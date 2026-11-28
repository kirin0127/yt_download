# YouTube 批次下載工具

把 YouTube 影片連結放進 `links.txt`，執行一次就能批次下載。腳本優先選擇可取得的最高解析度，同解析度時優先選擇較高幀率，再以 FFmpeg 將影音封裝成 MP4。影片依頻道存放，例如：

```text
downloads/@example 台灣旅行日記/台南散步 [影片ID].mp4
```

## 安裝

請先安裝 Python、FFmpeg（含 `ffprobe`），以及 Node.js 或 Deno，並確認這些工具可以從終端機執行。在專案資料夾開啟終端機，安裝 yt-dlp 和解析 YouTube 影片所需的元件：

```powershell
python -m pip install -U "yt-dlp[default]"
```

## 第一次下載

在 `download_youtube.py` 旁建立 UTF-8 編碼的 `links.txt`，每行貼上一支影片的連結。支援一般觀看網址和短網址，空白行及以 `#` 開頭的註解會自動略過。

```text
https://www.youtube.com/watch?v=jNQXAC9IVRw
```

在專案資料夾執行：

```powershell
python download_youtube.py
```

第一次會以未登入狀態下載，即使資料夾裡已有 cookies 也一樣。之後要下載新影片，直接把連結加到清單，再執行同一條指令即可。

## 補載需要登入的影片

如果 YouTube 要求登入或確認年齡，腳本會記下該影片，繼續下載其餘項目，最後列出待補載連結。

1. 保留待補載連結在 `links.txt` 中。
2. 在瀏覽器登入可觀看這些影片的 YouTube 帳號，重新匯出 Netscape 文字格式的 cookies，存到腳本旁的 `www.youtube.com_cookies.txt`。
3. 再執行 `python download_youtube.py`。腳本偵測到 cookies 檔更新後，這次只使用它補載待登入的影片。如果也加入了新連結，補載後再執行一次，就會匿名下載新影片。

## 下載紀錄

腳本用 `download_history.sqlite3` 按影片 ID 記錄進度。同一支影片即使換成短網址也會跳過；手動移動、改名或刪除已下載的 MP4，也會保留完成紀錄。

`links.txt`、匯出的 cookies、`downloads/` 和下載紀錄都已列入 `.gitignore`，只保存在本機。
