# ROS2 기반 맞춤형 스마트 외출 도우미

## 1. 작품 설명

사용자가 외출 지역, 날짜, 시간 및 개인별 온도 민감도를
입력하면 시간대별 기상정보를 분석하여 옷차림, 준비물,
외출 주의사항을 추천하는 ROS2 기반 시스템이다.

## 2. 개발 환경 및 활용 기술

- Windows / WSL2 Ubuntu 24.04
- ROS2 Jazzy
- Python
- rclpy (Python 기반 ROS2 클라이언트 라이브러리)
- Publisher / Subscriber
- std_msgs/msg/String
- PyQt5
- Matplotlib
- Open-Meteo API
- Visual Studio Code
- colcon
- rqt_graph

## 3. 주요 구현 기능

1. 사용자 외출 조건 입력
2. Open-Meteo 기상정보 요청
3. 시간대별 기상정보 수집 및 파싱
4. 외출 시간대 데이터 추출
5. 주요 기상 특징 분석
6. 개인 맞춤형 옷차림 추천
7. 외출 준비물 추천
8. 시간대별 기상정보 그래프 출력
9. 외출 주의사항 생성
10. GUI 통합 결과 출력

## 4. ROS2 노드 구성

| 노드 | 주요 역할 |
|---|---|
| weather_api_node | 기상정보 수집 및 발행 |
| recommend_node | 기상정보 분석, 옷차림 및 준비물 추천 |
| alert_node | 외출 주의사항 생성 |
| dashboard_node | 사용자 입력, 그래프 및 추천 결과 출력 |

10개의 기능 블록을 데이터 처리 과정과 역할에 따라
4개의 독립적인 ROS2 노드로 구성하였다.

## 5. ROS2 토픽 및 통신 구조

| 토픽 | Publisher | Subscriber |
|---|---|---|
| /outing/settings | dashboard_node | weather_api_node, recommend_node |
| /weather/hourly | weather_api_node | recommend_node |
| /weather/outing | recommend_node | dashboard_node |
| /weather/summary | recommend_node | alert_node, dashboard_node |
| /recommendation | recommend_node | dashboard_node |
| /alert | alert_node | dashboard_node |
| /weather/status | weather_api_node | dashboard_node |

각 노드는 std_msgs/msg/String 메시지를 사용하며
JSON 형식으로 데이터를 전달한다.

요청 ID를 이용하여 사용자 설정과 기상정보,
추천 결과 및 알림 결과를 구분한다.

## 6. 구현2 주요 개선 사항

- PyQt5 기반 통합 GUI 구현
- 시간대별 기온 및 체감온도 그래프 구현
- 강수량 및 강수 확률 그래프 구현
- 기상 조건에 따른 캐릭터 표현
- 개인별 온도 민감도 반영
- 지역 및 외출 시간 변경 기능
- 참고자료 기반 옷차림 추천 알고리즘 개선
- GUI 하단에 추천 기준 출처 표시
- ROS2 노드 및 토픽 확인
- rqt_graph를 이용한 노드 연결 구조 검증

## 7. 교수님 피드백 반영

### 피드백 1. 옷차림 추천 기준의 출처 및 선정 근거

#### 기존 문제점

기상정보의 출처는 명확했으나 옷차림 추천 기준은
ChatGPT가 제안한 초기 규칙을 사용하고 있었다.

#### 개선 방법

Weathernews의 기온별 옷차림 자료를 참고하여
온도 구간과 추천 의복을 변경하였다.

외출 시간대의 최저 체감온도에 개인별 온도 민감도를
반영한 후 옷차림을 추천한다.

- 추위 민감: -3°C
- 보통: 0°C
- 더위 민감: +3°C

#### 개선된 옷차림 추천 기준

| 보정된 체감온도 | 추천 옷차림 |
|---|---|
| 5°C 미만 | 패딩, 보온성 있는 상의 |
| 5°C 이상 ~ 8°C 미만 | 겨울용 코트, 니트 |
| 8°C 이상 ~ 12°C 미만 | 트렌치코트, 긴팔 상의 |
| 12°C 이상 ~ 16°C 미만 | 니트, 긴팔 상의 |
| 16°C 이상 ~ 20°C 미만 | 카디건, 긴팔 상의 |
| 20°C 이상 ~ 25°C 미만 | 긴팔 셔츠 |
| 25°C 이상 | 반팔 상의 |

Weathernews의 원자료는 기온을 기준으로 하며,
본 프로젝트에서는 보정된 체감온도에 적용하도록 응용하였다.

개인별 온도 보정값과 체감온도 적용 방식은
자체 설정이며 향후 사용자 검증이 필요하다.

추천 과정은 Python 조건문을 기반으로 수행되며
실행 중 ChatGPT API를 사용하지 않는다.

#### 개선 결과

동일한 외출 조건에서 변경된 옷차림 추천 결과를
확인하였으며 GUI 하단에 참고자료 출처를 표시하였다.

관련 증빙자료:
- 12_추천알고리즘개선.png

### 피드백 2. Python 기반 개발에서의 ROS2 활용 방식

#### 기존 문제점

Python으로 개발하는 과정에서 실제 ROS2 기능을
어떻게 활용하는지에 대한 설명이 부족하였다.

#### rclcpp와 rclpy의 차이

| 구분 | rclcpp | rclpy |
|---|---|---|
| 개발 언어 | C++ | Python |
| 역할 | ROS2 클라이언트 라이브러리 | ROS2 클라이언트 라이브러리 |
| 노드 생성 | 가능 | 가능 |
| 토픽 발행 | 가능 | 가능 |
| 토픽 구독 | 가능 | 가능 |
| 본 프로젝트 적용 | 미사용 | 사용 |

기존 수업에서는 C++ 기반의 rclcpp를 사용하였으나,
본 프로젝트에서는 Python 기반의 rclpy를 사용하였다.

Python은 기상정보 API 연동, 데이터 분석,
그래프 출력 및 GUI 구현에 활용하기 편리하다.

#### 실제 ROS2 적용 기술

- rclpy.init(): ROS2 초기화
- Node: ROS2 노드 생성
- create_publisher(): 토픽 발행자 생성
- create_subscription(): 토픽 구독자 생성
- publish(): 메시지 발행
- spin 또는 spin_once(): ROS2 콜백 처리
- std_msgs/msg/String: 메시지 형식
- colcon: ROS2 패키지 빌드
- rqt_graph: 노드 및 토픽 연결 구조 시각화

#### 검증 결과

- ros2 node list: ROS2 노드 4개 확인
- ros2 topic list: 프로젝트 토픽 7개 확인
- ROS2 기본 토픽 2개를 포함하여 전체 토픽 9개 확인
- rqt_graph: 노드 간 연결 구조 확인
- GUI에서 사용자 조건 변경 시 추천 결과 변경 확인

단순한 독립 Python 프로그램이 아니라
기능별 ROS2 노드가 토픽을 통해 데이터를
주고받는 분산형 구조로 구현하였다.

이번 피드백은 기존 rclpy 기반 구현 내용을 명확히 설명하고
실제 ROS2 통신 구조를 확인하는 방식으로 반영하였다.

관련 증빙자료:
- 13_전체노드및토픽.png
- 14_ROS2노드연결구조.png

## 8. 구현 결과 및 검증

| 검증 항목 | 결과 |
|---|---|
| ROS2 개발 환경 구성 | 완료 |
| 기상정보 API 연동 | 완료 |
| 기상정보 발행 및 구독 | 완료 |
| 외출 시간대 기상정보 분석 | 완료 |
| 옷차림 및 준비물 추천 | 완료 |
| 외출 주의사항 생성 | 완료 |
| GUI 및 그래프 출력 | 완료 |
| 온도 민감도 변경 테스트 | 완료 |
| 외출 시간 변경 테스트 | 완료 |
| 지역 변경 테스트 | 완료 |
| 추천 기준 변경 및 출처 표시 | 완료 |
| ROS2 노드 및 토픽 확인 | 완료 |
| rqt_graph 연결 구조 확인 | 완료 |
| 실제 하드웨어 연동 | 구현 예정 |

추천 규칙의 동작은 확인하였으나
사용자 만족도 및 추천 적절성에 대한 검증은 필요하다.

## 9. 실행 방법

ROS2 Jazzy가 설치된 환경에서 smart_outdoor_assistant
패키지를 ros2_ws/src 폴더에 배치한다.

필요한 Python 라이브러리를 설치한다.

```bash
sudo apt update
sudo apt install -y python3-requests python3-pyqt5 \
    python3-matplotlib fonts-noto-cjk
```

패키지를 빌드한다.

```bash
source /opt/ros/jazzy/setup.bash
cd ~/ros2_ws
colcon build --packages-select smart_outdoor_assistant
source install/local_setup.bash
```

각 터미널에서 환경을 설정한다.

```bash
source /opt/ros/jazzy/setup.bash
cd ~/ros2_ws
source install/local_setup.bash
```

터미널 1:

```bash
ros2 run smart_outdoor_assistant weather_api_node
```

터미널 2:

```bash
ros2 run smart_outdoor_assistant recommend_node
```

터미널 3:

```bash
ros2 run smart_outdoor_assistant alert_node
```

터미널 4:

```bash
ros2 run smart_outdoor_assistant dashboard_node
```

터미널 5:

```bash
ros2 node list
ros2 topic list
ros2 run rqt_graph rqt_graph
```

## 10. 구현 증빙자료 및 실행 결과

### 10-1. ROS2 개발 환경 구성

WSL2 Ubuntu 환경에서 ROS2 Jazzy 개발 환경을 구성하였다.

![개발환경](./구현_증빙자료/01_개발환경.png)

### 10-2. Open-Meteo API 연동

Open-Meteo API를 통해 시간대별 기상정보를 수집하였다.

![API 연동](./구현_증빙자료/02_API연동.png)

### 10-3. 기상정보 발행 및 패키지 빌드

ROS2 패키지를 빌드하고 기상정보 수집 노드에서
기상정보를 발행하도록 구현하였다.

![패키지 빌드](./구현_증빙자료/03_기상정보발행%20및%20패키지빌드.png)

### 10-4. ROS2 노드 및 토픽 확인

![노드 및 토픽](./구현_증빙자료/04_노드및토픽.png)

### 10-5. 기상정보 수신

Publisher와 Subscriber를 이용하여
노드 간 기상정보 전달을 확인하였다.

![기상정보 수신](./구현_증빙자료/05_기상정보수신.png)

### 10-6. 기상정보 분석 및 추천

외출 시간대의 기상정보를 추출하고
옷차림과 준비물을 추천하도록 구현하였다.

![분석 및 추천](./구현_증빙자료/06_기상정보분석및추천.png)

### 10-7. 외출 주의 알림

기온차, 강수량, 강수 확률, 풍속 등의
조건에 따라 외출 주의사항을 생성하였다.

![외출 주의 알림](./구현_증빙자료/07_외출주의알림.png)

### 10-8. GUI 및 시간대별 기상정보 그래프 구현

PyQt5 기반 사용자 인터페이스를 구현하고
Matplotlib를 이용하여 기상정보를 시각화하였다.

**사용자 입력 및 기상정보 그래프**

![GUI 및 그래프](./구현_증빙자료/08_1_GUI및그래프구현.png)

**맞춤형 외출 추천 결과**

![맞춤형 추천](./구현_증빙자료/08_2_맞춤형추천결과.png)

### 10-9. 개인별 온도 민감도 변경 테스트

동일한 기상 조건에서 개인별 온도 민감도를 변경하여
추천 옷차림이 달라지는 것을 확인하였다.

![온도 민감도 변경](./구현_증빙자료/09_1_온도민감도변경.png)

![민감도 추천 결과](./구현_증빙자료/09_2_온도민감도추천결과.png)

### 10-10. 외출 시간 변경 테스트

외출 시간대를 변경하여 해당 시간대의 기상정보만
분석 및 추천에 반영되는 것을 확인하였다.

![외출 시간 변경](./구현_증빙자료/10_1_외출시간변경.png)

![외출 시간 추천 결과](./구현_증빙자료/10_2_외출시간추천결과.png)

### 10-11. 지역 변경 테스트

사용자가 선택한 지역에 따라 기상정보 및
분석 결과가 변경되는 것을 확인하였다.

![지역 변경](./구현_증빙자료/11_1_지역변경.png)

![지역별 추천 결과](./구현_증빙자료/11_2_지역별추천결과.png)

### 10-12. 교수님 피드백 1 반영

**옷차림 추천 기준의 출처 및 선정 근거 개선**

Weathernews의 기온별 옷차림 자료를 참고하여
추천 알고리즘을 수정하였다.

또한 GUI 하단에 기상정보 출처와 옷차림 추천 기준의
출처를 명시하였다.

개인별 온도 보정값과 체감온도 적용 방식은
자체 설정이며 추가 검증이 필요하다.

![추천 알고리즘 개선](./구현_증빙자료/12_추천알고리즘개선.png)

### 10-13. 교수님 피드백 2 반영

**Python 기반 ROS2 활용 방식 및 실제 통신 검증**

C++ 기반의 rclcpp 대신 Python 기반의 rclpy를
사용하여 ROS2 시스템을 구현하였다.

실제 ROS2 노드 4개와 프로젝트 관련 토픽 7개,
ROS2 기본 토픽 2개를 확인하였다.

![전체 노드 및 토픽](./구현_증빙자료/13_전체노드및토픽.png)

### 10-14. rqt_graph 기반 ROS2 연결 구조 검증

rqt_graph를 활용하여 실제 노드 간 Publisher와
Subscriber의 연결 관계를 시각적으로 확인하였다.

![ROS2 노드 연결 구조](./구현_증빙자료/14_ROS2노드연결구조.png)

이를 통해 단순한 Python 프로그램이 아니라
rclpy 기반의 ROS2 노드 및 토픽 통신 구조로
구현되었음을 확인하였다.

## 11. 참고자료

- Open-Meteo API 공식 문서
  https://open-meteo.com/en/docs

- Weathernews, 기온에 따른 옷차림 선택 (2023.12.01)
  https://weathernews.jp/s/topics/202311/300085/

- ROS2 Jazzy 공식 문서
  https://docs.ros.org/en/jazzy/

- ROS2 rclpy
  https://github.com/ros2/rclpy

- ROS2 rclcpp
  https://github.com/ros2/rclcpp

## 12. 향후 개발 계획

- 실제 하드웨어와 ROS2 시스템 연결
- 하드웨어를 이용한 외출 추천 및 주의사항 출력
- 소프트웨어와 하드웨어 통합 테스트
- 개인별 옷차림 추천 기준의 적절성 검증
- 최종 작품 시연 및 기능 안정화

현재 구현2는 소프트웨어 구현 및 ROS2 통신 검증
단계이며 실제 하드웨어 연동은 최종 발표 전 구현 예정이다.
