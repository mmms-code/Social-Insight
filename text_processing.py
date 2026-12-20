"""文字處理：清理留言、中文斷詞、移除停用詞、統計關鍵字。"""
import html
import logging
import re
from collections import Counter

import jieba
import pandas as pd
from opencc import OpenCC

jieba.setLogLevel(logging.WARNING)
_t2s = OpenCC("t2s")

# jieba 不認識的新詞，可以自己加在這裡
CUSTOM_WORDS = ["人工智能", "人工智慧", "生成式", "ChatGPT", "環保", "碳排放", "塑膠袋", "台灣", "臺灣", "網紅", "下一集"]
for _word in CUSTOM_WORDS:
    jieba.add_word(_t2s.convert(_word))

STOPWORDS = """
的 了 是 我 你 他 她 它 們 我們 你們 他們 大家 自己 這 那 這個 那個 這些 那些 這樣 那樣 這種 那種
一個 一下 一些 一樣 一直 一定 什麼 怎麼 為什麼 如何 哪裡 有 沒 沒有 不 不是 就 就是 也 都 還 還是
又 再 很 太 更 最 非常 真的 真是 其實 覺得 感覺 可以 可能 可是 但 但是 不過 因為 所以 如果 雖然
然後 而且 或是 或者 還有 已經 現在 時候 知道 看到 看看 出來 起來 下去 應該 需要 不要 不會 不能 只是
只有 只要 比較 對於 關於 根本 完全 直接 一點 有點 東西 地方 事情 問題 影片 頻道 留言 訂閱 喜歡
啊 啦 喔 哦 嗎 呢 吧 呀 耶 欸 唉 哈 哈哈 哈哈哈 XD 呵呵 的話 來說 以及 並且 之後 之前 之類 透過 進行
很多 常常 那麼 這麼 有些 一些些 以後 最近 其他 請問 這支 下一集
the a an and or of to is are was be in on for it this that you i we they so but not with
"""
_STOPWORDS = {_t2s.convert(w).lower() for w in STOPWORDS.split()}


def clean_text(text):
    """移除網址、HTML 標籤、@帳號、時間戳記與多餘空白。"""
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"(https?://|www\.)[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+", " ", text)
    text = re.sub(r"@[\w.\-]+", " ", text)
    text = re.sub(r"\b\d{1,2}:\d{2}(:\d{2})?\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text, extra_stopwords=()):
    """中文斷詞。jieba 詞庫以簡體為主，先轉簡體斷詞，再切回原本的繁體字。"""
    simplified = _t2s.convert(text)
    # 繁轉簡通常一字對一字；長度不同時就直接用原文斷詞
    target = simplified if len(simplified) == len(text) else text
    extra = {_t2s.convert(w).lower() for w in extra_stopwords}

    words = []
    for word, start, end in jieba.tokenize(target):
        key = _t2s.convert(word).lower()
        if len(key) < 2 or key in _STOPWORDS or key in extra:
            continue
        if not re.search(r"[A-Za-z\u4e00-\u9fff]", key):  # 略過純數字、符號
            continue
        original = text[start:end]
        if original.isascii():  # 英文統一大小寫，短縮寫用大寫（AI、API）
            original = original.upper() if len(original) <= 3 else original.lower()
        words.append(original)
    return words


def keyword_table(token_lists, top_n=30):
    """統計熱門詞彙：總出現次數，以及有幾則留言提到。"""
    total, per_comment = Counter(), Counter()
    for tokens in token_lists:
        total.update(tokens)
        per_comment.update(set(tokens))
    rows = [(w, c, per_comment[w]) for w, c in total.most_common(top_n)]
    return pd.DataFrame(rows, columns=["詞彙", "出現次數", "出現留言數"])
