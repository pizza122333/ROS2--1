#include <Arduino_RouterBridge.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64

// LED 연결 예정 핀
const int RED_LED = 4;
const int GREEN_LED = 5;
const int BUZZER_PIN = 6;
const unsigned long BUZZER_DURATION = 500;

bool buzzerActive = false;
unsigned long buzzerStart = 0;
int previousState = -1;

const unsigned long TIMEOUT = 20000;

Adafruit_SSD1306 display(
    SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1
);

uint8_t frame[1024] = {0};
uint32_t receivedMask = 0;

bool oledReady = false;
bool outputActive = false;
unsigned long lastUpdate = 0;

// 16진수 문자 변환
int hexValue(char c) {
    if (c >= '0' && c <= '9')
        return c - '0';

    if (c >= 'a' && c <= 'f')
        return c - 'a' + 10;

    if (c >= 'A' && c <= 'F')
        return c - 'A' + 10;

    return -1;
}

// 이미지 데이터 32바이트 수신
bool write_frame_chunk(int offset, String hex) {
    if (offset < 0 || offset > 992)
        return false;

    if (offset % 32 != 0)
        return false;

    if (hex.length() != 64)
        return false;

    uint8_t chunk[32];

    for (int i = 0; i < 32; i++) {
        int high = hexValue(hex[i * 2]);
        int low = hexValue(hex[i * 2 + 1]);

        if (high < 0 || low < 0)
            return false;

        chunk[i] = (high << 4) | low;
    }

    if (offset == 0)
        receivedMask = 0;

    for (int i = 0; i < 32; i++) {
        frame[offset + i] = chunk[i];
    }

    receivedMask |= (1UL << (offset / 32));

    return true;
}

// OLED와 LED 출력 적용
bool apply_frame(int state) {
    if (state < 0 || state > 2)
        return false;

    if (receivedMask != 0xFFFFFFFFUL)
        return false;

    if (!oledReady)
        return false;

    display.clearDisplay();

    display.drawBitmap(
        0, 0, frame,
        SCREEN_WIDTH,
        SCREEN_HEIGHT,
        SSD1306_WHITE
    );

    display.display();

    // 0: 대기 / 1: 정상 / 2: 경고
    digitalWrite(
        RED_LED, state == 2 ? HIGH : LOW
    );

    digitalWrite(
        GREEN_LED, state == 1 ? HIGH : LOW
    );

    // 부저는 종류 확인 후 추가

    if (state == 2 && previousState != 2) {
        digitalWrite(BUZZER_PIN, HIGH);
        buzzerStart = millis();
        buzzerActive = true;
    } else if (state != 2) {
        digitalWrite(BUZZER_PIN, LOW);
        buzzerActive = false;
    }

    previousState = state;
    lastUpdate = millis();
    outputActive = true;

    return true;
}

void setup() {
    pinMode(RED_LED, OUTPUT);
    pinMode(GREEN_LED, OUTPUT);
    pinMode(BUZZER_PIN, OUTPUT);
    digitalWrite(BUZZER_PIN, LOW);

    digitalWrite(RED_LED, LOW);
    digitalWrite(GREEN_LED, LOW);

    Wire.begin();

    // OLED I2C 주소 확인
    Wire.beginTransmission(0x3C);

    if (Wire.endTransmission() == 0) {
        oledReady = display.begin(
            SSD1306_SWITCHCAPVCC, 0x3C
        );
    } else {
        Wire.beginTransmission(0x3D);

        if (Wire.endTransmission() == 0) {
            oledReady = display.begin(
                SSD1306_SWITCHCAPVCC, 0x3D
            );
        }
    }

    if (oledReady) {
        display.clearDisplay();
        display.display();
    }

    Bridge.begin();

    Bridge.provide_safe(
        "write_frame_chunk",
        write_frame_chunk
    );

    Bridge.provide_safe(
        "apply_frame",
        apply_frame
    );
}

void loop() {
    if (buzzerActive &&
        millis() - buzzerStart >= BUZZER_DURATION) {
        digitalWrite(BUZZER_PIN, LOW);
        buzzerActive = false;
    }

    // 통신이 끊기면 기존 추천 정보 제거
    if (outputActive &&
        millis() - lastUpdate > TIMEOUT) {

        digitalWrite(RED_LED, LOW);
        digitalWrite(GREEN_LED, LOW);

        if (oledReady) {
            display.clearDisplay();
            display.display();
        }

        digitalWrite(BUZZER_PIN, LOW);
        buzzerActive = false;
        previousState = -1;
        outputActive = false;
    }

    delay(10);
}
