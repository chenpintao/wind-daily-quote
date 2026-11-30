# -*- coding: utf-8 -*-
"""语录文件变动监听：内容变更 / 被删除 / 恢复。

QFileSystemWatcher 负责即时通知，另加低频轮询兜底（兼容 Word/WPS 的
"另存为临时文件再替换" 行为以及网络/同步盘上的漏报）。
"""
from __future__ import unicode_literals

import os

from PyQt5.QtCore import QFileSystemWatcher, QObject, QTimer, pyqtSignal


class FileMonitor(QObject):
    changed = pyqtSignal()
    missing = pyqtSignal()
    restored = pyqtSignal()

    def __init__(self, parent=None):
        super(FileMonitor, self).__init__(parent)
        self._path = ""
        self._known_exists = False
        self._known_sig = None
        self._watcher = QFileSystemWatcher(self)
        self._watcher.fileChanged.connect(self._on_event)
        self._watcher.directoryChanged.connect(self._on_event)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(500)
        self._debounce.timeout.connect(self._check)
        self._poll = QTimer(self)
        self._poll.setInterval(2000)
        self._poll.timeout.connect(self._check)
        self._poll.start()

    def set_path(self, path):
        self._path = os.path.abspath(path) if path else ""
        for entry in self._watcher.files() + self._watcher.directories():
            self._watcher.removePath(entry)
        if self._path:
            if os.path.isfile(self._path):
                self._watcher.addPath(self._path)
            parent = os.path.dirname(self._path)
            if parent and os.path.isdir(parent):
                self._watcher.addPath(parent)
        self._known_exists = bool(self._path) and os.path.isfile(self._path)
        self._known_sig = self._signature() if self._known_exists else None
        self._debounce.stop()

    def stop(self):
        self._poll.stop()
        self._debounce.stop()
        for entry in self._watcher.files() + self._watcher.directories():
            self._watcher.removePath(entry)

    def _signature(self):
        try:
            stat = os.stat(self._path)
            return (stat.st_mtime_ns, stat.st_size)
        except Exception:
            return None

    def _on_event(self, _path=None):
        self._debounce.start()

    def _check(self):
        if not self._path:
            return
        exists = os.path.isfile(self._path)
        sig = self._signature() if exists else None
        if exists != self._known_exists:
            self._known_exists = exists
            self._known_sig = sig
            if exists:
                # 文件被重新创建/替换，重新挂载监听。
                if self._path not in self._watcher.files():
                    self._watcher.addPath(self._path)
                self.restored.emit()
                self.changed.emit()
            else:
                self.missing.emit()
            return
        if exists and sig is not None and sig != self._known_sig:
            self._known_sig = sig
            self.changed.emit()
