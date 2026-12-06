import json
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

import paho.mqtt.client as mqtt


class HardwareNode(Node):

    def __init__(self):
        super().__init__('hardware_node')

        self.declare_parameter('mqtt_host', '127.0.0.1')
        self.declare_parameter('mqtt_port', 1883)

        host = self.get_parameter('mqtt_host').value
        port = self.get_parameter('mqtt_port').value

        self.mqtt_topic = 'smart_outdoor/result'
        self.request_id = None
        self.parts = {}

        self.payload = {
            'state': 'waiting',
            'request_id': ''
        }

        self.dirty = True
        self.last_sent = 0.0

        self.client = mqtt.Client()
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

        self.create_timer(1.0, self.publish_mqtt)

        self.get_logger().info(
            f'하드웨어 연동 노드 실행: {host}:{port}'
        )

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

    def receive(self, kind, msg):
        try:
            data = json.loads(msg.data)
            rid = data['request_id']

            self.parts.setdefault(rid, {})[kind] = data

            while len(self.parts) > 16:
                del self.parts[next(iter(self.parts))]

            self.combine()

        except Exception as e:
            self.get_logger().error(str(e))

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
            'warning': a['alert_count'] > 0
        }

        self.dirty = True
        self.parts.pop(rid, None)

        self.get_logger().info(
            '기상정보 및 맞춤형 추천 결과 통합 완료'
        )

    def publish_mqtt(self):
        if not self.client.is_connected():
            return

        now = time.monotonic()

        if not self.dirty and now - self.last_sent < 5:
            return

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
