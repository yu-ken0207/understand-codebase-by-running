# understand-codebase-by-running

[English](README.md)

**把一個看不懂的 Python 專案，變成可以一步一步跑的導覽，旁邊畫出實際發生了什麼。**

*導覽*是幾個實際執行真正程式碼的小情境，加上值得停下來的中斷點，每一站寫好要看什麼。LLM API、資料庫這類外部服務換成*替身*：照劇本回應的小假貨，所以每次都離線、結果一樣。AI 寫程式助理幫你寫好，你在偵錯器裡一步一步跑。

### ▶ [在瀏覽器試範例](https://yu-ken0207.github.io/understand-codebase-by-running/)

不用安裝，一步一步看 httpx 收到 401 後重送請求，或[看 47 秒的示範影片](docs/demo.mp4)。用在自己的程式要有 Python；要跟著偵錯器的面板，要有 VS Code。

![偵錯器停在 httpx 裡，旁邊的圖跳到對應的那一步](docs/images/follow.gif)

*上圖：偵錯器停在 httpx 裡，右邊的圖跳到對應的那一步，標出你在哪裡。*

## 為什麼

讀程式碼只能知道「可能」怎麼跑；實際跑一次，才看得到「真的」怎麼跑：哪個物件呼叫哪個、在哪條執行緒、照什麼順序、例外到底丟到哪裡。這個專案從實際執行的紀錄畫出這些，不是讀原始碼推測。

適合用在：要看懂不是自己寫的程式（包括 AI 幫你寫的），或審查一個修改時，想知道改過的那幾行到底有沒有被執行到。

## 做什麼

- **能實際跑的導覽**：選一個情境寫成小腳本，把外部服務（LLM API、網路、機器人、資料庫）換成照劇本回應的替身，每次都離線、結果一樣；列出要下的中斷點和每一站要看什麼。
- **驗證過的中斷點**：`tour.py check` 實際跑每一關，確認每個中斷點真的停得到、順序也對；停不到的會直接列出來。
- **執行期循序圖**：`tour.py diagram` 記下實際的呼叫畫成圖：每條執行緒一個顏色、重複的片段收成「×N」、替身另外標示、例外畫虛線、跟產生器來回交棒的程式（像 httpx 的認證）畫成「繼續」。
- **互動播放器**：`tour.py player` 產生一個 HTML 檔：上一步、下一步、總覽／細節、循序／時間軸（看得出哪些事同時發生），每一步都有說明。
- **跟著偵錯器走**：VS Code 擴充功能在編輯器旁邊打開播放器；偵錯停下時，圖跳到對應的那一步並標出「你在這裡」；在圖上點一步，編輯器跳到那段程式。
- **審查修改用的涵蓋報告**：`tour.py diff --base main` 列出改過的行哪些有被劇本跑到、哪些沒有。[看一個 httpx commit 的真實範例](docs/review-example.md)。

![httpx 收到 401 Digest 挑戰後重送請求的執行期循序圖](docs/images/sequence-diagram.png)

![播放器一步一步看 httpx 的 Digest 認證](docs/images/player.png)

## 跟同類工具比

| 工具 | 怎麼產生 | 能不能很快涵蓋整個 repo | 每個專案的設定 | code review 能做什麼 | 會不會實際執行 | 會不會跟著偵錯器 |
|---|---|---|---|---|---|---|
| [CodeTour](https://github.com/microsoft/codetour) | 人工手寫導覽 | 不能 | 要手寫導覽 | 沒有 | 不會 | 不會 |
| [archify](https://github.com/tt-a1i/archify) | AI 讀 repo 畫圖 | 能 | 指向 repo 就好 | 在架構圖上走一遍 PR | 不會 | 不會 |
| [Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) | AI 知識圖和導覽 | 能 | 在 repo 跑一個指令 | 在知識圖上看修改影響 | 不會 | 不會 |
| [noodles](https://github.com/unslop-xyz/noodles) | tree-sitter 呼叫圖加 LLM 畫圖 | 能 | 指向 repo 就好 | PR 分析 | 不會 | 不會 |
| understand-codebase-by-running | 用替身實際跑情境，記下真的發生的呼叫 | 不能，只涵蓋寫成情境的路線 | 情境，加上外部服務的替身 | 改過的行有沒有被情境跑到 | 會 | 會（VS Code） |

**想很快拿到整個 repo 的地圖**（尤其大型專案）就用靜態工具。**少數幾條非看懂不可、或要審查的路線**用這個：涵蓋的少很多，但圖上每一步都真的發生過，在偵錯器裡看得到真的值。兩種可以一起用。

## 審查一個修改

```bash
python3 scripts/tour.py diff <專案>/learn/tour.json --base main
```

報告列出每個改過的函式，以及改過的行有哪些被情境跑到。沒跑到的行，導覽沒有驗證到，要看測試或請人補一關情境。跑到也不代表正確：一行跑到了，裡面的條件可能永遠只走同一邊。[真實範例和怎麼看](docs/review-example.md)。

## 成本和可信度

- **值不值得用在你的專案？** 數一數主流程會碰到幾種外部的東西（資料庫、HTTP API、LLM、佇列、硬體、時間）。每一種先看專案的測試有沒有已經做好的假貨，有的話幾乎不花功夫；沒有的每一種都要寫替身，那就是大部分的工作。[各種替身怎麼做](skills/understand-codebase-by-running/references/stubs.md)。
- **寫導覽**：慢的是外部服務的替身。專案自己有測試替身的（httpx 有 `MockTransport`）很快；要接 ROS 和模擬器的機器人用戶端就花了久很多。大部分由 AI 寫，但情境腳本和替身要自己看過。
- **`check` 證明了什麼**：每一關實際跑一次，確認每個中斷點照順序停得到。它不證明說明寫得對；AI 寫的說明要人看。
- **CI**：中斷點沒停到或順序錯時，`tour.py check` 會回傳失敗，可以放進 CI，程式改了而導覽沒跟上時會被抓到。
- **速度**：追蹤會讓每一行 Python 變慢。httpx 範例正常跑 0.05 秒，`check` 大約 0.4 秒，記錄呼叫大約 0.5 秒（慢 8 到 10 倍），情境要寫短。

## 快速開始

**先跑範例**（clone httpx、在虛擬環境安裝、檢查每個中斷點、產生播放器，一行完成）：

```bash
git clone https://github.com/yu-ken0207/understand-codebase-by-running
bash understand-codebase-by-running/examples/httpx/setup.sh
```

Windows（PowerShell）的第二行改成 `powershell -ExecutionPolicy Bypass -File understand-codebase-by-running\examples\httpx\setup.ps1`，本頁的 `python3` 都改成 `python`。

**再用在自己的專案。** 需要：Python 3.9 以上，Linux、macOS、Windows 都可以；要偵錯和用面板的話，VS Code 加 Python 擴充功能。

1. **產生導覽**，放在 `<專案>/learn/`，三種方式擇一：
   - **Claude Code**：安裝外掛，打開專案，請它產生可以實際跑的導覽。
     ```
     /plugin install understand-codebase-by-running --marketplace yu-ken0207/understand-codebase-by-running
     ```
     2.1.275 以前的版本先執行 `/plugin marketplace add yu-ken0207/understand-codebase-by-running`，再執行 `/plugin install understand-codebase-by-running@understand-codebase-by-running`。
   - **其他 AI 助理**（Cursor、Copilot、Codex 等）：把 [`SKILL.md`](skills/understand-codebase-by-running/SKILL.md) 當成指示交給它，請它照著做。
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
     `script` 跑一個情境；`match` 是要停的那一行上的一段文字（不寫行號，程式改版也不會跑掉）。資料庫、HTTP API、LLM、硬體怎麼換成替身，見[替身做法](skills/understand-codebase-by-running/references/stubs.md)。完整範例：[`examples/`](examples/)。
2. **驗證和產生**：工具只需要 Python，不用裝其他套件。可以照下面在這個 repo 裡執行，也可以 `pip install understand-codebase-by-running`，之後用 `ucbr` 取代 `python3 scripts/tour.py`。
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
4. **面板（選用）**：從 Visual Studio Marketplace 安裝 [Understand Codebase by Running](https://marketplace.visualstudio.com/items?itemName=yu-ken0207.understand-codebase-by-running)，或在 VS Code 的「擴充功能」搜尋這個名稱。之後偵錯停下時，播放器會在編輯器旁邊打開。不能連網的電腦，可以從每個 [Release](https://github.com/yu-ken0207/understand-codebase-by-running/releases) 下載 `.vsix` 檔安裝。

## 範例

- [`examples/httpx`](examples/httpx)：一個 GET 請求、401 之後重送的 Digest 認證、轉址後出錯。用 httpx 自帶的 `MockTransport` 當替身。
- [`examples/mini-swe-agent`](examples/mini-swe-agent)：照劇本回應的模型推動 agent 迴圈，包含格式錯誤和送出兩條路。

## 現況與限制

- 早期版本，在三個專案上驗證過（一個寫程式的 agent、一個 HTTP 函式庫、一個 ROS 2 機器人用戶端）。
- 只支援 Python（`sys.settrace`）。多執行緒會追蹤，每條執行緒一個顏色；`asyncio` 的協程只畫開始那一次，`await` 回來不畫。子行程不追蹤。
- 播放器、循序圖、產生的 README 和命令列訊息有英文和繁體中文（`tour.json` 的 `lang`）。skill 會照使用者的語言寫導覽內容。
- 小資料物件很多的函式庫（例如 httpx 的 URL、Headers）畫出來的圖會很雜；特殊方法和屬性預設就不畫，其餘用 `tour.json` 的 `diagram.hide`、`overview_hide` 收掉。
- 停在中斷點時，程式裡的計時器還在跑；停太久可能觸發專案自己的逾時。

## 授權

[Apache-2.0](LICENSE)
