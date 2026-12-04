"""
gui.py 主界面
负责图形化控件处理

"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QDesktopWidget,
)

from config import *


"""导航栏内容"""
NAV_ITEMS = ["主页", "配置", "设置", "更新"]


def _parse_version(version):
    """把 1.0.0 这样的版本号转成数字列表，方便比较大小"""
    parts = []
    for item in str(version).strip().lstrip("vV").split("."):
        try:
            parts.append(int(item))
        except ValueError:
            parts.append(0)
    return parts


def _is_newer(latest, current):
    """最新版是否比当前版新"""
    a, b = _parse_version(latest), _parse_version(current)
    n = max(len(a), len(b))
    a += [0] * (n - len(a))
    b += [0] * (n - len(b))
    return a > b


def _mirror_urls(url):
    """更新地址的备用地址：如果主地址是 raw.githubusercontent.com，
    再试 jsDelivr 的镜像，国内一般能打开"""
    urls = [url]
    try:
        parts = urllib.parse.urlparse(url)
        if parts.netloc == "raw.githubusercontent.com":
            _, owner, repo, branch, *path = parts.path.split("/")
            mirror = (f"https://cdn.jsdelivr.net/gh/{owner}/{repo}"
                      f"@{branch}/{'/'.join(path)}")
            urls.append(mirror)
    except Exception:
        pass
    return urls


def _download_mirror_urls(url):
    """下载地址的备用地址：主地址失败时再试镜像站"""
    urls = [url]
    if url.startswith("https://github.com/"):
        urls.append("https://mirror.ghproxy.com/" + url)
    return urls


"""检查更新的后台线程：联网取更新地址的 JSON，不卡界面"""
class UpdateCheckWorker(QThread):
    result = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.used_url = url

    def run(self):
        last_error = ""
        for url in _mirror_urls(self.url):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": f"Mange/{VERSION}"}
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self.used_url = url
                self.result.emit(data)
                return
            except Exception as e:
                last_error = str(e)
        self.error.emit(last_error)


"""下载更新的后台线程：带进度"""
class UpdateDownloadWorker(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.used_url = url

    def run(self):
        try:
            name = os.path.basename(urllib.parse.urlparse(self.url).path)
            if not name:
                name = "mange-update"
            path = os.path.join(os.getcwd(), name)

            def _hook(block_num, block_size, total_size):
                if total_size > 0:
                    self.progress.emit(int(block_num * block_size * 100 / total_size))

            last_error = ""
            for url in _download_mirror_urls(self.url):
                try:
                    urllib.request.urlretrieve(url, path, reporthook=_hook)
                    self.used_url = url
                    self.progress.emit(100)
                    self.finished.emit(path)
                    return
                except Exception as e:
                    last_error = str(e)
            self.error.emit(last_error)
        except Exception as e:
            self.error.emit(str(e))


"""主界面"""
class MainGui(QMainWindow):
    def __init__(self):
        super().__init__()
        self._set_windows_config()
        self._control_windows()
        self._layout_windows()
        self.log("程序启动")
        self.log(f"窗口：{GUI_TITLE} {GUI_SIZE[0]}x{GUI_SIZE[1]}，居中显示")
        self.log("导航栏已创建：" + "、".join(NAV_ITEMS))
        self.log("页面已创建：" + "、".join(NAV_ITEMS))
        if UPDATE_URL:
            self.log(f"更新地址：{UPDATE_URL}")
        else:
            self.log("更新地址未配置，请在 config.py 中填写 UPDATE_URL")
        self.show_page("主页")

    # 界面配置
    def _set_windows_config(self):
        self.setFixedSize(*GUI_SIZE)
        self.setWindowTitle(GUI_TITLE)

        if GUI_CENTER:
            screen = QDesktopWidget().availableGeometry().center()
            win_w, win_h = GUI_SIZE
            pos_x = screen.x() - win_w // 2
            pos_y = screen.y() - win_h // 2
            self.move(pos_x, pos_y)

    # 界面控件
    def _control_windows(self):
        # 左侧导航栏
        self.nav_frame = QFrame(self)
        self.nav_frame.setFixedWidth(180)
        self.nav_frame.setStyleSheet("QFrame { background: #f0f0f0; }")

        self.nav_buttons = {}
        nav_layout = QVBoxLayout(self.nav_frame)
        nav_layout.setContentsMargins(12, 12, 12, 12)
        nav_layout.setSpacing(8)
        for name in NAV_ITEMS:
            btn = QPushButton(name, self.nav_frame)
            btn.setCheckable(True)
            btn.setMinimumHeight(40)
            btn.setStyleSheet(
                "QPushButton { text-align: center; border: none; "
                "background: transparent; font-size: 14px; }"
                "QPushButton:checked { background: #ffffff; "
                "border-radius: 6px; font-weight: bold; }"
            )
            btn.clicked.connect(lambda _checked, n=name: self.show_page(n))
            nav_layout.addWidget(btn)
            self.nav_buttons[name] = btn
        nav_layout.addStretch(1)

        # 右侧内容区，每个导航项对应一页
        self.stack = QStackedWidget(self)
        self.pages = {}
        self.latest_info = None
        for name in NAV_ITEMS:
            page = QWidget()
            if name == "更新":
                self._build_update_page(page)
            else:
                page_layout = QVBoxLayout(page)
                title = QLabel(name, page)
                title.setAlignment(Qt.AlignCenter)
                title.setStyleSheet("font-size: 24px; font-weight: bold;")
                hint = QLabel(f"这里是{name}页面", page)
                hint.setAlignment(Qt.AlignCenter)
                page_layout.addStretch(1)
                page_layout.addWidget(title)
                page_layout.addWidget(hint)
                page_layout.addStretch(1)
            self.stack.addWidget(page)
            self.pages[name] = page

        # 底部日志框
        self.log_frame = QFrame(self)
        log_layout = QVBoxLayout(self.log_frame)
        log_layout.setContentsMargins(8, 4, 8, 8)
        log_layout.setSpacing(4)

        log_header = QHBoxLayout()
        log_title = QLabel("日志", self.log_frame)
        log_title.setStyleSheet("font-weight: bold;")
        clear_btn = QPushButton("清空", self.log_frame)
        clear_btn.clicked.connect(self._clear_log)
        log_header.addWidget(log_title)
        log_header.addStretch(1)
        log_header.addWidget(clear_btn)

        self.log_box = QTextEdit(self.log_frame)
        self.log_box.setReadOnly(True)
        self.log_box.setFixedHeight(110)

        log_layout.addLayout(log_header)
        log_layout.addWidget(self.log_box)

    # 界面布局
    def _layout_windows(self):
        central = QWidget(self)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(0)
        top_layout.addWidget(self.nav_frame)
        top_layout.addWidget(self.stack, 1)

        main_layout.addLayout(top_layout, 1)
        main_layout.addWidget(self.log_frame)
        self.setCentralWidget(central)

    # 写日志：带时间，自动滚到底部
    def log(self, message):
        if not hasattr(self, "log_box"):
            return
        now = datetime.now().strftime("%H:%M:%S")
        self.log_box.append(f"[{now}] {message}")
        bar = self.log_box.verticalScrollBar()
        bar.setValue(bar.maximum())

    # 清空日志
    def _clear_log(self):
        self.log_box.clear()
        self.log("日志已清空")

    # 更新页的内容
    def _build_update_page(self, page):
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(12)

        title = QLabel("更新", page)
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        layout.addWidget(QLabel(f"当前版本：v{VERSION}", page))
        layout.addWidget(QLabel(
            f"更新地址：{UPDATE_URL if UPDATE_URL else '未配置'}", page))

        self.check_btn = QPushButton("检查更新", page)
        self.check_btn.setMinimumHeight(36)
        self.check_btn.clicked.connect(self.check_update)
        layout.addWidget(self.check_btn)

        self.update_status_label = QLabel("", page)
        self.update_status_label.setWordWrap(True)
        layout.addWidget(self.update_status_label)

        self.update_notes_label = QLabel("", page)
        self.update_notes_label.setWordWrap(True)
        layout.addWidget(self.update_notes_label)

        self.update_progress = QProgressBar(page)
        self.update_progress.setRange(0, 100)
        self.update_progress.setValue(0)
        self.update_progress.setVisible(False)
        layout.addWidget(self.update_progress)

        self.download_btn = QPushButton("下载更新", page)
        self.download_btn.setMinimumHeight(36)
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self.download_update)
        layout.addWidget(self.download_btn)

        layout.addStretch(1)

    # 点“检查更新”：先看有没有配地址，再后台联网查
    def check_update(self):
        if not UPDATE_URL:
            msg = "未配置更新地址，请在 config.py 中填写 UPDATE_URL"
            self.update_status_label.setText(msg)
            self.log(msg)
            return
        self.log(f"开始检查更新：{UPDATE_URL}")
        self.update_status_label.setText("正在检查更新…")
        self.update_notes_label.setText("")
        self.download_btn.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.check_worker = UpdateCheckWorker(UPDATE_URL)
        self.check_worker.result.connect(self._on_check_result)
        self.check_worker.error.connect(self._on_check_error)
        self.check_worker.start()

    # 检查到结果：比对版本号
    def _on_check_result(self, data):
        self.check_btn.setEnabled(True)
        if getattr(self.check_worker, "used_url", UPDATE_URL) != UPDATE_URL:
            self.log(f"主更新地址打不开，已改用备用地址：{self.check_worker.used_url}")
        latest = str(data.get("version", "")).strip()
        if not latest:
            msg = "更新地址返回的数据里没有 version 字段"
            self.update_status_label.setText(msg)
            self.log(msg)
            return
        if _is_newer(latest, VERSION):
            self.latest_info = data
            notes = data.get("notes", "")
            self.update_status_label.setText(
                f"发现新版本：v{latest}（当前 v{VERSION}）")
            self.update_notes_label.setText(notes)
            self.download_btn.setEnabled(True)
            self.log(f"发现新版本 v{latest}")
        else:
            self.latest_info = None
            self.update_status_label.setText(f"已经是最新版本（v{VERSION}）")
            self.log("已是最新版本，无需更新")

    # 检查出错：比如没网、地址打不开
    def _on_check_error(self, error):
        self.check_btn.setEnabled(True)
        msg = f"检查更新失败：{error}"
        self.update_status_label.setText(msg)
        self.log(msg)

    # 点“下载更新”：后台下载，进度条显示进度
    def download_update(self):
        if not self.latest_info:
            return
        url = self.latest_info.get("download_url") or self.latest_info.get("url")
        if not url:
            msg = "新版本没有提供下载地址"
            self.update_status_label.setText(msg)
            self.log(msg)
            return
        self.log(f"开始下载更新：{url}")
        self.update_status_label.setText("正在下载更新…")
        self.download_btn.setEnabled(False)
        self.update_progress.setValue(0)
        self.update_progress.setVisible(True)
        self.download_worker = UpdateDownloadWorker(url)
        self.download_worker.progress.connect(self.update_progress.setValue)
        self.download_worker.finished.connect(self._on_download_finished)
        self.download_worker.error.connect(self._on_download_error)
        self.download_worker.start()

    # 下载完成
    def _on_download_finished(self, path):
        self.update_progress.setVisible(False)
        if getattr(self.download_worker, "used_url", "") and \
                self.download_worker.used_url != self.latest_info.get("download_url"):
            self.log(f"主下载地址打不开，已改用备用地址下载")
        msg = f"下载完成：{path}"
        self.update_status_label.setText(msg + "，请关闭程序后手动替换运行")
        self.log(msg)

    # 下载出错
    def _on_download_error(self, error):
        self.update_progress.setVisible(False)
        self.download_btn.setEnabled(True)
        msg = f"下载失败：{error}"
        self.update_status_label.setText(msg)
        self.log(msg)

    # 切换页面
    def show_page(self, name):
        self.stack.setCurrentWidget(self.pages[name])
        for item, btn in self.nav_buttons.items():
            btn.setChecked(item == name)
        self.log(f"切换到{name}页面")


if __name__ == "__main__":
    # print(int(GUI_SIZE[1]/2))
    app = QApplication(sys.argv)
    window = MainGui()
    window.show()
    sys.exit(app.exec_())
