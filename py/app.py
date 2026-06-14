# Same GUI as Linux version; unchanged except it imports monitor from py.monitor
import sys, time, threading
from PyQt5 import QtWidgets, QtCore
from py.monitor import get_process_list, kill
from py.model import AnomalyDetector
from py import db
import os
import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np
import time as tm

class PlotCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=2, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi)
        self.ax = fig.add_subplot(111)
        super().__init__(fig)
        self.setParent(parent)
        self.ax.set_title('CPU usage (system)')
        self.x = []
        self.y = []

    def update(self, cpu_val):
        self.x.append(tm.time())
        self.y.append(cpu_val)
        # keep last 60 points
        self.x = self.x[-60:]
        self.y = self.y[-60:]
        self.ax.clear()
        self.ax.plot(self.y)
        self.ax.set_ylim(0,100)
        self.draw()

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('CPU Guardian (Windows)')
        self.resize(900,600)
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        # table
        self.table = QtWidgets.QTableWidget(0,5)
        self.table.setHorizontalHeaderLabels(['PID','Name','CPU %','Mem (MB)','Anomaly'])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        # plot
        self.plot = PlotCanvas(self, width=8, height=2)
        layout.addWidget(self.plot)

        # buttons
        hb = QtWidgets.QHBoxLayout()
        self.kill_btn = QtWidgets.QPushButton('Kill Selected')
        self.kill_btn.clicked.connect(self.kill_selected)
        hb.addWidget(self.kill_btn)
        self.refresh_btn = QtWidgets.QPushButton('Refresh Now')
        self.refresh_btn.clicked.connect(self.one_refresh)
        hb.addWidget(self.refresh_btn)
        layout.addLayout(hb)

        # status
        self.status = QtWidgets.QLabel('Status: starting...')
        layout.addWidget(self.status)

        # monitoring state
        self.previous = {}  # pid -> proc_time
        self.prev_total = None
        self.num_cpus = os.cpu_count() or 1
        self.detector = AnomalyDetector()
        db.init_db()

        self._running = True
        self.thread = threading.Thread(target=self.monitor_loop, daemon=True)
        self.thread.start()

    def closeEvent(self, event):
        self._running = False
        event.accept()

    def one_refresh(self):
        self.status.setText('Status: manual refresh')
        self.do_poll()

    def monitor_loop(self):
        while self._running:
            try:
                self.do_poll()
            except Exception as e:
                print('Error during poll', e)
            time_sleep = 2.0
            time = 0.0
            while time < time_sleep and self._running:
                time += 0.1
                tm.sleep(0.1)

    def read_total_jiffies(self):
        # On Windows we don't have /proc/stat; approximate using system times via GetSystemTimes would be better
        # For simplicity, return None so per-process cpu_percent will be relative to proc_time deltas only (not normalized)
        return None

    def do_poll(self):
        procs = get_process_list()
        total = self.read_total_jiffies()
        if not self.previous:
            for p in procs:
                self.previous[p['pid']] = p['proc_time']
            return
        table_rows = []
        system_cpu = 0.0
        now_ts = int(tm.time())
        for p in procs:
            pid = p['pid']
            name = p['name']
            proc_time = p['proc_time']
            prev = self.previous.get(pid, proc_time)
            delta_proc = proc_time - prev
            # On Windows proc_time is in "ticks" based on FILETIME/100 -> approx 10kHz; we normalize by elapsed wall time below
            # We'll compute cpu_percent using delta_proc / (elapsed_ticks * num_cpus) * 100 in Python
            cpu_percent = 0.0
            # we estimate elapsed ticks per loop as time difference * 10000 (since FILETIME is 100-ns units and we divided by 100)
            # But to keep behavior similar, compute a relative metric (not exact)
            elapsed = 2.0
            if elapsed > 0:
                cpu_percent = (delta_proc / (elapsed * 10000.0)) * 100.0
                if cpu_percent < 0: cpu_percent = 0.0
            mem_mb = p['rss_kb'] / 1024.0
            system_cpu += cpu_percent
            table_rows.append((pid, name, cpu_percent, mem_mb))
            # update detector
            self.detector.add_sample(cpu_percent, p['rss_kb'])
            db.insert_sample(now_ts, pid, name, cpu_percent, p['rss_kb'])
            self.previous[pid] = proc_time
        # maybe train detector
        self.detector.maybe_train()
        # update GUI
        QtCore.QMetaObject.invokeMethod(self, "_update_table", QtCore.Qt.QueuedConnection,
                                        QtCore.Q_ARG(object, table_rows),
                                        QtCore.Q_ARG(float, system_cpu))

    @QtCore.pyqtSlot(object, float)
    def _update_table(self, rows, system_cpu):
        self.table.setRowCount(len(rows))
        for r, (pid, name, cpu_percent, mem_mb) in enumerate(rows):
            self.table.setItem(r,0, QtWidgets.QTableWidgetItem(str(pid)))
            self.table.setItem(r,1, QtWidgets.QTableWidgetItem(name))
            self.table.setItem(r,2, QtWidgets.QTableWidgetItem(f"{cpu_percent:.2f}"))
            self.table.setItem(r,3, QtWidgets.QTableWidgetItem(f"{mem_mb:.2f}"))
            is_anom = self.detector.is_anomaly(cpu_percent, int(mem_mb*1024))
            itm = QtWidgets.QTableWidgetItem('YES' if is_anom else '')
            if is_anom:
                itm.setBackground(QtCore.Qt.red)
            self.table.setItem(r,4, itm)
        self.plot.update(system_cpu)
        self.status.setText(f'Status: monitoring — processes: {len(rows)} | system_cpu~{system_cpu:.2f}')

    def kill_selected(self):
        items = self.table.selectedItems()
        if not items:
            return
        row = items[0].row()
        pid_item = self.table.item(row,0)
        pid = int(pid_item.text())
        ok = kill(pid)
        if ok:
            QtWidgets.QMessageBox.information(self, 'Killed', f'Process {pid} terminated.')
        else:
            QtWidgets.QMessageBox.warning(self, 'Failed', f'Failed to kill process {pid}.')

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()



# --- Added by assistant: Windows GUI launcher ---
def _launch_windows_gui():
    try:
        import platform
        if platform.system().lower().startswith("win"):
            import windows_gui
            windows_gui.main()
            return True
    except Exception:
        pass
    return False

if __name__ == "__main__":
    # try to launch enhanced windows GUI first
    if not _launch_windows_gui():
        # fallback to original app entrypoint if defined
        try:
            main()
        except Exception:
            pass
