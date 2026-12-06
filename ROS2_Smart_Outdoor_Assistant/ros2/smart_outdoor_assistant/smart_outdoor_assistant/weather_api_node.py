import json
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


# [설명] 사용자 좌표를 기반으로 Open-Meteo API의 시간별 예보를 수집하는 노드이다.
class WeatherApiNode(Node):

    def __init__(self):
        super().__init__('weather_api_node')

        self.settings = None

        # 시간대별 기상정보 발행
        # [설명] 가공한 시간별 예보를 /weather/hourly로 발행한다.
        self.weather_pub = self.create_publisher(
            String, '/weather/hourly', 10
        )

        # API 조회 상태 발행
        # [설명] API 성공 또는 실패 상태를 /weather/status로 알려 준다.
        self.status_pub = self.create_publisher(
            String, '/weather/status', 10
        )

        # 사용자 외출 조건 구독
        # [설명] GUI에서 보낸 /outing/settings를 받아 settings_callback을 호출한다.
        self.settings_sub = self.create_subscription(
            String,
            '/outing/settings',
            self.settings_callback,
            10
        )

        # 5분마다 기상정보 갱신
        # [설명] 사용자 설정이 있을 때 300초(5분)마다 동일 조건의 예보를 다시 조회한다.
        self.timer = self.create_timer(
            300.0, self.fetch_weather
        )

        self.get_logger().info(
            '기상정보 수집 노드 실행 - 사용자 설정 대기 중'
        )

    # [설명] 딕셔너리를 JSON 문자열로 변환하고 std_msgs/String 메시지로 발행한다.
    def publish_json(self, publisher, data):
        msg = String()
        msg.data = json.dumps(data, ensure_ascii=False)
        publisher.publish(msg)

    # [설명] 수신한 조건을 파싱하고 좌표 범위를 확인한 후 즉시 날씨 조회를 시작한다.
    def settings_callback(self, msg):
        try:
            settings = json.loads(msg.data)

            latitude = float(settings['latitude'])
            longitude = float(settings['longitude'])

            if not (-90 <= latitude <= 90):
                raise ValueError('위도 범위 오류')

            if not (-180 <= longitude <= 180):
                raise ValueError('경도 범위 오류')

            self.settings = settings
            self.fetch_weather()

        except Exception as e:
            self.get_logger().error(
                f'사용자 설정 오류: {e}'
            )

    # [설명] 외출 조건이 없으면 반환하고, 있으면 API 요청부터 결과 발행까지 수행한다.
    def fetch_weather(self):
        if self.settings is None:
            return

        region = self.settings['region']
        request_id = self.settings.get('request_id')

        url = 'https://api.open-meteo.com/v1/forecast'

        # [설명] 서비스의 API 필드명을 프로젝트 내부의 통일된 기상 데이터 이름으로 매핑한다.
        fields = {
            'temperature': 'temperature_2m',
            'apparent_temperature': 'apparent_temperature',
            'humidity': 'relative_humidity_2m',
            'rain_probability': 'precipitation_probability',
            'precipitation': 'precipitation',
            'wind_speed': 'wind_speed_10m'
        }

        # [설명] 위도, 경도, 한국 시간대, m/s 단위, 2일 예보를 요청하도록 설정한다.
        params = {
            'latitude': self.settings['latitude'],
            'longitude': self.settings['longitude'],
            'hourly': ','.join(fields.values()),
            'timezone': 'Asia/Seoul',
            'wind_speed_unit': 'ms',
            'forecast_days': 2
        }

        try:
            # ② 기상정보 요청
            # [설명] HTTP GET 요청으로 예보를 가져오며 응답 대기 한도를 15초로 둔다.
            response = requests.get(
                url, params=params, timeout=15
            )
            response.raise_for_status()

            # ③ 기상정보 파싱
            # [설명] API 응답 JSON의 hourly 객체에서 시간대별 배열을 추출한다.
            hourly = response.json()['hourly']
            weather_list = []

            # [설명] 같은 인덱스의 기상값을 묶어서 한 시간당 하나의 딕셔너리로 재구성한다.
            for i, time in enumerate(hourly['time']):
                row = {'time': time}

                for name, key in fields.items():
                    row[name] = hourly[key][i]

                weather_list.append(row)

            fetched_at = datetime.now(
                ZoneInfo('Asia/Seoul')
            ).isoformat()

            result = {
                'request_id': request_id,
                'region': region,
                'fetched_at': fetched_at,
                'hourly': weather_list
            }

            # [설명] 요청 ID와 지역, 수집 시각, 예보 목록을 다음 노드에 전달한다.
            self.publish_json(self.weather_pub, result)

            self.publish_json(self.status_pub, {
                'request_id': request_id,
                'region': region,
                'success': True,
                'message': '기상정보 수집 성공',
                'fetched_at': fetched_at
            })

            self.get_logger().info(
                f'{region}: {len(weather_list)}시간 예보 발행 완료'
            )

        except Exception as e:
            self.get_logger().error(
                f'기상정보 조회 실패: {e}'
            )

            self.publish_json(self.status_pub, {
                'request_id': request_id,
                'region': region,
                'success': False,
                'message': str(e)
            })


# [설명] ROS2 초기화 후 노드를 생성하고 콜백이 실행되도록 spin한다.
def main(args=None):
    rclpy.init(args=args)
    node = WeatherApiNode()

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
