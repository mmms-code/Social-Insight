
import subprocess
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent

try:
    import jieba, opencc, openpyxl, pandas, plotly, requests, streamlit, wordcloud
except ImportError:
    print("第一次執行，正在安裝套件，請等幾分鐘…")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(folder / "requirements.txt")])

print("啟動中…要停止請在終端機按 Ctrl + C")
subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py", "--server.address=localhost"], cwd=folder)
