# -*- coding: utf-8 -*-
"""每日一句 · Windows 桌面悬浮工具 —— 程序入口与总控。"""
from __future__ import unicode_literals

import copy
import os
import sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from PyQt5.QtCore import (
    QObject,
    QTime,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt5.QtGui import QFont, QIcon, QPainter, QPixmap, QColor
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)

import config
import content
import platform_utils
from floating_widget import FloatingQuote
from settings_dialog import SettingsDialog
from watcher import FileMonitor


class AppController(QObject):
    """总控对象。parsed 信号用于把后台线程解析结果投递回 GUI 线程。"""

    parsed = pyqtSignal(list, str, int)

    def __init__(self, app, cfg):
        super(AppController, self).__init__()
        self.app = app
        self.cfg = cfg
        self.history = deque(config.load_history(), maxlen=config.HISTORY_LIMIT)
        self.quotes = []
        self.file_missing = False
        self._load_token = 0
        self._settings_dialog = None
        self._mutex = None
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.parsed.connect(self._on_parsed)

        self.widget = FloatingQuote(self.cfg)
        self.widget.geometryChanged.connect(self._on_geometry_changed)
        self.widget.update_visibility(animate=False)

        self.monitor = FileMonitor(self)
        self.monitor.changed.connect(self._on_file_changed)
        self.monitor.missing.connect(self._on_file_missing)
        self.monitor.restored.connect(self._on_file_restored)

        self.tray = QSystemTrayIcon(self._make_icon(False), self)
        self.tray.activated.connect(self._on_tray_activated)
        self._setup_tray()
        self.tray.show()

        self.foreground_timer = QTimer(self)
        self.foreground_timer.setInterval(500)
        self.foreground_timer.timeout.connect(self._poll_foreground)
        self.foreground_timer.start()

        self.dnd_timer = QTimer(self)
        self.dnd_timer.setInterval(30000)
        self.dnd_timer.timeout.connect(self._poll_dnd)
        self.dnd_timer.start()

        path = self.cfg.get("quote_file", "")
        self.monitor.set_path(path)
        if path and os.path.isfile(path):
            self._load_quotes()
        else:
            self._mark_file_missing()

        self._poll_foreground()
        self._poll_dnd()

    # ------------------------------------------------------------------ 托盘
    def _make_icon(self, warning):
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(37, 43, 60))
        painter.drawRoundedRect(3, 3, 58, 58, 14, 14)
        painter.setPen(QColor(255, 255, 255))
        font = QFont("Microsoft YaHei", 34, QFont.Bold)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "“")
        if warning:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(230, 70, 70))
            painter.drawEllipse(42, 42, 20, 20)
            painter.setPen(QColor(255, 255, 255))
            font = QFont("Microsoft YaHei", 15, QFont.Bold)
            painter.setFont(font)
            painter.drawText(pixmap.rect().adjusted(42, 42, -2, -2), Qt.AlignCenter, "!")
        painter.end()
        return QIcon(pixmap)

    def _setup_tray(self):
        menu = QMenu()
        self.action_toggle = menu.addAction("显示 / 隐藏")
        self.action_toggle.triggered.connect(self.toggle_visible)
        self.action_next = menu.addAction("换一句")
        self.action_next.triggered.connect(self.next_quote)
        self.action_open_file = menu.addAction("打开语录文件")
        self.action_open_file.triggered.connect(self.open_quote_file)
        self.action_settings = menu.addAction("设置...")
        self.action_settings.triggered.connect(self.open_settings)
        menu.addSeparator()
        action_quit = menu.addAction("退出")
        action_quit.triggered.connect(self.quit)
        self.tray.setContextMenu(menu)

    def _update_tray(self):
        if self.file_missing:
            self.tray.setIcon(self._make_icon(True))
            self.tray.setToolTip("每日一句 - 语录文件走丢了，请重新设置~")
        else:
            self.tray.setIcon(self._make_icon(False))
            self.tray.setToolTip("每日一句 - %s" % os.path.basename(self.cfg.get("quote_file", "")))

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.DoubleClick, QSystemTrayIcon.Trigger):
            self.toggle_visible()

    # ------------------------------------------------------------------ 内容
    def _mark_file_missing(self):
        self.file_missing = True
        self.widget.set_quote(config.FALLBACK_TEXT)
        self._update_tray()

    def _load_quotes(self):
        path = self.cfg.get("quote_file", "")
        if not path or not os.path.isfile(path):
            self._mark_file_missing()
            return
        self._load_token += 1
        token = self._load_token
        filter_headings = bool(self.cfg.get("filter_headings", True))
        table_first_column = bool(self.cfg.get("table_first_column", False))

        def finished(future, tok=token):
            quotes, error = [], ""
            try:
                quotes = future.result()
            except content.ParseError as exc:
                error = str(exc)
            except Exception as exc:
                error = "文档解析失败，请检查文件是否损坏或加密：%s" % exc
            # 在 GUI 线程通过信号接收结果。
            self.parsed.emit(quotes, error, tok)

        self.executor.submit(
            content.parse_file, path, filter_headings, table_first_column
        ).add_done_callback(finished)

    def _on_parsed(self, quotes, error, token):
        if token != self._load_token:
            return
        if error:
            QMessageBox.warning(
                None,
                "每日一句",
                error if "文档解析失败" in error else "文档解析失败，请检查文件是否损坏或加密\n\n%s" % error,
            )
            if not self.quotes:
                self.widget.set_quote(config.FALLBACK_TEXT)
            else:
                # 回退到上一次成功加载的语录库。
                self.next_quote()
            return
        self.quotes = quotes
        self.file_missing = False
        self._update_tray()
        self.next_quote()

    def next_quote(self):
        from content import pick_random
        if self.file_missing or not self.quotes:
            self.widget.set_quote(config.FALLBACK_TEXT)
            return
        quote = pick_random(self.quotes, self.history)
        if quote is None:
            return
        self.history.append(quote)
        config.save_history(self.history)
        self.widget.set_quote(quote)

    def _on_file_changed(self):
        self._load_quotes()
        self.tray.showMessage("每日一句", "语录文件已更新，正在重新解析...", QSystemTrayIcon.Information, 1500)

    def _on_file_missing(self):
        self._mark_file_missing()

    def _on_file_restored(self):
        self.file_missing = False
        self._update_tray()
        self._load_quotes()

    def open_quote_file(self):
        path = self.cfg.get("quote_file", "")
        if path and os.path.isfile(path):
            try:
                os.startfile(path)
            except Exception as exc:
                QMessageBox.warning(None, "每日一句", "无法打开文件：%s" % exc)
        else:
            QMessageBox.information(None, "每日一句", "语录文件不存在，请在设置中重新选择。")

    def toggle_visible(self):
        current = bool(self.cfg.get("show", True))
        self.cfg["show"] = not current
        self.widget.set_show_enabled(self.cfg["show"])
        config.save_config(self.cfg)

    # -------------------------------------------------------------- 智能隐藏
    def _poll_foreground(self):
        if not self.cfg.get("hide_on_fullscreen", True):
            self.widget.set_scene_hidden(False)
            return
        info = platform_utils.get_foreground_info()
        hidden = False
        exe = (info.exe or "").lower()
        title = (info.title or "").lower()
        is_ppt = exe in ("powerpnt.exe", "wpp.exe", "wps.exe") and (
            "slide show" in title
            or "幻灯片放映" in title
            or "放映" in title and "幻灯片" in title
        )
        left, top, right, bottom = info.rect
        fullscreen = False
        if right > left and bottom > top:
            rect_width, rect_height = right - left, bottom - top
            for screen in QApplication.screens():
                area = screen.geometry()
                if (
                    rect_width >= area.width() * 0.95
                    and rect_height >= area.height() * 0.95
                    and left <= area.left() + 5
                    and top <= area.top() + 5
                ):
                    fullscreen = True
                    break
        hidden = bool(is_ppt or fullscreen)
        self.widget.set_scene_hidden(hidden)

    def _poll_dnd(self):
        if not self.cfg.get("dnd_enabled", False):
            self.widget.set_dnd_hidden(False)
            return
        try:
            start = QTime.fromString(self.cfg.get("dnd_start", "23:00"), "HH:mm")
            end = QTime.fromString(self.cfg.get("dnd_end", "08:00"), "HH:mm")
            now = QTime.currentTime()
            if start <= end:
                hidden = start <= now <= end
            else:
                hidden = now >= start or now <= end
        except Exception:
            hidden = False
        self.widget.set_dnd_hidden(hidden)

    # ------------------------------------------------------------------ 设置
    def open_settings(self):
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return
        original = copy.deepcopy(self.cfg)
        dialog = SettingsDialog(self.cfg, None if self.widget.isHidden() else self.widget)
        dialog.previewChanged.connect(self._apply_preview)
        dialog.reloadRequested.connect(self._load_quotes)
        dialog.resetPositionRequested.connect(self.reset_position)
        dialog.clearHistoryRequested.connect(self._clear_history)
        self._settings_dialog = dialog
        if dialog.exec_() == SettingsDialog.Accepted:
            self.cfg = dialog.get_values()
            self._apply_all(self.cfg)
            ok, err = platform_utils.set_autostart(bool(self.cfg.get("autostart", True)))
            if not ok:
                QMessageBox.warning(None, "每日一句", "设置开机自启失败：%s" % err)
            self.cfg["autostart"] = bool(ok or platform_utils.is_autostart_enabled()) and bool(self.cfg.get("autostart", True))
            config.save_config(self.cfg)
        else:
            final_values = dialog.get_values()
            path_changed = original.get("quote_file") != final_values.get("quote_file")
            self.cfg = original
            self._apply_all(self.cfg)
            if path_changed:
                old_path = original.get("quote_file", "")
                if old_path and os.path.isfile(old_path):
                    self._load_quotes()
                else:
                    self._mark_file_missing()
        self._settings_dialog = None

    def _apply_preview(self, values):
        old_path = self.cfg.get("quote_file", "")
        self.cfg = copy.deepcopy(values)
        self.widget.apply_config(self.cfg)
        self.widget.update_visibility(animate=False)
        new_path = self.cfg.get("quote_file", "")
        if new_path != old_path and new_path and os.path.isfile(new_path):
            self.monitor.set_path(new_path)
            self._load_quotes()

    def _apply_all(self, cfg):
        self.widget.apply_config(cfg)
        self.widget.update_visibility(animate=False)
        path = cfg.get("quote_file", "")
        if path != self.monitor._path:
            self.monitor.set_path(path)
        self._poll_foreground()
        self._poll_dnd()

    def reset_position(self):
        self.widget.restore_geometry({"geometry": {}})
        self.cfg["geometry"] = self.widget.current_geometry()
        config.save_config(self.cfg)

    def _clear_history(self):
        self.history.clear()
        config.save_history(self.history)

    def _on_geometry_changed(self, geometry):
        self.cfg["geometry"] = geometry
        config.save_config(self.cfg)

    def quit(self):
        self.monitor.stop()
        self.executor.shutdown(wait=False)
        config.save_config(self.cfg)
        config.save_history(self.history)
        self.tray.hide()
        self.app.quit()


def _acquire_single_instance():
    """防止重复启动；返回 mutex 引用或 None。"""
    try:
        import win32api
        import win32con
        import win32event
        mutex = win32event.CreateMutex(None, False, "Local\\WindDailyQuote_SingleInstance")
        if win32api.GetLastError() == win32con.ERROR_ALREADY_EXISTS:
            return None
        return mutex
    except Exception:
        return "unavailable"


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("WindDailyQuote")

    mutex = _acquire_single_instance()
    if mutex is None:
        QMessageBox.information(None, "每日一句", "程序已经在运行了。")
        return 1

    cfg = config.load_config()
    # 开机自启默认开启，并在每次启动时与配置保持同步。
    ok, _err = platform_utils.set_autostart(bool(cfg.get("autostart", True)))
    if not ok:
        cfg["autostart"] = False
    config.save_config(cfg)

    controller = AppController(app, cfg)
    app._controller = controller  # 保持引用
    app._mutex = mutex
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
