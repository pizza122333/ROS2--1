import json
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class WeatherApiNode(Node):

    def __init__(self):
        super().__init__('weather_api_node')

        self.settings = None

        # 시간대별 기상정보 발행
        self.weather_pub = self.create_publisher(
            String, '/weather/hourly', 10
        )

        # API 조회 상태 발행
        self.status_pub = self.create_publisher(
            String, '/weather/status', 10
        )

        # 사용자 외출 조건 구독
        self.settings_sub = self.create_subscription(
            String,
            '/outing/settings',
            self.settings_callback,
            10
        )

        # 5분마다 기상정보 갱신
        self.timer = self.create_timer(
            300.0, self.fetch_weather
        )

        self.get_logger().info(
            '기상정보 수집 노드 실행 - 사용자 설정 대기 중'
        )

    def publish_json(self, publisher, data):
        msg = String()
        msg.data = json.dumps(data, ensure_ascii=False)
        publisher.publish(msg)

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

    def fetch_weather(self):
        if self.settings is None:
            return

        region = self.settings['region']
        request_id = self.settings.get('request_id')

        url = 'https://api.open-meteo.com/v1/forecast'

        fields = {
            'temperature': 'temperature_2m',
            'apparent_temperature': 'apparent_temperature',
            'humidity': 'relative_humidity_2m',
            'rain_probability': 'precipitation_probability',
            'precipitation': 'precipitation',
            'wind_speed': 'wind_speed_10m'
        }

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
            response = requests.get(
                url, params=params, timeout=15
            )
            response.raise_for_status()

            # ③ 기상정보 파싱
            hourly = response.json()['hourly']
            weather_list = []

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
