# Muse Avatar Skill Pack · v5.3-RC4.1

![Muse Avatar：會說話的紙頁與聲波](assets/muse-avatar-banner.png)

## 演出示範

![Muse Avatar 示範：角色開口說話並眨眼](assets/muse-avatar-demo.gif)

[開啟有聲完整版（MP4）](https://raw.githubusercontent.com/hankku43/muse-avatar-skill-pack/main/assets/muse-avatar-demo.mp4)

> **Welcome to the era of installers that end in `.md`.**

*Give your AI assistant a face, a voice, and a personality.*

給 Muse 一張立繪和一句情境，做出有日語配音、繁體中文字幕、嘴型和眨眼的短片。預設講完就收尾，不等待你回答。建角前可以先用內建圓臉試跑，不需要提供照片或 SOUL。

## 複製給 Muse

> 請閱讀我提供的專案 README.md 和 START_HERE.md，在獨立目錄按 DEPENDENCIES.md 安裝 CPU 版，先跑 doctor 和兩支示範。只從官方來源取得依賴。若受阻，說明卡點與最少需要我提供的檔案。成功後依 CHARACTER.md 用我的參考圖建角，先給我看睜眼、張嘴、閉眼預覽。按 PERSONALITY.md 問我聲線與個性，再用「今天加班太晚了，提醒我收工」做一支短片。最後詢問主動發送偏好。請勿自行讀私人記憶、上傳素材、修改全域設定、啟用排程或公開發布。

## 使用路線

1. [首次出片](START_HERE.md) · [安裝與故障排除](DEPENDENCIES.md)
2. [從一張圖建角](CHARACTER.md) · [選聲與演出](PERSONALITY.md)
3. [情境範本](templates/README.md) · [發送偏好](BEHAVIOR.md)

主要目標為有 Python、檔案操作及本機服務權限的 Muse。安裝指南以 Linux x86-64 CPU 為準。其他平台屬實驗性相容。新 Muse 帳號全程實裝仍待驗證。若環境不支援圖片編輯，需要另外提供對位圖。

## 授權與分享

本專案原創程式、文件、範例及 demo_circle 採 [MIT](LICENSE)。引擎、聲庫、字型、使用者角色與生成內容各自適用其條款。發表配音前請看[署名說明](DEPENDENCIES.md)。本包未附引擎、字型或私人角色。

RC4.1 沿用 RC4 的演出功能。新版本補齊建角與安裝文件，缺少選配表情時提示並回到中性，移除重複的本機 profile，並限制工作畫布寬度為 128 至 2048。提交前用 git status 及 git diff --cached 檢查檔案，私人工作一律放 private/。
