import json
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

import paho.mqtt.client as mqtt


# [설명] ROS2의 분리된 분석 결과를 통합하고 MQTT로 Uno Q에 보내는 노드이다.
class HardwareNode(Node):

    def __init__(self):
        super().__init__('hardware_node')

        # [설명] 실행 시 mqtt_host와 mqtt_port를 지정하여 실제 Uno Q 브로커로 연결할 수 있다.
        self.declare_parameter('mqtt_host', '127.0.0.1')
        self.declare_parameter('mqtt_port', 1883)

        host = self.get_parameter('mqtt_host').value
        port = self.get_parameter('mqtt_port').value

        self.mqtt_topic = 'smart_outdoor/result'
        self.request_id = None
        # [설명] 요청 ID별로 요약, 추천, 경고 데이터를 임시로 저장하는 사전이다.
        self.parts = {}

        self.payload = {
            'state': 'waiting',
            'request_id': ''
        }

        self.dirty = True
        self.last_sent = 0.0

        self.client = mqtt.Client()
        # [설명] MQTT 브로커에 비동기로 접속하고 네트워크 처리를 별도 루프로 실행한다.
        self.client.connect_async(host, port, 60)
        self.client.loop_start()

        self.create_subscription(
            String, '/outing/settings',
            self.settings_callback, 10
        )

        self.create_subscription(
            String, '/weather/summary',
            lambda msg: self.receive('summary', msg), 10
        )

        self.create_subscription(
            String, '/recommendation',
            lambda msg: self.receive('recommendation', msg), 10
        )

        self.create_subscription(
            String, '/alert',
            lambda msg: self.receive('alert', msg), 10
        )

        # [설명] 1초마다 발행 조건을 확인한다. 실제 동일 결과 재발행 간격은 아래 5초 조건으로 제한한다.
        self.create_timer(1.0, self.publish_mqtt)

        self.get_logger().info(
            f'하드웨어 연동 노드 실행: {host}:{port}'
        )

    # [설명] 새 요청이면 준비 중 상태로 바꾸고 해당 요청의 결과 통합을 시도한다.
    def settings_callback(self, msg):
        try:
            data = json.loads(msg.data)
            rid = data['request_id']

            if rid != self.request_id:
                self.request_id = rid
                self.payload = {
                    'state': 'waiting',
                    'request_id': rid
                }
                self.dirty = True
                self.combine()

        except Exception as e:
            self.get_logger().error(str(e))

    # [설명] 서로 다른 토픽에서 온 결과를 요청 ID와 데이터 종류별로 저장한다.
    def receive(self, kind, msg):
        try:
            data = json.loads(msg.data)
            rid = data['request_id']

            self.parts.setdefault(rid, {})[kind] = data

            # [설명] 미완료 요청 데이터가 계속 누적되지 않도록 최대 16개 그룹만 유지한다.
            while len(self.parts) > 16:
                del self.parts[next(iter(self.parts))]

            self.combine()

        except Exception as e:
            self.get_logger().error(str(e))

    # [설명] 현재 요청의 요약, 추천, 경고 세 가지가 모두 모일 때만 ready 결과를 만든다.
    def combine(self):
        rid = self.request_id

        if rid is None:
            return

        group = self.parts.get(rid, {})

        if not all(k in group for k in (
            'summary', 'recommendation', 'alert'
        )):
            return

        s = group['summary']
        r = group['recommendation']
        a = group['alert']

        # 기존 추천 결과를 OLED용 영어로 변환
        # [설명] 이전 OLED용 영문 복장 이름도 유지한다. 최종 한글 출력은 outfit 필드를 사용한다.
        wear_map = {
            '패딩': 'PADDING',
            '겨울용 코트': 'COAT',
            '트렌치코트': 'TRENCH',
            '니트': 'KNIT',
            '카디건': 'CARDIGAN',
            '긴팔 셔츠': 'LONG SLEEVE',
            '반팔 상의': 'T-SHIRT'
        }

        wear = 'CHECK GUI'

        for korean, english in wear_map.items():
            if r['outfit'].startswith(korean):
                wear = english
                break

        self.payload = {
            'state': 'ready',
            'request_id': rid,
            'region': s['region'],
            'min_temp': s['min_temp'],
            'max_temp': s['max_temp'],
            'min_feel': s['min_feel'],
            'adjusted_temp': r['adjusted_temp'],
            'rain_probability': s['max_rain_probability'],
            'outfit': r['outfit'],
            'wear': wear,
            'items': r['items'],
            'umbrella': '우산' in r['items'],
            'alert_count': a['alert_count'],
            'alerts': a['alerts'],
            # [설명] 실제 경고 개수가 1개 이상이면 하드웨어 경고 플래그를 True로 설정한다.
            'warning': a['alert_count'] > 0
        }

        self.dirty = True
        self.parts.pop(rid, None)

        self.get_logger().info(
            '기상정보 및 맞춤형 추천 결과 통합 완료'
        )

    # [설명] MQTT 연결 확인 후 새 결과 또는 주기적인 동일 결과를 발행한다.
    def publish_mqtt(self):
        if not self.client.is_connected():
            return

        now = time.monotonic()

        # [설명] 변경되지 않은 결과는 마지막 발행 후 5초가 지나기 전까지 다시 보내지 않는다.
        if not self.dirty and now - self.last_sent < 5:
            return

        # [설명] smart_outdoor/result 토픽에 JSON을 QoS 1, retain=False로 발행한다.
        result = self.client.publish(
            self.mqtt_topic,
            json.dumps(self.payload, ensure_ascii=False),
            qos=1,
            retain=False
        )

        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            if self.dirty:
                self.get_logger().info(
                    'MQTT 발행 요청: ' +
                    json.dumps(self.payload, ensure_ascii=False)
                )

            self.dirty = False
            self.last_sent = now

    # [설명] 노드 종료 시 MQTT 연결과 네트워크 루프를 정리한다.
    def close_mqtt(self):
        self.client.disconnect()
        self.client.loop_stop()


def main(args=None):
    rclpy.init(args=args)
    node = HardwareNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.close_mqtt()
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
