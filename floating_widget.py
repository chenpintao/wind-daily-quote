# -*- coding: utf-8 -*-
"""桌面悬浮窗：无边框、可拖拽、可点击穿透、淡入淡出、贴边收缩。"""
from __future__ import unicode_literals

from PyQt5.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt5.QtGui import QColor, QCursor, QFont, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

import platform_utils

EDGE_STRIP = 8  # 贴边隐藏后露出的像素高度


class FloatingQuote(QWidget):
    geometryChanged = pyqtSignal(dict)

    def __init__(self, cfg, parent=None):
        super(FloatingQuote, self).__init__(parent)
        self.cfg = dict(cfg)
        self._text = ""
        self._scene_hidden = False
        self._dnd_hidden = False
        self._show_enabled = bool(cfg.get("show", True))
        self._passthrough = False
        self._dragging = False
        self._drag_offset = QPoint()
        self._resizing = False
        self._resize_edges = set()
        self._resize_origin = QRect()
        self._resize_start = QPoint()
        self._config_width = None
        self._edge_hidden = False
        self._edge_animating = False
        self._normal_pos = None

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        self.label = QLabel("", self)
        # 折行由 _fit_text 按显示框尺寸控制，避免 QLabel 二次折行导致行数失控。
        self.label.setWordWrap(False)
        self.label.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.label.setTextInteractionFlags(Qt.NoTextInteraction)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(0)
        layout.addWidget(self.label)

        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.setDuration(300)
        self._opacity_anim.setEasingCurve(QEasingCurve.InOutQuad)
        self._opacity_anim.finished.connect(self._on_fade_finished)

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setDuration(260)
        self._pos_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._pos_anim.finished.connect(self._on_pos_finished)

        self._pointer_timer = QTimer(self)
        self._pointer_timer.setInterval(80)
        self._pointer_timer.timeout.connect(self._poll_pointer)
        self._pointer_timer.start()

        self.apply_config(self.cfg)
        self.restore_geometry(self.cfg)

    # ------------------------------------------------------------------ 外观
    def apply_config(self, cfg):
        self.cfg = dict(cfg)
        family = self.cfg.get("font_family") or "微软雅黑"
        size = int(self.cfg.get("font_size", 18))
        font = QFont(family, size)
        self.setFont(font)
        self.label.setFont(font)

        line_height = QFontMetrics(font).lineSpacing()
        min_height = line_height + 22
        self.setMinimumSize(240, min_height)

        # 宽度设置只在显式修改时生效，拖动调整后的尺寸不会被配置刷新覆盖。
        width = max(360, int(self.cfg.get("window_width", 720)))
        if self._config_width is None:
            self.resize(width, line_height * 2 + 22)
        elif width != self._config_width:
            self.resize(width, max(self.height(), min_height))
        self._config_width = width
        if self.height() < min_height:
            self.resize(self.width(), min_height)

        color = QColor(self.cfg.get("text_color", "#FFFFFF"))
        color.setAlphaF(max(0.0, min(1.0, float(self.cfg.get("text_opacity", 1.0)))))
        self.label.setStyleSheet("color: %s; background: transparent;" % color.name(QColor.HexArgb))

        self._set_passthrough(bool(self.cfg.get("click_through", True)))
        platform_utils.apply_acrylic(
            self.winId(),
            bool(self.cfg.get("acrylic", False)),
            self.cfg.get("background_color", "#1F2430"),
            int(max(0.0, min(1.0, float(self.cfg.get("background_opacity", 0.45)))) * 255),
        )
        self.update()
        self.set_quote(self._text)

    def _fit_text(self, text, width, height):
        """按显示框大小折行；行数不限，仅当内容超出可视区域才加省略号。"""
        metrics = QFontMetrics(self.font())
        line_height = max(1, metrics.lineSpacing())
        max_lines = max(1, height // line_height)

        lines = []
        current = ""
        for char in text:
            trial = current + char
            if not current or metrics.width(trial) <= width:
                current = trial
                continue
            space = current.rfind(" ")
            if space > 0 and char != " ":
                lines.append(current[:space])
                current = current[space + 1:] + char
            else:
                lines.append(current)
                current = char
        if current:
            lines.append(current)

        if len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1].rstrip()
            while last and metrics.width(last + "…") > width:
                last = last[:-1]
            lines[-1] = (last + "…") if last else "…"
        return "\n".join(lines)

    def _relayout_text(self):
        line_height = max(1, QFontMetrics(self.font()).lineSpacing())
        width = max(50, self.width() - 36)
        height = max(line_height, self.height() - 20)
        self.label.setText(self._fit_text(self._text.replace("\n", " "), width, height))

    def set_quote(self, text):
        self._text = text or ""
        self._relayout_text()
        self.setToolTip(self._text)

    def resizeEvent(self, event):
        super(FloatingQuote, self).resizeEvent(event)
        self._relayout_text()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRect(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(QColor(255, 255, 255, 38), 1))
        if not self.cfg.get("acrylic", False):
            bg = QColor(self.cfg.get("background_color", "#1F2430"))
            bg.setAlphaF(max(0.0, min(1.0, float(self.cfg.get("background_opacity", 0.45)))))
            painter.setBrush(bg)
        else:
            painter.setBrush(Qt.transparent)
        painter.drawRoundedRect(rect, 10, 10)

    def showEvent(self, event):
        super(FloatingQuote, self).showEvent(event)
        # 某些 Windows 版本在窗口重新显示后会重置亚克力属性。
        platform_utils.apply_acrylic(
            self.winId(),
            bool(self.cfg.get("acrylic", False)),
            self.cfg.get("background_color", "#1F2430"),
            int(max(0.0, min(1.0, float(self.cfg.get("background_opacity", 0.45)))) * 255),
        )

    # ------------------------------------------------------------------ 显隐
    def _wanted_visible(self):
        return self._show_enabled and not self._scene_hidden and not self._dnd_hidden

    def set_show_enabled(self, enabled):
        self._show_enabled = bool(enabled)
        self.update_visibility()

    def set_scene_hidden(self, hidden):
        hidden = bool(hidden)
        if hidden == self._scene_hidden:
            return
        self._scene_hidden = hidden
        self.update_visibility()

    def set_dnd_hidden(self, hidden):
        hidden = bool(hidden)
        if hidden == self._dnd_hidden:
            return
        self._dnd_hidden = hidden
        self.update_visibility()

    def update_visibility(self, animate=True):
        if self._wanted_visible():
            if self.isHidden():
                self.show()
            self._animate_opacity(float(self.cfg.get("global_opacity", 1.0)), animate)
        else:
            self._animate_opacity(0.0, animate)

    def _animate_opacity(self, target, animate=True):
        if self._opacity_anim.state() == QPropertyAnimation.Running:
            self._opacity_anim.stop()
        if not animate:
            self.setWindowOpacity(target)
            if target <= 0.0 and not self._wanted_visible():
                self.hide()
            return
        self._opacity_anim.setStartValue(self.windowOpacity())
        self._opacity_anim.setEndValue(target)
        self._opacity_anim.start()

    def _on_fade_finished(self):
        if self.windowOpacity() <= 0.01 and not self._wanted_visible():
            self.hide()

    # -------------------------------------------------------------- 鼠标交互
    def _set_passthrough(self, enabled):
        if enabled == self._passthrough:
            return
        self.setAttribute(Qt.WA_TransparentForMouseEvents, bool(enabled))
        self._passthrough = bool(enabled)

    # ------------------------------------------------------------ 尺寸拖动
    def _hit_edges(self, pos):
        """判断鼠标是否位于窗口边缘/角落，用于拖动调整显示框大小。"""
        margin = 8
        rect = self.rect()
        edges = set()
        if pos.x() <= margin:
            edges.add("left")
        elif pos.x() >= rect.width() - margin:
            edges.add("right")
        if pos.y() <= margin:
            edges.add("top")
        elif pos.y() >= rect.height() - margin:
            edges.add("bottom")
        return edges

    def _update_resize_cursor(self, pos):
        edges = self._hit_edges(pos)
        horizontal = "left" in edges or "right" in edges
        vertical = "top" in edges or "bottom" in edges
        if horizontal and vertical:
            shape = Qt.SizeFDiagCursor if ("left" in edges) == ("top" in edges) else Qt.SizeBDiagCursor
        elif horizontal:
            shape = Qt.SizeHorCursor
        elif vertical:
            shape = Qt.SizeVertCursor
        else:
            shape = Qt.ArrowCursor
        self.setCursor(QCursor(shape))

    def _poll_pointer(self):
        if not self.isVisible():
            return
        pos = QCursor.pos()
        geo = self.geometry()
        inside = geo.contains(pos)
        near_strip = False
        if self._edge_hidden:
            near_strip = (
                geo.left() <= pos.x() <= geo.right()
                and pos.y() <= geo.bottom() + 12
            )

        want_mouse = (
            self._dragging
            or self._resizing
            or self._edge_hidden
            or inside
            or near_strip
            or not bool(self.cfg.get("click_through", True))
        )
        self._set_passthrough(not want_mouse)

        if self._edge_animating or self._resizing:
            return
        if self._edge_hidden:
            if near_strip:
                self._slide_down()
        elif self.cfg.get("edge_hide", False) and not inside and not self._dragging:
            self._slide_up()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._set_passthrough(False)
            edges = self._hit_edges(event.pos())
            if edges:
                self._resizing = True
                self._resize_edges = edges
                self._resize_origin = self.geometry()
                self._resize_start = event.globalPos()
            else:
                self._dragging = True
                self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super(FloatingQuote, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resizing:
            delta = event.globalPos() - self._resize_start
            rect = QRect(self._resize_origin)
            min_w = self.minimumWidth()
            min_h = self.minimumHeight()
            if "right" in self._resize_edges:
                rect.setRight(max(rect.left() + min_w, rect.right() + delta.x()))
            if "bottom" in self._resize_edges:
                rect.setBottom(max(rect.top() + min_h, rect.bottom() + delta.y()))
            if "left" in self._resize_edges:
                rect.setLeft(min(rect.right() - min_w, rect.left() + delta.x()))
            if "top" in self._resize_edges:
                rect.setTop(min(rect.bottom() - min_h, rect.top() + delta.y()))
            self.setGeometry(rect)
            event.accept()
            return
        if self._dragging:
            new_pos = event.globalPos() - self._drag_offset
            self.move(new_pos)
            event.accept()
            return
        self._update_resize_cursor(event.pos())
        super(FloatingQuote, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and (self._dragging or self._resizing):
            self._dragging = False
            self._resizing = False
            self._resize_edges = set()
            self._normal_pos = self.pos()
            self.geometryChanged.emit(self.current_geometry())
            event.accept()
        else:
            super(FloatingQuote, self).mouseReleaseEvent(event)

    def enterEvent(self, _event):
        self._set_passthrough(False)

    def leaveEvent(self, _event):
        if not self._dragging and not self._resizing and self.cfg.get("click_through", True) and not self._edge_hidden:
            self._set_passthrough(True)

    # ---------------------------------------------------------------- 贴边隐藏
    def _screen_for_window(self):
        return QApplication.screenAt(self.frameGeometry().center()) or QApplication.primaryScreen()

    def _slide_up(self):
        if self._edge_hidden or self._edge_animating:
            return
        screen = self._screen_for_window()
        if screen is None:
            return
        self._normal_pos = self.pos()
        target_y = screen.geometry().top() - self.height() + EDGE_STRIP
        self._move_to(QPoint(self.x(), target_y), to_hidden=True)

    def _slide_down(self):
        if not self._edge_hidden or self._edge_animating:
            return
        target = self._normal_pos or QPoint(self.x(), self._screen_for_window().geometry().top() + 14)
        self._move_to(target, to_hidden=False)

    def _move_to(self, target, to_hidden):
        if self._pos_anim.state() == QPropertyAnimation.Running:
            self._pos_anim.stop()
        self._edge_animating = True
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(target)
        self._pos_anim.setPropertyName(b"pos")
        self._pending_hidden = to_hidden
        self._pos_anim.start()

    def _on_pos_finished(self):
        self._edge_animating = False
        self._edge_hidden = bool(getattr(self, "_pending_hidden", False))
        if not self._edge_hidden:
            self.geometryChanged.emit(self.current_geometry())

    # ---------------------------------------------------------------- 位置记忆
    def current_geometry(self):
        screen = self._screen_for_window()
        if screen is None:
            return self.cfg.get("geometry", {})
        area = screen.geometry()
        pos = self._normal_pos if self._edge_hidden else self.pos()
        return {
            "screen": screen.name(),
            "x": int(pos.x() - area.left()),
            "y": int(pos.y() - area.top()),
            "width": int(self.width()),
            "height": int(self.height()),
        }

    def restore_geometry(self, cfg):
        self.cfg = dict(cfg)
        geo = cfg.get("geometry") or {}
        screen = None
        for item in QApplication.screens():
            if item.name() == geo.get("screen"):
                screen = item
                break
        if screen is None:
            screen = QApplication.primaryScreen()
        if screen is None:
            return

        area = screen.geometry()
        width = int(geo.get("width") or 0)
        height = int(geo.get("height") or 0)
        if width > 0 or height > 0:
            self.resize(
                width if width >= self.minimumWidth() else self.width(),
                height if height >= self.minimumHeight() else self.height(),
            )
        x = area.left() + int(geo.get("x", 0))
        y = area.top() + int(geo.get("y", 0))
        valid = (
            area.left() - self.width() + 40 <= x <= area.right() - 40
            and area.top() - self.height() + 20 <= y <= area.bottom() - 20
        )
        if not valid:
            x = area.left() + (area.width() - self.width()) // 2
            y = area.top() + 14
        self.move(x, y)
        self._normal_pos = self.pos()
