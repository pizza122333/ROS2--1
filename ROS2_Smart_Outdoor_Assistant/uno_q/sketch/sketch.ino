#include <Arduino_RouterBridge.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64

// LED 연결 예정 핀
// [설명] D4: 경고 LED, D5: 정상 LED, D6: 부저 제어 신호이다.
const int RED_LED = 4;
const int GREEN_LED = 5;
const int BUZZER_PIN = 6;
// [설명] 부저를 500ms(0.5초) 동안만 켜기 위한 시간 상수이다.
const unsigned long BUZZER_DURATION = 500;

bool buzzerActive = false;
unsigned long buzzerStart = 0;
int previousState = -1;

// [설명] MCU가 마지막 apply_frame 성공 이후 20초 넘게 갱신되지 않을 때 출력을 지운다.
const unsigned long TIMEOUT = 20000;

Adafruit_SSD1306 display(
    SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1
);

// [설명] 128×64 1비트 프레임을 보관하고 receivedMask의 32비트로 각 블록 수신 여부를 기록한다.
uint8_t frame[1024] = {0};
uint32_t receivedMask = 0;

bool oledReady = false;
bool outputActive = false;
unsigned long lastUpdate = 0;

// 16진수 문자 변환
// [설명] 16진수 문자 하나를 0~15 정수로 바꾸며 유효하지 않은 문자는 -1을 반환한다.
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
// [설명] MPU가 전달하는 32바이트 블록을 검증하고 지정 위치에 저장하는 RPC 함수이다.
bool write_frame_chunk(int offset, String hex) {
    if (offset < 0 || offset > 992)
        return false;

    if (offset % 32 != 0)
        return false;

    // [설명] 바이트 하나는 16진수 문자 두 개로 표현되므로 32바이트에는 64문자가 필요하다.
    if (hex.length() != 64)
        return false;

    uint8_t chunk[32];

    for (int i = 0; i < 32; i++) {
        int high = hexValue(hex[i * 2]);
        int low = hexValue(hex[i * 2 + 1]);

        if (high < 0 || low < 0)
            return false;

        // [설명] 상위 4비트와 하위 4비트를 결합하여 원래 바이트를 복원한다.
        chunk[i] = (high << 4) | low;
    }

    // [설명] 첫 블록을 받으면 이전 프레임의 수신 완료 표시를 초기화한다.
    if (offset == 0)
        receivedMask = 0;

    for (int i = 0; i < 32; i++) {
        frame[offset + i] = chunk[i];
    }

    // [설명] 받은 블록 번호에 해당하는 비트를 1로 표시한다.
    receivedMask |= (1UL << (offset / 32));

    return true;
}

// OLED와 LED 출력 적용
// [설명] 상태 값, 전체 블록 수신 여부, OLED 초기화 여부를 검사한 뒤 출력을 적용한다.
bool apply_frame(int state) {
    if (state < 0 || state > 2)
        return false;

    // [설명] 32개 블록의 모든 비트가 1이어야 완성된 프레임으로 인정한다.
    if (receivedMask != 0xFFFFFFFFUL)
        return false;

    if (!oledReady)
        return false;

    display.clearDisplay();

    // [설명] MPU에서 렌더링한 비트맵을 화면 버퍼에 그리고 display()로 실제 OLED에 전송한다.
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

    // [설명] 경고로 새로 전환됐을 때만 부저를 켠다. 같은 경고의 반복 수신은 다시 울리지 않는다.
    if (state == 2 && previousState != 2) {
        digitalWrite(BUZZER_PIN, HIGH);
        buzzerStart = millis();
        buzzerActive = true;
    } else if (state != 2) {
        digitalWrite(BUZZER_PIN, LOW);
        buzzerActive = false;
    }

    // [설명] 현재 상태를 기억하고 마지막 출력 적용 시각을 기록한다.
    previousState = state;
    lastUpdate = millis();
    outputActive = true;

    return true;
}

// [설명] 전원 켜짐 또는 리셋 시 한 번 실행: GPIO, I2C, OLED 및 Bridge를 초기화한다.
void setup() {
    pinMode(RED_LED, OUTPUT);
    pinMode(GREEN_LED, OUTPUT);
    pinMode(BUZZER_PIN, OUTPUT);
    digitalWrite(BUZZER_PIN, LOW);

    digitalWrite(RED_LED, LOW);
    digitalWrite(GREEN_LED, LOW);

    Wire.begin();

    // OLED I2C 주소 확인
    // [설명] OLED의 대표 I2C 주소 0x3C를 검사하고 실패 시 0x3D도 검사한다.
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

    // [설명] MPU에서 호출할 수 있도록 프레임 수신 및 출력 적용 함수를 RPC로 등록한다.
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

// [설명] 반복 실행: 부저 종료 시간과 MCU 출력 갱신 시간 초과를 검사한다.
void loop() {
    // [설명] millis()로 경과 시간을 비교하여 0.5초 후 부저를 끈다. 긴 delay를 사용하지 않는다.
    if (buzzerActive &&
        millis() - buzzerStart >= BUZZER_DURATION) {
        digitalWrite(BUZZER_PIN, LOW);
        buzzerActive = false;
    }

    // 통신이 끊기면 기존 추천 정보 제거
    // [설명] 마지막 출력 갱신 이후 20초 넘게 지나면 LED, 부저, OLED를 모두 끈다.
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
