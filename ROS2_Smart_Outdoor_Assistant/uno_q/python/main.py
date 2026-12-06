import os
import socket
import struct
from uno_q_receiver import run


# [설명] 환경변수 또는 로컬 주소와 기본 게이트웨이를 이용해 MQTT 브로커 주소를 찾는다.
def find_mqtt_host():
    # [설명] MQTT_HOST 환경변수가 지정돼 있다면 그 주소를 우선 사용한다.
    configured = os.environ.get("MQTT_HOST")
    if configured:
        return configured

    # [설명] 로컬 주소를 후보에 넣고 Linux 라우팅 테이블에서 기본 게이트웨이를 추가한다.
    candidates = ["127.0.0.1"]

    with open("/proc/net/route") as f:
        for line in f.readlines()[1:]:
            fields = line.split()
            if fields[1] == "00000000":
                gateway = socket.inet_ntoa(
                    struct.pack("<I", int(fields[2], 16))
                )
                candidates.append(gateway)

    for host in candidates:
        try:
            # [설명] 후보 주소의 TCP 1883 포트에 연결 가능한지 확인한다. MQTT 인증 성공까지 확인하는 것은 아니다.
            with socket.create_connection((host, 1883), timeout=3):
                print(f"MQTT HOST: {host}", flush=True)
                return host
        except OSError:
            continue

    raise RuntimeError("MQTT broker not reachable")


# [설명] App Lab 실행 진입점이다. 브로커 주소를 찾아 실제 MPU-MCU Bridge 모드로 수신부를 실행한다.
if __name__ == "__main__":
    run(
        host=find_mqtt_host(),
        bridge_mode=True
    )
