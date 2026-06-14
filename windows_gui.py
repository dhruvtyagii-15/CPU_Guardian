
"""
Enhanced Windows PyQt GUI for CPU Guardian.

Features added:
- Native Windows alert popup (MessageBox) when anomaly detected.
- Attractive PyQt layout with embedded Matplotlib live-updating graph.
- Uses existing AnomalyDetector and monitor modules if present; falls back to simulated data.
"""

import sys, threading, time, math
from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QFrame
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib.pyplot as plt

# Native Windows message box
try:
    import ctypes
    def windows_alert(title, text):
        # MB_ICONWARNING = 48, MB_OK = 0
        ctypes.windll.user32.MessageBoxW(0, str(text), str(title), 0x00000030)
except Exception as e:
    def windows_alert(title, text):
        print("ALERT:", title, text)

# Try to import existing project modules
try:
    from py.monitor import get_process_list, kill
except Exception:
    get_process_list = None
    kill = None

try:
    from py.model import AnomalyDetector
except Exception:
    AnomalyDetector = None

# Fallback simulated anomaly detector
class SimulatedAnomalyDetector:
    def __init__(self, threshold=80):
        self.threshold = threshold
        self.counter = 0
    def check(self, value):
        # returns True if anomaly
        return value > self.threshold

class LiveCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=3, dpi=100):
        self.fig, self.ax = plt.subplots(figsize=(width,height), dpi=dpi)
        super().__init__(self.fig)
        self.setParent(parent)
        plt.tight_layout()
        self.ax.set_title("CPU Usage (%)")
        self.ax.set_ylim(0,100)
        self.xdata = []
        self.ydata = []
        self.line, = self.ax.plot([], [], lw=2)

    def update_plot(self, x, y):
        self.xdata.append(x)
        self.ydata.append(y)
        # keep last 60 points
        self.xdata = self.xdata[-60:]
        self.ydata = self.ydata[-60:]
        self.line.set_data(self.xdata, self.ydata)
        if self.xdata:
            self.ax.set_xlim(self.xdata[0], self.xdata[-1])
        self.ax.relim()
        self.ax.autoscale_view(True, True, True)
        self.draw()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CPU Guardian — Windows (Enhanced)")
        self.resize(900,600)
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout()
        central.setLayout(layout)

        # Left panel - controls & status
        left = QFrame()
        left.setFrameShape(QFrame.StyledPanel)
        left.setMinimumWidth(300)
        lv = QVBoxLayout()
        left.setLayout(lv)
        self.status_label = QLabel("Status: Monitoring")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size:16px; font-weight:bold; padding:8px;")
        lv.addWidget(self.status_label)

        self.anomaly_list = QLabel("Anomalies: 0")
        self.anomaly_list.setAlignment(Qt.AlignLeft)
        lv.addWidget(self.anomaly_list)

        self.start_btn = QPushButton("Start Monitoring")
        self.start_btn.clicked.connect(self.start_monitoring)
        lv.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop Monitoring")
        self.stop_btn.clicked.connect(self.stop_monitoring)
        self.stop_btn.setEnabled(False)
        lv.addWidget(self.stop_btn)

        lv.addStretch()
        layout.addWidget(left)

        # Right panel - graph
        right = QFrame()
        right.setFrameShape(QFrame.StyledPanel)
        rv = QVBoxLayout()
        right.setLayout(rv)
        self.canvas = LiveCanvas(self, width=6, height=4)
        rv.addWidget(self.canvas)
        layout.addWidget(right)

        # monitoring state
        self._running = False
        self._thread = None
        self._anomaly_count = 0

        # choose detector
        if AnomalyDetector:
            try:
                self.detector = AnomalyDetector()
            except Exception:
                self.detector = SimulatedAnomalyDetector()
        else:
            self.detector = SimulatedAnomalyDetector()

        # time index
        self._t0 = time.time()

    def start_monitoring(self):
        if self._running:
            return
        self._running = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("Status: Monitoring")
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()

    def stop_monitoring(self):
        self._running = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("Status: Stopped")

    def _monitor_loop(self):
        i = 0
        while self._running:
            # get sample CPU usage
            try:
                # if get_process_list available, estimate CPU% from it.
                if get_process_list:
                    # this function is project-specific; fall back to simulated
                    sample = None
                    try:
                        plist = get_process_list()
                        # try to infer overall CPU usage by summing process cpu_percent if available
                        cpu_vals = []
                        for p in plist:
                            # p may be dict or tuple
                            if isinstance(p, dict) and 'cpu_percent' in p:
                                cpu_vals.append(p['cpu_percent'])
                        if cpu_vals:
                            sample = sum(cpu_vals)
                    except Exception:
                        sample = None
                    if sample is None:
                        sample = 10 + 30 * abs(math.sin(i/6.0)) + (i%7)
                else:
                    sample = 10 + 30 * abs(math.sin(i/6.0)) + (i%7)
            except Exception:
                sample = 20 + 10 * (i%5)
            timestamp = time.time() - self._t0
            # update GUI graph (on main thread)
            QtCore.QMetaObject.invokeMethod(self, "_update_ui", Qt.QueuedConnection,
                                            QtCore.Q_ARG(float, timestamp), QtCore.Q_ARG(float, float(sample)))
            # check anomaly
            try:
                is_anomaly = False
                if hasattr(self.detector, 'check'):
                    is_anomaly = self.detector.check(sample)
                elif hasattr(self.detector, 'predict'):
                    is_anomaly = bool(self.detector.predict([sample]))
                else:
                    is_anomaly = sample > 80
                if is_anomaly:
                    self._anomaly_count += 1
                    title = "CPU Guardian — Anomaly Detected"
                    text = f"Anomaly #{self._anomaly_count}: CPU usage {sample:.1f}%"
                    # show native alert
                    windows_alert(title, text)
                    # update anomaly label on GUI (queued)
                    QtCore.QMetaObject.invokeMethod(self, "_update_anomaly_label", Qt.QueuedConnection)
            except Exception as e:
                print("Detector error:", e)
            i += 1
            time.sleep(1.0)

    @QtCore.pyqtSlot(float, float)
    def _update_ui(self, t, sample):
        try:
            self.canvas.update_plot(t, sample)
        except Exception:
            pass

    @QtCore.pyqtSlot()
    def _update_anomaly_label(self):
        self.anomaly_list.setText(f"Anomalies: {self._anomaly_count}")

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
