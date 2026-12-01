# -*- coding: utf-8 -*-
"""配置与历史记录的持久化。

配置文件位置：%APPDATA%/WindDailyQuote/config.json
历史记录位置：%APPDATA%/WindDailyQuote/history.json
"""
from __future__ import unicode_literals

import copy
import datetime
import json
import os

APP_NAME = "WindDailyQuote"
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
HISTORY_PATH = os.path.join(CONFIG_DIR, "history.json")
HISTORY_LIMIT = 20

FALLBACK_TEXT = "语录文件走丢了，请重新设置~"

DEFAULTS = {
    "quote_file": "",
    "autostart": True,
    # 透明度，0.0 - 1.0
    "global_opacity": 1.0,
    "background_opacity": 0.45,
    "text_opacity": 1.0,
    "background_color": "#1F2430",
    "text_color": "#FFFFFF",
    "font_family": "微软雅黑",
    "font_size": 18,
    "window_width": 720,
    "click_through": True,
    "acrylic": False,
    # Word 解析
    "filter_headings": True,
    "table_first_column": False,
    # 智能隐藏
    "hide_on_fullscreen": True,
    "edge_hide": False,
    "dnd_enabled": True,
    "dnd_start": "07:00",
    "dnd_end": "07:30",
    "show": True,
    "geometry": {"screen": "", "x": 0, "y": 0, "width": 0, "height": 0},
}


def _ensure_dir():
    if not os.path.isdir(CONFIG_DIR):
        os.makedirs(CONFIG_DIR)


def load_config():
    """读取配置，缺失项自动用默认值补齐。"""
    cfg = copy.deepcopy(DEFAULTS)
    try:
        if os.path.isfile(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                for key in DEFAULTS:
                    if key in data:
                        cfg[key] = data[key]
                geo = data.get("geometry")
                if isinstance(geo, dict):
                    cfg["geometry"].update({k: v for k, v in geo.items() if k in cfg["geometry"]})
    except Exception:
        pass
    return cfg


def save_config(cfg):
    _ensure_dir()
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    try:
        os.replace(tmp, CONFIG_PATH)
    except Exception:
        if os.path.isfile(CONFIG_PATH):
            os.remove(CONFIG_PATH)
        os.rename(tmp, CONFIG_PATH)


def load_history():
    try:
        if os.path.isfile(HISTORY_PATH):
            with open(HISTORY_PATH, "r", encoding="utf-8") as fh:
                items = json.load(fh)
            if isinstance(items, list):
                return [str(x) for x in items[-HISTORY_LIMIT:]]
    except Exception:
        pass
    return []


def save_history(items):
    _ensure_dir()
    try:
        with open(HISTORY_PATH, "w", encoding="utf-8") as fh:
            json.dump(list(items)[-HISTORY_LIMIT:], fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def in_time_window(start, end, now=None):
    """判断当前时间是否位于 [start, end] 显示时段内（支持跨天）。

    start/end 为 "HH:mm" 字符串；两者相同时视为全天显示。
    """
    try:
        start_time = datetime.datetime.strptime(start, "%H:%M").time()
        end_time = datetime.datetime.strptime(end, "%H:%M").time()
    except (TypeError, ValueError):
        return True
    if now is None:
        now = datetime.datetime.now().time()
    elif isinstance(now, str):
        try:
            now = datetime.datetime.strptime(now, "%H:%M").time()
        except (TypeError, ValueError):
            return True

    if start_time == end_time:
        return True
    if start_time < end_time:
        return start_time <= now <= end_time
    return now >= start_time or now <= end_time
