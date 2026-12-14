---
name: understand-codebase-by-running
description: 幫使用者產生一套「開偵錯就能一步一步跑」的導覽，用來看懂一個專案（尤其是 AI 寫的程式）的架構：找出主流程、把外部相依（LLM、資料庫、網路、硬體）換成照劇本回應的替身讓它離線可重現、產生 VS Code launch.json 和附說明的中斷點清單，並實際跑一次驗證每個中斷點都會停到。使用者說「帶我用偵錯模式看懂這個專案」「understand codebase by running」「導覽這個專案」「我想一步一步看程式怎麼跑」「幫我理解這個 repo 的架構（要能實際跑）」時使用。目前只支援 Python。
---

# understand-codebase-by-running：產生可以一步一步跑的架構導覽

目標不是幫使用者除錯，而是**讓他自己開偵錯、一步一步跑、看變數，看懂架構**。AI 只負責把路鋪好：能跑、會停在對的地方、每一站說清楚要看什麼。

**對話先、文件後**：使用者不用點開文件就要看懂。架構、流程、每一關在做什麼，都在對話裡用圖＋表格講；`learn/README.md` 是之後想查的時候才開的參考。

工具在本 skill 的 `scripts/tour.py`（以下寫 `TOUR`）。完整範例在 `examples/mini-swe-agent/`。

## 流程

1. **先看懂再設計導覽**（自己讀，不要叫使用者讀）
   - 語言、入口（CLI、`main`、範例腳本）、核心迴圈或主流程、零件之間怎麼傳資料。
   - 列出外部相依：LLM／API、資料庫、網路服務、檔案系統、硬體、時間和亂數。
   - 先用文字給使用者一段 5～10 行的架構導覽（零件表＋一次主流程），讓他知道等一下要看什麼。

2. **選路線**：一條「主線」加 1～2 條「分支」。
   - 主線：最短、但會走過每個核心零件的情境。
   - 分支：錯誤處理、結束條件、重試，這些是看懂設計的關鍵，但真實執行不一定會走到，所以要用劇本讓它一定走到。

3. **做替身，讓它離線、每次一樣**（最重要，見 `references/stubs.md`）
   - 先找專案自帶的：測試用的假模型、fixture、mock、`test_*` 裡的 helper。用專案自己的最好，代表維護者認可的邊界。
   - 沒有才在 `learn/` 裡寫最小替身。**不改專案原始碼。**
   - 第 1 關一定是離線版；真實相依的版本當第 2 關（有的話）。

4. **環境**：專案已經有環境設定（conda、`env.sh`、ROS 之類要 source 的）就用專案的：寫一支 `learn/python.sh`（source 完再 `exec python "$@"`），`tour.json` 的 `python` 指到它，VS Code 和 `check` 都會用。沒有才在專案資料夾建 `.venv`、`pip install -e .`。
   - 產生的東西寫進 `.git/info/exclude`，不動 `.gitignore`。是使用者自己的 repo 時，`learn/` 先排除，問他要不要 commit。

5. **寫導覽**：`learn/0N_<名稱>.py`（每關一支，開頭註解寫這關會走過哪些回合）＋ `learn/tour.json`。
   - 每一站用 `file`＋`match`（那一行的一段文字）定位，不寫行號；同一段出現多次加 `nth`。
   - `look` 寫停下來要看哪個變數、看到什麼代表什麼；`next` 寫動作名稱「跳過」「進入」「繼續」（不寫按鍵，各編輯器按鍵不同；README 會附對照表）。
   - 一關 5～8 站。站太多就拆成兩關。
   - 站要選「分支裡面」那一行，不要選迴圈裡每拍都會判斷的條件行（例如 `if cancel_event.is_set()`）：條件行第一拍就經過，順序會錯、使用者也會一直停。
   - `nth` 是照檔案裡出現的順序算，不是照函式；不確定就先跑 `check`，它會抓。

6. **驗證**（每次改完都跑，不用等使用者說）
   ```bash
   python3 TOUR check learn/tour.json   # 每一關實際跑一次，確認每站都停到、順序對
   python3 TOUR build learn/tour.json   # 產生 learn/README.md 和 .vscode/launch.json
   ```
   - `check` 回報「經過 N 次」。N 大於 1 時要想想使用者會在這裡停幾次，說明裡要講（例如一個 `except` 子句，別種例外經過時也會停在比對那行）。
   - 有「沒停到」或「順序要調」就修劇本或換站，不要只改說明。
   - 有執行緒的程式，經過次數會隨執行速度變（例如巡檢 3～4 次），說明寫範圍，不要寫死。
   - 最後用 VS Code 內附的 debugpy 跑一次，確認從 VS Code 開偵錯那條路也通：
     `PYTHONPATH=$(ls -d ~/.vscode-server/extensions/ms-python.debugpy-*/bundled/libs | head -1) <python> -m debugpy --listen 127.0.0.1:5899 <腳本>`

7. **交付（在對話裡）**：
   - 先跑 `TOUR diagram learn/tour.json`（產生執行紀錄快取和 README 用的完整圖）。
   - 在 `tour.json` 的 `diagram.groups` 把元件收成 6～8 個方塊，畫總覽：`TOUR diagram learn/tour.json --scenario 01 --overview --max 40 --title "總覽：…" --out <暫存>/overview.svg`。
   - 用 SendUserFile（display: render）把圖送到側邊面板，對話裡貼工具印出的表格，每一列補一句「為什麼」。
   - 講完總覽，再挑這關最關鍵的一段放大：`--threads`、`--after 名字#第幾次`、`--until`、`--hide 雜訊函式`，一張最多 15 步、8 個元件。
   - 最後才說：要下哪些中斷點、按哪個設定；完整說明在 `learn/README.md`。停下來時可以把變數貼給你，你對照原始碼解說。
   - 使用者之後問「這段怎麼跑」，同樣用切片圖＋表格回答，不叫他去開文件。
   - 沒有側邊面板（例如純終端機）時，只貼表格，表格本身就要看得懂。

## 執行期循序圖

```bash
python3 TOUR diagram learn/tour.json    # 每一關實際跑一次，畫成 learn/diagrams/<id>.svg（和 .mmd），build 會嵌進 README
```

- 圖是從實際執行記下來的：只畫跨元件（模組＋類別）的呼叫，重複片段收成「×N」，每條執行緒一個顏色，替身用虛線框，例外用紅色虛線（「丟出 X」）。
- `tour.json` 的 `diagram` 設定：`start_at`（從這個呼叫開始畫，含它本身）或 `start_after`（從這個函式之後開始畫，跳過組裝）、`overview_hide`（總覽時整組不畫、當透明，例如網址、編碼、工具）、`hide`（不畫的元件或函式名，當透明：箭頭接到它的呼叫者）、`threads`（執行緒名稱開頭 → 顯示名稱）、`stub_dirs`、`skip_dirs`。
- 預設不畫的雜訊：特殊方法（`__bool__`、`__str__`…，保留 `__init__`、`__call__`）、屬性讀寫（`@property`）、特殊方法裡丟出又被接住的 KeyError／IndexError／AttributeError。資料物件多的函式庫（例如 httpx 的 URL、Headers）沒有這條會整張圖都是雜訊。
- 一般產生器被 `next()`／`.send()` 叫醒會畫成「函式名（繼續）」（例如 httpx 的認證流程：Client 把 401 交回認證產生器）；非同步協程每次 await 回來不畫。
- `notes` 的鍵依序比對：完整函式名（`Request.__init__`、`sync_auth_flow（繼續）`）、`元件.函式`、函式名。
- 先畫一次看參與者數量，超過 15 個就用 `hide` 收掉輔助元件（紀錄、設定、時間函式）。畫完自己轉成 PNG 看一次（`rsvg-convert`）。
- 切片的執行紀錄有快取（`learn/diagrams/<id>.calls.json`，寫進 `.git/info/exclude`），改了程式或劇本要加 `--refresh`。
- `groups` 的鍵照順序比對開頭，較細的（類別）放前面，較粗的（資料夾）放後面。
- 靜態架構圖不自己做：之後接 archify（見概念文件）。這張圖補的是靜態工具做不到的「實際怎麼跑、跨執行緒怎麼交接」。

## 互動網頁（逐步播放）

```bash
python3 TOUR player learn/tour.json     # 產生 learn/diagrams/player.html：每一關一個分頁
```

- 總覽（`diagram.groups`）／細節切換，點總覽的方塊會切到細節並標出裡面的元件；循序／時間軸切換（時間軸看得出哪些事同時發生）；執行緒可以點掉；上一步、下一步、播放、拖拉、鍵盤左右鍵和空白鍵。
- 每一步下方顯示：誰呼叫誰、為什麼（`diagram.notes`，鍵可以是函式名、`類別.函式`）、執行緒、時間、程式位置；導覽站所在的函式標 ★。
- `notes` 由你產生導覽時寫好（每個會出現的函式一句「為什麼」），請使用者看過再改；對話裡的表格也用同一份。
- 怎麼打開（使用者實際用過、確定可行）：VS Code 終端機在 `learn/diagrams` 跑 `python3 -m http.server 8977 --bind 127.0.0.1`，Ctrl+Shift+P 執行 `Simple Browser: Show`，網址 `http://127.0.0.1:8977/player.html`；看完 Ctrl+C。遠端連線時 VS Code 會轉送埠，本機瀏覽器也能開。不要寫「在側邊面板」：SendUserFile 的檔案出現在哪沒確認過。
- 版面要精簡：上方一行（標題、關卡下拉、切換鈕、執行緒），圖至少佔畫面高度六成。
- 改完用無頭瀏覽器點一輪（分頁、時間軸、點方塊、拖到最後）並截圖確認，console 沒有錯誤。

## 跟中斷點同步（VS Code 擴充功能，`vscode/`）

- 裝好後，偵錯停下來會自動在旁邊打開 `learn/diagrams/player.html`，跳到停下那一行所在函式的那一步、標「你在這裡」；同一個函式行數往後＝同一次呼叫（不動），同一行或更前面＝又被呼叫一次（找下一個）。在圖上點一步，編輯器跳到那段程式。
- 用偵錯設定的 `program` 對到 `tour.json` 的關卡，所以 launch.json 要用 `tour.py build` 產生的那份。
- 指令：「Understand Codebase by Running：開啟執行流程圖」「Understand Codebase by Running：重新載入執行流程圖」（重新產生 player.html 之後用）。

## 審查一個修改（code review）

導覽做好後，可以拿來看某個修改有沒有被劇本執行到：

```bash
python3 TOUR diff learn/tour.json --base main            # PR：工作目錄跟 main 比
python3 TOUR diff learn/tour.json --commit abc123         # 過去的 commit：用 git blame 對到現在的程式
python3 TOUR diff learn/tour.json --base main --md learn/out/review.md
```

- 只算函式本體裡可執行的行；測試檔另外列成「這次附的測試」。
- 「沒跑到」的修改要明白告訴使用者：導覽沒驗證到，要看測試或補一關劇本。
- 「全部跑到」也不代表每種結果都試過（只算行，不算條件的兩邊），交付時要講。

## 規則

- 要錄影或截圖時，`tour.json` 設 `"debug_console": "internalConsole"`：偵錯不開終端機，畫面上不會出現帶帳號、主機名稱、路徑的 shell 提示字元。

- 語言：`tour.json` 的 `lang`（`en` 或 `zh-TW`）決定播放器介面、循序圖標籤和產生的 README 用哪種語言；導覽內容（關卡、每站說明、notes、分組名稱）照使用者的語言寫，要公開的範例用英文。

- 對外文字（說明、README、播放器）不提特定按鍵：用「開始偵錯」「繼續」「跳過」「進入」，按鍵只放在 README 的對照表。

- 使用者的語言寫說明（`tour.json` 的文字、README）。
- 不改專案原始碼；所有東西都在 `learn/` 和 `.vscode/`。
- 第 1 關不能需要網路、API key 或特殊硬體。
- 沒驗證的不要說「會停在這裡」。
- 刪除 `learn/sandbox/` 之類的資料夾交給使用者，不要用萬用字元 `rm -rf`。
