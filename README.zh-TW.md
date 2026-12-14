# understand-codebase-by-running

[English](README.md)

**把一個看不懂的 Python 專案，變成可以一步一步跑的導覽，旁邊畫出實際發生了什麼。**

*導覽*是幾個實際執行真正程式碼的小情境（LLM API、資料庫這類外部服務換成替身，所以每次都離線、結果一樣），加上值得停下來的中斷點，每一站寫好要看什麼。AI 寫程式助理幫你寫好，你在偵錯器裡一步一步跑。

### ▶ [在瀏覽器直接試](https://yu-ken0207.github.io/understand-codebase-by-running/)，不用安裝

一步一步看 httpx 收到 401 後重送請求，或[看 47 秒的示範影片](docs/demo.mp4)。

![偵錯器停在 httpx 裡，旁邊的圖跳到對應的那一步](docs/images/follow.gif)

*上圖：偵錯器停在 httpx 裡，右邊的圖跳到對應的那一步，標出你在哪裡。*

## 為什麼

讀程式碼只能知道「可能」怎麼跑；實際跑一次，才看得到「真的」怎麼跑：哪個物件呼叫哪個、在哪條執行緒、照什麼順序、例外到底丟到哪裡。這個專案從實際執行的紀錄畫出這些，不是讀原始碼推測。

適合用在：要看懂不是自己寫的程式（包括 AI 幫你寫的），或審查一個修改時，想知道改過的那幾行到底有沒有被執行到。

## 做什麼

- **能實際跑的導覽**：選一個情境寫成小腳本，把外部服務（LLM API、網路、機器人、資料庫）換成照劇本回應的替身，每次都離線、結果一樣；列出要下的中斷點和每一站要看什麼。
- **驗證過的中斷點**：`tour.py check` 實際跑每一關，確認每個中斷點真的停得到、順序也對；停不到的會直接列出來。
- **執行期循序圖**：`tour.py diagram` 記下實際的呼叫畫成圖：每條執行緒一個顏色、重複的片段收成「×N」、替身另外標示、例外畫虛線、產生器的來回（`.send()`）畫成「繼續」。
- **互動播放器**：`tour.py player` 產生一個 HTML 檔：上一步、下一步、總覽／細節、循序／時間軸（看得出哪些事同時發生），每一步都有說明。
- **跟著偵錯器走**：VS Code 擴充功能在編輯器旁邊打開播放器；偵錯停下時，圖跳到對應的那一步並標出「你在這裡」；在圖上點一步，編輯器跳到那段程式。
- **審查修改用的涵蓋報告**：`tour.py diff --base main` 列出改過的行哪些有被劇本跑到、哪些沒有。

![httpx 收到 401 Digest 挑戰後重送請求的執行期循序圖](docs/images/sequence-diagram.png)

![播放器一步一步看 httpx 的 Digest 認證](docs/images/player.png)

## 跟同類工具比

| 工具 | 怎麼產生 | 會不會實際執行 | 會不會跟著偵錯器 |
|---|---|---|---|
| [CodeTour](https://github.com/microsoft/codetour) | 人工手寫導覽 | 不會 | 不會 |
| [archify](https://github.com/tt-a1i/archify) | AI 讀 repo 畫架構圖；PR 導覽 | 不會 | 不會 |
| [Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) | AI 知識圖、導覽、修改影響分析 | 不會 | 不會 |
| [noodles](https://github.com/unslop-xyz/noodles) | tree-sitter 呼叫圖加 LLM 畫圖 | 不會 | 不會 |
| understand-codebase-by-running | 用替身實際跑情境，記下真的發生的呼叫 | 會 | 會（VS Code） |

靜態工具一下子就能涵蓋整個 repo；這個工具涵蓋的路線比較少，但圖上的每一步都真的發生過。

## 快速開始

**先跑範例**（clone httpx、在虛擬環境安裝、檢查每個中斷點、產生播放器，一行完成）：

```bash
git clone https://github.com/yu-ken0207/understand-codebase-by-running
bash understand-codebase-by-running/examples/httpx/setup.sh
```

**再用在自己的專案。** 需要：目標專案用 Python 3.11 以上；要偵錯和用面板的話，VS Code 加 Python 擴充功能。

1. **產生導覽**，放在 `<專案>/learn/`，三種方式擇一：
   - **Claude Code**：把這個資料夾複製或連結到 `~/.claude/skills/understand-codebase-by-running`，打開專案，請它產生可以實際跑的導覽。
   - **其他 AI 助理**（Cursor、Copilot、Codex 等）：把 [`SKILL.md`](SKILL.md) 當成指示交給它，請它照著做。
   - **自己寫**：每個情境寫一支小腳本，加上像這樣的 `tour.json`：
     ```json
     {
       "title": "Understand myproject by running it",
       "lang": "zh-TW",
       "python": ".venv/bin/python",
       "scenarios": [
         {"id": "01", "name": "第 1 關：一個請求", "script": "learn/01_one_request.py"}
       ],
       "stops": [
         {"scenario": "01", "file": "myproject/server.py", "match": "response = self.handle(request)",
          "look": "處理之前 `request` 裝了什麼", "next": "進入"}
       ]
     }
     ```
     `script` 跑一個情境；`match` 是要停的那一行上的一段文字（不寫行號，程式改版也不會跑掉）。資料庫、HTTP API、LLM、硬體怎麼換成替身，見[替身做法](references/stubs.md)。完整範例：[`examples/`](examples/)。
2. **驗證和產生**：
   ```bash
   # 每個中斷點都停得到、順序對嗎
   python3 scripts/tour.py check   <專案>/learn/tour.json
   # learn/README.md 和 .vscode/launch.json
   python3 scripts/tour.py build   <專案>/learn/tour.json
   # 循序圖（SVG 和 Mermaid）
   python3 scripts/tour.py diagram <專案>/learn/tour.json
   # learn/diagrams/player.html
   python3 scripts/tour.py player  <專案>/learn/tour.json
   ```
3. **偵錯**：用 VS Code 開啟專案，在「執行與偵錯」選一關，下好列出的中斷點，開始偵錯。
4. **面板（選用）**：執行 `Developer: Install Extension from Location...`，選 [`vscode/`](vscode/) 資料夾。之後偵錯停下時，播放器會在編輯器旁邊打開。想要安裝檔的話，執行 `python3 scripts/build_vsix.py vscode understand-codebase-by-running.vsix`（不需要 Node）。

## 範例

- [`examples/httpx`](examples/httpx)：一個 GET 請求、401 之後重送的 Digest 認證、轉址後出錯。用 httpx 自帶的 `MockTransport` 當替身。
- [`examples/mini-swe-agent`](examples/mini-swe-agent)：照劇本回應的模型推動 agent 迴圈，包含格式錯誤和送出兩條路。

## 現況與限制

- 早期版本，在三個專案上驗證過（一個寫程式的 agent、一個 HTTP 函式庫、一個 ROS 2 機器人用戶端）。
- 只支援 Python（`sys.settrace`）。
- 播放器、循序圖、產生的 README 和命令列訊息有英文和繁體中文（`tour.json` 的 `lang`）。skill 會照使用者的語言寫導覽內容。
- 有些專案要先設定自己的雜訊規則（`diagram.hide`、`overview_hide`），圖才好讀。
- 停在中斷點時，程式裡的計時器還在跑；停太久可能觸發專案自己的逾時。

## 授權

[Apache-2.0](LICENSE)
