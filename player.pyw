from pathlib import Path
import sys
import traceback
import ctypes
import os

base = Path(__file__).resolve().parent
os.chdir(base)
if sys.stdout is None:
    sys.stdout = open(os.devnull,"w")
if sys.stderr is None:
    sys.stderr = sys.stdout

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PlayerK.Desktop")
    from player import main
    main()
except Exception:
    ctypes.windll.user32.MessageBoxW(None,traceback.format_exc(),"PlayerK 启动失败",16)
