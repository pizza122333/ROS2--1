# ROS2 기반 맞춤형 스마트 외출 도우미

> 외출 지역과 시간, 개인의 온도 민감도를 반영해 날씨와 옷차림, 준비물을 추천하고 Arduino Uno Q를 통해 외출 정보를 안내하는 시스템

## 1. 프로젝트 소개

### 개발 목적 및 선정 이유

기온만으로 외출 복장을 결정하면 체감온도, 강수 가능성, 개인별 온도 민감도 등을 놓치기 쉽다. 본 프로젝트는 사용자가 입력한 외출 조건을 바탕으로 필요한 날씨 정보를 수집하고, 맞춤형 옷차림과 우산 등 준비물을 추천한다. 컴퓨터 GUI뿐 아니라 실제 하드웨어에서도 핵심 정보와 경고를 확인할 수 있도록 구현하였다.

### 주요 기능

- 외출 지역, 날짜, 시간, 온도 민감도 설정
- 날씨 API를 활용한 시간대별 날씨 정보 조회 및 그래프 표시
- 기온과 사용자 조건을 고려한 맞춤형 복장 및 준비물 추천
- ROS2 노드 간 데이터 처리 및 MQTT를 통한 하드웨어 연동
- 128×64 OLED 한글 정보 표시
- 정상 상태는 초록색 LED, 경고 상태는 빨간색 LED로 표시
- 경고 상태로 전환될 때 0.5초 동안 부저 경고음 출력
- 데이터 수신 중단 시 이전 정보 대신 수신 대기 화면 표시 및 LED 소등, 이후 수신 복구

## 2. 개발 환경

| 구분 | 사용 기술 |
|---|---|
| PC | Windows, WSL2 Ubuntu 24.04 |
| 로봇 미들웨어 | ROS2 Jazzy, rclpy, std_msgs |
| 소프트웨어 | Python, GUI, 날씨 API |
| 통신 | MQTT, Mosquitto, paho-mqtt |
| 하드웨어 | Arduino Uno Q, SSD1306 OLED, LED 2개, 부저 |
| 보드 개발 환경 | Arduino App Lab, Python, Arduino C++ Sketch |
| MPU–MCU 연동 | Arduino RouterBridge RPC |
| 이미지 및 한글 처리 | Pillow, Noto Sans CJK |

## 3. 전체 시스템 구성도

```mermaid
flowchart TD
    U[사용자: 외출 조건 입력] --> D[dashboard_node: GUI]
    D --> W[weather_api_node: 날씨 조회]
    W --> R[recommend_node: 복장 추천]
    R --> A[alert_node: 경고 판단]
    W -. 날씨 정보 .-> D
    R -. 추천 정보 .-> D
    A -. 경고 정보 .-> D
    W --> H[hardware_node: 결과 통합 및 발행]
    R --> H
    A --> H
    H -->|MQTT: smart_outdoor/result| B[Mosquitto 브로커]
    B --> P[Uno Q MPU: Python 수신 및 OLED 렌더링]
    P -->|RouterBridge RPC| M[Uno Q MCU: Arduino Sketch]
    M --> O[OLED 한글 정보]
    M --> L[빨간색 / 초록색 LED]
    M --> Z[부저 경고음]
```

위 그림은 기능 중심의 논리적 데이터 흐름을 나타낸다. 실제 ROS2 토픽 이름 및 연결의 세부 내용은 각 노드 소스코드를 참고한다.

## 4. ROS2 노드 구성

| 노드 | 역할 |
|---|---|
| `weather_api_node` | 외출 조건에 따른 날씨 정보 수집 |
| `recommend_node` | 사용자 조건에 따른 복장 및 준비물 추천 |
| `alert_node` | 외출 시 주의가 필요한 상황 판단 |
| `dashboard_node` | 외출 조건 입력, 그래프 및 추천 결과 표시 |
| `hardware_node` | 처리된 외출 정보를 MQTT로 발행하여 Uno Q와 연동 |

## 5. 하드웨어 구성 및 동작

<img src="docs/images/01_전체_하드웨어_구성.jpg" alt="전체 하드웨어 구성" width="650">

| 부품 | 연결 및 역할 |
|---|---|
| Arduino Uno Q | Linux MPU에서 Python 실행, MCU에서 하드웨어 출력 제어 |
| SSD1306 OLED (128×64) | I2C SDA/SCL, 3.3V 및 GND 연결, 외출 핵심 정보 표시 |
| 빨간색 LED | D4, 220Ω 직렬 저항, 경고 상태 표시 |
| 초록색 LED | D5, 220Ω 직렬 저항, 정상 상태 표시 |
| 부저 | D6 제어, PN2222A NPN 트랜지스터를 이용한 스위칭 회로 |
| 부저 주변 회로 | 1kΩ 베이스 저항, 220Ω 전원 직렬 저항, 1N4007 보호 다이오드 |
| 브레드보드 | 3.3V 전원 및 공통 GND 분배 |

부저의 전원은 3.3V 전원에서 공급하며 D6는 트랜지스터의 제어 신호로 사용한다. 다이오드는 부저와 병렬로 배치하고 띠가 있는 캐소드를 부저의 양극 쪽에 연결하였다.

> 실제 사용한 부저의 정확한 모델과 정격은 확인되지 않았다. 위 내용은 시제품의 시험 배선이며, 재현 시 부품 정격과 트랜지스터 핀 배열, 전원 공급 여유를 반드시 확인해야 한다.

| 상태 | OLED | 초록색 LED | 빨간색 LED | 부저 |
|---|---|---|---|---|
| 정상 | 외출 정보 및 주의사항 없음 | ON | OFF | 무음 |
| 경고 | 외출 정보 및 경고 문구 | OFF | ON | 경고 상태 전환 시 0.5초 |
| 수신 대기 | 날씨 정보 수신 대기 문구 또는 시간 초과 후 화면 지움 | OFF | OFF | 무음 |

## 6. 개발 과정에서의 문제 및 해결

### 6-1. OLED 한글 폰트 깨짐 개선

기존 OLED 문자 출력 방식에서는 한글 글리프를 제대로 표시하기 어려웠다. 사용자에게 정보를 직관적으로 제공하기 위해 한글 출력 문제를 개선하는 방향을 제안하고, Uno Q의 Linux 환경에서 한글 텍스트를 이미지로 변환한 뒤 MCU에서 출력하는 구조로 구현하였다.

```mermaid
flowchart TD
    A[한글 외출 정보] --> B[Python / Pillow + Noto Sans CJK]
    B --> C[128 x 64 흑백 이미지 렌더링]
    C --> D[1024바이트 비트맵]
    D --> E[32바이트씩 분할하여 RouterBridge로 전달]
    E --> F[MCU에서 프레임 재구성]
    F --> G[SSD1306 drawBitmap 출력]
```

- Pillow와 한글 지원 폰트를 이용해 제목, 기온, 복장, 강수확률, 경고 문구를 렌더링한다.
- 128×64 1비트 이미지를 1,024바이트 프레임으로 구성한다.
- 프레임을 32바이트씩 나누어 MCU에 전달하고 완성된 프레임을 OLED에 출력한다.
- 소스 파일의 한글 인코딩 문제를 줄이기 위해 필요한 문자열에 유니코드 이스케이프 표기를 적용하였다.
- 작은 OLED 화면에서도 읽을 수 있도록 글자 크기와 표시할 정보를 조정하였다.

**개선 결과: 실제 OLED에서 한글 날씨 정보, 추천 복장, 우산 경고 문구의 정상 출력을 확인하였다.**

<img src="docs/images/02_OLED_한글_출력_및_경고.jpg" alt="OLED 한글 출력 및 경고" width="520">

### 6-2. LED 및 부저 알림 개선

정상·경고 상태를 시각적으로 구분하고, 경고 발생 시 청각적으로도 알 수 있도록 LED와 부저를 추가하였다. 경고 데이터가 반복 수신되어도 경고음이 계속 반복되지 않도록 이전 상태를 비교하고, `millis()`를 사용해 500ms 이후 부저를 끄도록 구현하였다.

### 6-3. 데이터 수신 중단 대응

통신 중단 시 마지막 날씨 정보가 계속 표시되는 문제를 방지하기 위해 시간 초과 처리를 구현하였다. Python 수신부는 약 15초 동안 새로운 데이터가 없을 때 수신 대기 화면을 출력하고, MCU에도 약 20초의 별도 출력 시간 초과 처리가 있다. 두 시간 초과 처리는 서로 다른 기준으로 동작하므로 대기 화면 표시 후 화면이 지워질 수 있다.

MQTT 발행을 중단한 뒤 대기 화면과 LED 소등을 확인하고, 다시 정상 데이터를 발행하여 OLED 및 초록색 LED가 복구되는 것을 확인하였다.

## 7. 최종 구현 결과

### 7-1. GUI 외출 조건 및 날씨 그래프

<img src="docs/images/03-1_GUI_외출조건_및_날씨그래프.png" alt="GUI 외출 조건 및 날씨 그래프" width="750">

### 7-2. 맞춤형 외출 추천 결과

<img src="docs/images/03-2_GUI_맞춤형_외출추천결과.png" alt="GUI 맞춤형 외출 추천 결과" width="750">

실제 조회 시연에서는 GUI의 기온 범위(12.8~15.1℃), 최대 강수확률(80%), 트렌치코트 및 우산 추천이 OLED의 핵심 정보와 일치하는 것을 확인하였다. OLED는 화면 크기의 제약으로 GUI의 세부 정보 일부를 생략한다.

### 7-3. 정상 상태와 경고 상태

| 정상 상태 | 경고 상태 |
|---|---|
| <img src="docs/images/04_정상상태_초록색_LED.jpg" alt="정상 상태 초록색 LED" width="340"> | <img src="docs/images/02_OLED_한글_출력_및_경고.jpg" alt="경고 상태 빨간색 LED" width="340"> |
| 초록색 LED, 주의사항 없음 | 빨간색 LED, 우산 경고 문구 |

### 7-4. 수신 대기 상태

<img src="docs/images/05_데이터_수신대기_화면.jpg" alt="데이터 수신 대기 화면" width="520">

### 7-5. 최종 시연 영상

| 영상 | 시연 내용 |
|---|---|
| [01. 전체 시스템 시연](docs/videos/06_전체시스템_시연영상.mp4) | 실제 GUI 날씨 조회에서 OLED, LED, 부저 출력까지 연결 |
| [02. LED 및 부저 동작](docs/videos/07_LED_부저_동작영상.mp4) | 외출 시간 변경에 따른 정상·경고 상태 전환 |
| [03. 데이터 수신 중단 및 복구](docs/videos/08_수신중단_및_복구영상.mp4) | MQTT 시험 데이터 발행 중단, 수신 대기 상태 및 데이터 재수신 |

영상 링크를 클릭하여 재생하거나 다운로드할 수 있다. GitHub의 화면에 따라 다운로드가 필요할 수 있다.

### 7-6. 기능 검증 결과 (2026.12.06)

| 검증 항목 | 결과 | 검증 방식 |
|---|---|---|
| ROS2–Uno Q 전체 연동 | 성공 | 실제 GUI 날씨 조회 |
| GUI와 OLED 정보 일치 | 성공 | 실제 출력 비교 |
| OLED 한글 표시 | 성공 | 실제 하드웨어 확인 |
| 정상·경고 LED 전환 | 성공 | 외출 조건 변경 및 시험 데이터 |
| 부저 경고음 출력 | 성공 | 실제 동작 확인 |
| 데이터 수신 중단 대응 | 성공 | MQTT 시험 데이터 발행 중단 |
| 데이터 재수신 및 출력 복구 | 성공 | MQTT 시험 데이터 재발행 |

위 결과는 시제품에 대한 기능 동작 검증이다. 반복 횟수별 성공률, 통신 지연 정량 평가, 실제 인터넷 단절 후 재연결 및 장시간 안정성 시험까지 수행한 것은 아니다.

## 8. 저장소 구조

```text
.
├── README.md
├── ros2/
│   └── smart_outdoor_assistant/
│       ├── package.xml
│       ├── setup.py
│       ├── setup.cfg
│       ├── resource/
│       ├── smart_outdoor_assistant/
│       │   ├── weather_api_node.py
│       │   ├── recommend_node.py
│       │   ├── alert_node.py
│       │   ├── dashboard_node.py
│       │   └── hardware_node.py
│       └── test/
├── uno_q/
│   ├── app.yaml
│   ├── python/
│   │   ├── main.py
│   │   ├── oled_renderer.py
│   │   ├── uno_q_receiver.py
│   │   ├── font_index.txt
│   │   └── requirements.txt
│   └── sketch/
│       ├── sketch.ino
│       └── sketch.yaml
└── docs/
    ├── images/
    └── videos/
```

`uno_q/`는 부저 및 한글 출력 개선이 반영된 최종 하드웨어 코드이다. 이전 하드웨어 실험 코드, 캐시, 자동 생성된 프레임 및 가상환경은 제출용 저장소에서 제외하였다.

## 9. 설치 및 실행 방법

아래는 개발 당시의 실행 절차를 바탕으로 정리한 안내이다. 새 환경에서 처음부터 재설치하는 전체 과정은 별도로 재검증하지 않았으므로 환경별 추가 의존성이 필요할 수 있다.

### 9-1. PC: ROS2 환경 구성

Ubuntu 24.04 및 ROS2 Jazzy가 설치되어 있다고 가정한다. 저장소의 루트 디렉터리에서 다음을 실행한다. 동일한 패키지가 이미 작업공간에 있는 경우 중복 복사하지 않는다.

```bash
mkdir -p ~/ros2_ws/src
cp -r ros2/smart_outdoor_assistant ~/ros2_ws/src/
cd ~/ros2_ws
source /opt/ros/jazzy/setup.bash
sudo apt update
sudo apt install python3-paho-mqtt
rosdep install --from-paths src/smart_outdoor_assistant --ignore-src -r -y
colcon build --packages-select smart_outdoor_assistant
source install/setup.bash
```

GUI 표시가 가능한 Ubuntu 데스크톱 또는 WSLg 환경이 필요하다. `package.xml`에 선언된 의존성 외의 Python GUI 및 그래프 라이브러리는 실제 import 문을 참고하여 설치한다.

### 9-2. Arduino Uno Q: MQTT 및 한글 폰트 준비

Uno Q Linux 터미널에서 실행한다.

```bash
sudo apt update
sudo apt install mosquitto fontconfig fonts-noto-cjk
sudo systemctl enable --now mosquitto
hostname -I
systemctl is-active mosquitto
ss -lnt | grep 1883
```

Mosquitto는 PC에서 접속 가능한 보드의 네트워크 주소에 대한 리스너 설정이 필요하다. 개발 환경에서는 TCP 1883 포트를 사용하였다. 신뢰할 수 있는 사설망에서만 시험하고, 외부 공개 환경에서는 인증 및 접근 제한을 별도로 설정한다.

Arduino App Lab에서 `Smart Outdoor Assistant` 앱을 구성하고 저장소의 `uno_q/`에 있는 Python 및 Sketch 파일, 설정 파일을 해당 앱에 배치한다. 기존 앱이 있는 경우 덮어쓰기 전에 백업한다. Python 의존성은 `requirements.txt`에 기록되어 있으며, Sketch 라이브러리 버전은 `sketch.yaml`에 기록되어 있다.

**한글 폰트 준비:** 폰트 바이너리는 저장소에 포함하지 않았다. 개발 환경에서 사용한 방식처럼 시스템의 한글 지원 폰트와 해당 TTC 인덱스를 앱의 Python 폴더에 복사하여 사용하도록 설정할 수 있다. 다음은 Uno Q에서 수행하는 설치 안내 예시이다. 앱 폴더 이름이 다르면 경로를 변경한다.

```bash
cd ~/ArduinoApps/smart-outdoor-assistant
font_path=$(fc-match -f '%{file}' 'Noto Sans CJK KR')
font_index=$(fc-match -f '%{index}' 'Noto Sans CJK KR')
printf '%s\n%s\n' "$font_path" "$font_index"
```

위 출력에서 실제 한국어 지원 Noto CJK TTC 파일이 선택되었는지 확인한 후 실행한다.

```bash
cp "$font_path" python/NotoSansCJK.ttc
printf '%s\n' "$font_index" > python/font_index.txt
```

`oled_renderer.py`는 번들 폰트와 인덱스를 우선 사용하며, 없는 경우 시스템 폰트 검색을 시도한다. App Lab 실행 환경에서 호스트 시스템 폰트가 보이지 않을 수 있으므로 위와 같이 앱 폴더에 폰트를 배치하는 방식을 권장한다.

Arduino App Lab에서 Run을 눌러 앱을 시작한다.

### 9-3. ROS2 노드 실행

다음 명령어를 각각 별도의 Ubuntu 터미널에서 실행한다. 각 터미널에서는 먼저 ROS2 환경을 불러온다.

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
```

터미널별 실행 명령어:

```bash
ros2 run smart_outdoor_assistant weather_api_node
```
```bash
ros2 run smart_outdoor_assistant recommend_node
```
```bash
ros2 run smart_outdoor_assistant alert_node
```
```bash
ros2 run smart_outdoor_assistant hardware_node --ros-args -p mqtt_host:=<UNO_Q_IP>
```
```bash
ros2 run smart_outdoor_assistant dashboard_node
```

`<UNO_Q_IP>`는 실제 Uno Q의 접근 가능한 IPv4 주소로 바꾼다. 개발 환경에서는 `192.168.35.239`를 사용했으며, 다른 네트워크에서는 주소가 달라질 수 있다.

별도 Ubuntu 터미널에서 `ros2 node list`로 5개 노드가 각각 한 번씩 실행되는지 확인한다. GUI에서 외출 조건을 입력하고 기상정보 조회 및 추천 버튼을 누른 뒤 하드웨어 출력을 확인한다.

### 9-4. 종료 방법

ROS2 노드 및 GUI를 종료하고 Arduino App Lab에서 Stop을 누른다. Uno Q를 완전히 종료하려면 보드 Linux 터미널에서 `sudo poweroff`를 실행한 다음 종료가 완료된 것을 확인하고 전원을 분리한다.

## 10. 개인 기여 및 개선 사항

### OLED 한글 출력 개선 아이디어

기존 OLED 출력에서 한글 폰트가 깨져 정보 전달력이 떨어지는 문제를 발견하고, 한글을 제대로 표시하도록 개선하는 아이디어를 제안하였다. 이를 구현하기 위해 Uno Q의 Linux 환경에서 Pillow와 Noto Sans CJK 폰트를 활용하여 한글을 비트맵으로 렌더링하고, MCU가 해당 이미지를 출력하도록 구성하였다.

### 구현 및 검증 과정

- Uno Q와 OLED, LED, 부저 회로 연결 및 동작 확인
- 실제 한글 출력, LED 상태 전환, 부저 경고음 검증
- 데이터 수신 중단 시 대기 화면 및 LED 소등, 재수신 시 복구 확인
- 최종 소스코드 백업 및 사진·시연 영상 정리

개인 기여 항목은 실제 제안과 참여 내용을 중심으로 작성하였으며, 프로젝트의 모든 코드 및 기술을 개인 단독으로 개발했다는 의미는 아니다.

## 11. 한계 및 향후 개선

- 현재 결과는 실제 하드웨어의 주요 기능 동작을 확인한 시제품 수준의 결과이다.
- 작은 OLED 화면으로 인해 GUI의 세부 기상 정보 및 복장 추천 일부는 생략된다.
- 네트워크 연결, 날씨 API 응답 및 MQTT 브로커 동작에 의존한다.
- 다양한 날씨 조건과 장시간 운용에 대한 정량적인 안정성 검증, 네트워크 보안 강화, 부저 정격 확인은 향후 개선 사항이다.

## 12. 참고 자료

- [ROS2 Jazzy Documentation](https://docs.ros.org/en/jazzy/)
- [Arduino Uno Q User Manual](https://docs.arduino.cc/tutorials/uno-q/user-manual)
- [Arduino App Lab Bridge API](https://docs.arduino.cc/software/app-lab/bridge/bridge-api)
- [Debian fonts-noto-cjk](https://packages.debian.org/trixie/fonts-noto-cjk)
- [Pillow Documentation](https://pillow.readthedocs.io/)
- [Eclipse Mosquitto](https://mosquitto.org/)

폰트 및 외부 라이브러리는 각 프로젝트의 라이선스를 따른다. 본 프로젝트 자체의 배포 라이선스는 별도로 확정하지 않았다.
