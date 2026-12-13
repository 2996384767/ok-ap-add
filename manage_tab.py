"""Read-only management tab for the ok-ap manage toolkit."""

import os

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit, QVBoxLayout

from ok.ui.qt.kit.buttons import Button
from ok.ui.qt.kit.labels import Label
from ok.ui.qt.widget.CustomTab import CustomTab

LOG_PATH = r"D:\ok-ap\daily_chain.log"
MANAGE_DIR = r"D:\ok-ap\_manage"


class ManageTab(CustomTab):
    name = "ok-ap 管理"
    icon = "grid"
    add_after_default_tabs = False

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.addWidget(Label("ok-ap 管理", "subtitle"))
        layout.addWidget(Label(
            "管理包：D:\\ok-ap\\_manage；串行任务：每日串行（内置，同一进程执行日常/巡游/路线/磨坊/订单）。",
            "secondary", word_wrap=True))
        layout.addWidget(Label(
            "本页只读展示 daily_chain.log；运行串行任务请到「任务 → 每日串行」或计划任务。",
            "secondary", word_wrap=True))
        row = QHBoxLayout()
        refresh = Button("刷新")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        log_button = Button("打开日志")
        log_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(LOG_PATH)))
        row.addWidget(log_button)
        folder_button = Button("打开管理目录")
        folder_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(MANAGE_DIR)))
        row.addWidget(folder_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        layout.addWidget(self.log)
        self.addLayout(layout)
        self.refresh()

    def refresh(self):
        try:
            if os.path.exists(LOG_PATH):
                with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as handle:
                    lines = handle.readlines()[-200:]
                self.log.setPlainText("".join(lines))
            else:
                self.log.setPlainText("日志不存在：" + LOG_PATH)
        except Exception as exc:
            self.log.setPlainText(f"读取失败：{exc}")
