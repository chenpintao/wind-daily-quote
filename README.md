# 每日一句 · Windows 桌面悬浮工具

轻量级、高自定义的桌面语录展示工具：读取本地 TXT / Markdown / DOCX / DOC 文件，在屏幕顶部以无边框悬浮窗随机展示语录。

## 快速开始

环境：Windows 7+，Python 3.7+（已在 Python 3.7.5 上验证）。

```bat
py -m pip install -r requirements.txt
run.bat
```

也可以直接 `py main.py`（会保留控制台，便于查看报错）。首次运行会默认开启开机自启，可在“设置 → 常规”中关闭。

托盘图标右键菜单：显示/隐藏、换一句、打开语录文件、设置、退出；双击托盘图标切换显示状态。

## 文件支持

| 格式 | 解析方式 | 说明 |
| --- | --- | --- |
| `.txt` / `.md` | 内置文本解析 | 自动尝试 UTF-8 / GB18030 / UTF-16 编码；过滤空行，归一化 Markdown 标题、引用、列表标记 |
| `.docx` | python-docx | 提取正文段落；可选过滤 Heading/“标题”样式；可选提取表格第一列 |
| `.doc` | Word / WPS COM（pywin32） | 需要本机安装 Microsoft Word 或 WPS；若不可用，会提示另存为 `.docx` / `.txt` |

解析失败时弹窗提示“文档解析失败，请检查文件是否损坏或加密”，并回退到上一次成功加载的语录库；文件被删除或移动时显示兜底文案“语录文件走丢了，请重新设置~”，托盘图标出现红色警告角标。

文件修改保存后会自动重新解析并生效（QFileSystemWatcher + 2 秒轮询兜底）。

## 功能一览

- 随机展示，最近 20 条不重复（历史记录持久化）。
- 无边框、置顶、可拖拽，退出时记忆坐标与所在显示器；主屏顶部居中为默认位置。
- 鼠标未悬停时点击穿透；悬停后可选中/拖拽。
- 三档透明度：整体 20%–100%、背景透明度、文字透明度；可选 Win10 1809+ 毛玻璃背景（不支持时自动降级为纯色）。
- 超长文本按显示框自动折行，行数不限；仅在内容超出显示框时于末尾显示 `…`。
- 悬浮窗四边/四角可拖动调整显示框大小，字号保持不变；位置与尺寸自动记忆。
- PPT 放映 / 全屏应用自动淡出隐藏，退出后恢复。
- 显示时段（支持跨天，如 23:00–08:00）：仅在设定时段内显示，其他时间自动隐藏；起止时间相同表示全天显示。
- 贴边自动隐藏：鼠标移开收缩到屏幕顶部，悬停顶部细条平滑滑出。
- 0.3 秒淡入淡出动画。
- 独立设置面板：常规 / 外观 / 高级三个标签页，支持实时预览。
- 多显示器支持，位置按显示器名称分别记忆。

## 配置与数据

- 配置文件：`%APPDATA%\WindDailyQuote\config.json`
- 展示历史：`%APPDATA%\WindDailyQuote\history.json`

删除这两个文件即可恢复默认设置与历史。

## 打包为 EXE

```bat
py -m pip install pyinstaller==5.13.2
build.bat
```

输出为单文件 `dist\WindDailyQuote.exe`（约 43 MB，内含 Python 与 Qt 运行时，目标机无需安装 Python）。双击即可运行，开机自启会自动指向该 exe。也可手动执行：

```bat
py -m PyInstaller --noconfirm --clean --onefile --windowed --icon icon.ico --name WindDailyQuote --hidden-import docx --hidden-import win32com.client --hidden-import pythoncom --hidden-import lxml.etree main.py
```

## 自测

```bat
py selftest.py      :: 解析与历史逻辑自测
py gui_smoke.py     :: GUI 组件冒烟测试（offscreen）
```

开发验证时使用过样例文件 `C:\Users\admin\Desktop\提气寄语.docx`，可提取 53 条语录。

## 目录结构

```
main.py              入口与总控（托盘、显隐逻辑、后台解析、设置联动）
content.py           TXT/MD/DOCX/DOC 解析、随机抽取与去重
config.py            配置/历史读写
watcher.py           文件变动监听
floating_widget.py   悬浮窗：绘制、透明度、拖拽、穿透、贴边动画
settings_dialog.py   设置面板
platform_utils.py    开机自启、前台窗口检测、亚克力背景
selftest.py          解析逻辑自测
gui_smoke.py         GUI 冒烟测试
run.bat              启动脚本
build.bat            PyInstaller 打包脚本
icon.ico             应用图标
```
