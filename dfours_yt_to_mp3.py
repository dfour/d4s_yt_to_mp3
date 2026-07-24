# this app is my version of a youtube to mp3 converter
# since all web versions either dont work or require multiple clicks past adverts

# test url = https://www.youtube.com/watch?v=FrdJpBC2Vz0&list=RDHR1kDZ9h3gE&index=3

from PyQt6.QtGui import QFont, QCursor
from PyQt6.QtCore import QObject, Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QTextEdit, QFrame
)
import time
import sys
from pytubefix import YouTube
from pytubefix.cli import on_progress
import os
from pathlib import Path
import validators
import subprocess

THIS_DIR = os.path.dirname(os.path.realpath(__file__))

URL = "https://www.youtube.com/watch?v=FrdJpBC2Vz0&list=RDHR1kDZ9h3gE&index=3"
url = URL

print(THIS_DIR)


class DfourDownload:

    def __init__(self, currentDir, dlFolder) -> None:
        self.cd = currentDir
        self.dlFolder = dlFolder
        self.url = ""
        self.isReady = False
        self.filename = ""
        self.inputFile = ""

    def setURL(self, strURL: str):
        if validators.url(strURL):
            self.url = strURL
            self.isReady = True
            return True
        else:
            print("Invalid URL")
            return False

    def downloadFile(self):
        if self.isReady:
            # create youtube object for URL
            yt = YouTube(self.url, on_progress_callback=on_progress)
            self.filename = yt.title
            audioStream = yt.streams.get_audio_only()
            audioStream.download(output_path=f"{self.dlFolder}")
            self.inputFile = self.dlFolder+"\\"+audioStream.default_filename
            return True
        else:
            print("unable to download file. possible invalid URL.")
            return False


class DownloadWorker(QThread):
    log_signal = pyqtSignal(str, str)  # Emits (Log Type, Message String)
    finished_signal = pyqtSignal()     # Tells UI when processing ends

    def __init__(self, startDIR: str, infile: str, outfile: str) -> None:
        super(QThread, self).__init__()
        self.startDIR = startDIR
        self.infile = infile
        self.outfile = outfile

    def run(self):
        # region example194761234098576
        # 1. Handshake Simulation
        # self.log_signal.emit("INFO", "Resolving configuration manifests...")
        # 2. Connection Simulation
        # self.log_signal.emit(
        #    "INFO", "Connected safely to remote downstream node endpoints.")
        # 3. Warning Simulation
        # self.log_signal.emit(
        #    "WARN", "Network jitter identified. Optimizing socket windows...")
        # 4. Active Data Streaming Simulation
        # self.log_signal.emit(
        #    "SUCCESS", "Pipe streaming operational. Downloading blocks: 24MB/s")
        # 5. Final Assembly Pipeline
        # self.log_signal.emit(
        #    "SUCCESS", "File asset compile complete. Stream terminating safely.")
        # self.finished_signal.emit()
        # endregion

        command = f"ffmpeg -i \"{self.infile}\" -c:a libmp3lame -q:a 8 \"{self.startDIR}\outaudio\{self.outfile}.mp3\""
        print(command)

        proc = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        limit = 100  # set limit so it doesnt get stuck
        while True or limit > 0:
            line = proc.stdout.readline().decode('utf-8')
            self.log_signal.emit("INFO", line)
            if not line:
                if limit <= 0:
                    break
                else:
                    limit -= 1
            limit -= 1
            poll = proc.poll()
            if poll is None:
                break
            time.sleep(0.1)
        self.log_signal.emit(
            "SUCCESS", f"File downloaded ({self.startDIR}\outaudio\{self.outfile}.mp3)")
        self.finished_signal.emit()


# --- Main User Interface Layer ---
class DownloadApp(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.downloader = DfourDownload(THIS_DIR, THIS_DIR+"\\inaudio")

    def inputURLChanged(self):
        if self.downloader.setURL(self.url_input.text()):
            print("Valid URL")
        else:
            print("Invalid URL")

    def init_ui(self):
        # Base Application Canvas Setup
        self.setWindowTitle("DFours Youtube to Mp3 Conversion tool")
        self.setFixedSize(540, 520)
        self.setObjectName("MainWindow")

        # Comprehensive CSS Stylesheet matching the modern web mockup spec
        self.setStyleSheet("""
            QWidget#MainWindow {
                background-color: #F3F4F6;
            }
            QFrame#CardFrame {
                background-color: #FFFFFF;
                border-radius: 16px;
            }
            QLabel#TitleLabel {
                color: #111827;
                font-size: 22px;
                font-weight: bold;
            }
            QLabel#DescLabel {
                color: #6B7280;
                font-size: 13px;
            }
            QLabel#InputLabel {
                color: #374151;
                font-size: 13px;
                font-weight: bold;
            }
            QLineEdit {
                border: 1px solid #D1D5DB;
                border-radius: 8px;
                padding: 10px 12px;
                font-size: 14px;
                background-color: #FFFFFF;
                color: #111827;
            }
            QLineEdit:focus {
                border: 2px solid #4F46E5;
            }
            QPushButton#DownloadBtn {
                background-color: #4F46E5;
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                font-size: 15px;
                font-weight: bold;
                padding: 12px;
            }
            QPushButton#DownloadBtn:hover {
                background-color: #4338CA;
            }
            QPushButton#DownloadBtn:disabled {
                background-color: #9CA3AF;
            }
            QLabel#LogTitle {
                color: #6B7280;
                font-size: 11px;
                font-weight: bold;
            }
            QTextEdit#ConsoleDisplay {
                background-color: #1E293B;
                border-radius: 8px;
                padding: 12px;
                color: #E2E8F0;
                font-size: 12px;
                border: none;
            }
        """)

        # Main Layout Structure
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Central Card Container (Mimics HTML component wrapping)
        card_frame = QFrame()
        card_frame.setObjectName("CardFrame")
        card_layout = QVBoxLayout(card_frame)
        card_layout.setContentsMargins(32, 32, 32, 32)
        card_layout.setSpacing(16)

        # Header Titles Area
        title = QLabel("Youtube to Mp3, By D4")
        title.setObjectName("TitleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel(
            "Enter the youtube link to start conversion.")
        subtitle.setObjectName("DescLabel")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)

        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(8)

        # Single Input Box Module
        input_label = QLabel("Enter Youtube Link")
        input_label.setObjectName("InputLabel")
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com")
        self.url_input.textChanged.connect(self.inputURLChanged)

        card_layout.addWidget(input_label)
        card_layout.addWidget(self.url_input)

        # Download CTA Button Action
        self.download_btn = QPushButton("📥  Convert Now")
        self.download_btn.setObjectName("DownloadBtn")
        self.download_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.download_btn.clicked.connect(self.start_download_pipeline)
        card_layout.addWidget(self.download_btn)
        card_layout.addSpacing(12)

        # Separator Line Rule
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFrameShadow(QFrame.Shadow.Sunken)
        divider.setStyleSheet(
            "background-color: #E5E7EB; max-height: 1px; border: none;")
        card_layout.addWidget(divider)

        # Activity Stream Terminal Controls Header
        log_header_layout = QHBoxLayout()
        log_title = QLabel("▼  PROGRESS LOGS")
        log_title.setObjectName("LogTitle")
        log_header_layout.addWidget(log_title)
        card_layout.addLayout(log_header_layout)

        # Monospace Text Box Engine Panel Simulation
        self.console = QTextEdit()
        self.console.setObjectName("ConsoleDisplay")
        self.console.setReadOnly(True)
        self.console.setFontFamily("Courier New")

        # Print initial system environment update message array line
        self.append_formatted_log(
            "INFO", "System idle. Awaiting Link")
        card_layout.addWidget(self.console)

        # Nest card onto desktop viewport container screen array target bounds
        main_layout.addWidget(card_frame)
        self.setLayout(main_layout)

    # --- HTML System Log Tokenizer formatter ---
    def append_formatted_log(self, log_type, message):
        timestamp = time.strftime("%H:%M:%S")

        # Map specific log categories to design-approved hex string code variants
        color_map = {
            "INFO": "#38BDF8",     # Light Blue
            "SUCCESS": "#34D399",  # Emerald Green
            "WARN": "#FBBF24",     # Amber Gold
            "ERROR": "#F87171"     # Crimson Red
        }
        color = color_map.get(log_type, "#E2E8F0")

        # Compile string payload containing explicit safe CSS span declarations
        log_html = f"""
            <div style='margin-bottom: 4px;'>
                <span style='color: #64748B;'>[{timestamp}]</span> 
                <span style='color: {color}; font-weight: bold;'>[{log_type}]</span> 
                <span style='color: #E2E8F0;'>{message}</span>
            </div>
        """
        self.console.append(log_html)

        # Forces viewport to auto scroll lock to recent bottom messages
        self.console.verticalScrollBar().setValue(
            self.console.verticalScrollBar().maximum())

    # --- Controller Signals Execution Pipeline ---
    def start_download_pipeline(self):
        # Button text update processing action block state
        self.download_btn.setEnabled(False)
        self.download_btn.setText("Processing Stream...")

        if self.downloader.downloadFile():
            print("downloaded")
        else:
            print("Failed")
            return

        infile = self.downloader.inputFile
        outfile = self.downloader.filename

        # Instantiate worker configuration threads
        self.worker = DownloadWorker(THIS_DIR, infile, outfile)
        self.worker.log_signal.connect(self.append_formatted_log)
        self.worker.finished_signal.connect(self.reset_ui_state)
        self.worker.start()

    def reset_ui_state(self):
        # Unlock click states targets once complete
        self.download_btn.setEnabled(True)
        self.download_btn.setText("📥  Download Now")


# Application Initialization Pipeline Entry Point
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DownloadApp()
    window.show()
    sys.exit(app.exec())
