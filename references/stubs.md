# 做替身：讓導覽離線、每次結果一樣

## 原則

- 替身要接在**專案自己的介面**上（Protocol、抽象類別、建構子參數、設定檔裡的類別名稱），不要 monkeypatch 深處的函式。接在介面上，使用者剛好看懂「這裡是可以換的」。
- 劇本要讓分支**一定**走到：錯誤、重試、結束、逾時。
- 替身越小越好，放在 `learn/` 的腳本裡，開頭註解寫清楚它代替了什麼。
- 替身的輸出要跟真的長得一樣（同樣的 dict 欄位、同樣的例外類別），不然使用者看到的變數是假的。

- **停在中斷點時替身不能偷跑**：替身的進度用「被呼叫幾次」推進，不要用牆鐘（例如假 Nav2 每被問一次 `done()` 車走一步）。專案自己的看門狗、逾時如果是牆鐘，停太久還是會觸發，要在導覽開頭寫出上限。

## 常見相依怎麼換

| 相依 | 做法 |
|---|---|
| LLM | 照劇本回傳訊息的模型類別；要模擬格式錯誤，就在那回合丟專案自己的例外（不要把例外物件放進會被序列化的設定裡） |
| HTTP API | 專案用 requests／httpx 的話，用 `responses`／`respx`（專案已經依賴才用），或在介面層換成回傳固定 JSON 的 client |
| 資料庫 | SQLite 記憶體資料庫＋腳本裡建表塞幾筆；ORM 專案用它的測試設定 |
| 檔案系統 | `learn/sandbox/` 當工作目錄，每次執行前內容要能預期 |
| 時間、亂數 | 固定 seed；時間用可注入的 clock，沒有就接受不固定，但說明不要寫具體時間 |
| ROS action（Nav2 等） | 換 action client：`wait_for_server`、`send_goal_async` 回已完成的 future（goal handle），`get_result_async` 回一個每被問一次就前進一步、順便呼叫 feedback callback 的 future；`cancel_goal_async` 把結果改成 CANCELED |
| 硬體、ROS、模擬器 | 在最上層的介面（例如 MCP 工具、driver 類別）換成回傳錄好資料的替身；做不到就誠實說這一段只能靜態看 |

## 例子：mini-swe-agent

專案自帶 `DeterministicToolcallModel`（測試用），直接拿來用；格式錯誤那回合繼承它，在 `query()` 丟 `FormatError`。見 `examples/mini-swe-agent/01_scripted.py`。
