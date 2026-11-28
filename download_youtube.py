"""從同目錄的 links.txt 批次下載 YouTube 影片。"""

import io
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

try:
    from yt_dlp import YoutubeDL
    from yt_dlp.extractor.youtube import YoutubeIE
    from yt_dlp.utils import DownloadError
except ModuleNotFoundError as exc:
    if exc.name != "yt_dlp":
        raise
    sys.exit('請先安裝下載工具：python -m pip install -U "yt-dlp[default]"')


PROJECT = Path(__file__).resolve().parent
COOKIES_NAME = "www.youtube.com_cookies.txt"


def read_links():
    path = PROJECT / "links.txt"
    try:
        rows = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        sys.exit(
            f"找不到影片清單 links.txt。請在以下位置建立檔案：\n{path}\n"
            "每行貼上一個 YouTube 影片連結，存檔後再執行腳本。"
        )
    links = {}
    failed = False
    for number, row in enumerate(rows, start=1):
        url = row.strip()
        if not url or url.startswith("#"):
            continue
        if YoutubeIE.suitable(url):
            links.setdefault(YoutubeIE.extract_id(url), (url, number))
        else:
            print(f"第 {number} 行無法辨識為 YouTube 影片連結。", file=sys.stderr)
            failed = True

    if not links:
        sys.exit("請在 links.txt 每行放一個 YouTube 影片連結。")
    return links, failed


def cookie_version(path):
    # 匿名階段只比對檔案資訊，不讀取登入內容。
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return f"{stat.st_mtime_ns}-{stat.st_size}-{stat.st_ino}"


def needs_login(error):
    message = str(error).casefold().replace("’", "'")
    return any(phrase in message for phrase in (
        "sign in", "log in", "login required", "login_required",
        "authentication required", "requires authentication", "confirm your age",
        "age-restricted", "age verification", "verify your age", "private video",
        "members-only", "members only", "join this channel", "channel's members",
    ))


def download_options():
    return {
        "format": "bv*+ba/b",
        "format_sort": ["res", "fps"],
        "format_sort_force": True,
        "merge_output_format": "mp4",
        "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
        "paths": {"home": str(PROJECT / "downloads")},
        "outtmpl": {
            "default": (
                "%(uploader_id,channel_id|未知頻道)s%(channel,uploader& {}|)s/"
                "%(title).120s [%(id)s].%(ext)s"
            ),
        },
        "windowsfilenames": True,
        "noplaylist": True,
        "js_runtimes": {"deno": {}, "node": {}},
    }


def run_batch(db, links):
    db.execute("""
        CREATE TABLE IF NOT EXISTS videos (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            cookie_version TEXT
        )
    """)
    history = {
        vid: (status, version)
        for vid, status, version in db.execute("SELECT id, status, cookie_version FROM videos")
    }
    new = [vid for vid in links if vid not in history]
    pending = {
        vid: history[vid][1]
        for vid in links if vid in history and history[vid][0] == "needs_cookie"
    }

    cookies = PROJECT / COOKIES_NAME
    version = cookie_version(cookies) if pending else None
    retry = [vid for vid in pending if version is not None and pending[vid] != version]
    options = download_options()
    if retry:
        print(f"已更新 cookies，這次只補載 {len(retry)} 支需要登入的影片。", flush=True)
        options["cookiefile"] = io.StringIO(cookies.read_text(encoding="utf-8-sig"))
    elif new:
        print(f"這次以未登入狀態下載 {len(new)} 支影片。", flush=True)

    failed = False
    batch = retry or new
    if batch:
        if not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe")):
            sys.exit("請安裝 FFmpeg，並將含有 ffmpeg 和 ffprobe 的目錄加入 PATH。")
        with YoutubeDL(options) as downloader:
            for vid in batch:
                url, number = links[vid]
                try:
                    downloader.download([url])
                except DownloadError as exc:
                    if not needs_login(exc):
                        print(f"第 {number} 行下載失敗，下次可重試。", file=sys.stderr)
                        failed = True
                        continue
                    status = "needs_cookie"
                    seen_version = version if retry else cookie_version(cookies)
                    pending[vid] = seen_version
                else:
                    status = "done"
                    seen_version = None
                    pending.pop(vid, None)

                # 逐支提交，程式中斷後也保留已完成的進度。
                with db:
                    db.execute("""
                        INSERT INTO videos (id, status, cookie_version) VALUES (?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            status = excluded.status, cookie_version = excluded.cookie_version
                        WHERE videos.status != 'done'
                    """, (vid, status, seen_version))

    if pending:
        print(f"仍有 {len(pending)} 支待登入補載：")
        for vid in pending:
            print(f"  {links[vid][0]}")
        if retry and any(pending[vid] != version for vid in pending):
            print("部分影片因其他錯誤補載失敗，可用目前的 cookies 再執行一次。")
        if not retry or version in pending.values():
            print(f"請將新匯出的 cookies 存成 {COOKIES_NAME}，再執行同一支腳本。")
    elif not batch:
        print("清單中的影片都已下載。")
    if retry and new:
        print(f"另有 {len(new)} 支尚未完成匿名下載，可再執行一次。")
    return failed or bool(pending)


def main():
    links, invalid = read_links()
    with closing(sqlite3.connect(PROJECT / "download_history.sqlite3")) as db:
        failed = run_batch(db, links)
    return int(failed or invalid)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError, sqlite3.Error) as exc:
        sys.exit(f"檔案讀寫失敗：{exc}")
    except KeyboardInterrupt:
        sys.exit("下載已中斷。")
