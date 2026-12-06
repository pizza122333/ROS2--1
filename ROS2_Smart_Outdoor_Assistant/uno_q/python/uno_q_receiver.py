import argparse
import json
import time
from queue import Queue, Empty
from pathlib import Path

import paho.mqtt.client as mqtt
from oled_renderer import render_oled

TOPIC = "smart_outdoor/result"
CHUNK_SIZE = 32
TIMEOUT = 15

def run(host="127.0.0.1", bridge_mode=False):

    bridge = None

    if bridge_mode:
        from arduino.app_utils import App, Bridge
        bridge = Bridge

    inbox = Queue()
    last_signature = None
    last_seen = time.monotonic()
    timed_out = False

    folder = Path(__file__).resolve().parent

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("MQTT 연결 성공", flush=True)
            client.subscribe(TOPIC, qos=1)
        else:
            print("MQTT 연결 실패:", rc)

    def on_message(client, userdata, msg):
        try:
            data = json.loads(
                msg.payload.decode("utf-8")
            )
            inbox.put(data)
        except Exception as e:
            print("수신 오류:", e)

    def output(data):
        nonlocal last_signature

        image = render_oled(data)
        frame = image.tobytes()

        if len(frame) != 1024:
            raise ValueError("OLED 이미지 크기 오류")

        ready = data.get("state") == "ready"
        warning = ready and bool(
            data.get("warning", False)
        )

        # 0: 대기, 1: 정상, 2: 경고
        state = 2 if warning else (1 if ready else 0)

        signature = (frame, state)

        chunks = [
            frame[i:i + CHUNK_SIZE]
            for i in range(0, len(frame), CHUNK_SIZE)
        ]

        if bridge is not None:
            if signature != last_signature:
                for i, chunk in enumerate(chunks):
                    result = bridge.call(
                        "write_frame_chunk",
                        i * CHUNK_SIZE,
                        chunk.hex()
                    )

                    if not result:
                        raise RuntimeError(
                            "Bridge 이미지 전달 실패"
                        )

            result = bridge.call("apply_frame", state)

            if not result:
                raise RuntimeError("MCU 출력 적용 실패")

        if signature != last_signature:
            image.save(folder / "uno_q_preview.png")

            print("\n==============================")
            print("Uno Q 수신 프로그램")
            print("실행 모드:",
                  "실제 Bridge" if bridge_mode
                  else "연결 전 테스트")
            print("요청 ID:", data.get("request_id", ""))
            print("OLED 해상도:", image.size)
            print("이미지 크기:", len(frame), "bytes")
            print("전송 블록:", len(chunks), "개")
            print("빨간색 LED:",
                  "켜짐" if state == 2 else "꺼짐")
            print("초록색 LED:",
                  "켜짐" if state == 1 else "꺼짐")
            print("부저:",
                  "경고음 요청" if state == 2
                  else "꺼짐")
            print("출력 데이터 준비 완료")
            print("==============================",
                  flush=True)

        last_signature = signature

    def process():
        nonlocal last_seen, timed_out, last_signature

        try:
            data = inbox.get(timeout=0.2)

            while not inbox.empty():
                data = inbox.get_nowait()

            last_seen = time.monotonic()
            timed_out = False

            output(data)

        except Empty:
            if (not timed_out and
                    time.monotonic() - last_seen > TIMEOUT):

                timed_out = True
                print("통신 시간 초과 - 대기 상태 전환")

                try:
                    output({"state": "waiting"})
                except Exception as e:
                    last_signature = None
                    print("출력 오류:", e)

        except Exception as e:
            last_signature = None
            print("처리 오류:", e)

    if hasattr(mqtt, "CallbackAPIVersion"):
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION1
        )
    else:
        client = mqtt.Client()

    client.on_connect = on_connect
    client.on_message = on_message

    client.connect_async(host, 1883, 60)
    client.loop_start()

    try:
        if bridge_mode:
            App.run(user_loop=process)
        else:
            while True:
                process()

    except KeyboardInterrupt:
        pass

    finally:
        client.disconnect()
        client.loop_stop()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--host", default="127.0.0.1"
    )

    parser.add_argument(
        "--bridge", action="store_true"
    )

    args = parser.parse_args()

    run(args.host, args.bridge)
