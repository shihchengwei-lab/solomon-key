# 維護工具

平常使用從 [CLI 指南](../docs/GUIDE.md) 開始。這個目錄留給開發與重現。

| 工具 | 用途 |
|---|---|
| [score_bench.py](score_bench.py) | 對同一份已封印契約重算整包題庫，列出揭穿數與誤判。 |
| [score_file.py](score_file.py) | 用一份契約評一個候選檔，逐條看規則結果或讀評分。 |
| [score_old.py](score_old.py) | 早期瓦沙克的比較腳本；只為讀懂或重現當時評分的做法保留，不是現行題庫入口，也不會自動載入當時的引擎版本。 |
| [setup_rust.sh](setup_rust.sh) | 安裝 [Rust/Wasm 模式](../docs/RUST.md)所需元件。 |
| [smoke_installed.sh](smoke_installed.sh) | 從乾淨環境驗證裝好的 CLI；由 [GitHub Actions](../.github/workflows/tests.yml) 呼叫。 |

要比較歷代結果，先看[實測索引](../docs/TRIALS.md)列出的版本、題庫與測試預算，不用當前分數代替舊報告。
