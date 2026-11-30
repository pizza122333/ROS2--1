# ROS2 기말프로젝트 — 구현 1

**작품명:** ROS2 기반 맞춤형 스마트 외출 도우미  
**발표 단계:** 구현 1 (중간 구현 결과)  
**기본 구현 검증일:** 2026년 11월 26일

## 1. 작품 설명 및 구현 목표

사용자가 지역, 외출 날짜, 외출·귀가 시각, 추위·더위 민감도를 설정하면 Open-Meteo API에서 시간별 기상 예보를 수집하고, 외출 구간의 기상 특징을 분석하여 옷차림과 준비물을 추천하는 시스템이다. 최종적으로 시간대별 그래프, 외출 주의 알림 및 통합 사용자 화면을 제공하는 것을 목표로 한다.

이번 구현 1에서는 터미널을 통해 사용자 설정을 입력하고, 기상정보 수집 노드와 분석·추천 노드 사이의 ROS2 통신 및 추천 결과를 확인하였다.

## 2. 개발 환경

- Windows / WSL Ubuntu 24.04 / ROS2 Jazzy / Python 3.12.3
- ROS2 패키지: `smart_outdoor_assistant` (`ament_python`)
- 라이브러리: `rclpy`, `std_msgs`, `requests`
- GUI 구현 예정 라이브러리: PyQt5, Matplotlib (import 확인 완료, 실제 GUI 미검증)
- 외부 데이터 제공처: Open-Meteo Forecast API

## 3. 기능별 구현 현황

| 번호 | 기능 블록 | 구현 1 상태 |
|---|---|---|
| 1 | 외출 조건 입력 | 터미널 입력으로 임시 대체, GUI 예정 |
| 2 | 기상정보 요청 | 구현 및 기본 검증 완료 |
| 3 | 기상정보 파싱 | 구현 및 기본 검증 완료 |
| 4 | 외출 시간대 추출 | 구현 및 기본 검증 완료 |
| 5 | 기상 특징 계산 | 구현 및 기본 검증 완료 |
| 6 | 옷차림 추천 | 규칙 기반 구현 및 기본 검증 완료 |
| 7 | 준비물 추천 | 규칙 기반 구현 및 기본 검증 완료 |
| 8 | 시간대별 그래프 생성 | 다음 단계 |
| 9 | 외출 주의 알림 생성 | 기능 검증 전 |
| 10 | 결과 통합 화면 출력 | 다음 단계 |

## 4. ROS2 노드 및 토픽 구성

```mermaid
flowchart LR
    CLI[터미널: 외출 조건 입력] -->|/outing/settings| W[weather_api_node]
    CLI -->|/outing/settings| R[recommend_node]
    API[(Open-Meteo API)] <-->|HTTP 요청 / JSON 응답| W
    W -->|/weather/hourly| R
    R -->|/weather/summary| A[alert_node: 검증 예정]
    R -->|/weather/outing| D[dashboard_node: 구현 예정]
    R -->|/recommendation| D
    R -->|/weather/summary| D
    W -->|/weather/status| D
    A -.->|/alert| D
    classDef planned stroke-dasharray: 5 5;
    class A,D planned;
```

| 노드 | 담당 기능 | 상태 |
|---|---|---|
| `weather_api_node` | 기상정보 요청 및 파싱 | 실행·송수신 확인 |
| `recommend_node` | 시간대 추출, 기상 특징 계산, 옷차림 및 준비물 추천 | 실행 결과 확인 |
| `alert_node` | 외출 주의 알림 생성 | 검증 전 |
| `dashboard_node` | 외출 조건 입력, 그래프 생성, 화면 통합 | 구현 예정 |

기능 블록 10개를 담당 기능과 데이터 흐름에 따라 4개 노드로 구성한다. 기상정보 분석·추천 기능은 동일한 외출 구간의 데이터를 활용하므로 한 노드로 묶어 불필요한 노드 간 통신을 줄인다. 그래프는 요약값이 아닌 외출 구간의 시간별 데이터를 사용하도록 토픽을 분리하였다.

| 토픽 | 발행자 | 구독자 | 데이터 |
|---|---|---|---|
| `/outing/settings` | 터미널(향후 dashboard_node) | weather_api_node, recommend_node | 외출 조건, 요청 ID |
| `/weather/hourly` | weather_api_node | recommend_node | 48시간 예보 |
| `/weather/status` | weather_api_node | dashboard_node(예정) | API 조회 상태 |
| `/weather/outing` | recommend_node | dashboard_node(예정) | 외출 구간 예보 |
| `/weather/summary` | recommend_node | alert_node, dashboard_node(예정) | 기상 요약 |
| `/recommendation` | recommend_node | dashboard_node(예정) | 옷차림, 준비물 |
| `/alert` | alert_node(검증 전) | dashboard_node(예정) | 주의사항 |

메시지 타입은 `std_msgs/msg/String`이며, JSON 형태로 데이터를 전달한다. `request_id`를 비교하여 서로 다른 외출 요청의 설정과 예보가 혼합되지 않도록 한다. `/weather/hourly`의 송수신과 추천 노드의 분석 결과는 확인했으며, 나머지 출력 토픽의 독립 수신 및 전체 통합은 추가 검증할 예정이다.

## 5. 세부 구현 방법

### 5.1 기상정보 수집 노드

- 위도·경도 기반 Open-Meteo API 요청 및 JSON 파싱
- 기온, 체감온도, 습도, 강수 확률, 시간당 강수량, 풍속 수집
- 한국 시간대 기준 2일(48시간) 예보 수집 및 `/weather/hourly` 발행
- 사용자 설정 수신 시 즉시 조회하고 이후 300초 간격으로 API 재조회
- API 재조회 주기는 예보 자체의 갱신 주기를 의미하지 않음

### 5.2 분석 및 추천 노드

- 사용자 설정과 기상 예보의 요청 ID 일치 여부 확인
- 외출 및 귀가 시각에 해당하는 시간별 데이터 선택
- 최저·최고기온, 최저 체감온도, 외출 구간 기온차, 최대 강수 확률·강수량·풍속 계산
- 최저 체감온도를 기준으로 민감도별 보정값 적용(추위 -3°C, 보통 0°C, 더위 +3°C)
- 보정 체감온도와 외출 구간 기온차로 옷차림 추천
- 강수 확률 40% 이상 또는 강수량이 0보다 크면 우산 추천, 시간당 강수량 3mm 이상이면 방수용품 추가, 풍속 8m/s 이상이면 방풍용품 추천

※ 추천 기준은 초기 시제품의 규칙이며 개인별 적합성이나 최적 임계값이 검증된 것은 아니다.

## 6. 실제 구현 결과

**2026년 11월 26일 테스트 (request_id: `test004`)**

| 입력 및 결과 | 실제 출력 |
|---|---|
| 지역 | 군산 |
| 외출 구간 | 09:00~19:00 |
| 사용자 민감도 | cold(추위를 많이 탐) |
| 전체 수집 예보 | 48개 |
| 외출 구간 예보 | 11개 |
| 최저 / 최고기온 | 7.4°C / 15.6°C |
| 최저 체감온도 | 4.0°C |
| 외출 구간 기온차 | 8.2°C |
| 최대 강수 확률 | 0% |
| 최대 시간당 강수량 | 0.0mm |
| 최대 풍속 | 6.04m/s |
| 추천 옷차림 | 패딩 또는 두꺼운 코트, 니트 / 탈착하기 쉬운 겉옷 권장 |
| 추천 준비물 | 별도 추가 준비물 없음 |

수집한 예보에서 설정한 시간 구간만 추출하였으며, 계산한 기상 특징과 사용자 민감도에 따라 추천 결과가 출력되었다. 이후 5분 주기 재조회에 따른 재분석 로그도 확인하였다. 위 수치는 당시 예보 기반의 실제 실행 결과이며 현재 날씨나 관측값을 의미하지 않는다.

![기상정보 분석 및 추천 결과](구현_증빙자료/06_기상정보분석및추천.png)

### 구현 증빙자료

| 파일 | 확인 내용 |
|---|---|
| [01_개발환경](구현_증빙자료/01_개발환경.png) | ROS2 및 Python 환경, 라이브러리 import |
| [02_API연동](구현_증빙자료/02_API연동.png) | API 연결 및 시간별 기상정보 |
| [03_기상정보발행 및 패키지빌드](<구현_증빙자료/03_기상정보발행 및 패키지빌드.png>) | 빌드 성공 및 기상정보 발행 |
| [04_노드및토픽](구현_증빙자료/04_노드및토픽.png) | 노드·토픽 확인 및 사용자 설정 발행 |
| [05_기상정보수신](구현_증빙자료/05_기상정보수신.png) | `/weather/hourly` 수신 |
| [06_기상정보분석및추천](구현_증빙자료/06_기상정보분석및추천.png) | 기상 특징 계산 및 추천 결과 |

## 7. 문제점 및 해결 과정

| 발견한 문제 | 원인 분석 및 해결 방법 | 결과 |
|---|---|---|
| 사용자 설정 발행 후 추천 노드가 계속 대기 | 두 노드와의 연결이 완료되기 전에 일회성 메시지가 발행되었을 가능성을 확인. `ros2 node list` 및 `ros2 topic info -v`로 노드 수, 구독자 수, QoS를 점검하고 `--once -w 2`로 두 구독자 연결 후 발행 | 추천 노드에서 분석 및 추천 결과 정상 출력. 최초 실패 원인은 확정되지 않음 |
| 서로 다른 요청의 데이터가 섞일 가능성 | 설정과 예보에 요청 ID를 포함하고 ID가 일치할 때만 분석 | 기본 정상 요청 처리 확인, 연속 설정 변경 테스트 예정 |
| 예보 전체를 그대로 사용하면 외출하지 않는 시간의 날씨가 반영될 수 있음 | 시작·종료 시각에 해당하는 시간별 데이터만 추출한 뒤 특징 계산 | 48개 중 11개 추출 확인 |

### 남은 문제 및 제한사항

- 추천 기준은 초기 규칙이며 민감도별 비교, 비·강풍 등 다양한 날씨 조건의 검증이 필요하다.
- API 요청 범위는 2일로 제한되어 있으며, 범위를 벗어난 날짜 및 일부 누락 예보에 대한 사용자 안내가 필요하다.
- 현재 기본 테스트는 정시 단위이다. 비정시 입력 시 예상 데이터 개수 계산이 맞지 않을 수 있으므로 GUI 입력 범위 및 시간 추출 로직을 보완할 예정이다.
- 사용자 입력, 알림, 시간대별 그래프 및 통합 화면은 아직 전체 동작을 검증하지 않았다.

## 8. 실행 방법 (구현 1)

패키지를 `~/ros2_ws/src/smart_outdoor_assistant`에 배치한다. ROS2 Jazzy 및 `requests`가 설치된 환경에서 실행한다.

**터미널 1 — 빌드 및 기상정보 수집 노드**

```bash
source /opt/ros/jazzy/setup.bash
cd ~/ros2_ws
colcon build --packages-select smart_outdoor_assistant
source install/local_setup.bash
ros2 run smart_outdoor_assistant weather_api_node
```

**터미널 3 — 분석 및 추천 노드**

```bash
source /opt/ros/jazzy/setup.bash
cd ~/ros2_ws
source install/local_setup.bash
ros2 run smart_outdoor_assistant recommend_node
```

**터미널 2 — 외출 조건 발행** (두 노드 실행 후)

```bash
source /opt/ros/jazzy/setup.bash
cd ~/ros2_ws
source install/local_setup.bash
ros2 topic pub --once -w 2 /outing/settings std_msgs/msg/String "{data: '{\"request_id\":\"demo001\",\"region\":\"군산\",\"latitude\":35.9677,\"longitude\":126.7366,\"date\":\"$(TZ=Asia/Seoul date +%F)\",\"start_time\":\"09:00\",\"end_time\":\"19:00\",\"sensitivity\":\"cold\"}'}"
```

터미널 1의 기상정보 발행 로그 및 터미널 3의 분석·추천 로그를 확인한다. 실행 시점의 예보에 따라 수치는 달라진다.

## 9. 다음 구현 계획

- 외출 주의 알림 노드 구현 및 토픽 수신 검증
- PyQt5 기반 외출 조건 입력 화면 및 추천 결과 통합
- Matplotlib 기반 기온, 체감온도, 강수 관련 시간대별 그래프 구현
- 민감도, 외출 시간대, 기상 조건 변경 테스트 및 오류 처리 보완
- 4개 ROS2 노드 통합 실행과 데이터 흐름 확인
