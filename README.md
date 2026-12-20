# Social Insight－社群聲量與熱門議題分析系統

輸入主題關鍵字，蒐集 YouTube 公開影片與留言，分析關鍵字、情緒與趨勢，並匯出 CSV / Excel。

## 一、執行方式（VS Code）

需要 Python 3.10 以上。用 VS Code 開啟 `social_insight` 資料夾，開啟終端機：

```bash
# 1. 建立虛擬環境
python -m venv .venv

# 2. 啟用虛擬環境
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux

# 3. 安裝套件
python -m pip install -r requirements.txt

# 4. 啟動網頁
python -m streamlit run app.py
```

瀏覽器會開啟 http://localhost:8501 。按「載入示範資料」即可體驗，不需要金鑰。

Windows 若顯示「無法載入 Activate.ps1」，在終端機先執行
`Set-ExecutionPolicy -Scope Process RemoteSigned`，再啟用一次。

## 二、申請 YouTube API 金鑰

1. 到 https://console.cloud.google.com 登入並建立專案
2. 「API 和服務」→「程式庫」→ 啟用 **YouTube Data API v3**
3. 「憑證」→「建立憑證」→「API 金鑰」，建議限制只能呼叫 YouTube Data API v3
4. 貼到網頁左側欄；或把 `.streamlit/secrets.toml.example` 複製成 `secrets.toml` 並填入

金鑰不要寫在程式裡，也不要上傳 GitHub。

配額：依官方文件，搜尋每天預設 100 次，其他讀取共用每天 10,000 單位。
https://developers.google.com/youtube/v3/determine_quota_cost

## 三、檔案結構

| 檔案 | 負責內容 |
|---|---|
| `app.py` | Streamlit 介面、圖表、文字雲 |
| `youtube_api.py` | 搜尋影片、分頁抓留言、錯誤處理 |
| `text_processing.py` | 清理、Jieba 斷詞、停用詞、詞頻 |
| `sentiment.py` | 詞典法情緒分析 |
| `analysis.py` | 串接分析流程、趨勢、匯出 |
| `database.py` | SQLite 儲存與讀取 |
| `demo_data.py` | 虛構示範資料 |
| `tests/` | 單元測試：`python -m unittest` |

資料流程：關鍵字 → API 蒐集 → SQLite → 清理與斷詞 → 情緒與趨勢 → 儀表板與匯出

## 四、情緒分析原理

1. 比對正面詞（+1）與負面詞（-1），長詞優先
2. 詞前面有程度詞（很、超、太）時乘 1.5
3. 再前面有否定詞（不、沒）時正負反轉
4. 表情符號 ±0.5
5. 總分 ≥ 0.5 為正面、≤ -0.5 為負面，其餘中立

例：「不是很好」→ 好 (+1) → 很 (×1.5) → 不是 (反轉) → -1.5 → 負面

## 五、限制（報告時請主動說明）

- 看不懂反諷、比喻與上下文，新流行語要自己加進詞典
- 只分析搜尋到的部分影片與主留言（不含回覆），不代表整體民意
- 「聲量趨勢」是抽樣留言的日期分布；選「最新留言」時容易集中在近期
- 停用詞與詞典是人工整理的，會影響結果
- 不儲存留言者名稱；資料庫超過 30 天的紀錄會在下次存取時刪除（配合 YouTube API 政策）

## 六、兩週進度建議（用來讀懂並改成自己的）

| 天數 | 工作 |
|---|---|
| 1–2 | 安裝、跑示範資料、申請金鑰 |
| 3–4 | 讀懂 `youtube_api.py`，自己印出 API 回傳的 JSON |
| 5–6 | 讀懂斷詞，依自己的主題增加停用詞與自訂詞 |
| 7–9 | 擴充情緒詞典；抓真實留言人工標記 100 則以上，記錄準確率 |
| 10–11 | 調整圖表與版面，加一個自己的功能 |
| 12–14 | 寫報告、截圖、練習口試 |

驗證時請分開「用來改詞典的留言」和「用來算準確率的留言」，否則準確率會虛高。
網頁上的標記不會自動儲存，重新整理就會消失，請把結果記下來。

## 七、口試可能被問

- **為什麼不用深度學習模型？** 詞典法不需訓練資料與 GPU，每個判斷可解釋；缺點是準確度有限，可列為未來改進。
- **為什麼斷詞前要轉簡體？** Jieba 內建詞庫以簡體為主，轉換後斷詞，再依位置切回原本的繁體字。
- **為什麼用 SQLite？** 免安裝伺服器，重新分析不用再消耗 API 配額。
