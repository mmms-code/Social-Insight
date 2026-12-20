"""情緒分析：詞典法（正負面詞 + 否定詞 + 程度詞）。

優點是每個判斷都能解釋；缺點是看不懂反諷與上下文。
"""
import re

from opencc import OpenCC

_t2s = OpenCC("t2s")

POSITIVE = """
喜歡 很棒 超棒 好棒 棒 讚 超讚 好看 好聽 好用 好吃 厲害 優秀 精彩 實用 有用 有趣 好玩 開心 快樂
高興 感謝 謝謝 感恩 支持 推薦 期待 方便 進步 清楚 詳細 用心 認真 專業 受益 收穫 學到 幫助 有幫助
感動 溫暖 可愛 漂亮 美麗 舒服 滿意 成功 值得 正確 同意 認同 贊成 加油 愛了 最愛 神器 強大 優質
便利 安心 放心 佩服 尊敬 驚艷 療癒 划算 貼心 順暢 流暢 穩定 不錯 好 不得了 太神
good great nice love awesome amazing thanks helpful useful
"""

NEGATIVE = """
討厭 難看 難聽 難用 難吃 很爛 超爛 爛 糟 糟糕 差勁 很差 太差 垃圾 廢物 無聊 無趣 失望 生氣 憤怒
火大 氣死 噁心 可怕 恐怖 害怕 擔心 憂心 焦慮 難過 傷心 痛苦 可惜 遺憾 後悔 浪費 麻煩 困難 危險
嚴重 失敗 錯誤 騙 詐騙 騙人 假的 造假 抄襲 侵權 污染 破壞 失業 取代 威脅 風險 濫用 誤導 離譜
誇張 傻眼 無言 崩潰 受不了 不爽 反感 抵制 反對 批評 抱怨 浮誇 業配 坑 貴 太貴 卡頓 當機 不行 鬼扯
bad hate terrible worst awful boring scam fake
"""

# 含有情緒字、但其實沒有情緒的詞，先比對掉避免誤判
IGNORE = "好像 好奇 好多 好幾 剛好 只好 正好 最好 好了 好嗎 好不好 友好度 愛好 貴公司 貴校"

NEGATORS = ["不", "沒", "無", "別", "非", "未", "不是", "沒有", "不太", "並不"]
INTENSIFIERS = ["很", "超", "非常", "太", "真", "好", "極", "特別", "十分", "超級"]
EMOJI_POS = "👍❤😍🥰😊😄👏🎉💖🔥"
EMOJI_NEG = "👎😡😠😢😭🤮💩😱😞🙄"


def _s(text):
    return _t2s.convert(text).lower()


def _build_lexicon():
    lexicon = {_s(w): 0 for w in IGNORE.split()}
    lexicon.update({_s(w): 1 for w in POSITIVE.split()})
    lexicon.update({_s(w): -1 for w in NEGATIVE.split()})
    return lexicon


LEXICON = _build_lexicon()
# 長的詞排前面，確保「不錯」不會被拆成「不」+「錯」
_PATTERN = re.compile("|".join(
    rf"\b{re.escape(w)}\b" if w.isascii() else re.escape(w)
    for w in sorted(LEXICON, key=len, reverse=True)
))
_NEGATORS = tuple(_s(w) for w in NEGATORS)
_INTENSIFIERS = tuple(_s(w) for w in INTENSIFIERS)


def score_text(text):
    """回傳 (分數, 命中的詞)。分數 > 0 偏正面，< 0 偏負面。"""
    score, hits = 0.0, []
    # 依標點分句，否定詞不會跨句影響
    for clause in re.split(r"[，。！？、；,.!?;\n ]+", _s(str(text))):
        for match in _PATTERN.finditer(clause):
            weight = LEXICON[match.group()]
            if weight == 0:
                continue
            before = clause[:match.start()]
            # 先剝掉緊鄰的程度詞，例如「不是很好」
            for word in _INTENSIFIERS:
                if before.endswith(word):
                    weight *= 1.5
                    before = before[: -len(word)]
                    break
            if before.endswith(_NEGATORS):
                weight *= -1
            score += weight
            hits.append(match.group())

    for char in str(text):
        if char in EMOJI_POS:
            score += 0.5
        elif char in EMOJI_NEG:
            score -= 0.5
    return round(score, 2), hits


def classify(score, threshold=0.5):
    if score >= threshold:
        return "正面"
    if score <= -threshold:
        return "負面"
    return "中立"
