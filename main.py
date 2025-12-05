# main.py
import sys
import json
import os
from PyQt5.QtCore import QObject, pyqtSlot, QUrl
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QPushButton, QMessageBox
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWebChannel import QWebChannel
from profile_parser import parse_profile_file

class Bridge(QObject):
    @pyqtSlot(str)
    def receiveMessage(self, msg):
        # msg — строка JSON от JS
        data = json.loads(msg)
        print("Получено из JS:", data)
        # Здесь можно реагировать: сохранить в БД, обновить UI и т.д.

class MainWindow(QMainWindow):
    def __init__(self, profile_path: str | None = None):
        super().__init__()
        self.setWindowTitle("Радиотрассы КВ диапазона с потерями")
        self.resize(1200, 700)

        # Sidebar for parameters
        sidebar = QWidget()
        vbox = QVBoxLayout()
        sidebar.setLayout(vbox)
        self.year_edit = QLineEdit("2025")
        self.month_edit = QLineEdit("11")
        self.day_edit = QLineEdit("14")
        self.hour_edit = QLineEdit("10")
        self.minute_edit = QLineEdit("15")
        self.lon_edit = QLineEdit("37.62")
        self.lat_edit = QLineEdit("55.75")
        self.freq_edit = QLineEdit("5.0")

        vbox.addWidget(QLabel("Год:"))
        vbox.addWidget(self.year_edit)
        vbox.addWidget(QLabel("Месяц:"))
        vbox.addWidget(self.month_edit)
        vbox.addWidget(QLabel("День:"))
        vbox.addWidget(self.day_edit)
        vbox.addWidget(QLabel("Час:"))
        vbox.addWidget(self.hour_edit)
        vbox.addWidget(QLabel("Минута:"))
        vbox.addWidget(self.minute_edit)
        vbox.addWidget(QLabel("Широта (lat):"))
        vbox.addWidget(self.lon_edit)
        vbox.addWidget(QLabel("Долгота (lon):"))
        vbox.addWidget(self.lat_edit)
        vbox.addWidget(QLabel("Частота (freq):"))
        vbox.addWidget(self.freq_edit)
        self.calc_btn = QPushButton("Рассчитать")
        vbox.addWidget(self.calc_btn)
        vbox.addStretch(1)

        # Map view
        self.view = QWebEngineView(self)
        self.channel = QWebChannel()
        self.bridge = Bridge()
        self.channel.registerObject('bridge', self.bridge)
        self.view.page().setWebChannel(self.channel)
        html = self._generate_html()
        self.view.setHtml(html, QUrl(""))

        # Layout: sidebar right, map left
        main_widget = QWidget()
        hbox = QHBoxLayout()
        hbox.addWidget(self.view, stretch=4)
        hbox.addWidget(sidebar, stretch=1)
        main_widget.setLayout(hbox)
        self.setCentralWidget(main_widget)

        # Profile file path
        if profile_path:
            self.profile_path = profile_path
        else:
            self.profile_path = os.path.join(os.path.dirname(__file__), 'PROFILE.txt')

        # Connect signals
        self.view.page().loadFinished.connect(self._on_load_finished)
        self.calc_btn.clicked.connect(self._on_calculate)

    def _on_load_finished(self, ok: bool):
        if not ok:
            print('Web page failed to load')
            return
        self._inject_markers()

    def _inject_markers(self):
        # try to parse profile file and add markers
        try:
            points = parse_profile_file(self.profile_path)
        except Exception as e:
            print(f'Failed to parse profile file {self.profile_path}: {e}')
            QMessageBox.warning(self, "Ошибка", f"Не удалось прочитать профиль: {e}")
            return

        # compute color mapping based on losses_dBm (min -> green, max -> red)
        losses_vals = [p.losses_dBm for p in points if p.losses_dBm is not None]
        if losses_vals:
            lo = min(losses_vals)
            hi = max(losses_vals)
        else:
            lo = hi = None

        def loss_to_hex_color(val):
            if val is None or lo is None or hi is None:
                return '#888888'  # gray for unknown
            if hi == lo:
                t = 0.5
            else:
                t = (val - lo) / (hi - lo)
                t = max(0.0, min(1.0, t))
            r = int(255 * t)
            g = int(255 * (1 - t))
            b = 0
            return f'#{r:02x}{g:02x}{b:02x}'

        # очистить старые маркеры
        self.view.page().runJavaScript("clearMarkers();")
        # добавить новые маркеры
        for p in points:
            lat = p.lat
            lon = p.lon
            popup = f'losses: {p.losses_dBm}' if p.losses_dBm is not None else ''
            popup_js = json.dumps(popup)
            color = loss_to_hex_color(p.losses_dBm)
            color_js = json.dumps(color)
            js = f"setMarker({lat}, {lon}, {popup_js}, {color_js});"
            self.view.page().runJavaScript(js)

    def _on_calculate(self):
        # Get parameters from sidebar
        try:
            year = int(self.year_edit.text())
            month = int(self.month_edit.text())
            day = int(self.day_edit.text())
            hour = int(self.hour_edit.text())
            minute = int(self.minute_edit.text())
            lon = float(self.lon_edit.text())
            lat = float(self.lat_edit.text())
            freq = float(self.freq_edit.text())
        except ValueError:
            QMessageBox.warning(self, "Ошибка", "Введите корректные значения всех параметров!")
            return

        # Run C++ exe to generate PROFILE.txt
        try:
            import subprocess
            script_dir = os.path.dirname(os.path.abspath(__file__))
            build_dir = os.path.abspath(os.path.join(script_dir, '..', 'source', 'hf_losses', 'build', 'x64', 'Debug'))
            exe = None
            for name in os.listdir(build_dir):
                if name.lower().endswith('.exe'):
                    exe = os.path.join(build_dir, name)
                    break
            if not exe:
                raise FileNotFoundError(f'Не найден exe в {build_dir}')
            out_path = os.path.join(build_dir, 'PROFILE.txt')
            cmd = [exe, '--out', out_path,
                   '--year', str(year), '--month', str(month), '--day', str(day),
                   '--hour', str(hour), '--min', str(minute),
                   '--tx-lon', str(lon), '--tx-lat', str(lat), '--freq', str(freq)]
            print('Запуск:', ' '.join(cmd))
            proc = subprocess.Popen(cmd, cwd=build_dir, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            import time
            start = time.time()
            while True:
                if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                    time.sleep(0.2)
                    break
                if proc.poll() is not None:
                    break
                if time.time() - start > 15:
                    proc.kill()
                    raise TimeoutError('Ожидание файла PROFILE.txt превысило 15 секунд')
                time.sleep(0.2)
            rc = proc.poll()
            stdout, stderr = '', ''
            try:
                stdout, stderr = proc.communicate(timeout=2)
            except Exception:
                pass
            if rc not in (None, 0):
                raise RuntimeError(f'Exe завершился с кодом {rc}\nstdout: {stdout}\nstderr: {stderr}')
            self.profile_path = out_path
            self._inject_markers()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка расчёта", str(e))

    def _generate_html(self) -> str:
        # Используем CDN для Leaflet и qwebchannel (qrc путь)
        return """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>Leaflet + QWebChannel</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
  <style> html,body,#map { height:100%; margin:0; padding:0; } </style>
</head>
<body>
  <div id="map"></div>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>

  <!-- Qt WebChannel JS: загружается через qrc -->
  <script src="qrc:///qtwebchannel/qwebchannel.js"></script>

  <script>
    // Инициализация карты
    var map = L.map('map').setView([55.76, 37.64], 10);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '© OpenStreetMap'
    }).addTo(map);

        // Массив для хранения всех маркеров
        var allMarkers = [];

        // Функция для очистки всех маркеров
        function clearMarkers() {
            for (var i = 0; i < allMarkers.length; i++) {
                map.removeLayer(allMarkers[i]);
            }
            allMarkers = [];
        }

        // Простая функция для добавления цветного маркера (можно вызывать из Python)
        // signature: setMarker(lat, lng, popup, color)
        function setMarker(lat, lng, popup, color) {
            var options = {
                radius: 6,
                color: color || '#3388ff',
                fillColor: color || '#3388ff',
                fillOpacity: 0.9,
                weight: 1
            };
            var marker = L.circleMarker([lat, lng], options).addTo(map);
            if (popup) marker.bindPopup(popup);
            allMarkers.push(marker);
        }

    // Подключаемся к QWebChannel чтобы отправлять данные в Python
    new QWebChannel(qt.webChannelTransport, function(channel) {
      window.bridge = channel.objects.bridge;

      // При клике на карту отправляем координаты в Python
      map.on('click', function(e) {
        var payload = {lat: e.latlng.lat, lng: e.latlng.lng};
        // bridge.receiveMessage ожидает строку
        window.bridge.receiveMessage(JSON.stringify(payload));
      });

      // Пример: можно вызвать из Python: view.page().runJavaScript("setMarker(55.76,37.64,'Hello')")
    });
  </script>
</body>
</html>
"""

if __name__ == '__main__':
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec_())