# 範例與題庫

第一次用，從香火分配開始。以下連結指向契約或案例說明，不必在實驗輸出裡找入口。

| 想看什麼 | 從哪裡開始 |
|---|---|
| 單一函式：輸入、規則、預期輸出 | [香火分配](offering/contract.py)，搭配根目錄的 [run_demo.sh](../run_demo.sh) |
| 有狀態的契約：每一步都查規則 | [上香階段](incense_stage/contract.py)（未封印的格式示意）、[《願行》虔誠度](devotion/contract.py)（已封印） |
| 框架掌管狀態，工匠只寫小函式 | [虔誠度框架版](devotion_framed/contract.py)、[單鉤子版](devotion_reached/contract.py) |
| 從開源 PR 提煉出的回歸案例 | [HBase 區塊快取](block_cache/README.md)、[Kafka 索引快取](index_cache/README.md)（`main`；這些是 Python 縮版） |
| 比較出題器本身，而不是驗應用程式 | [第四份瓦沙克考卷](vassago_machine4/contract.py)與[實測紀錄](../docs/TRIALS.md)（`main`） |

`bench*` 和各柱的歷代契約留在各範例旁，供重跑和比較。舊的試跑報告集中在[歷史試跑紀錄](../records/runs/)；你自己產生的 `runs/` 不進 Git。要改自己的契約，先把起始範例複製到其他目錄，保留原有封印與紀錄。
