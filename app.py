import sys
import os
import hashlib
import csv
import smtplib
from datetime import datetime
from email.message import EmailMessage

from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QPushButton, QMessageBox
)
from PyQt6.QtCore import QThread, pyqtSignal
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


# ================== CONFIG ==================
MONITOR_DIR = "monitor_folder"
LOG_DIR = "logs"
REPORT_DIR = "reports"
CSV_FILE = "events.csv"
LOG_FILE = f"{LOG_DIR}/forensic_log.txt"
REPORT_FILE = f"{REPORT_DIR}/hash_report.txt"

EMAIL_ALERTS = False   # Set True after configuring email
EMAIL_SENDER = "your_email@gmail.com"
EMAIL_PASSWORD = "your_app_password"
EMAIL_RECEIVER = "receiver@gmail.com"
# ============================================

os.makedirs(MONITOR_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)


def calculate_hash(file_path):
    try:
        with open(file_path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except:
        return "N/A"


def log_forensics(message):
    with open(LOG_FILE, "a") as log:
        log.write(f"{datetime.now()} | {message}\n")


def send_email_alert(subject, body):
    if not EMAIL_ALERTS:
        return
    try:
        msg = EmailMessage()
        msg.set_content(body)
        msg["Subject"] = subject
        msg["From"] = EMAIL_SENDER
        msg["To"] = EMAIL_RECEIVER

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)
    except:
        pass


class FileEventHandler(FileSystemEventHandler):
    def __init__(self, callback):
        self.callback = callback
        self.hashes = {}

    def record_event(self, file, event, old_hash, new_hash):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with open(CSV_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, file, event, old_hash, new_hash])

        log_forensics(f"{event} | {file}")
        send_email_alert(
            "FILE INTEGRITY ALERT",
            f"{event} detected\nFile: {file}\nTime: {timestamp}"
        )

        self.callback(file, event, old_hash, new_hash)

    def on_created(self, event):
        if not event.is_directory:
            new_hash = calculate_hash(event.src_path)
            self.hashes[event.src_path] = new_hash
            self.record_event(event.src_path, "CREATED", "N/A", new_hash)

    def on_modified(self, event):
        if not event.is_directory:
            old_hash = self.hashes.get(event.src_path, "N/A")
            new_hash = calculate_hash(event.src_path)
            if old_hash != new_hash:
                self.hashes[event.src_path] = new_hash
                self.record_event(event.src_path, "MODIFIED", old_hash, new_hash)

    def on_deleted(self, event):
        if not event.is_directory:
            old_hash = self.hashes.pop(event.src_path, "N/A")
            self.record_event(event.src_path, "DELETED", old_hash, "N/A")


class MonitorThread(QThread):
    update_signal = pyqtSignal(str, str, str, str)

    def run(self):
        handler = FileEventHandler(
            lambda f, e, o, n: self.update_signal.emit(f, e, o, n)
        )
        observer = Observer()
        observer.schedule(handler, MONITOR_DIR, recursive=False)
        observer.start()
        observer.join()


class FileIntegrityMonitor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Advanced File Integrity Monitor")
        self.setGeometry(150, 80, 950, 550)

        layout = QVBoxLayout()

        title = QLabel("🔐 Advanced File Integrity Monitoring System")
        title.setStyleSheet("font-size:18px; font-weight:bold;")
        layout.addWidget(title)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["File", "Event", "Old Hash", "New Hash"]
        )
        layout.addWidget(self.table)

        btn_report = QPushButton("Generate Hash Verification Report")
        btn_report.clicked.connect(self.generate_report)
        layout.addWidget(btn_report)

        self.setLayout(layout)

        self.thread = MonitorThread()
        self.thread.update_signal.connect(self.update_table)
        self.thread.start()

    def update_table(self, file, event, old_hash, new_hash):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(os.path.basename(file)))
        self.table.setItem(row, 1, QTableWidgetItem(event))
        self.table.setItem(row, 2, QTableWidgetItem(old_hash))
        self.table.setItem(row, 3, QTableWidgetItem(new_hash))

    def generate_report(self):
        with open(REPORT_FILE, "w") as report:
            report.write("HASH VERIFICATION REPORT\n\n")
            for file in os.listdir(MONITOR_DIR):
                path = os.path.join(MONITOR_DIR, file)
                if os.path.isfile(path):
                    report.write(f"{file} : {calculate_hash(path)}\n")

        QMessageBox.information(
            self, "Report Generated", "Hash verification report created!"
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FileIntegrityMonitor()
    window.show()
    sys.exit(app.exec())
