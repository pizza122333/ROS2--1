import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# [설명] OLED 해상도는 가로 128, 세로 64픽셀이다.
WIDTH = 128
HEIGHT = 64


# [설명] 앱 내부 TTC 폰트 및 글꼴 인덱스를 우선 사용하고 없으면 시스템 폰트를 검색한다.
def find_font():
    base = Path(__file__).resolve().parent
    bundled_font = base / "NotoSansCJK.ttc"
    index_file = base / "font_index.txt"

    if bundled_font.exists() and index_file.exists():
        return str(bundled_font), int(index_file.read_text().strip())

    result = subprocess.check_output(
        [
            "fc-match", "-f", "%{file}\n%{index}\n",
            "Noto Sans CJK KR"
        ],
        text=True
    ).splitlines()

    return result[0], int(result[1])


# [설명] Pillow로 TTC 안의 지정한 글꼴을 원하는 크기로 불러온다.
def load_font(font_path, font_index, size):
    return ImageFont.truetype(
        font_path, size, index=font_index
    )


# [설명] 날씨와 추천 정보를 한글 글리프가 포함된 OLED용 흑백 이미지로 렌더링한다.
def render_oled(data):
    font_path, font_index = find_font()

    # [설명] 검은색 8비트 회색조 캔버스를 생성하고 글씨를 흰색으로 그린다.
    image = Image.new("L", (WIDTH, HEIGHT), 0)
    draw = ImageDraw.Draw(image)

    title_font = load_font(font_path, font_index, 12)
    body_font = load_font(font_path, font_index, 10)
    small_font = load_font(font_path, font_index, 9)

    # [설명] 글자의 경계 상자를 계산하여 지정 위치 또는 화면 중앙에 맞춰 그린다.
    def draw_text(text, x, y, font, center=False):
        box = draw.textbbox((0, 0), text, font=font)
        w = box[2] - box[0]

        if center:
            x = (WIDTH - w) // 2

        draw.text(
            (x - box[0], y - box[1]),
            text,
            font=font,
            fill=255
        )

    # [설명] 글자가 폭 124픽셀, 높이 12픽셀 이내에 들어오도록 글꼴 크기를 선택한다.
    def fit_text(text, y, prefer_small=False):
        fonts = (
            [body_font, small_font]
            if prefer_small
            else [title_font, body_font, small_font]
        )

        for font in fonts:
            box = draw.textbbox((0, 0), text, font=font)
            w = box[2] - box[0]
            h = box[3] - box[1]

            if w <= 124 and h <= 12:
                draw_text(text, 2, y, font)
                return

        # [설명] 어떤 글꼴 크기로도 맞지 않으면 처음 12글자만 작은 글꼴로 표시한다.
        draw_text(text[:12], 2, y, small_font)

    draw_text(
        "\uc2a4\ub9c8\ud2b8 \uc678\ucd9c \ub3c4\uc6b0\ubbf8",
        0, 1, title_font, center=True
    )

    draw.line((2, 13, 125, 13), fill=255)

    # [설명] 아직 준비되지 않았거나 수신이 중단된 경우 날씨 정보 대신 대기 문구를 그린다.
    if data.get("state") != "ready":
        draw_text(
            "\ub0a0\uc528\uc815\ubcf4 \uc218\uc2e0 \ub300\uae30 \uc911",
            0, 30, body_font, center=True
        )

    else:
        outfit = data.get("outfit", "")
        # [설명] 작은 화면에서는 전체 복장 목록 대신 첫 번째 핵심 복장만 표시한다.
        outfit = outfit.split(",")[0]
        outfit = outfit.split(" / ")[0]

        min_temp = data.get("min_temp", 0)
        max_temp = data.get("max_temp", 0)
        rain = data.get("rain_probability", 0)

        fit_text(
            f"\uae30\uc628: {min_temp:g}~{max_temp:g}\u2103",
            17, prefer_small=True
        )

        fit_text(
            f"\ucd94\ucc9c: {outfit}",
            29, prefer_small=True
        )

        fit_text(
            f"\uac15\uc218\ud655\ub960: {rain:g}%",
            41, prefer_small=True
        )

        # [설명] 우산 안내를 우선하고 그 외에는 일반 경고 또는 주의사항 없음 문구를 표시한다.
        if data.get("umbrella"):
            status = "\uc6b0\uc0b0\uc744 \ucc59\uae30\uc138\uc694!"
        elif data.get("warning"):
            status = "\uc678\ucd9c \uc2dc \uc8fc\uc758\ud558\uc138\uc694!"
        else:
            status = "\uc8fc\uc758\uc0ac\ud56d \uc5c6\uc74c"

        fit_text(status, 53, prefer_small=True)

    # [설명] 밝기 96을 기준으로 픽셀을 0 또는 1비트 흑백 이미지로 변환한다. 128×64÷8=1024바이트이다.
    return image.point(
        lambda p: 255 if p >= 96 else 0,
        mode="1"
    )


# [설명] 개발용 미리보기 경로이다. 실제 앱은 main.py에서 수신부와 render_oled를 호출한다.
def preview():
    import paho.mqtt.client as mqtt

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("MQTT CONNECTED", flush=True)
            client.subscribe(
                "smart_outdoor/result", qos=1
            )
        else:
            print("MQTT CONNECTION FAILED:", rc)

    def on_message(client, userdata, msg):
        try:
            data = json.loads(
                msg.payload.decode("utf-8")
            )

            if data.get("state") != "ready":
                return

            image = render_oled(data)
            folder = Path(__file__).resolve().parent

            image.save(folder / "oled_preview.png")

            image.resize(
                (512, 256),
                Image.Resampling.NEAREST
            ).save(folder / "oled_preview_4x.png")

            frame = image.tobytes()

            (folder / "oled_frame.bin").write_bytes(frame)

            print("OLED RENDER COMPLETE")
            print("Resolution:", image.size)
            print("Frame size:", len(frame), "bytes")
            print("Request ID:", data.get("request_id"))
            print("Saved to:", folder)

            client.disconnect()

        except Exception as e:
            print("OLED RENDER ERROR:", e)

    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message

    client.connect("127.0.0.1", 1883, 60)
    client.loop_forever()


if __name__ == "__main__":
    preview()
