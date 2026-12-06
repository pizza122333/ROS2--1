import sys
import json
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from PyQt5.QtCore import QTimer, QDate, Qt
from PyQt5.QtGui import (
    QPainter, QPainterPath, QPixmap, QColor, QPen
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton,
    QComboBox, QDateEdit, QVBoxLayout, QHBoxLayout,
    QGridLayout, QGroupBox, QScrollArea
)

from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import (
    FigureCanvasQTAgg as FigureCanvas
)



# [설명] QPainter로 날씨 상태별 아이콘을 그린다. 추천 계산과는 별개의 GUI 기능이다.
def weather_art(kind):
    import math

    pix = QPixmap(144, 104)
    pix.fill(Qt.transparent)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    def ellipse(x, y, w, h, color):
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(x, y, w, h)

    def line(x1, y1, x2, y2, color, width=3):
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(x1, y1, x2, y2)

    def path_fill(path, color):
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(color))
        painter.drawPath(path)

    def face(x, y, cold=False):
        ellipse(x-14, y, 6, 9, '#526078')
        ellipse(x+8, y, 6, 9, '#526078')
        ellipse(x-24, y+12, 12, 6, '#F4B7C1')
        ellipse(x+12, y+12, 12, 6, '#F4B7C1')

        mouth = QPainterPath()
        mouth.moveTo(x-6, y+13)
        mouth.quadTo(
            x, y+6 if cold else y+23,
            x+6, y+13
        )

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor('#526078'), 2))
        painter.drawPath(mouth)

    def cloud():
        ellipse(25, 43, 94, 43, '#B8C9EB')
        ellipse(35, 24, 52, 57, '#B8C9EB')
        ellipse(24, 39, 94, 43, '#FFFFFF')
        ellipse(36, 20, 52, 57, '#FFFFFF')
        ellipse(69, 33, 44, 40, '#FFFFFF')

    if kind in ('idle', 'warm'):
        for i in range(12):
            a = i * math.pi / 6
            line(
                int(72+34*math.cos(a)),
                int(51+34*math.sin(a)),
                int(72+44*math.cos(a)),
                int(51+44*math.sin(a)),
                '#EDC366', 5
            )

        ellipse(43, 22, 58, 58, '#FFDA86')
        face(72, 44)

    elif kind == 'cold':
        cloud()
        face(72, 43, True)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor('#9EAFE8'))
        painter.drawRoundedRect(43, 75, 61, 15, 6, 6)
        painter.drawRoundedRect(86, 83, 15, 18, 4, 4)

        for x, y in [(16,25),(123,30),(19,79)]:
            line(x-5,y,x+5,y,'#A7BDE9',2)
            line(x,y-5,x,y+5,'#A7BDE9',2)

    elif kind == 'rain':
        umbrella = QPainterPath()
        umbrella.moveTo(15, 42)
        umbrella.quadTo(72, -20, 129, 42)
        umbrella.quadTo(110, 31, 91, 42)
        umbrella.quadTo(72, 31, 53, 42)
        umbrella.quadTo(34, 31, 15, 42)
        umbrella.closeSubpath()
        path_fill(umbrella, '#92CEBD')

        line(72, 42, 72, 90, '#58988B', 3)

        ellipse(27, 56, 85, 30, '#FFFFFF')
        ellipse(43, 42, 45, 40, '#FFFFFF')
        face(70, 61)

        for x, y in [(17,52),(120,54),(113,88),(22,87)]:
            line(x,y,x-4,y+9,'#85BBD9',4)

    elif kind == 'shirt':
        shirt = QPainterPath()
        shirt.moveTo(50, 18)
        shirt.lineTo(27, 33)
        shirt.lineTo(39, 55)
        shirt.lineTo(50, 49)
        shirt.lineTo(50, 88)
        shirt.lineTo(94, 88)
        shirt.lineTo(94, 49)
        shirt.lineTo(105, 55)
        shirt.lineTo(117, 33)
        shirt.lineTo(94, 18)
        shirt.quadTo(72, 36, 50, 18)
        shirt.closeSubpath()
        path_fill(shirt, '#DEA68B')

    elif kind == 'bag':
        painter.setPen(QPen(QColor('#69AD9A'), 5))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(57, 12, 30, 30, 9, 9)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor('#92CEBD'))
        painter.drawRoundedRect(39, 29, 66, 62, 14, 14)

        painter.setBrush(QColor('#D7F0E7'))
        painter.drawRoundedRect(49, 60, 46, 23, 6, 6)

    elif kind == 'alert':
        triangle = QPainterPath()
        triangle.moveTo(72, 12)
        triangle.lineTo(121, 89)
        triangle.lineTo(23, 89)
        triangle.closeSubpath()
        path_fill(triangle, '#EDC37A')
        line(72, 37, 72, 61, '#FFFFFF', 7)
        ellipse(68, 69, 8, 8, '#FFFFFF')

    painter.end()
    return pix


# [설명] ROS2 통신 담당 클래스: 사용자 조건을 발행하고 다른 노드의 결과를 구독한다.
class DashboardNode(Node):

    def __init__(self):
        super().__init__('dashboard_node')

        # [설명] String 메시지를 /outing/settings 토픽으로 발행하는 Publisher를 만든다.
        self.settings_pub = self.create_publisher(
            String, '/outing/settings', 10
        )

        self.window = None

        self.subscriptions_list = []

        # [설명] 외출 구간 예보, 기상 요약, 추천, 경고, API 상태를 받아 화면에 전달한다.
        topics = {
            '/weather/outing': 'hourly',
            '/weather/summary': 'summary',
            '/recommendation': 'recommendation',
            '/alert': 'alert',
            '/weather/status': 'status'
        }

        for topic, kind in topics.items():
            sub = self.create_subscription(
                String, topic,
                lambda msg, k=kind: self.receive(msg, k),
                10
            )
            self.subscriptions_list.append(sub)

    # [설명] 수신한 JSON 문자열을 딕셔너리로 바꿔 GUI의 update_result로 전달한다.
    def receive(self, msg, kind):
        try:
            data = json.loads(msg.data)

            if self.window is not None:
                self.window.update_result(kind, data)

        except Exception as e:
            self.get_logger().error(str(e))


# [설명] PyQt5로 입력 위젯, 조회 버튼, 그래프 및 추천 결과 화면을 구성한다.
class DashboardWindow(QWidget):

    def __init__(self, node):
        super().__init__()

        self.node = node
        self.request_id = None

        self.setWindowTitle(
            'ROS2 Smart Outdoor Assistant'
        )
        self.resize(1100, 850)

        # [설명] 선택한 지역 이름을 API에 필요한 위도와 경도로 변환하기 위한 사전이다.
        self.regions = {
            '군산': (35.9677, 126.7366),
            '서울': (37.5665, 126.9780),
            '전주': (35.8242, 127.1480),
            '대전': (36.3504, 127.3845),
            '부산': (35.1796, 129.0756)
        }

        outer = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)

        title = QLabel('스마트 외출 도우미')
        title.setStyleSheet(
            'font-size: 28px; font-weight: bold;'
        )
        header = QHBoxLayout()
        header_text = QVBoxLayout()
        header_text.addWidget(title)

        subtitle = QLabel(
            'ROS2 기반 개인 맞춤형 기상정보 추천 시스템'
        )
        header_text.addWidget(subtitle)

        self.mascot_caption = QLabel()
        self.mascot_caption.setWordWrap(True)
        self.mascot_caption.setStyleSheet(
            "background: #E8EDFF;"
            "color: #586D9F;"
            "padding: 10px;"
            "border-radius: 12px;"
            "font-weight: bold;"
        )

        header_text.addWidget(self.mascot_caption)

        self.mascot_icon = QLabel()
        self.mascot_icon.setFixedSize(144, 104)
        self.mascot_icon.setAlignment(Qt.AlignCenter)

        header.addLayout(header_text, 1)
        header.addWidget(self.mascot_icon)
        layout.addLayout(header)

        self.set_mascot('idle')

        # 1. 외출 조건 입력
        input_group = QGroupBox('외출 조건 입력')
        form = QGridLayout()

        self.region = QComboBox()
        self.region.addItems(list(self.regions.keys()))

        today = datetime.now(
            ZoneInfo('Asia/Seoul')
        ).date()

        qtoday = QDate(
            today.year, today.month, today.day
        )

        self.date = QDateEdit(qtoday)
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat('yyyy-MM-dd')
        self.date.setMinimumDate(qtoday)
        self.date.setMaximumDate(qtoday.addDays(1))

        self.start = QComboBox()
        self.end = QComboBox()

        hours = [
            f'{h:02d}:00' for h in range(24)
        ]

        self.start.addItems(hours)
        self.end.addItems(hours)

        self.start.setCurrentText('09:00')
        self.end.setCurrentText('19:00')

        self.sensitivity = QComboBox()
        self.sensitivity.addItem('추위 민감', 'cold')
        self.sensitivity.addItem('보통', 'normal')
        self.sensitivity.addItem('더위 민감', 'hot')

        form.addWidget(QLabel('지역'), 0, 0)
        form.addWidget(self.region, 0, 1)
        form.addWidget(QLabel('날짜'), 0, 2)
        form.addWidget(self.date, 0, 3)

        form.addWidget(QLabel('시작 시간'), 1, 0)
        form.addWidget(self.start, 1, 1)
        form.addWidget(QLabel('종료 시간'), 1, 2)
        form.addWidget(self.end, 1, 3)

        form.addWidget(
            QLabel('온도 민감도'), 2, 0
        )
        form.addWidget(
            self.sensitivity, 2, 1, 1, 3
        )

        self.button = QPushButton(
            '기상정보 조회 및 추천'
        )
        # [설명] 버튼을 클릭하면 send_settings 함수가 호출되도록 연결한다.
        self.button.clicked.connect(
            self.send_settings
        )

        form.addWidget(self.button, 3, 0, 1, 4)

        input_group.setLayout(form)
        layout.addWidget(input_group)

        self.status = QLabel('사용자 입력 대기 중')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        # 2. 시간대별 그래프
        graph_group = QGroupBox(
            '시간대별 기상정보'
        )
        graph_layout = QVBoxLayout()

        self.figure = Figure(figsize=(10, 3.6))
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setMinimumHeight(350)
        self.canvas.setMaximumHeight(390)

        graph_layout.addWidget(self.canvas)
        graph_group.setLayout(graph_layout)
        layout.addWidget(graph_group)

        self.draw_empty_graph()

        # 3. 분석 및 추천 결과
        result_group = QGroupBox(
            '맞춤형 외출 추천 결과'
        )
        result_layout = QVBoxLayout()

        self.summary_label = QLabel('기상 특징: -')
        self.outfit_label = QLabel('추천 옷차림: -')
        self.items_label = QLabel('추천 준비물: -')
        self.alert_label = QLabel('외출 주의사항: -')

        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet(
            "background: #E8EDFF;"
            "padding: 8px; border-radius: 10px;"
        )
        result_layout.addWidget(self.summary_label)

        cards = [
            (self.outfit_label, 'shirt', '#FFF0E8'),
            (self.items_label, 'bag', '#E6F5EF'),
            (self.alert_label, 'alert', '#FFF6E1')
        ]

        for label, kind, background in cards:
            panel = QWidget()
            panel.setStyleSheet(
                f"background: {background};"
                "border-radius: 10px;"
            )

            panel_layout = QHBoxLayout(panel)
            panel_layout.setContentsMargins(8, 5, 8, 5)

            picture = QLabel()
            picture.setPixmap(
                weather_art(kind).scaled(
                    44, 44,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
            )

            picture.setStyleSheet(
                "background: transparent;"
            )

            label.setWordWrap(True)
            label.setStyleSheet(
                "background: transparent;"
                "padding: 3px;"
            )

            panel_layout.addWidget(picture)
            panel_layout.addWidget(label, 1)
            result_layout.addWidget(panel)

        result_group.setLayout(result_layout)
        layout.addWidget(result_group)

        layout.addWidget(
            QLabel(
                '기상정보 출처: Open-Meteo API\n'
                '옷차림 추천 기준: Weathernews (2023.12.01) 참고 및 자체 응용\n'
                '개인별 온도 보정값: 자체 설정 (추가 검증 필요)'
            )
        )

        self.setStyleSheet("""
            QWidget {
                background-color: #f1f4fc;
                color: #43516f;
                font-size: 14px;
            }
            QGroupBox {
                background-color: white;
                border: 1px solid #dce2f2;
                border-radius: 8px;
                margin-top: 14px;
                padding: 12px;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 5px;
            }
            QComboBox, QDateEdit {
                background-color: white;
                border: 1px solid #dce2f2;
                padding: 7px;
                border-radius: 5px;
            }
            QPushButton {
                background-color: #829de0;
                color: white;
                padding: 12px;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #6d8bd5;
            }
        """)

        # ROS2 메시지와 Qt 이벤트 처리
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.spin_ros)
        # [설명] 50ms마다 ROS2 메시지를 처리하여 Qt 이벤트 루프와 함께 동작하게 한다.
        self.timer.start(50)

    def set_mascot(self, kind):

        messages = {
            'idle': '안녕! 외출 조건을 선택해 주세요.',
            'warm': '기분 좋은 외출을 준비해요!',
            'cold': '쌀쌀할 수 있어요. 따뜻하게 입어요!',
            'rain': '강수 예보가 있어요. 우산을 챙겨요!'
        }

        self.mascot_icon.setPixmap(weather_art(kind))
        self.mascot_caption.setText(messages[kind])

    # [설명] spin_once의 대기 시간을 0으로 설정하여 GUI 이벤트 처리를 오래 막지 않는다.
    def spin_ros(self):
        if rclpy.ok():
            rclpy.spin_once(
                self.node, timeout_sec=0.0
            )

    # [설명] 필요한 노드의 연결 및 시간 범위를 확인하고 사용자 입력을 ROS2로 발행한다.
    def send_settings(self):

        if self.node.settings_pub.get_subscription_count() < 2:
            self.status.setText(
                '기상정보 수집 노드와 추천 노드의 연결을 확인하세요.'
            )
            return

        if any(
            sub.get_publisher_count() == 0
            for sub in self.node.subscriptions_list
        ):
            self.status.setText(
                '필요한 ROS2 노드가 모두 연결되었는지 확인하세요.'
            )
            return

        if self.end.currentText() < self.start.currentText():
            self.status.setText(
                '현재 화면에서는 같은 날의 외출 시간만 지원합니다.'
            )
            return

        region = self.region.currentText()
        latitude, longitude = self.regions[region]

        # [설명] 조회마다 고유한 ID를 생성하여 이전 조회의 응답과 새 응답이 섞이지 않게 한다.
        self.request_id = uuid.uuid4().hex

        # [설명] 지역, 좌표, 날짜, 시간, 온도 민감도와 요청 ID를 하나의 데이터로 묶는다.
        settings = {
            'request_id': self.request_id,
            'region': region,
            'latitude': latitude,
            'longitude': longitude,
            'date': self.date.date().toString('yyyy-MM-dd'),
            'start_time': self.start.currentText(),
            'end_time': self.end.currentText(),
            'sensitivity': self.sensitivity.currentData()
        }

        msg = String()
        msg.data = json.dumps(
            settings, ensure_ascii=False
        )

        self.set_mascot('idle')
        self.alert_label.setStyleSheet(
            'background: transparent;'
        )
        self.summary_label.setText('기상 특징: 분석 중')
        self.outfit_label.setText('추천 옷차림: 분석 중')
        self.items_label.setText('추천 준비물: 분석 중')
        self.alert_label.setText('외출 주의사항: 분석 중')

        self.draw_empty_graph()

        self.status.setText(
            f'{region} 기상정보 요청 중...'
        )

        # [설명] JSON 형식의 외출 조건을 /outing/settings 토픽으로 발행한다.
        self.node.settings_pub.publish(msg)

    def draw_empty_graph(self):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.set_title('Waiting for weather data')
        ax.set_xlabel('Time')
        ax.set_ylabel('Temperature (C)')
        ax.grid(True, alpha=0.2)
        self.figure.tight_layout()
        self.canvas.draw_idle()

    # 8. 시간대별 그래프 생성
    # [설명] 선택한 시간대의 기온과 체감온도, 강수량과 강수확률을 Matplotlib으로 시각화한다.
    def draw_graph(self, hourly):

        from matplotlib.font_manager import FontProperties
        from pathlib import Path

        if not hourly:
            return

        font_path = Path(
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
        )

        font = (
            FontProperties(fname=str(font_path))
            if font_path.exists()
            else FontProperties(family='Noto Sans CJK KR')
        )

        self.figure.clear()
        self.figure.set_facecolor('#FFFFFF')

        times = [r['time'][11:16] for r in hourly]
        x = list(range(len(times)))

        temperature = [r['temperature'] for r in hourly]
        apparent = [r['apparent_temperature'] for r in hourly]
        rain_prob = [r['rain_probability'] for r in hourly]
        precipitation = [r['precipitation'] for r in hourly]

        ax1 = self.figure.add_subplot(211)
        ax2 = self.figure.add_subplot(212, sharex=ax1)

        ax1.set_facecolor('#F5F7FF')
        ax2.set_facecolor('#F2FAF7')

        # 기온 및 체감온도 그래프
        ax1.plot(
            x, temperature,
            marker='o',
            markersize=6,
            markeredgecolor='white',
            linewidth=2.8,
            color='#7798E7',
            label='기온'
        )

        ax1.plot(
            x, apparent,
            marker='o',
            markersize=5,
            markeredgecolor='white',
            linewidth=2.3,
            linestyle='--',
            color='#EAA06E',
            label='체감온도'
        )

        ax1.fill_between(
            x, temperature, apparent,
            color='#B9CDF9',
            alpha=0.25
        )

        ax1.set_title(
            '시간대별 기온 변화',
            fontproperties=font,
            fontsize=12,
            color='#43516F',
            fontweight='bold'
        )

        ax1.set_ylabel('Temperature (°C)')
        ax1.legend(
            loc='best',
            prop=font,
            fancybox=True,
            framealpha=0.9
        )

        # 강수량 그래프
        ax2.bar(
            x, precipitation,
            width=0.5,
            color='#9FD3C7',
            alpha=0.8,
            label='강수량'
        )

        ax2.set_ylim(
            0, max(1, max(precipitation) * 1.2)
        )

        ax2.set_ylabel('Precipitation (mm)')
        ax2.set_xlabel('Time')

        # 강수 확률 그래프
        ax3 = ax2.twinx()

        ax3.plot(
            x, rain_prob,
            color='#459E91',
            marker='o',
            markersize=5,
            linewidth=2.2,
            linestyle='--',
            label='강수 확률',
            clip_on=False
        )

        ax3.set_ylim(0, 100)
        ax3.set_ylabel('Probability (%)')

        ax2.set_title(
            '시간대별 강수 정보',
            fontproperties=font,
            fontsize=12,
            color='#43516F',
            fontweight='bold'
        )

        ax2.legend(
            loc='upper left',
            prop=font,
            fancybox=True
        )

        ax3.legend(
            loc='upper right',
            prop=font,
            fancybox=True
        )

        if max(precipitation) == 0 and max(rain_prob) == 0:
            ax2.text(
                0.5, 0.45,
                '선택한 시간대에 강수 예보 없음',
                transform=ax2.transAxes,
                ha='center',
                fontproperties=font,
                fontsize=11,
                color='#459E91'
            )

        ticks = x[::max(1, len(x) // 8)]

        for ax in [ax1, ax2]:

            ax.set_xticks(ticks)
            ax.set_xticklabels([times[i] for i in ticks])
            ax.set_xlim(-0.5, len(x) - 0.5)

            ax.grid(
                True,
                linestyle='--',
                alpha=0.22,
                color='#AAB5CC'
            )

            ax.set_axisbelow(True)
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)

            ax.tick_params(
                labelsize=9,
                colors='#64748B'
            )

        ax3.spines['top'].set_visible(False)
        ax3.tick_params(colors='#459E91')

        self.figure.tight_layout(pad=1.3)
        self.canvas.draw_idle()

    # 10. 결과 통합 화면 출력
    # [설명] 현재 요청 ID와 일치하는 결과만 종류별로 GUI에 반영한다.
    def update_result(self, kind, data):

        if data.get('request_id') != self.request_id:
            return

        if kind == 'hourly':
            self.draw_graph(data['hourly'])

        elif kind == 'summary':

            if (
                data['max_rain_probability'] >= 40
                or data['max_precipitation'] > 0
            ):
                self.set_mascot('rain')

            elif data['min_feel'] <= 10:
                self.set_mascot('cold')

            else:
                self.set_mascot('warm')
            self.summary_label.setText(
                f"최저기온: {data['min_temp']}°C | "
                f"최고기온: {data['max_temp']}°C | "
                f"최저 체감온도: {data['min_feel']}°C\n"
                f"외출 구간 기온차: {data['temp_diff']}°C | "
                f"최대 강수 확률: {data['max_rain_probability']}% | "
                f"최대 풍속: {data['max_wind_speed']}m/s"
            )

        elif kind == 'recommendation':
            self.outfit_label.setText(
                '추천 옷차림: ' + data['outfit']
            )

            self.items_label.setText(
                '추천 준비물: ' +
                ', '.join(data['items'])
            )

        elif kind == 'alert':
            alerts = '\n'.join(data['alerts'])

            self.alert_label.setText(
                f"외출 주의사항 ({data['alert_count']}개)\n"
                + alerts
            )

            color = (
                '#c46b70'
                if data['alert_count'] > 0
                else '#43886b'
            )

            self.alert_label.setStyleSheet(
                f'color: {color}; font-weight: bold; background: transparent;'
            )

        elif kind == 'status':

            if data.get('success'):
                self.status.setText(
                    '기상정보 수집 성공 | ' +
                    data.get('fetched_at', '')[:19]
                )

            else:
                self.status.setText(
                    '기상정보 수집 실패: ' +
                    data.get('message', '')
                )


# [설명] ROS2와 Qt 앱을 초기화하고 화면을 표시한 뒤 Qt 이벤트 루프를 실행한다.
def main(args=None):
    rclpy.init(args=args)

    app = QApplication(sys.argv)

    node = DashboardNode()
    window = DashboardWindow(node)
    node.window = window

    window.show()

    try:
        app.exec_()

    finally:
        window.timer.stop()
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
