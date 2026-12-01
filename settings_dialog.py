# -*- coding: utf-8 -*-
"""设置面板：常规 / 外观 / 高级 三个标签页。"""
from __future__ import unicode_literals

import copy
import os

from PyQt5.QtCore import QTime, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

import content
import platform_utils


class SettingsDialog(QDialog):
    previewChanged = pyqtSignal(dict)
    reloadRequested = pyqtSignal()
    resetPositionRequested = pyqtSignal()
    clearHistoryRequested = pyqtSignal()

    def __init__(self, cfg, parent=None):
        super(SettingsDialog, self).__init__(parent)
        self.setWindowTitle("设置 - 每日一句")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(520, 560)
        self.values = copy.deepcopy(cfg)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        tabs = QTabWidget(self)
        root.addWidget(tabs)
        tabs.addTab(self._general_tab(), "常规")
        tabs.addTab(self._appearance_tab(), "外观")
        tabs.addTab(self._advanced_tab(), "高级")

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.Apply,
            Qt.Horizontal,
            self,
        )
        buttons.button(QDialogButtonBox.Ok).setText("确定")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.button(QDialogButtonBox.Apply).setText("应用")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Apply).clicked.connect(self._apply)
        root.addWidget(buttons)

    # ------------------------------------------------------------------ 常规
    def _general_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        group = QGroupBox("语录文件")
        form = QFormLayout(group)
        row = QHBoxLayout()
        self.file_edit = QLineEdit(self.values.get("quote_file", ""))
        self.file_edit.setReadOnly(True)
        self.file_button = QPushButton("选择文件...")
        self.file_button.clicked.connect(self._choose_file)
        row.addWidget(self.file_edit, 1)
        row.addWidget(self.file_button)
        form.addRow("文件路径:", row)
        form.addRow(QLabel("支持 .txt, .md, .doc, .docx"))
        layout.addWidget(group)

        parse_group = QGroupBox("Word 解析规则")
        parse_layout = QVBoxLayout(parse_group)
        self.heading_check = QCheckBox("过滤标题样式（Heading / 标题），仅提取正文段落")
        self.heading_check.setChecked(bool(self.values.get("filter_headings", True)))
        self.heading_check.stateChanged.connect(lambda: self._set("filter_headings", self.heading_check.isChecked()))
        self.table_check = QCheckBox("同时提取表格第一列作为语录")
        self.table_check.setChecked(bool(self.values.get("table_first_column", False)))
        self.table_check.stateChanged.connect(lambda: self._set("table_first_column", self.table_check.isChecked()))
        self.reload_button = QPushButton("重新加载当前文件")
        self.reload_button.clicked.connect(self.reloadRequested.emit)
        parse_layout.addWidget(self.heading_check)
        parse_layout.addWidget(self.table_check)
        parse_layout.addWidget(self.reload_button)
        layout.addWidget(parse_group)

        system_group = QGroupBox("系统")
        system_layout = QVBoxLayout(system_group)
        self.autostart_check = QCheckBox("开机自启（静默启动）")
        self.autostart_check.setChecked(bool(self.values.get("autostart", True)))
        self.autostart_check.stateChanged.connect(lambda: self._set("autostart", self.autostart_check.isChecked()))
        system_layout.addWidget(self.autostart_check)
        layout.addWidget(system_group)

        layout.addStretch(1)
        return page

    def _choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择语录文件", self.values.get("quote_file", ""), content.FILE_FILTER
        )
        if path:
            self.file_edit.setText(path)
            self._set("quote_file", os.path.abspath(path))

    # ------------------------------------------------------------------ 外观
    def _appearance_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        opacity_group = QGroupBox("透明度")
        form = QFormLayout(opacity_group)
        self.global_slider, self.global_label = self._slider(20, 100, int(float(self.values.get("global_opacity", 1.0)) * 100), "global_opacity")
        self.bg_slider, self.bg_label = self._slider(0, 100, int(float(self.values.get("background_opacity", 0.45)) * 100), "background_opacity")
        self.text_slider, self.text_label = self._slider(10, 100, int(float(self.values.get("text_opacity", 1.0)) * 100), "text_opacity")
        form.addRow("整体 (20%-100%):", self._slider_row(self.global_slider, self.global_label))
        form.addRow("背景:", self._slider_row(self.bg_slider, self.bg_label))
        form.addRow("文字:", self._slider_row(self.text_slider, self.text_label))
        layout.addWidget(opacity_group)

        style_group = QGroupBox("样式")
        style_form = QFormLayout(style_group)
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont(self.values.get("font_family", "微软雅黑")))
        self.font_combo.currentFontChanged.connect(lambda f: self._set("font_family", f.family()))
        style_form.addRow("字体:", self.font_combo)

        self.size_spin = QSpinBox()
        self.size_spin.setRange(10, 48)
        self.size_spin.setValue(int(self.values.get("font_size", 18)))
        self.size_spin.valueChanged.connect(lambda v: self._set("font_size", v))
        style_form.addRow("字号:", self.size_spin)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(360, 1600)
        self.width_spin.setValue(int(self.values.get("window_width", 720)))
        self.width_spin.valueChanged.connect(lambda v: self._set("window_width", v))
        style_form.addRow("默认宽度（可拖边框调整）:", self.width_spin)

        self.bg_color_button = QPushButton()
        self.bg_color_button.clicked.connect(lambda: self._choose_color("background_color", self.bg_color_button))
        self._paint_color_button(self.bg_color_button, self.values.get("background_color", "#1F2430"))
        style_form.addRow("背景颜色:", self.bg_color_button)

        self.text_color_button = QPushButton()
        self.text_color_button.clicked.connect(lambda: self._choose_color("text_color", self.text_color_button))
        self._paint_color_button(self.text_color_button, self.values.get("text_color", "#FFFFFF"))
        style_form.addRow("文字颜色:", self.text_color_button)
        layout.addWidget(style_group)

        behavior_group = QGroupBox("交互")
        behavior_layout = QVBoxLayout(behavior_group)
        self.click_check = QCheckBox("鼠标未悬停时点击穿透")
        self.click_check.setChecked(bool(self.values.get("click_through", True)))
        self.click_check.stateChanged.connect(lambda: self._set("click_through", self.click_check.isChecked()))
        self.acrylic_check = QCheckBox("毛玻璃背景（Win10 1809+，不支持时自动降级）")
        self.acrylic_check.setChecked(bool(self.values.get("acrylic", False)))
        self.acrylic_check.stateChanged.connect(lambda: self._set("acrylic", self.acrylic_check.isChecked()))
        behavior_layout.addWidget(self.click_check)
        behavior_layout.addWidget(self.acrylic_check)
        layout.addWidget(behavior_group)

        layout.addStretch(1)
        return page

    def _slider(self, minimum, maximum, value, key):
        slider = QSlider(Qt.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        label = QLabel("%d%%" % value)
        label.setMinimumWidth(42)
        slider.valueChanged.connect(lambda v: self._on_slider(key, v, label))
        return slider, label

    def _slider_row(self, slider, label):
        row = QHBoxLayout()
        row.addWidget(slider, 1)
        row.addWidget(label)
        widget = QWidget()
        widget.setLayout(row)
        return widget

    def _on_slider(self, key, value, label):
        label.setText("%d%%" % value)
        self._set(key, value / 100.0)

    def _choose_color(self, key, button):
        color = QColorDialog.getColor(QColor(self.values.get(key, "#FFFFFF")), self, "选择颜色")
        if color.isValid():
            name = color.name()
            self.values[key] = name
            self._paint_color_button(button, name)
            self.previewChanged.emit(self.values)

    def _paint_color_button(self, button, color):
        button.setText(color)
        button.setStyleSheet("background-color: %s; color: %s; padding: 4px;" % (
            color, "#FFFFFF" if QColor(color).lightness() < 128 else "#000000"
        ))

    # ------------------------------------------------------------------ 高级
    def _advanced_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        hide_group = QGroupBox("智能隐藏")
        hide_layout = QVBoxLayout(hide_group)
        self.fullscreen_check = QCheckBox("检测到 PPT 放映 / 全屏应用时自动隐藏")
        self.fullscreen_check.setChecked(bool(self.values.get("hide_on_fullscreen", True)))
        self.fullscreen_check.stateChanged.connect(lambda: self._set("hide_on_fullscreen", self.fullscreen_check.isChecked()))
        self.edge_check = QCheckBox("贴边自动隐藏（鼠标移开收缩至顶部，悬停滑出）")
        self.edge_check.setChecked(bool(self.values.get("edge_hide", False)))
        self.edge_check.stateChanged.connect(lambda: self._set("edge_hide", self.edge_check.isChecked()))
        hide_layout.addWidget(self.fullscreen_check)
        hide_layout.addWidget(self.edge_check)

        dnd_row = QHBoxLayout()
        self.dnd_check = QCheckBox("仅在此时段显示（其余时间隐藏）")
        self.dnd_check.setChecked(bool(self.values.get("dnd_enabled", False)))
        self.dnd_check.stateChanged.connect(lambda: self._set("dnd_enabled", self.dnd_check.isChecked()))
        self.dnd_start = QTimeEdit()
        self.dnd_end = QTimeEdit()
        self.dnd_start.setDisplayFormat("HH:mm")
        self.dnd_end.setDisplayFormat("HH:mm")
        self.dnd_start.setTime(QTime.fromString(self.values.get("dnd_start", "23:00"), "HH:mm"))
        self.dnd_end.setTime(QTime.fromString(self.values.get("dnd_end", "08:00"), "HH:mm"))
        self.dnd_start.timeChanged.connect(lambda t: self._set("dnd_start", t.toString("HH:mm")))
        self.dnd_end.timeChanged.connect(lambda t: self._set("dnd_end", t.toString("HH:mm")))
        dnd_row.addWidget(self.dnd_check)
        dnd_row.addWidget(self.dnd_start)
        dnd_row.addWidget(QLabel("至"))
        dnd_row.addWidget(self.dnd_end)
        hide_layout.addLayout(dnd_row)
        hide_layout.addWidget(QLabel("提示：支持跨天时段（如 23:00 - 08:00），起止时间相同表示全天显示。"))
        layout.addWidget(hide_group)

        other_group = QGroupBox("其他")
        other_layout = QVBoxLayout(other_group)
        self.reset_button = QPushButton("恢复默认位置（主屏顶部居中）")
        self.reset_button.clicked.connect(self.resetPositionRequested.emit)
        self.clear_button = QPushButton("清除最近展示历史")
        self.clear_button.clicked.connect(self.clearHistoryRequested.emit)
        other_layout.addWidget(self.reset_button)
        other_layout.addWidget(self.clear_button)
        other_layout.addWidget(QLabel("历史记录最多保留最近 20 条，用于避免短时间重复。"))
        layout.addWidget(other_group)

        layout.addStretch(1)
        return page

    def _set(self, key, value):
        self.values[key] = value
        self.previewChanged.emit(self.values)

    def _apply(self):
        self.accept()

    def get_values(self):
        return copy.deepcopy(self.values)
