# 所羅門的小鑰匙 · Solomon's Key

**給 AI 寫的程式一份可執行的驗收契約。** 你定義規則、範例和輸入範圍，AI 寫實作，裁判用屬性測試（property-based testing）判程式行為。不通過就交回能重跑的反例；判分不靠另一個 AI 猜。

> **Solomon's Key is a contract-first test harness for AI-written code.** Seal rules and examples, run deterministic property-based tests, and replay the counterexamples. It also has a state-aware test generator and an optional Rust/WebAssembly execution path.

[![tests](https://github.com/shihchengwei-lab/solomon-key/actions/workflows/tests.yml/badge.svg)](https://github.com/shihchengwei-lab/solomon-key/actions/workflows/tests.yml) · [快速開始](#五分鐘跑起來) · [使用指南](docs/GUIDE.md) · [English guide](docs/OVERVIEW.en.md)

![戴著印戒的手在契約上留下紅蠟印，三角陣裡的魔神將另一張紙遞出陣線。](docs/assets/sealing-the-contract-ring-a585961d.webp)

**先封契約、再召喚、最後試煉。** 瓦沙克用屬性測試找反例；如果你手上有一張狀態表，巴欽可以另外排出要走哪些事件路線。魔神是工具的名字，契約才是它們的工作範圍。

## 安裝

```sh
python3 -m pip install "solomon-key[all] @ git+https://github.com/shihchengwei-lab/solomon-key@v1.1.0"
solomon --version
```

裝好後有 `solomon`（等於下面的 `python3 solomon.py`）和 `solomon-mcp`（MCP 服務）兩個指令。需要 Python 3.12 以上。只要 Python 部分可以不加 `[all]`；`[rust]` 只裝 Rust 模式要的 wasmtime，`[mcp]` 只裝 MCP 服務要的套件。範例契約和示範腳本在原始碼裡，要跑示範請照下一節把專案下載下來。穩定版與 `main` 尚未發版的差異見 [`CHANGELOG.md`](CHANGELOG.md)。

## 五分鐘跑起來

以下示範用 Python 3.12 和 Bash；Windows 可以用 WSL。它會用預先寫好的答案走完試煉，**不用模型帳號，也不用 Rust 工具鏈**。

```sh
git clone https://github.com/shihchengwei-lab/solomon-key.git
cd solomon-key
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install .
bash run_demo.sh
```

要用 Rust 模式（`--lang rust`）：先裝 [rustup](https://rustup.rs)，再跑 `bash tools/setup_rust.sh`，詳見 [`docs/RUST.md`](docs/RUST.md)。

要跑專案自己的測試：`python3 -m pip install pytest`，再跑 `python3 -m pytest -q`。沒裝 Rust 時，Rust 那幾個測試會自動略過。GitHub 每次有人推上或送來改動，都會自動跑一次（Python 3.12、3.13，另一組裝好 Rust 跑全部）。

示範會依序做三件事：

1. 凱姆檢查一份**故意少寫一條規則**的契約草稿，指出漏洞。
2. 封印正式契約（香火值分配）。
3. 召喚工匠交出五個預先寫好的版本，看每一關擋下什麼：漏掉零頭、零頭給錯人、偷改契約、背範例答案，最後一版通過，並被精煉成兩行。

## 魔神分工

- **訂契約：** 但他林起草，凱姆挑漏洞，你看過規則和範例後按下印戒。
- **驗收實作：** 馬巴斯交程式，安德雷斐斯檢查，瓦沙克跑測試，歐若博司判定；扎岡只精煉已通過的版本。
- **狀態機題單：** 巴欽排操作、弗卡斯補看晚一步才露餡的錯，克羅賽量每個錯最少幾步才看得出來。

[各柱的職責與選用時機](docs/GUIDE.md#魔神分工)

## 接下來去哪裡

| 想做什麼 | 從哪裡開始 |
|---|---|
| 寫契約、跑 CLI 或接外部 AI | [使用指南](docs/GUIDE.md) · [命令速查](docs/GUIDE.md#指令) |
| 在 Claude Code 寫程式時即時判題 | [配置 MCP](docs/GUIDE.md#在-claude-code-裡判題mcp) |
| 試單一函式、狀態機或開源 PR 回歸案例 | [範例索引](examples/README.md) |
| 讓工匠交 Rust / WebAssembly | [Rust 指南](docs/RUST.md) |
| 想知道哪一輪真的進步、哪一輪沒過 | [實測及封存索引](docs/TRIALS.md) · [逐輪開發紀錄](docs/HISTORY.md) |
| 找原始對話、跑分與框架試煉材料 | [原始紀錄索引](records/README.md) |
| 追版本、看尚未發版的變動 | [更新紀錄](CHANGELOG.md) |
| 維護、比較題庫、驗證打包 | [維護工具](tools/README.md) |

## 目前的限制

通過有限的測試不等於證明正確。Python 靜態檢查不是安全沙箱；契約本身會執行，只使用你讀過、信任的契約。MCP 目前只判 Python 實作。[封印的保護範圍](docs/GUIDE.md#封印防什麼不防什麼)與[已知測試缺口](docs/TRIALS.md#目前的測試缺口)另有說明。

## 授權

[MIT](LICENSE)
