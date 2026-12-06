import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WIDTH = 128
HEIGHT = 64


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


def load_font(font_path, font_index, size):
    return ImageFont.truetype(
        font_path, size, index=font_index
    )


def render_oled(data):
    font_path, font_index = find_font()

    image = Image.new("L", (WIDTH, HEIGHT), 0)
    draw = ImageDraw.Draw(image)

    title_font = load_font(font_path, font_index, 12)
    body_font = load_font(font_path, font_index, 10)
    small_font = load_font(font_path, font_index, 9)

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

        draw_text(text[:12], 2, y, small_font)

    draw_text(
        "\uc2a4\ub9c8\ud2b8 \uc678\ucd9c \ub3c4\uc6b0\ubbf8",
        0, 1, title_font, center=True
    )

    draw.line((2, 13, 125, 13), fill=255)

    if data.get("state") != "ready":
        draw_text(
            "\ub0a0\uc528\uc815\ubcf4 \uc218\uc2e0 \ub300\uae30 \uc911",
            0, 30, body_font, center=True
        )

    else:
        outfit = data.get("outfit", "")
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

        if data.get("umbrella"):
            status = "\uc6b0\uc0b0\uc744 \ucc59\uae30\uc138\uc694!"
        elif data.get("warning"):
            status = "\uc678\ucd9c \uc2dc \uc8fc\uc758\ud558\uc138\uc694!"
        else:
            status = "\uc8fc\uc758\uc0ac\ud56d \uc5c6\uc74c"

        fit_text(status, 53, prefer_small=True)

    return image.point(
        lambda p: 255 if p >= 96 else 0,
        mode="1"
    )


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
