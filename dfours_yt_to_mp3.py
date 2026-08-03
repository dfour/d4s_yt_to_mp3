# this app is my version of a youtube to mp3 converter
# since all web versions either dont work or require multiple clicks past adverts
#TODO : check for ffmpeg and deny conversion until its installed

# BUG: file downloaded but wasnt ready for ffmpeg conversion (add some check)
# BUG: ffmpeg doesnt post error code for missing file

# test url = https://www.youtube.com/watch?v=FrdJpBC2Vz0&list=RDHR1kDZ9h3gE&index=3
# tes url with invaliud char  https://www.youtube.com/watch?v=fRXeO5JpFxM&list=RDMEtdyn2QEzA&index=8

from PyQt6.QtGui import QAction, QCursor
from PyQt6.QtCore import Qt, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QMainWindow, QStatusBar, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QTextEdit, QFrame
)
import time
import sys
from pytubefix import YouTube
from pytubefix.cli import on_progress
import json
import os
import validators
import subprocess
import re
import ffmpeg_downloader as ffdl

THIS_DIR = os.path.dirname(os.path.realpath(__file__))
INFOLDER = os.path.join(THIS_DIR, "inaudio")
OUTFOLDER = os.path.join(THIS_DIR, "outaudio")
PREFS_FILE = "yttmp3.prefs"

class DfourDownload:
    """ Manages the download of files from youtube """

    def __init__(self, currentDir, dlFolder) -> None:
        self.cd = currentDir
        self.dlFolder = dlFolder
        self.url = ""
        self.isReady = False
        self.filename = "" # name no suffix
        self.inputFile = "" # name with suffix

    def setURL(self, strURL: str):
        if validators.url(strURL):
            self.url = strURL
            self.isReady = True
            return True
        else:
            print("Invalid URL")
            return False

    def parseFilename(self, inString: str) -> str:
        print(f"fixing filenames")
        outstring = re.sub(r'[^a-zA-Z0-9.\-_ \n]', '', inString)
        print(f"outstring[{outstring}]")
        return outstring

    def downloadFile(self):
        if self.isReady:
            # create youtube object for URL
            yt = YouTube(self.url, on_progress_callback=on_progress)
            self.filename = self.parseFilename(yt.title)

            # check if already exists
            inpath = os.path.join(self.dlFolder, self.filename)
            if os.path.isfile(inpath):
                print("already exists")
                self.inputFile = inpath
                return True

            # doesnt exist so get stream
            audioStream = yt.streams.get_audio_only()
            if audioStream:
                audioStream.download(
                    output_path=f"{self.dlFolder}", filename=self.filename+".m4a", skip_existing=True)
                self.inputFile = self.dlFolder+"\\"+self.filename+".m4a"
                return True
            else:
                print("unable to get audio stream")
        else:
            print("unable to download file. possible invalid URL.")
            return False

class FFMPEGInstaller(QThread):
    """Thread for downloading and installing FFMPEG"""
    log_signal = pyqtSignal(str, str)  # Emits (Log Type, Message String)
    finished_signal = pyqtSignal()     # Tells UI when processing ends
    error_signal = pyqtSignal(str) # signals a failure of some kind with error code

    def __init__(self, upgrade=True):
        super(QThread, self).__init__()
        self.upgrade = upgrade

    def run(self):
        command = "python -m ffmpeg_downloader install --add-path"
        if self.upgrade:
            command = "python -m ffmpeg_downloader install --upgrade"
        proc = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.log_signal.emit("INFO", "Downloading Required conversion files (FFMPEG)")
        while proc.poll() is None:
            line = proc.stdout.readline()
            if len(line) > 1:
                self.log_signal.emit("INFO", line)
        poll = proc.poll()
        if poll == 0:
            self.log_signal.emit("SUCCESS", "FFMPEG installed")
            self.finished_signal.emit()
        elif poll > 0:
            self.log_signal.emit("ERROR", f"Unable to Install FFMPEG errorcode {poll}")
            self.finished_signal.emit()
            

        print('Not sleeping any longer.  Exited with returncode %d' % proc.returncode)

class ConvertWorker(QThread):
    log_signal = pyqtSignal(str, str)  # Emits (Log Type, Message String)
    finished_signal = pyqtSignal()     # Tells UI when processing ends
    error_signal = pyqtSignal(str) # signals a failure of some kind with error code

    def __init__(self, startDIR: str, infile: str, outfile: str) -> None:
        super(QThread, self).__init__()
        self.startDIR = startDIR
        self.infile = infile
        self.outfile = outfile

    def run(self):
        # add -y flag to stop ffmpeg hangining waiting for answers
        command = f"ffmpeg -hide_banner -loglevel warning -y -i \"{self.infile}\" -c:a libmp3lame -q:a 8 \"{self.outfile}.mp3\""
        print(command)
        proc = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        limit = 100  # set limit so it doesnt get stuck
        while True or limit > 0:
            assert proc.stdout is not None
            line = proc.stdout.readline()

            if len(line) > 1:
                self.log_signal.emit("INFO", line)
            
            if not line:
                if limit <= 0:
                    print("limit of 1000 reached")
                    break
                else:
                    limit -= 1  
            limit -= 1
            poll = proc.poll()
            if poll == 0:
                break
            elif poll == 1:
                self.log_signal.emit("ERROR", "Unable to convert File")
                self.finished_signal.emit()
                break
            time.sleep(0.01)  # do I even need this now?!?!?
        self.log_signal.emit(
            "SUCCESS", f"File downloaded ({self.outfile}.mp3)")
        self.finished_signal.emit()


# --- Main User Interface Layer ---
class DownloadWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.createInOutFolder()
        self.downloader = DfourDownload(
            THIS_DIR, os.path.join(THIS_DIR, INFOLDER))
        # prefs
        self.desiredOutFolder = OUTFOLDER
        self.del_m4a_after_use = False
        self.convert_to_mp3 = True

        if self.checkForFFmpeg() == False:
            self.downloadFFMPEG()

    def checkForFFmpeg(self):
        self.append_formatted_log("INFO", "Checking for FFMPEG")
        if ffdl.installed() == False:
            return False
        return True

    def downloadFFMPEG(self):
        self.append_formatted_log("INFO", "Initial setup: Downloading FFMPEG")
        self.ffmpegworker = FFMPEGInstaller(upgrade=False)
        self.ffmpegworker.log_signal.connect(self.append_formatted_log)
        self.ffmpegworker.error_signal.connect(self.error_to_log)
        self.ffmpegworker.finished_signal.connect(self.reset_ui_state)
        self.ffmpegworker.start()

    def createInOutFolder(self):
        if os.path.isdir(INFOLDER) == False:
            os.makedirs(INFOLDER)
        if os.path.isdir(OUTFOLDER) == False:
            os.makedirs(OUTFOLDER)

    def inputURLChanged(self):
        if self.downloader.setURL(self.url_input.text()):
            self.append_formatted_log("INFO", "Valid URL")
        elif len(self.url_input.text()) > 0:
            self.append_formatted_log("WARN", "Invalid URL")
            #print("Invalid URL")

    def init_ui(self):
        # Base Application Canvas Setup
        self.setWindowTitle("DFour's Youtube to Mp3 Conversion tool")
        self.setFixedSize(600, 700)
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
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=fRXeO5JpFxM")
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
        log_title = QLabel("▼  OUTPUT")
        log_title.setObjectName("LogTitle")
        log_header_layout.addWidget(log_title)
        card_layout.addLayout(log_header_layout)

        # Monospace Text Box Engine Panel Simulation
        self.console = QTextEdit()
        self.console.setObjectName("ConsoleDisplay")
        self.console.setReadOnly(True)
        self.console.setFontFamily("Courier New")

        # Print initial system environment update message array line
        self.append_formatted_log("INFO", "System idle. Awaiting Link")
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
        sb = self.console.verticalScrollBar()
        sb.setValue(sb.maximum())

    def error_to_log(self, errorString):
        self.append_formatted_log("ERROR", errorString)

    def lockDownload(self,lockState:bool,lockText:str="Processing...",ulockText:str="📥  Download Now"):
        if lockState:
            self.download_btn.setEnabled(False)
            self.download_btn.setText(lockText)
        else:
            self.download_btn.setEnabled(True)
            self.download_btn.setText(ulockText)

        # --- Controller Signals Execution Pipeline ---
    def start_download_pipeline(self):
        # Button text update processing action block state
        self.lockDownload(True)

        if self.downloader.downloadFile():
            print("downloaded")
        else:
            print("Failed")
            return

        infile = self.downloader.inputFile
        outfile = os.path.join(self.desiredOutFolder,self.downloader.filename)

        if self.convert_to_mp3:
            self.worker = ConvertWorker(THIS_DIR, infile, outfile)
            self.worker.log_signal.connect(self.append_formatted_log)
            self.worker.error_signal.connect(self.error_to_log)
            self.worker.finished_signal.connect(self.reset_ui_state)
            self.worker.start()
        else:
            os.rename(infile, outfile)
            self.append_formatted_log("SUCCESS", f"File downloaded ({outfile})")


    def reset_ui_state(self):
        self.lockDownload(False)
        self.url_input.setText("")


class MainWindow(QMainWindow):
    """The main pyqt window responsible for displaying the application"""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("yttmp3d4")
        self.dlw = DownloadWidget()
        self.setCentralWidget(self.dlw)

        button_setdlf = QAction("&Dl Folder", self)
        button_setdlf.setStatusTip("Set Download Folder")
        button_setdlf.triggered.connect(self.open_dialog)

        button_quit = QAction("&Quit", self)
        button_quit.setStatusTip("Quit Application")
        button_quit.triggered.connect(self.quit)

        button_ffmpegu = QAction("&Upgrade FFMPEG",self)
        button_ffmpegu.setStatusTip("Upgrade your FFMPEG version")
        button_ffmpegu.triggered.connect(self.dlw.downloadFFMPEG)


        menu = self.menuBar()
        file_menu = menu.addMenu("&File")
        file_menu.addAction(button_ffmpegu)
        file_menu.addAction(button_quit)

        self.button_m4a = QAction(".M&4a",self)
        self.button_m4a.setStatusTip("Save audio as .m4a")
        self.button_m4a.setCheckable(True)
        self.button_m4a.setChecked(False)
        self.button_m4a.triggered.connect(self.togglem4a)

        self.button_mp3 = QAction(".mp&3",self)
        self.button_mp3.setStatusTip("Save audio as .m4a")
        self.button_mp3.setCheckable(True)
        self.button_mp3.setChecked(True)
        self.button_mp3.triggered.connect(self.togglemp3)

        options_menu = menu.addMenu("&Options")
        options_menu.addAction(button_setdlf)
        options_menu.addSection("Download Type")
        options_menu.addSeparator()
        options_menu.addAction(self.button_m4a)
        options_menu.addAction(self.button_mp3)

        self.setStatusBar(QStatusBar(self))
        self.readPrefsFile()

    def togglemp3(self):
        self.button_m4a.setChecked(False)
        self.button_mp3.setChecked(True)
        self.dlw.convert_to_mp3 = True
        self.updatePrefsFile("mime","mp3")

    def togglem4a(self):
        self.button_m4a.setChecked(True)
        self.button_mp3.setChecked(False)
        self.dlw.convert_to_mp3 = False
        self.updatePrefsFile("mime","m4a")

    def quit(self):
        app.exit()

    def updatePrefsFile(self, key: str, val: str):
        """Save a preferrence value with a key"""
        data = {}
        fp = os.path.join(THIS_DIR, PREFS_FILE)
        if os.path.exists(fp) and os.path.getsize(fp) > 0:
            with open(fp, "r", encoding="utf-8") as file:
                data = json.load(file)

        data[key] = val

        with open(fp, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

    def readPrefsFile(self):
        """Read prefs fiel and assign to system flags"""
        fp = os.path.join(THIS_DIR, PREFS_FILE)
        if os.path.exists(fp) and os.path.getsize(fp) > 0:
            with open(fp, "r", encoding="utf-8") as file:
                data = json.load(file)
            # set preferred download folder
            if "dlfolder" in data:
                self.dlw.desiredOutFolder = data['dlfolder']
                self.dlw.append_formatted_log(
                    "INFO", "Preference loaded (output folder)")
                self.dlw.append_formatted_log(
                    "INFO", "-> "+self.dlw.desiredOutFolder)
            if "mime" in data:
                if data['mime'] == "mp3":
                    self.dlw.convert_to_mp3 = True
                    self.togglemp3()
                    self.dlw.append_formatted_log("INFO", "Preference loaded (output type[mp3])")
                if data['mime'] == "m4a":
                    self.dlw.convert_to_mp3 = False
                    self.togglem4a()
                    self.dlw.append_formatted_log("INFO", "Preference loaded (output type[m4a])")

    # for selecting output folder
    @pyqtSlot()
    def open_dialog(self):
        fname = QFileDialog.getExistingDirectory(
            self,
            "Select Download Folder",
            "",
        )
        self.dlw.desiredOutFolder = fname
        self.dlw.append_formatted_log("INFO", "New Download folder set")
        self.updatePrefsFile("dlfolder", fname)
        self.dlw.append_formatted_log("INFO", "Preferences Saved.")


# Application Initialization Pipeline Entry Point
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
