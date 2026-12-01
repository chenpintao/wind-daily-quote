# -*- coding: utf-8 -*-
"""GUI 组件冒烟测试（offscreen，不弹出真实窗口）：python gui_smoke.py"""
from __future__ import unicode_literals

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PyQt5.QtGui import QMouseEvent  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

import config  # noqa: E402
from floating_widget import FloatingQuote  # noqa: E402
from settings_dialog import SettingsDialog  # noqa: E402


def main():
    app = QApplication([])
    cfg = config.load_config()
    widget = FloatingQuote(cfg)
    widget.set_quote("这是一条非常非常长的语录，用来测试自动折行与超出显示框后的省略号显示效果。" * 4)
    print("FIT:", repr(widget.label.text()))
    widget.show()
    app.processEvents()
    widget.resize(420, 160)
    print("AFTER_RESIZE:", repr(widget.label.text()))
    right, bottom = widget.width() - 1, widget.height() - 1
    mid_x, mid_y = right // 2, bottom // 2
    cursor_cases = (
        (0, mid_y, Qt.SizeHorCursor), (right, mid_y, Qt.SizeHorCursor),
        (mid_x, 0, Qt.SizeVerCursor), (mid_x, bottom, Qt.SizeVerCursor),
        (0, 0, Qt.SizeFDiagCursor), (right, bottom, Qt.SizeFDiagCursor),
        (right, 0, Qt.SizeBDiagCursor), (0, bottom, Qt.SizeBDiagCursor),
        (mid_x, mid_y, Qt.ArrowCursor),
    )
    for x, y, expected in cursor_cases:
        event = QMouseEvent(QEvent.MouseMove, QPoint(x, y), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
        QApplication.sendEvent(widget, event)
        assert widget.cursor().shape() == expected, (x, y, widget.cursor().shape(), expected)
    widget.restore_geometry({"geometry": {}})
    print("GEOMETRY:", widget.current_geometry())
    widget.apply_config(cfg)
    widget.update_visibility(animate=False)
    dialog = SettingsDialog(cfg)
    print("SETTINGS_VALUE:", dialog.get_values()["font_size"])
    dialog.close()
    print("GUI SMOKE OK")
    app.quit()


if __name__ == "__main__":
    main()
