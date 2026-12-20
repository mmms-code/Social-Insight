"""示範資料：全部是程式產生的虛構留言，沒有金鑰時用來展示功能。"""
import random
from datetime import datetime, timedelta, timezone

import pandas as pd

SENTENCES = [
    "人工智慧真的很實用，寫報告方便很多", "這個工具很好用，推薦給大家", "講解得很清楚，受益良多，謝謝",
    "生成式AI的進步太厲害了，很期待未來發展", "對學生學習很有幫助", "老師整理得很用心，讚👍",
    "擔心以後很多工作會被人工智慧取代", "AI常常亂講，錯誤很多，有點失望", "詐騙用AI造假聲音太可怕了",
    "版權問題很嚴重，根本是抄襲", "訂閱費太貴了，不太划算", "過度依賴AI很危險，學生都不思考了",
    "請問這個要怎麼使用？", "公司最近也開始導入ChatGPT", "下一集會介紹其他模型嗎",
    "資料中心的用電量跟碳排放也值得討論", "學校應該開課教大家使用AI工具", "我覺得不是很好用",
    "其實沒有想像中那麼可怕", "五年後回來看這支影片",
]
ENDINGS = ["", "！", "～", " 😊", "。", "，大家覺得呢"]


def make_demo(count=240, seed=42):
    rng = random.Random(seed)  # 固定亂數種子，每次展示結果相同
    now = datetime.now(timezone.utc)
    videos = pd.DataFrame([
        {"video_id": f"demo{i}", "title": f"【示範】虛構影片 {i}", "channel": "示範頻道",
         "published_at": (now - timedelta(days=14)).isoformat(), "views": 10000 * i,
         "likes": 300 * i, "comment_count": count // 3}
        for i in range(1, 4)
    ])
    comments = pd.DataFrame([
        {"comment_id": f"c{i}", "video_id": f"demo{rng.randint(1, 3)}",
         "text": rng.choice(SENTENCES) + rng.choice(ENDINGS),
         # betavariate 讓較近期的留言多一些，趨勢圖比較有起伏
         "published_at": (now - timedelta(days=14 * rng.betavariate(1, 2))).isoformat(),
         "likes": int(rng.expovariate(1 / 5))}
        for i in range(count)
    ])
    return videos, comments
