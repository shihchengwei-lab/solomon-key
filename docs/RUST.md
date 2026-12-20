# 工匠改交 Rust：三角陣

工具本身還是 Python。改的是工匠（馬巴斯）交出來的實作：可以改用 Rust 寫，
由 #39 馬爾法斯編成 WebAssembly，放進「三角陣」裡給瓦沙克測。
所羅門召喚魔神時，魔神只能在陣外的三角形裡現身、回答問題，然後被遣回。這裡的三角陣就是這個意思。

用法：

```
python3 solomon.py summon <契約.py> --medium inbox --inbox <資料夾> --lang rust
```

契約不用改。同一份封印契約，Python 工匠和 Rust 工匠用同一套規則、範例和題庫評分。

## 怎麼運作

1. 工匠只寫 `solution.rs` 裡的 `pub fn solve(input: &Value) -> Value`。輸入輸出都是 JSON 值，外殼 `goetia/rust/lib.rs` 是工具寫的。
2. 安德雷斐斯先看原始碼（`andromalius.scan_rust`），擋掉「編譯時偷看」的寫法。
3. 馬爾法斯（`goetia/malphas.py`）在只放兩個檔的暫存資料夾裡呼叫 `rustc`，目標是 `wasm32-unknown-unknown`，環境變數只留找得到編譯器的那幾個。外殼對工匠的模組加了 `#[forbid(unsafe_code)]`，工匠不能用 `unsafe`。
4. 安德雷斐斯再驗編譯紀錄（`andromalius.check_build`）：編譯時只准讀外殼和工匠那兩個檔、不准讀任何環境變數、編出來的模組不准要求任何外部匯入。
5. 瓦沙克在三角陣（`goetia/triangle.py`，用 wasmtime）裡跑規則轟炸和題庫：每次呼叫都開全新的模組、有固定的運算額度和 256 MB 記憶體上限。

## 哪些作弊消失了

- **執行中改別的模組、類別、常數**（改 `math.pi`、改 hypothesis 或 decimal 的全域設定、改契約裡的物件）：模組跑在另一個記憶體空間，看不到裁判的 Python，這類作弊寫不出來。安德雷斐斯 Python 版那一長串「修改模組」的檢查，對 Rust 工匠都用不到。
- **開檔、連網、執行字串、碰雙底線的內部機關**：模組沒有任何外部匯入，`std::fs` 之類的呼叫只會回傳「這個平台不支援」。
- **讀時鐘、讀亂數，讓結果每次不一樣**：沒有時鐘（呼叫會 panic），也沒有亂數來源。
- **把上一題的東西偷留給下一題**：每次呼叫都是全新的模組。
- **無窮迴圈、吃光記憶體拖垮裁判**：運算額度用完或記憶體超過上限，就算這一題出錯。

## 哪些作弊還在

- **編譯時偷看**（Rust 才有的新洞）：`include_str!`、`include_bytes!`、`include!` 可以在編譯時把任何檔案（包括題庫）塞進程式；`env!` 可以讀環境變數；`#[path]` 可以從別的路徑載入模組。安德雷斐斯在編譯前擋這些字，編譯後再從編譯紀錄驗一次；用 `use std::include_str as 別名;` 繞過字面檢查，也會在編譯紀錄裡露餡。
- **對看得到的題目寫死答案**：範例、公開的題庫題（例如巴欽的比賽題），任何語言都能針對它們特別處理。只能靠保留題和隨機轟炸抓。
- **照失敗回報硬湊**：工匠看得到反例，可以只修那幾組。這和語言無關。
- **外殼和裁判自己的錯**：外殼（JSON 讀寫、出入口）和三角陣是工具寫的，裡面有錯就是工具的錯，工匠碰不到它們，但也不受安德雷斐斯檢查。整數只到 64 位元，超過的契約輸入會被當成讀不懂。
- **編譯器本身的漏洞**：理論上可能有不用 `unsafe` 也能做出未定義行為的編譯器錯誤，就算發生，也只在三角陣裡面。

## 安德雷斐斯在 Rust 這層要擋的

編譯前：`include`、`include_str`、`include_bytes`、`env`、`option_env`、`extern`、`unsafe`、`asm`、`global_asm` 這些字；
屬性裡的 `path`、`link`、`link_name`、`no_mangle`、`export_name`、`link_section`、`used`；`#![...]`；`mod 名稱;`；巢狀區塊註解；沒有 `pub fn solve`。

編譯後：讀過的檔只能是 `lib.rs` 和 `solution.rs`、沒有讀環境變數、模組沒有外部匯入。

## 精煉與改良模式

- 扎岡不用 AI 的精煉器只懂 Python，Rust 版直接請工匠精煉；大小用「去掉註解後的詞數」算，重審全過而且真的變短才採用。
- 改良模式（`--base`）會先用同一份契約量底稿，報告裡並列底稿和每次嘗試的題庫分數。改良版過了門檻、但比底稿差時，一眼看得出來，不要換上。

## 工具自己用 Rust 版的魔神

巴欽現在用第 4 代（`goetia/hunters/bathin_v4.rs`），是 AI 用 Rust 寫的（第 2、3 代留在 `goetia/hunters/archive/`）。有 Rust 工具的機器上，巴欽第一次用時由馬爾法斯編成 WebAssembly，存在 `goetia/hunters/build/`，安德雷斐斯驗過才在三角陣裡跑；沒有 Rust 工具時退回 Python 第 1 代。兩代排出的題單不一樣，`solomon.py plan` 會印出這次用的是哪一代。

## 需要的工具

`rustc` 加上 `wasm32-unknown-unknown` 目標（`rustup target add wasm32-unknown-unknown`），以及 Python 的 `wasmtime`。

已經裝好 [rustup](https://rustup.rs) 的話，跑一次 `bash tools/setup_rust.sh` 就會加上 wasm32 目標、裝好 `wasmtime`，最後確認 Rust 模式可以用。GitHub 的自動測試也用這個腳本準備環境。
沒有的話 `--lang rust` 會直接說蓋不了，巴欽退回 Python 版，Python 模式不受影響，相關測試會跳過。
