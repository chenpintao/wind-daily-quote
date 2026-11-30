# -*- coding: utf-8 -*-
"""Windows 平台相关能力：开机自启、前台窗口检测、亚克力背景。"""
from __future__ import unicode_literals

import ctypes
import os
import sys
from ctypes import wintypes

RUN_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "WindDailyQuote"


def _registry():
    try:
        import win32api
        import win32con
        return win32api, win32con
    except ImportError:
        return None, None


def autostart_command():
    """返回开机自启命令行。"""
    if getattr(sys, "frozen", False):
        return '"%s"' % sys.executable
    python_exe = sys.executable
    base, ext = os.path.splitext(python_exe)
    pythonw = base + "w" + ext if ext.lower() == ".exe" else python_exe + "w"
    if not os.path.isfile(pythonw):
        pythonw = python_exe
    script = os.path.abspath(os.path.join(os.path.dirname(__file__), "main.py"))
    return '"%s" "%s"' % (pythonw, script)


def set_autostart(enabled):
    """写入/删除 HKCU Run 项。返回 (成功, 错误信息)。"""
    win32api, win32con = _registry()
    if win32api is None:
        return False, "缺少 pywin32，无法设置开机自启"
    try:
        key = win32api.RegOpenKeyEx(win32con.HKEY_CURRENT_USER, RUN_KEY, 0, win32con.KEY_SET_VALUE | win32con.KEY_QUERY_VALUE)
        try:
            if enabled:
                win32api.RegSetValueEx(key, RUN_VALUE, 0, win32con.REG_SZ, autostart_command())
            else:
                try:
                    win32api.RegDeleteValue(key, RUN_VALUE)
                except Exception:
                    pass
        finally:
            win32api.RegCloseKey(key)
        return True, ""
    except Exception as exc:
        return False, str(exc)


def is_autostart_enabled():
    win32api, win32con = _registry()
    if win32api is None:
        return False
    try:
        key = win32api.RegOpenKeyEx(win32con.HKEY_CURRENT_USER, RUN_KEY, 0, win32con.KEY_QUERY_VALUE)
        try:
            value, _ = win32api.RegQueryValueEx(key, RUN_VALUE)
            return bool(value)
        finally:
            win32api.RegCloseKey(key)
    except Exception:
        return False


class ForegroundInfo(object):
    def __init__(self, title="", class_name="", exe="", rect=None, pid=0):
        self.title = title or ""
        self.class_name = class_name or ""
        self.exe = exe or ""
        self.rect = rect or (0, 0, 0, 0)
        self.pid = pid


def _exe_from_pid(pid):
    process = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not process:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buffer))
        ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size))
        return os.path.basename(buffer.value) if ok else ""
    except Exception:
        return ""
    finally:
        ctypes.windll.kernel32.CloseHandle(process)


def get_foreground_info():
    """获取当前前台窗口信息（失败时返回空对象）。"""
    try:
        import win32gui
        import win32process
    except ImportError:
        return ForegroundInfo()
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return ForegroundInfo()
        title = win32gui.GetWindowText(hwnd)
        class_name = win32gui.GetClassName(hwnd)
        rect = win32gui.GetWindowRect(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        return ForegroundInfo(title, class_name, _exe_from_pid(pid), rect, pid)
    except Exception:
        return ForegroundInfo()


class _AccentPolicy(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId", ctypes.c_int),
    ]


class _WindowCompositionAttribute(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.c_void_p),
        ("DataSize", ctypes.c_int),
    ]


def apply_acrylic(hwnd, enabled, color_hex="#1F2430", alpha=90):
    """为窗口启用 Win10/11 亚克力（模糊）背景；失败时静默降级为纯色。"""
    if not hwnd:
        return False
    try:
        accent = _AccentPolicy()
        if enabled:
            color = color_hex.lstrip("#")
            if len(color) == 6:
                r, g, b = int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
            else:
                r, g, b = 31, 36, 48
            a = max(0, min(255, int(alpha)))
            # SetWindowCompositionAttribute 颜色格式为 ABGR。
            accent.AccentState = 4  # ACCENT_ENABLE_ACRYLICBLURBEHIND
            accent.AccentFlags = 2
            accent.GradientColor = (a << 24) | (b << 16) | (g << 8) | r
        else:
            accent.AccentState = 0
            accent.AccentFlags = 0
            accent.GradientColor = 0

        data = _WindowCompositionAttribute()
        data.Attribute = 19  # WCA_ACCENT_POLICY
        data.Data = ctypes.cast(ctypes.byref(accent), ctypes.c_void_p)
        data.DataSize = ctypes.sizeof(accent)
        return bool(ctypes.windll.user32.SetWindowCompositionAttribute(int(hwnd), ctypes.byref(data)))
    except Exception:
        return False
