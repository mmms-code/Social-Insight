"""資料蒐集：呼叫 YouTube Data API v3 取得公開影片與留言。"""
import pandas as pd
import requests

BASE_URL = "https://www.googleapis.com/youtube/v3/"


class YouTubeError(Exception):
    """API 呼叫失敗。reason 是 Google 回傳的錯誤代碼。"""

    def __init__(self, message, reason=""):
        super().__init__(message)
        self.reason = reason


MESSAGES = {
    "quotaExceeded": "今日 API 配額已用完，請明天再試，或先使用示範資料。",
    "rateLimitExceeded": "請求太頻繁，請稍後再試。",
    "commentsDisabled": "此影片已關閉留言。",
    "badRequest": "請求被拒絕，請確認 API 金鑰是否正確。",
    "keyInvalid": "API 金鑰無效。",
    "forbidden": "沒有權限，請確認已啟用 YouTube Data API v3。",
}


def _get(endpoint, api_key, **params):
    # 金鑰放在 header 而不是網址，錯誤訊息才不會把金鑰印出來
    try:
        response = requests.get(
            BASE_URL + endpoint,
            params=params,
            headers={"X-Goog-Api-Key": api_key},
            timeout=15,
        )
    except requests.RequestException as exc:
        raise YouTubeError("無法連線到 YouTube，請檢查網路。", "network") from exc

    if response.ok:
        return response.json()

    try:
        error = response.json()["error"]
        reason = error["errors"][0]["reason"]
        detail = error.get("message", "")
    except (ValueError, KeyError, IndexError):
        reason, detail = "", ""
    message = MESSAGES.get(reason, f"YouTube API 錯誤（HTTP {response.status_code}）：{detail}")
    raise YouTubeError(message, reason)


def search_videos(api_key, keyword, max_videos=5):
    """依關鍵字搜尋影片，並補上觀看數與留言數。"""
    found = _get(
        "search", api_key, part="snippet", q=keyword, type="video",
        maxResults=max_videos, relevanceLanguage="zh-Hant", regionCode="TW",
    )
    ids = [item["id"]["videoId"] for item in found.get("items", [])]
    if not ids:
        return pd.DataFrame()

    details = _get("videos", api_key, part="snippet,statistics", id=",".join(ids))
    rows = []
    for item in details.get("items", []):
        stats = item.get("statistics", {})
        rows.append({
            "video_id": item["id"],
            "title": item["snippet"]["title"],
            "channel": item["snippet"]["channelTitle"],
            "published_at": item["snippet"]["publishedAt"],
            "views": int(stats.get("viewCount", 0)),
            "likes": int(stats.get("likeCount", 0)),
            "comment_count": int(stats.get("commentCount", 0)),
        })
    return pd.DataFrame(rows)


def fetch_comments(api_key, video_id, max_comments=100, order="time"):
    """抓取一部影片的主留言（不含回覆）。每頁最多 100 則。"""
    rows, page_token = [], None
    while len(rows) < max_comments:
        params = {
            "part": "snippet", "videoId": video_id, "order": order,
            "textFormat": "plainText",
            "maxResults": min(100, max_comments - len(rows)),
        }
        if page_token:
            params["pageToken"] = page_token
        data = _get("commentThreads", api_key, **params)

        for item in data.get("items", []):
            top = item["snippet"]["topLevelComment"]
            # 不儲存留言者名稱，避免蒐集不必要的個人資料
            rows.append({
                "comment_id": top["id"],
                "video_id": video_id,
                "text": top["snippet"]["textDisplay"],
                "published_at": top["snippet"]["publishedAt"],
                "likes": int(top["snippet"].get("likeCount", 0)),
            })

        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return rows


def collect(api_key, keyword, max_videos, max_comments, order, progress=None):
    """完整蒐集流程，回傳 (影片表, 留言表, 被略過的影片說明)。"""
    videos = search_videos(api_key, keyword, max_videos)
    comments, skipped = [], []
    for i, video in enumerate(videos.to_dict("records"), start=1):
        try:
            comments += fetch_comments(api_key, video["video_id"], max_comments, order)
        except YouTubeError as exc:
            # 配額、金鑰、網路問題要中止；單一影片的問題則跳過
            if exc.reason not in ("commentsDisabled", "videoNotFound", "processingFailure"):
                raise
            skipped.append(f"{video['title']}：{exc}")
        if progress:
            progress(i / len(videos))
    return videos, pd.DataFrame(comments), skipped
