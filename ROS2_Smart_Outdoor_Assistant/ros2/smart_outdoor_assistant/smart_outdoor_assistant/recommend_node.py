import json
import math
from datetime import datetime, timedelta

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class RecommendNode(Node):

    def __init__(self):
        super().__init__('recommend_node')

        self.settings = None
        self.weather = None

        # 사용자 설정 구독
        self.create_subscription(
            String, '/outing/settings',
            self.settings_callback, 10
        )

        # 전체 시간별 기상정보 구독
        self.create_subscription(
            String, '/weather/hourly',
            self.weather_callback, 10
        )

        # 외출 구간 예보 발행
        self.outing_pub = self.create_publisher(
            String, '/weather/outing', 10
        )

        # 기상 특징 발행
        self.summary_pub = self.create_publisher(
            String, '/weather/summary', 10
        )

        # 맞춤형 추천 결과 발행
        self.recommend_pub = self.create_publisher(
            String, '/recommendation', 10
        )

        self.get_logger().info(
            '추천 노드 실행 - 기상정보 대기 중'
        )

    def publish_json(self, publisher, data):
        msg = String()
        msg.data = json.dumps(data, ensure_ascii=False)
        publisher.publish(msg)

    def settings_callback(self, msg):
        try:
            self.settings = json.loads(msg.data)
            self.analyze()
        except Exception as e:
            self.get_logger().error(str(e))

    def weather_callback(self, msg):
        try:
            self.weather = json.loads(msg.data)
            self.analyze()
        except Exception as e:
            self.get_logger().error(str(e))

    def analyze(self):
        if self.settings is None or self.weather is None:
            return

        # 서로 다른 요청의 데이터가 섞이는 것을 방지
        if self.settings['request_id'] != self.weather['request_id']:
            return

        request_id = self.settings['request_id']
        region = self.settings['region']
        date = self.settings['date']
        sensitivity = self.settings['sensitivity']

        start = datetime.fromisoformat(
            date + 'T' + self.settings['start_time']
        )

        end = datetime.fromisoformat(
            date + 'T' + self.settings['end_time']
        )

        # 자정을 넘겨 귀가하는 경우
        if end < start:
            end += timedelta(days=1)

        # ④ 외출 시간대 추출
        selected = [
            row for row in self.weather['hourly']
            if start <= datetime.fromisoformat(row['time']) <= end
        ]

        if not selected:
            self.get_logger().warning(
                '선택한 외출 시간대의 예보가 없습니다.'
            )
            return

        expected = int((end - start).total_seconds() // 3600) + 1

        if len(selected) != expected:
            self.get_logger().warning(
                '외출 구간의 일부 예보가 누락되었습니다.'
            )
            return

        fields = [
            'temperature', 'apparent_temperature',
            'humidity', 'rain_probability',
            'precipitation', 'wind_speed'
        ]

        for row in selected:
            for field in fields:
                value = row.get(field)
                if not isinstance(value, (int, float)) or not math.isfinite(value):
                    self.get_logger().warning(
                        '유효하지 않은 기상 데이터가 있습니다.'
                    )
                    return

        # ⑤ 기상 특징 계산
        min_temp = min(r['temperature'] for r in selected)
        max_temp = max(r['temperature'] for r in selected)

        min_feel = min(
            r['apparent_temperature'] for r in selected
        )

        max_rain_prob = max(
            r['rain_probability'] for r in selected
        )

        max_rain = max(
            r['precipitation'] for r in selected
        )

        max_wind = max(
            r['wind_speed'] for r in selected
        )

        temp_diff = round(max_temp - min_temp, 1)

        rain_peak = max(
            selected, key=lambda r: r['precipitation']
        )

        coldest = min(
            selected, key=lambda r: r['apparent_temperature']
        )

        summary = {
            'request_id': request_id,
            'region': region,
            'start': start.isoformat(),
            'end': end.isoformat(),
            'count': len(selected),
            'min_temp': min_temp,
            'max_temp': max_temp,
            'min_feel': min_feel,
            'temp_diff': temp_diff,
            'max_rain_probability': max_rain_prob,
            'max_precipitation': max_rain,
            'max_wind_speed': max_wind,
            'rain_peak_time': rain_peak['time'],
            'coldest_time': coldest['time'],
            'return_temperature': selected[-1]['temperature']
        }

        # ⑥ 개인별 맞춤 옷차림 추천
        adjustment = {
            'cold': -3,
            'normal': 0,
            'hot': 3
        }.get(sensitivity, 0)

        adjusted_temp = min_feel + adjustment

        # Clothing reference: Weathernews (2023-12-01)
        # https://weathernews.jp/s/topics/202311/300085/
        # Original temperature ranges are adapted to
        # personalized apparent temperature.

        if adjusted_temp < 5:
            outfit = '패딩, 보온성 있는 상의'

        elif adjusted_temp < 8:
            outfit = '겨울용 코트, 니트'

        elif adjusted_temp < 12:
            outfit = '트렌치코트, 긴팔 상의'

        elif adjusted_temp < 16:
            outfit = '니트, 긴팔 상의'

        elif adjusted_temp < 20:
            outfit = '카디건, 긴팔 상의'

        elif adjusted_temp < 25:
            outfit = '긴팔 셔츠'

        else:
            outfit = '반팔 상의'

        if temp_diff >= 7:
            outfit += ' / 탈착하기 쉬운 겉옷 권장'

        # ⑦ 준비물 추천
        items = []

        if max_rain_prob >= 40 or max_rain > 0:
            items.append('우산')

        if max_rain >= 3:
            items.append('방수 신발 또는 우비')

        if max_wind >= 8:
            items.append('방풍용품')

        if adjusted_temp <= 0:
            items.append('장갑 또는 목도리')

        if not items:
            items.append('별도 추가 준비물 없음')

        recommendation = {
            'request_id': request_id,
            'region': region,
            'sensitivity': sensitivity,
            'adjusted_temp': round(adjusted_temp, 1),
            'outfit': outfit,
            'items': items
        }

        # 분석 결과를 각각의 토픽으로 발행
        self.publish_json(self.outing_pub, {
            'request_id': request_id,
            'region': region,
            'hourly': selected
        })

        self.publish_json(self.summary_pub, summary)
        self.publish_json(
            self.recommend_pub, recommendation
        )

        # 테스트 및 발표 증빙용 로그
        self.get_logger().info(
            '===== 외출 시간대 추출 결과 ====='
        )

        self.get_logger().info(
            f'{region} | {start:%m/%d %H:%M} ~ '
            f'{end:%m/%d %H:%M} | {len(selected)}개 예보'
        )

        self.get_logger().info(
            '===== 기상 특징 계산 결과 ====='
        )

        self.get_logger().info(
            f'최저기온: {min_temp}°C | 최고기온: {max_temp}°C'
        )

        self.get_logger().info(
            f'최저체감온도: {min_feel}°C | 기온차: {temp_diff}°C'
        )

        self.get_logger().info(
            f'최대강수확률: {max_rain_prob}% | '
            f'최대시간당강수량: {max_rain}mm'
        )

        self.get_logger().info(
            f'최대풍속: {max_wind}m/s'
        )

        self.get_logger().info(
            '===== 맞춤형 추천 결과 ====='
        )

        self.get_logger().info(
            f'온도 민감도: {sensitivity}'
        )

        self.get_logger().info(
            f'추천 옷차림: {outfit}'
        )

        self.get_logger().info(
            f'추천 준비물: {", ".join(items)}'
        )


def main(args=None):
    rclpy.init(args=args)
    node = RecommendNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
