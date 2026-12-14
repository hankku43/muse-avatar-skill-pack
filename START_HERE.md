# 第一次使用

先確認環境，再投入建角。解壓或取得專案後進入含 avatar_kit.py 的目錄。依 [DEPENDENCIES.md](DEPENDENCIES.md) 完成設定，回到同一目錄執行以下指令。每一步成功再繼續。

```sh
. .venv/bin/activate
python avatar_kit.py doctor
python avatar_kit.py < job.demo.json
python avatar_kit.py < job.profile.demo.json
```

| 步驟 | 預期結果 |
| --- | --- |
| doctor | 退出碼 0、ok 為 true，角色含 demo_circle。只驗證引擎檔案條件，實際合成仍須試片 |
| 基礎 | output_root 下的 first.mp4 和 first.srt，日語問候、繁中字幕 |
| 個性 | profile-demo.mp4 和 profile-demo.srt，先側看思考，再回正。微笑未啟用 |

聽到日語台詞且嘴型有變化再回報完成。缺字型時保留外掛 SRT。重跑請複製 job 至 private/，改 output 為全新檔名，保留舊成果。測試語音須另標模擬。

## 換成自己的角色

1. 依 [建角指南](CHARACTER.md) 請使用者提供參考圖，確認預覽。若已有完整素材就直接沿用。
2. 依 [選聲與演出](PERSONALITY.md) 建立角色設定並試聽。重新執行 doctor。
3. 由 Muse 參照 [情境範本](templates/README.md) 產生 private/job.json，執行 `python avatar_kit.py < private/job.json`。使用者只需看成片並用自然語言調整。
4. 依 [發送偏好](BEHAVIOR.md) 詢問意願。套件本身不排程、不發訊息。

若只想驗證安裝，可在兩支示範完成後停止。
