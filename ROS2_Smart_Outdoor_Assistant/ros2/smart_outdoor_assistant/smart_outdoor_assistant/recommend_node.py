import json
import math
from datetime import datetime, timedelta

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


# [설명] 사용자 조건과 시간별 예보를 결합하여 기상 특징 및 맞춤 추천을 계산한다.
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

    # [설명] 외출 조건을 저장한다. 예보도 준비되면 analyze에서 계산한다.
    def settings_callback(self, msg):
        try:
            self.settings = json.loads(msg.data)
            self.analyze()
        except Exception as e:
            self.get_logger().error(str(e))

    # [설명] 시간별 예보를 저장하고 조건과 함께 분석할 수 있는지 확인한다.
    def weather_callback(self, msg):
        try:
            self.weather = json.loads(msg.data)
            self.analyze()
        except Exception as e:
            self.get_logger().error(str(e))

    # [설명] 동일 요청의 조건과 예보가 모두 준비됐을 때만 추천 로직을 진행한다.
    def analyze(self):
        if self.settings is None or self.weather is None:
            return

        # 서로 다른 요청의 데이터가 섞이는 것을 방지
        # [설명] 이전 요청의 날씨와 새 요청의 조건이 섞이지 않게 하는 검사이다.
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
        # [설명] 내부 분석에서는 자정을 넘는 종료 시간을 다음 날로 보정한다. 현재 GUI는 당일 외출만 허용한다.
        if end < start:
            end += timedelta(days=1)

        # ④ 외출 시간대 추출
        # [설명] 전체 예보에서 사용자가 선택한 시작~종료 시간에 포함되는 데이터만 추출한다.
        selected = [
            row for row in self.weather['hourly']
            if start <= datetime.fromisoformat(row['time']) <= end
        ]

        if not selected:
            self.get_logger().warning(
                '선택한 외출 시간대의 예보가 없습니다.'
            )
            return

        # [설명] 시작과 종료 시간을 포함한 예상 데이터 개수를 계산하여 누락을 검사한다.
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
                # [설명] None, 문자열, NaN, 무한대 등 정상적인 수치가 아닌 데이터는 추천에 사용하지 않는다.
                if not isinstance(value, (int, float)) or not math.isfinite(value):
                    self.get_logger().warning(
                        '유효하지 않은 기상 데이터가 있습니다.'
                    )
                    return

        # ⑤ 기상 특징 계산
        # [설명] 외출 구간의 최저/최고 기온, 최저 체감온도, 최대 강수와 풍속을 구한다.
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

        # [설명] 일교차가 아닌 사용자가 지정한 외출 시간 구간의 기온차를 계산한다.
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
        # [설명] 추위 민감 -3, 보통 0, 더위 민감 +3의 자체 설정 보정값을 선택한다.
        adjustment = {
            'cold': -3,
            'normal': 0,
            'hot': 3
        }.get(sensitivity, 0)

        # [설명] 외출 중 가장 낮은 체감온도에 개인별 보정값을 더한다.
        adjusted_temp = min_feel + adjustment

        # Clothing reference: Weathernews (2023-12-01)
        # https://weathernews.jp/s/topics/202311/300085/
        # Original temperature ranges are adapted to
        # personalized apparent temperature.

        # [설명] 보정된 온도를 구간별 조건문으로 분류하여 복장을 선택한다. 학습 모델은 사용하지 않는다.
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

        # [설명] 외출 구간 기온차가 크면 쉽게 벗고 입을 수 있는 겉옷을 추가 권장한다.
        if temp_diff >= 7:
            outfit += ' / 탈착하기 쉬운 겉옷 권장'

        # ⑦ 준비물 추천
        # [설명] 강수확률, 강수량, 풍속과 보정 온도를 기준으로 추가 준비물을 결정한다.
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
        # [설명] 외출 구간 예보, 기상 요약, 추천 결과를 각각의 토픽으로 발행한다.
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
