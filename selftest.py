# -*- coding: utf-8 -*-
"""无需 GUI 的解析自测：python selftest.py"""
from __future__ import unicode_literals

import os
import shutil
import tempfile

import config
import content


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("  OK - %s" % message)


def main():
    folder = tempfile.mkdtemp(prefix="wind_selftest_")
    try:
        txt = os.path.join(folder, "quotes.txt")
        with open(txt, "w", encoding="utf-8") as fh:
            fh.write("第一行语录\n\n   \n第二行语录\n# Markdown 标题\n> 引用语录\n- 列表语录\n")

        quotes = content.parse_file(txt)
        check("第一行语录" in quotes and "第二行语录" in quotes, "TXT/Markdown 解析与空行过滤")
        check("Markdown 标题" in quotes and "引用语录" in quotes, "Markdown 标记归一化")

        docx = os.path.join(folder, "quotes.docx")
        import docx as docx_lib
        document = docx_lib.Document()
        document.add_heading("文档标题", level=1)
        document.add_paragraph("正文语录一")
        document.add_paragraph("   ")
        document.add_paragraph("正文语录二")
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "表格第一列语录"
        table.cell(0, 1).text = "忽略我"
        table.cell(1, 0).text = "第二行表格语录"
        table.cell(1, 1).text = "忽略我"
        document.save(docx)

        quotes = content.parse_file(docx, filter_headings=True, table_first_column=False)
        check("正文语录一" in quotes and "正文语录二" in quotes, "DOCX 正文段落提取")
        check("文档标题" not in quotes and "表格第一列语录" not in quotes, "DOCX 标题/表格默认过滤")

        quotes = content.parse_file(docx, filter_headings=False, table_first_column=True)
        check("文档标题" in quotes and "表格第一列语录" in quotes, "DOCX 可选标题/表格第一列提取")
        check("忽略我" not in quotes, "DOCX 表格非首列未混入")

        from collections import deque
        history = deque(maxlen=20)
        for _ in range(30):
            picked = content.pick_random(["A", "B"], history)
            history.append(picked)
        check(all(x in ("A", "B") for x in history) and len(history) <= 20, "随机抽取与历史记录上限")

        bad = os.path.join(folder, "broken.docx")
        with open(bad, "wb") as fh:
            fh.write(b"not a real docx")
        try:
            content.parse_file(bad)
            check(False, "损坏文档应抛出异常")
        except content.ParseError:
            check(True, "损坏文档抛出 ParseError")

        check(config.HISTORY_LIMIT == 20, "历史记录上限为 20")

        check(config.in_time_window("09:00", "18:00", "12:00"), "时段内判定")
        check(not config.in_time_window("09:00", "18:00", "20:00"), "时段外判定")
        check(config.in_time_window("23:00", "08:00", "23:30"), "跨天时段内判定")
        check(config.in_time_window("23:00", "08:00", "07:30"), "跨天时段次日判定")
        check(not config.in_time_window("23:00", "08:00", "12:00"), "跨天时段外判定")
        check(config.in_time_window("08:00", "08:00", "15:00"), "起止相同视为全天")
        print("全部自测通过。")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    main()
