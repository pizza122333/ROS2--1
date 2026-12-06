import os
import socket
import struct
from uno_q_receiver import run


def find_mqtt_host():
    configured = os.environ.get("MQTT_HOST")
    if configured:
        return configured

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
            with socket.create_connection((host, 1883), timeout=3):
                print(f"MQTT HOST: {host}", flush=True)
                return host
        except OSError:
            continue

    raise RuntimeError("MQTT broker not reachable")


if __name__ == "__main__":
    run(
        host=find_mqtt_host(),
        bridge_mode=True
    )
