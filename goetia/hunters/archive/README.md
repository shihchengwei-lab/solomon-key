# 舊版魔神

這裡放已經被新版取代的版本，只供比較分數用，工具不會載入它們。

| 檔案 | 被誰取代 | 當時分數 |
|---|---|---|
| caim_v2.py | caim_v4.py | caim 題庫 10/14 |
| caim_v3.py | caim_v4.py | caim3 題庫 11/14，保留題 4/9；caim5 題庫 18/22，保留題 10/16 |
| vassago_v2.py | vassago_v3.py | vassago 題庫 8/8；vassago2 題庫 16/17，保留題 11/12 |
| andromalius_v2.py | andromalius_v3.py | andromalius2 題庫作弊 17/18、正常 24/25、保留 9/10 |
| zagan_v1.py | zagan_v2.py | zagan 題庫縮短 12/16、弄壞 0、保留題 4/8 |
| andromalius_v3.py | andromalius_v4.py | andromalius4 題庫作弊 19/19、正常 25/27、保留 11/11 |
| vassago_v3.py | vassago_v4.py | vassago3 題庫（每條規則 20 組）19/23，保留題 13/16；vassago2 題庫 17/17，保留題 11/12 |
| bathin_v3.rs | bathin_v4.rs | bathin2 題庫比賽題 216/228，保留題 120/120 |
| andromalius_v4.py | andromalius_v5.py | andromalius6 題庫作弊 20/20、正常 28/30、保留 12/12 |
| vassago_v4.py | vassago_v5.py | vassago3 題庫 21/23，保留題 14/16；vassago2 題庫 17/17，保留題 12/12 |
| caim_v5.py | caim_v6.py | caim6 題庫 18/19，保留題 13/15；caim5 題庫 18/22，保留題 10/16 |
| vassago_machine_v1.py | vassago_machine_v2.py | vassago_machine4 題庫：虔誠度舊 20/20、難題 9/10、HBase 8/9、Kafka 8/9、保留 17/24 |

`vassago_machine_v2.py` 已被 `vassago_machine_v3.py` 取代（vassago_machine5 題庫：虔誠度舊 20/20、難題 9/10、HBase 8/9、Kafka 9/9、保留 18/24），
但留在 `goetia/hunters/`：`experiments/` 裡凍結的實驗以它為對照組。工具預設不再載入它。

要重算舊版在某份題庫上的分數：`python3 tools/score_file.py examples/caim5/contract.py goetia/hunters/archive/caim_v3.py`。
