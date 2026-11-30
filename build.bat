@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --icon icon.ico ^
  --name WindDailyQuote ^
  --hidden-import docx ^
  --hidden-import win32com.client ^
  --hidden-import pythoncom ^
  --hidden-import lxml.etree ^
  --exclude-module matplotlib ^
  --exclude-module numpy ^
  --exclude-module pandas ^
  --exclude-module sklearn ^
  --exclude-module scipy ^
  --exclude-module pygame ^
  main.py
echo.
echo 输出文件：dist\WindDailyQuote.exe
pause
