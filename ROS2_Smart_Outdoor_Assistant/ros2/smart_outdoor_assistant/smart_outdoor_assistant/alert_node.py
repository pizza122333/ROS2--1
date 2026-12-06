import json
import rclpy

from rclpy.node import Node
from std_msgs.msg import String


class AlertNode(Node):

    def __init__(self):
        super().__init__('alert_node')

        self.summary_sub = self.create_subscription(
            String,
            '/weather/summary',
            self.summary_callback,
            10
        )

        self.alert_pub = self.create_publisher(
            String,
            '/alert',
            10
        )

        self.get_logger().info(
            '알림 노드 실행 - 기상 특징 대기 중'
        )

    def summary_callback(self, msg):
        try:
            summary = json.loads(msg.data)

            request_id = summary['request_id']
            region = summary['region']

            temp_diff = summary['temp_diff']
            min_feel = summary['min_feel']
            max_temp = summary['max_temp']
            rain_prob = summary['max_rain_probability']
            precipitation = summary['max_precipitation']
            wind_speed = summary['max_wind_speed']

            alerts = []

            if temp_diff >= 7:
                alerts.append(
                    f'외출 시간대 기온차가 {temp_diff}°C입니다. '
                    '기온 변화에 주의하세요.'
                )

            if rain_prob >= 40 or precipitation > 0:
                alerts.append(
                    f'최대 강수 확률은 {rain_prob}%입니다. '
                    '강수 가능성에 주의하세요.'
                )

            if precipitation >= 3:
                alerts.append(
                    f'최대 시간당 강수량이 {precipitation}mm입니다. '
                    '이동 시 주의하세요.'
                )

            if wind_speed >= 8:
                alerts.append(
                    f'최대 풍속이 {wind_speed}m/s입니다. '
                    '강한 바람에 주의하세요.'
                )

            if min_feel <= 0:
                alerts.append(
                    f'최저 체감온도가 {min_feel}°C입니다. '
                    '체온 유지에 주의하세요.'
                )

            if max_temp >= 30:
                alerts.append(
                    f'최고기온이 {max_temp}°C입니다. '
                    '더위와 수분 부족에 주의하세요.'
                )

            alert_count = len(alerts)

            if not alerts:
                alerts.append(
                    '설정된 기준에 해당하는 기상 주의사항이 없습니다.'
                )

            result = {
                'request_id': request_id,
                'region': region,
                'alert_count': alert_count,
                'alerts': alerts
            }

            alert_msg = String()
            alert_msg.data = json.dumps(
                result, ensure_ascii=False
            )

            self.alert_pub.publish(alert_msg)

            self.get_logger().info(
                '===== 외출 주의 알림 결과 ====='
            )

            self.get_logger().info(
                f'지역: {region}'
            )

            self.get_logger().info(
                f'주의 알림 수: {alert_count}개'
            )

            for alert in alerts:
                self.get_logger().info(alert)

            self.get_logger().info(
                '/alert 토픽 발행 완료'
            )

        except Exception as e:
            self.get_logger().error(
                f'알림 생성 실패: {e}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = AlertNode()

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
