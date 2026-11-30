# -*- coding: utf-8 -*-
"""语录文件解析：TXT / Markdown / DOCX / DOC。

DOCX 使用 python-docx；DOC 优先调用本机 Word COM，失败时尝试 WPS COM，
均失败则抛出 ParseError，由界面提示用户另存为 .docx / .txt。
"""
from __future__ import unicode_literals

import os
import re

SUPPORTED_EXTENSIONS = (".txt", ".md", ".docx", ".doc")
FILE_FILTER = "语录文件 (*.txt *.md *.doc *.docx);;文本文件 (*.txt *.md);;Word 文档 (*.doc *.docx);;所有文件 (*.*)"


class ParseError(Exception):
    """解析失败，面向用户的错误信息。"""


def is_supported(path):
    return os.path.splitext(path or "")[1].lower() in SUPPORTED_EXTENSIONS


def _clean(text):
    """清理单条语录中的不可见字符与空白。"""
    if text is None:
        return ""
    text = text.replace("\r", " ").replace("\n", " ").replace("\v", " ")
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"\s+", " ", text).strip()


def _is_heading(style_name):
    name = (style_name or "").lower()
    return name.startswith("heading") or name.startswith("标题") or name.startswith("title")


def _read_plain_text(path):
    raw = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "utf-16", "cp1252"):
        try:
            with open(path, "r", encoding=encoding) as fh:
                raw = fh.read()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
        except Exception:
            break
    if raw is None:
        with open(path, "rb") as fh:
            raw = fh.read().decode("utf-8", errors="replace")

    quotes = []
    in_code_block = False
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        # Markdown 轻量归一化：去掉标题/引用/列表标记。
        md_prefix = re.match(r"^(#{1,6}\s*|>\s*|[-*+]\s+|\d+[.)]\s+)", stripped)
        if md_prefix:
            stripped = stripped[md_prefix.end():].strip()
        item = _clean(stripped)
        if item:
            quotes.append(item)
    return quotes


def _parse_docx(path, filter_headings, table_first_column):
    try:
        import docx
    except ImportError:
        raise ParseError("缺少 python-docx 库，无法解析 .docx 文件")

    document = docx.Document(path)
    quotes = []
    for paragraph in document.paragraphs:
        try:
            style_name = paragraph.style.name if paragraph.style is not None else ""
        except Exception:
            style_name = ""
        if filter_headings and _is_heading(style_name):
            continue
        item = _clean(paragraph.text)
        if item:
            quotes.append(item)

    if table_first_column:
        for table in document.tables:
            for row in table.rows:
                if not row.cells:
                    continue
                item = _clean(row.cells[0].text)
                if item:
                    quotes.append(item)
    return quotes


def _open_word_app():
    try:
        import pythoncom
        import win32com.client as win32
    except ImportError:
        raise ParseError("缺少 pywin32 库，无法读取旧版 .doc 文件")

    # COM 在解析线程中初始化。
    try:
        pythoncom.CoInitialize()
    except Exception:
        pass

    last_error = None
    for prog_id in ("Word.Application", "KWPS.Application", "WPS.Application"):
        try:
            app = win32.DispatchEx(prog_id)
            return app
        except Exception as exc:
            last_error = exc
    raise ParseError(
        "未检测到可用的 Microsoft Word / WPS，无法读取 .doc 文件。"
        "请将文件另存为 .docx 或 .txt 格式后重试。"
    )


def _parse_doc(path, filter_headings, table_first_column):
    app = _open_word_app()
    doc = None
    try:
        try:
            app.Visible = False
        except Exception:
            pass
        try:
            app.DisplayAlerts = 0
        except Exception:
            pass
        try:
            doc = app.Documents.Open(
                os.path.abspath(path),
                ReadOnly=True,
                ConfirmConversions=False,
                AddToRecentFiles=False,
                Visible=False,
            )
        except Exception:
            raise ParseError("文档解析失败，请检查文件是否损坏或加密")

        quotes = []
        for paragraph in doc.Paragraphs:
            try:
                style_name = paragraph.Style.NameLocal
            except Exception:
                style_name = ""
            if filter_headings and _is_heading(style_name):
                continue
            try:
                raw = paragraph.Range.Text
            except Exception:
                continue
            # Word 段落文本以 \r 和 \x07（单元格结束符）结尾。
            raw = (raw or "").replace("\r", " ").replace("\x07", " ")
            item = _clean(raw)
            if item:
                quotes.append(item)

        if table_first_column:
            for table in doc.Tables:
                for row_index in range(1, table.Rows.Count + 1):
                    try:
                        raw = table.Cell(row_index, 1).Range.Text
                    except Exception:
                        continue
                    item = _clean((raw or "").replace("\x07", " "))
                    if item:
                        quotes.append(item)
        return quotes
    finally:
        if doc is not None:
            try:
                doc.Close(False)
            except Exception:
                pass
        try:
            app.Quit()
        except Exception:
            pass
        try:
            import pythoncom
            pythoncom.CoUninitialize()
        except Exception:
            pass


def parse_file(path, filter_headings=True, table_first_column=False):
    """返回语录列表；失败时抛出 ParseError。"""
    if not path or not os.path.isfile(path):
        raise ParseError("语录文件不存在或已被移动")
    if not is_supported(path):
        raise ParseError("不支持的文件格式，请选择 .txt、.md、.doc 或 .docx 文件")

    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".txt", ".md"):
            quotes = _read_plain_text(path)
        elif ext == ".docx":
            quotes = _parse_docx(path, filter_headings, table_first_column)
        else:
            quotes = _parse_doc(path, filter_headings, table_first_column)
    except ParseError:
        raise
    except Exception as exc:
        raise ParseError("文档解析失败，请检查文件是否损坏或加密：%s" % exc)

    # 去重但保持原顺序。
    seen = set()
    unique = []
    for item in quotes:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    if not unique:
        raise ParseError("文档中未提取到可用语录，请检查内容或样式过滤设置")
    return unique


def pick_random(quotes, history):
    """从语录池随机抽取，尽量避开最近 HISTORY_LIMIT 条。"""
    if not quotes:
        return None
    recent = set(list(history)[-20:])
    candidates = [q for q in quotes if q not in recent]
    if not candidates:
        # 历史覆盖整个语录池时，清空历史后重新抽取。
        candidates = list(quotes)
        try:
            history.clear()
        except Exception:
            pass
    import random
    return random.choice(candidates)
