# 個性轉演出
優先理解自己的 SOUL（選填）；沒有就簡短訪談（說話節奏、表情幅度、視線習慣）。
轉換為 performance_profile：pause.base_s、expression_map、gaze_map、逐句 intonation_delta。
語音：VOICEVOX 試聽選聲線與 pitch/intonation/speed，數字價格用文字。
使用者可用自然語言持續調整（「再克制一點」→ 停頓縮短、表情減少），改 profile 不改核心。
不把任何既有角色的個性套用到自己身上。

## profile 載入與優先順序
job 內嵌 profile 物件載入；lines[].intent 對應 expression_map/gaze_map/pause.after_intent_s。
優先順序：逐句顯式欄位 > profile intent 映射 > 預設。映射值 null 表示中性。
注意：expression_map 指向的表情必須有素材，否則改 null。

## 最短訪談

經同意才使用 SOUL 摘要，無需轉交全文。可直接問「希望我乾脆一點還是溫柔一點？喜歡哪個試聽聲音？要不要偶爾主動傳短片？」只問缺少的偏好。未同意主動傳送時保持關閉。

複製 job.profile.demo.json 至 private/job.json，換 character 與 output。把 performance_profile.example.json 的內容放進 job.profile，核心不會自動載入同名外部檔。think 和 warm 放在 lines[].intent。停頓只作用於句與句之間，單句不保留回答時間。逐句 intonation_delta 放在 lines[] 的各句物件上。

例如「再乾脆一點」可試著將 think 的 after_intent_s 從 0.34 改為 0.18，第二句加 intonation_delta 為 -0.05。保留上一版，聽完再決定。沒有 smile 素材可直接用 null。若指向未登記或不存在的合法表情名稱，核心會警告並回到中性。素材損毀仍須修復。

換聲線請由本機 VOICEVOX /speakers 查詢實際可用的 style_id。用同一句短台詞試聽兩種，再更新角色的 voice_hint.style_id 與 credit。local.json 的 voice_params 由本機角色共用。
