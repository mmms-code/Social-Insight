"""把清理、斷詞、情緒分析串起來，並做趨勢統計與報表匯出。"""
import io
import re

import pandas as pd

from sentiment import classify, score_text
from text_processing import clean_text, keyword_table, tokenize

TIMEZONE = "Asia/Taipei"
COLUMNS = {
    "date": "日期", "video_title": "影片標題", "text": "原始留言", "clean": "清理後留言",
    "sentiment": "情緒", "score": "情緒分數", "likes": "按讚數",
}


def analyze(comments, videos, extra_stopwords=()):
    """輸入原始留言，回傳加上分析欄位的新資料表。"""
    if comments.empty:
        return comments
    df = comments.drop_duplicates("comment_id").copy()
    df["clean"] = df["text"].map(clean_text)
    df = df[df["clean"] != ""].copy()
    if df.empty:
        return df

    df["tokens"] = [tokenize(t, extra_stopwords) for t in df["clean"]]
    df["score"] = [score_text(t)[0] for t in df["clean"]]
    df["sentiment"] = df["score"].map(classify)
    local = pd.to_datetime(df["published_at"], utc=True).dt.tz_convert(TIMEZONE)
    df["date"] = local.dt.date
    titles = dict(zip(videos["video_id"], videos["title"]))
    df["video_title"] = df["video_id"].map(titles)
    return df.reset_index(drop=True)


def daily_trend(df):
    """每天、每種情緒的留言數（沒有留言的日期補 0）。"""
    table = pd.crosstab(pd.to_datetime(df["date"]), df["sentiment"])
    days = pd.date_range(table.index.min(), table.index.max(), freq="D")
    table = table.reindex(days, fill_value=0).reindex(columns=["正面", "中立", "負面"], fill_value=0)
    table.index.name = "日期"
    return table.reset_index().melt(id_vars="日期", var_name="情緒", value_name="留言數")


def export_table(df):
    return df[list(COLUMNS)].rename(columns=COLUMNS)


def _safe(value):
    """避免留言以 = + - @ 開頭時，被 Excel 當成公式執行。"""
    if not isinstance(value, str):
        return value
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def to_csv_bytes(df):
    # utf-8-sig 讓 Excel 開啟時中文不會亂碼
    return export_table(df).map(_safe).to_csv(index=False).encode("utf-8-sig")


def to_excel_bytes(df, videos):
    buffer = io.BytesIO()
    summary = df["sentiment"].value_counts().rename_axis("情緒").reset_index(name="留言數")
    sheets = {
        "留言明細": export_table(df),
        "情緒統計": summary,
        "熱門關鍵字": keyword_table(df["tokens"], 50),
        "每日趨勢": daily_trend(df),
        "影片清單": videos,
    }
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, table in sheets.items():
            table.map(_safe).to_excel(writer, sheet_name=name, index=False)
    return buffer.getvalue()
