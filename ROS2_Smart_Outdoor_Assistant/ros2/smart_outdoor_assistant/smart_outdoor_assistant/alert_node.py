import json
import rclpy

from rclpy.node import Node
from std_msgs.msg import String


# [설명] 기상 요약값을 받아 기준에 해당하는 외출 주의사항을 생성한다.
class AlertNode(Node):

    def __init__(self):
        super().__init__('alert_node')

        # [설명] /weather/summary를 구독하여 summary_callback에서 경고를 판정한다.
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

    # [설명] 요청 ID와 기상 특징을 추출하고 조건별 경고 문구를 생성한다.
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

            # [설명] 한 요청에서 여러 경고가 동시에 발생할 수 있으므로 리스트에 모은다.
            alerts = []

            # [설명] 외출 시간대 기온차 7도 이상일 때 기온 변화 경고를 추가한다.
            if temp_diff >= 7:
                alerts.append(
                    f'외출 시간대 기온차가 {temp_diff}°C입니다. '
                    '기온 변화에 주의하세요.'
                )

            # [설명] 강수확률 40% 이상 또는 예상 강수량이 0보다 크면 강수 경고를 추가한다.
            if rain_prob >= 40 or precipitation > 0:
                alerts.append(
                    f'최대 강수 확률은 {rain_prob}%입니다. '
                    '강수 가능성에 주의하세요.'
                )

            # [설명] 최대 시간당 강수량이 3mm 이상이면 이동 주의 경고를 추가한다.
            if precipitation >= 3:
                alerts.append(
                    f'최대 시간당 강수량이 {precipitation}mm입니다. '
                    '이동 시 주의하세요.'
                )

            # [설명] 최대 풍속이 8m/s 이상이면 강풍 주의 경고를 추가한다.
            if wind_speed >= 8:
                alerts.append(
                    f'최대 풍속이 {wind_speed}m/s입니다. '
                    '강한 바람에 주의하세요.'
                )

            # [설명] 최저 체감온도가 0도 이하이면 체온 유지 경고를 추가한다.
            if min_feel <= 0:
                alerts.append(
                    f'최저 체감온도가 {min_feel}°C입니다. '
                    '체온 유지에 주의하세요.'
                )

            # [설명] 최고기온이 30도 이상이면 더위와 수분 부족 경고를 추가한다.
            if max_temp >= 30:
                alerts.append(
                    f'최고기온이 {max_temp}°C입니다. '
                    '더위와 수분 부족에 주의하세요.'
                )

            # [설명] 정상 안내 문구를 넣기 전에 실제 경고 개수를 저장한다.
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

            # [설명] 경고 개수와 문구를 /alert로 발행하여 GUI와 하드웨어가 활용한다.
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
