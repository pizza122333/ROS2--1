import argparse
import json
import time
from queue import Queue, Empty
from pathlib import Path

import paho.mqtt.client as mqtt
from oled_renderer import render_oled

# [설명] PC의 hardware_node와 동일한 MQTT 토픽 이름을 사용한다.
TOPIC = "smart_outdoor/result"
# [설명] 1024바이트 프레임을 32바이트씩 총 32개 블록으로 나눈다.
CHUNK_SIZE = 32
# [설명] 새 데이터가 약 15초 동안 없으면 수신 대기 화면으로 전환한다.
TIMEOUT = 15

# [설명] MQTT 수신과 OLED 렌더링, 실제 Bridge 또는 개발용 모드를 실행한다.
def run(host="127.0.0.1", bridge_mode=False):

    bridge = None

    if bridge_mode:
        from arduino.app_utils import App, Bridge
        bridge = Bridge

    # [설명] MQTT 콜백에서 받은 메시지를 큐에 저장하고 출력 처리는 별도 루프에서 수행한다.
    inbox = Queue()
    last_signature = None
    last_seen = time.monotonic()
    timed_out = False

    folder = Path(__file__).resolve().parent

    # [설명] MQTT 연결 성공 시 결과 토픽을 QoS 1로 구독한다.
    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("MQTT 연결 성공", flush=True)
            client.subscribe(TOPIC, qos=1)
        else:
            print("MQTT 연결 실패:", rc)

    # [설명] 수신 바이트를 UTF-8 JSON으로 디코딩한 후 처리 큐에 넣는다.
    def on_message(client, userdata, msg):
        try:
            data = json.loads(
                msg.payload.decode("utf-8")
            )
            inbox.put(data)
        except Exception as e:
            print("수신 오류:", e)

    # [설명] 수신한 데이터로 OLED 프레임과 하드웨어 상태 값을 만들어 MCU에 전달한다.
    def output(data):
        nonlocal last_signature

        image = render_oled(data)
        frame = image.tobytes()

        # [설명] 해상도와 1비트 형식에 맞는 프레임 길이인지 검사한다.
        if len(frame) != 1024:
            raise ValueError("OLED 이미지 크기 오류")

        ready = data.get("state") == "ready"
        warning = ready and bool(
            data.get("warning", False)
        )

        # 0: 대기, 1: 정상, 2: 경고
        # [설명] 0은 대기, 1은 정상, 2는 경고 상태로 MCU에 전달한다.
        state = 2 if warning else (1 if ready else 0)

        signature = (frame, state)

        chunks = [
            frame[i:i + CHUNK_SIZE]
            for i in range(0, len(frame), CHUNK_SIZE)
        ]

        if bridge is not None:
            # [설명] 프레임과 상태가 변경되었을 때만 이미지 블록을 다시 보낸다.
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

            # [설명] 이미지가 같아도 출력 적용 RPC를 호출하여 MCU 상태와 마지막 갱신 시간을 업데이트한다.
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

    # [설명] 큐에서 최신 데이터를 선택하고 수신 시간 및 타임아웃 상태를 관리한다.
    def process():
        nonlocal last_seen, timed_out, last_signature

        try:
            data = inbox.get(timeout=0.2)

            # [설명] 밀린 데이터가 있을 경우 이전 항목들을 건너뛰고 가장 최근 데이터를 사용한다.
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
                    # [설명] 일정 시간 데이터가 오지 않으면 대기 상태를 MCU에 출력한다.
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
            # [설명] App Lab의 사용자 루프로 process 함수를 반복 실행한다.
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
