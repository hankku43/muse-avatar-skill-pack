# 安裝與故障排除

以下在專案根目錄使用 Bash。參考環境為 Linux x86-64、Python 3.12、CPU 4 核心與 8 GB RAM。依原維護者紀錄，解壓後的引擎約 4 GB，另需壓縮檔、暫存與影片空間。先用 `df -h .` 確認。引擎和字型可沿用已核實來源的本機檔案。

## 1. 準備環境

```bash
uname -m
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
ffmpeg -version
ffprobe -version
ffmpeg -hide_banner -encoders | grep -E 'libx264| aac '
mkdir -p private out fonts
```

原維護者記錄使用 Pillow 13.0.0、NumPy 2.5.5。requirements.txt 為最低版本條件。缺少 FFmpeg 或 7-Zip 時，使用環境提供的套件管理方式或參考 [FFmpeg](https://ffmpeg.org/download.html)、[7-Zip](https://www.7-zip.org/download.html)。無全域安裝權限時請用工作區的執行檔並在本次 shell 設定 PATH。

## 2. 安裝 VOICEVOX Engine

開啟 [0.26.2 官方發行頁](https://github.com/VOICEVOX/voicevox_engine/releases/tag/0.26.2)，在 Assets 選 linux-cpu-x64 原生分卷，取齊同組 .7z.001、.002 等所有檔案。不要混用 GPU 版、原始碼或 .vvppp 外掛。可用下列指令取得該次發行的精確檔名、大小、下載網址與官方提供的雜湊欄位。

```bash
python - <<'PY'
import json, urllib.request
url = "https://api.github.com/repos/VOICEVOX/voicevox_engine/releases/tags/0.26.2"
with urllib.request.urlopen(url, timeout=30) as r:
    for a in json.load(r)["assets"]:
        if "linux-cpu-x64" in a["name"] and ".7z" in a["name"]:
            print(a["name"], a["size"], a["browser_download_url"], a.get("digest"))
PY
```

下載至專用空目錄 private/download/。比對官方大小及可用的雜湊，只有第一卷要交給解壓程式，其餘放同一目錄。若系統使用 7zz，將下列 7z 替換為 7zz。

```bash
7z t private/download/*linux-cpu-x64*.7z.001 &&
7z x private/download/*linux-cpu-x64*.7z.001 -oprivate/engine
find "$PWD/private/engine" -type f -name run -print
```

保留解壓出的完整目錄結構。確認 run 來源後，若遺失執行權限，對該檔執行 chmod u+x。遇 403 或下載不完整，請使用者從上方官方頁下載完整原生分卷，在本機解壓後提供含 run 的資料夾。無法傳入或執行時，記錄阻礙並先做角色預覽。

## 3. 字型與設定

從 [google/fonts](https://github.com/google/fonts/tree/main/ofl/notosanstc) 下載 Noto Sans TC 的原始 TTF，將本機副本命名為 `fonts/NotoSansTC-Regular.ttf`。勿將網頁存成字型。可用以下命令驗證。

```bash
python -c "from PIL import ImageFont; ImageFont.truetype('fonts/NotoSansTC-Regular.ttf', 34)"
cp -n local.example.json local.json
```

編輯 local.json 的兩個絕對路徑。以下假設專案位於 /home/user/avatar-skill-pack。請依 find 的結果改成 run 的直接父目錄。

```json
{
  "voicevox_engine_dir": "/home/user/avatar-skill-pack/private/engine/linux-cpu-x64",
  "output_root": "/home/user/avatar-skill-pack/out",
  "voice_params": {"pitchScale": -0.05, "intonationScale": 0.675, "speedScale": 1.01}
}
```

回到 [首次出片](START_HERE.md)。核心會重用 127.0.0.1:50021 的既有服務，請先確認該服務可信。若沒有服務，核心會自行啟動 `./run --host 127.0.0.1 --port 50021`，並在合成後終止自己啟動的程序。若啟動失敗，可從引擎目錄手動執行該指令查看錯誤，測完按 Ctrl+C。輸出位置須可寫並支援硬連結。

## 發表配音

依 [VOICEVOX 使用條款](https://voicevox.hiroshiba.jp/term/) 與所選聲庫規約標示來源。示範設定的署名為 `VOICEVOX:東北きりたん`，換聲後請由引擎 /speakers 核對 style_id 和聲庫名稱，同步更新 credit。程式只回傳署名文字，公開時請自行放入影片或說明。請勿把下載的引擎、聲庫或字型當成專案 MIT 授權的部分一起轉發。
