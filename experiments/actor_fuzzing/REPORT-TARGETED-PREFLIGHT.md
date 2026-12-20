# 第 25 輪前測：生成替代路線，仍未換出新題

這是重跑**已開封的**第 23、24 輪，不是新的盲測分數。方法針對原題單中只靠一條路線辨識的模型內變異，生成不同前置歷史與辨識後綴，並嘗試把新探針接在其後。替換條件仍是保住第一輪的精確可辨識集合。題單上限仍為 14 條，每條 12 步。

| 公開題庫 | 第一輪 | 替代路線法 | 少掉舊命中 | 換掉的題 |
|---|---:|---:|---:|---:|
| [第 23 輪](targeted-r25-open-r23.json) | 17/36 | 17/36 | 0 | 0 |
| [第 24 輪](targeted-r25-open-r24.json) | 20/36 | 20/36 | 0 | 0 |

12 組流程／種子交回的都是原題單，沒有新增實際命中；兩份前測的 48 組正確對照零誤判。三項替代路線單元測試通過。沒有將這個候選送去新盲題，沒有達到 26/36 且不漏舊命中的升版線。

```sh
python -m experiments.actor_fuzzing.upgrade_trial --round 23 --method targeted_exact_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 24 --method targeted_exact_deck --jobs 4
```

這是現有合成／選擇策略無法找出改進，不是證明所有 14 條題單都不可能達標。

## 為什麼新候選池換不動

各取一個公開題庫的第一列重建實際送交選擇器的候選池。儘管各有 362、364 條路線，仍各有 **12/14 條原路線**是某個必保模型內變異在該池的唯一見證；因而不能換。兩列以外沒有外推，也不代表所有可能路線的全域下界。這個約束是保護第一輪實際命中的較強代理，不等同於判分規則本身。

[候選池稽核](targeted-r25-pool-audit.json) 可用 `python -m experiments.actor_fuzzing.audit_targeted_preflight` 重跑。
