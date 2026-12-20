"""Social Insight 主程式。執行方式：streamlit run app.py"""
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from wordcloud import WordCloud

import database
import youtube_api
from analysis import analyze, daily_trend, export_table, to_csv_bytes, to_excel_bytes
from demo_data import make_demo
from text_processing import keyword_table

COLORS = {"正面": "#2E9E6B", "中立": "#9AA0A6", "負面": "#D9534F"}
FONT_CANDIDATES = [
    "C:/Windows/Fonts/msjh.ttc",                                # Windows 微軟正黑體
    "/System/Library/Fonts/PingFang.ttc",                       # macOS
    "/System/Library/Fonts/STHeiti Medium.ttc",                 # macOS
    "/Library/Fonts/Arial Unicode.ttf",                         # macOS
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",   # Linux
]


def default_api_key():
    try:
        return st.secrets["YOUTUBE_API_KEY"]
    except (KeyError, FileNotFoundError):
        return os.getenv("YOUTUBE_API_KEY", "")


def find_font():
    local = sorted(Path(__file__).parent.glob("fonts/*.[ot]t[fc]"))
    return next((str(p) for p in [*local, *map(Path, FONT_CANDIDATES)] if Path(p).exists()), None)


def store(keyword, videos, comments, note):
    st.session_state["result"] = {"keyword": keyword, "videos": videos, "comments": comments, "note": note}


def sidebar():
    with st.sidebar:
        st.header("搜尋設定")
        source = st.radio("資料來源", ["示範資料", "YouTube API", "歷史紀錄"])

        if source == "示範資料":
            st.caption("程式產生的虛構留言，不需要金鑰。")
            if st.button("載入示範資料", type="primary", width="stretch"):
                store("示範資料（虛構）", *make_demo(), note="目前顯示的是虛構示範資料，不代表真實輿情。")

        elif source == "YouTube API":
            api_key = st.text_input("API 金鑰", value=default_api_key(), type="password")
            keyword = st.text_input("主題關鍵字", placeholder="例如：人工智慧、環保")
            max_videos = st.slider("影片數量", 1, 10, 5)
            max_comments = st.slider("每部影片最多留言數", 20, 500, 100, step=20)
            order = st.radio("留言排序", ["time", "relevance"],
                             format_func={"time": "最新留言", "relevance": "熱門留言"}.get)
            if st.button("開始分析", type="primary", width="stretch"):
                search(api_key.strip(), keyword.strip(), max_videos, max_comments, order)

        else:
            history = database.list_searches()
            if not history:
                st.caption("還沒有紀錄。")
            else:
                labels = {i: f"{k}（{t}）" for i, k, t in history}
                chosen = st.selectbox("選擇紀錄", list(labels), format_func=labels.get)
                if st.button("載入", type="primary", width="stretch"):
                    keyword, videos, comments = database.load_search(chosen)
                    store(keyword, videos, comments, note="這是先前儲存的資料（保留 30 天）。")

        st.divider()
        extra = st.text_input("額外停用詞（用空白分隔）", help="想從關鍵字與文字雲中排除的詞")
    return extra.split()


def search(api_key, keyword, max_videos, max_comments, order):
    if not api_key or not keyword:
        st.error("請輸入 API 金鑰與關鍵字。")
        return
    st.session_state.pop("result", None)
    bar = st.progress(0.0, text="蒐集資料中…")
    try:
        videos, comments, skipped = youtube_api.collect(
            api_key, keyword, max_videos, max_comments, order,
            progress=lambda p: bar.progress(p, text="蒐集留言中…"),
        )
    except youtube_api.YouTubeError as exc:
        st.error(str(exc))
        return
    finally:
        bar.empty()

    for message in skipped:
        st.warning(message)
    if comments.empty:
        st.warning("沒有找到可分析的留言，請換個關鍵字。")
        return
    database.save_search(keyword, videos, comments)
    store(keyword, videos, comments, note="結果只代表本次抽樣到的影片與主留言，不等於整體民意。")


def show_overview(df, videos):
    counts = df["sentiment"].value_counts().reindex(COLORS, fill_value=0)
    left, right = st.columns(2)
    with left:
        fig = px.pie(names=counts.index, values=counts.values, hole=0.5,
                     color=counts.index, color_discrete_map=COLORS, title="情緒分布")
        st.plotly_chart(fig, width="stretch")
    with right:
        words = keyword_table(df["tokens"], 15)
        fig = px.bar(words, x="出現次數", y="詞彙", orientation="h", title="熱門關鍵字 Top 15")
        fig.update_yaxes(categoryorder="total ascending")
        st.plotly_chart(fig, width="stretch")

    st.subheader("影片清單")
    table = videos.assign(url="https://www.youtube.com/watch?v=" + videos["video_id"])
    columns = ["title", "channel", "views", "likes", "comment_count"]
    config = {"title": "標題", "channel": "頻道", "views": "觀看數", "likes": "按讚數", "comment_count": "留言數"}
    if not table["video_id"].str.startswith("demo").all():
        columns.append("url")
        config["url"] = st.column_config.LinkColumn("連結", display_text="觀看")
    st.dataframe(table[columns], column_config=config, hide_index=True, width="stretch")


def show_keywords(df):
    words = keyword_table(df["tokens"], 100)
    if words.empty:
        st.info("沒有足夠的詞彙。")
        return
    font = find_font()
    if font:
        cloud = WordCloud(font_path=font, width=1200, height=550, background_color="white", random_state=42)
        cloud.generate_from_frequencies(dict(zip(words["詞彙"], words["出現次數"])))
        st.image(cloud.to_array(), width="stretch")
    else:
        st.warning("找不到中文字型：請把任一中文 .ttf/.otf/.ttc 字型放到專案的 fonts 資料夾。")
    st.dataframe(words, hide_index=True, width="stretch")


def show_trend(df):
    trend = daily_trend(df)
    total = trend.groupby("日期", as_index=False)["留言數"].sum()
    st.plotly_chart(px.line(total, x="日期", y="留言數", markers=True, title="每日留言數"), width="stretch")
    fig = px.bar(trend, x="日期", y="留言數", color="情緒", color_discrete_map=COLORS, title="每日情緒變化")
    st.plotly_chart(fig, width="stretch")
    st.caption("日期以台灣時間計算。每部影片有抓取上限，因此這是樣本趨勢，不是全部留言。")


def show_comments(df):
    chosen = st.multiselect("情緒", list(COLORS), default=list(COLORS))
    query = st.text_input("在留言中搜尋")
    view = df[df["sentiment"].isin(chosen)]
    if query:
        view = view[view["clean"].str.contains(query, case=False, regex=False)]
    st.caption(f"共 {len(view)} 則")
    st.dataframe(export_table(view.sort_values("likes", ascending=False)), hide_index=True, width="stretch")


def show_evaluation(df):
    st.write("抽樣留言讓你**自己標記**情緒，再和系統判斷比較，就能得到準確率。")
    sample = df.sample(min(30, len(df)), random_state=1)
    edited = st.data_editor(
        pd.DataFrame({"留言": sample["clean"], "人工標記": None}),
        column_config={"人工標記": st.column_config.SelectboxColumn(options=list(COLORS))},
        disabled=["留言"], hide_index=True, width="stretch",
        key=f"label_{len(df)}_{df['comment_id'].iloc[0]}",
    )
    labeled = edited["人工標記"].dropna()
    if labeled.empty:
        st.info("標記後，這裡會顯示準確率與混淆矩陣。")
        return
    # sample 與 edited 的列順序相同
    predicted = sample.loc[labeled.index, "sentiment"]
    st.metric("準確率", f"{(predicted == labeled).mean():.1%}", f"已標記 {len(labeled)} 則", delta_color="off")
    st.dataframe(pd.crosstab(labeled.rename("人工"), predicted.rename("系統")))


def main():
    st.set_page_config(page_title="Social Insight", page_icon="📊", layout="wide")
    st.title("📊 Social Insight")
    st.caption("社群聲量與熱門議題分析系統")
    extra_stopwords = sidebar()

    result = st.session_state.get("result")
    if not result:
        st.info("請從左側選擇資料來源。第一次使用可以先按「載入示範資料」。")
        return

    df = analyze(result["comments"], result["videos"], extra_stopwords)
    if df.empty:
        st.warning("清理後沒有可分析的留言。")
        return

    st.subheader(f"主題：{result['keyword']}")
    st.info(result["note"])
    a, b, c, d = st.columns(4)
    a.metric("分析留言數", f"{len(df):,}")
    b.metric("影片總觀看數", f"{int(result['videos']['views'].sum()):,}")
    c.metric("正面比例", f"{(df['sentiment'] == '正面').mean():.1%}")
    d.metric("負面比例", f"{(df['sentiment'] == '負面').mean():.1%}")

    tabs = st.tabs(["總覽", "關鍵字與文字雲", "趨勢", "留言明細", "準確度驗證", "匯出"])
    with tabs[0]:
        show_overview(df, result["videos"])
    with tabs[1]:
        show_keywords(df)
    with tabs[2]:
        show_trend(df)
    with tabs[3]:
        show_comments(df)
    with tabs[4]:
        show_evaluation(df)
    with tabs[5]:
        st.download_button("下載 CSV（留言明細）", to_csv_bytes(df), "social_insight.csv", "text/csv")
        st.download_button(
            "下載 Excel（完整報表）", to_excel_bytes(df, result["videos"]), "social_insight.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


if __name__ == "__main__":
    main()
