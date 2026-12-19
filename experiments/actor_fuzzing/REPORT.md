# 多角色試煉：總量一樣，座位卻換錯人

這是功能驗收實驗：同一間閱覽室、同樣兩張座位，三個讀者依序操作。保留操作者與座位的歸屬，就能驗證兩種運作方式是否真的等價。

| 操作 | 正確 | 動錯人的版本 | 兩邊共有的人數 |
|---|---|---|---:|
| A 入座 | A、空 | A、空 | 1 |
| B 入座 | A、B | A、B | 2 |
| A 離席 | 空、B | A、空 | 1 |
| C 入座 | C、B | A、C | 2 |

只驗人數，連每一步都看不出錯；逐座位驗歸屬，第三步就能分辨。這個固定反例驗證的是**模型多記了什麼**，不是哪個出題器比較強。

## 題單對照

兩邊用同一份有座位歸屬的公開狀態表和同一裁判。巴欽照原本方式規劃；挑戰者用角色和動作標籤，從同樣的前情安排同一人接續與換人接續的對照。最多更換四條，保留既有狀態轉移覆蓋，總量同為每種子 14 條、每條最多 12 步。

| 功能流程 | 原巴欽 | 多角色選題 |
|---|---:|---:|
| 閱覽室（開發題） | 9/9 | 9/9 |
| 樂器借還（盲測） | 15/15 | 15/15 |
| 廚房備料單（盲測） | 10/15 | 10/15 |
| **盲測合計** | **25/30** | **25/30** |

分母是錯誤家族 × 種子。每組都換了四條，但新命中及漏掉的原命中均為零，兩邊在兩個盲測流程的 12 組正確對照全過。這證明**有角色資訊的模型很有用**，還未證明**特別拿角色資訊來選題更有用**。已知剩餘盲點可以當回歸；下一輪若要比較，應另封資源易手後隔幾步才看出歸屬不對的題。

這是序列執行的功能測試，沒有模擬真正同時執行。主線 CLI 不依賴這個試驗。

## 重跑

在這條分支的 repo 根目錄用 Python 3.12 執行，不需另外安裝套件：

```sh
python -m experiments.actor_fuzzing.compare --witness
python -m experiments.actor_fuzzing.compare
python -m experiments.actor_fuzzing.compare --fixtures experiments.actor_fuzzing.holdout --actions experiments/actor_fuzzing/holdout-actions.json
python -m unittest discover -s tests -p 'test_actor_fuzzing*.py'
```

[封存規則](PROTOCOL.md) · [公開題完整結果](reading-room-result.json) · [盲測完整結果](holdout-result.json)
