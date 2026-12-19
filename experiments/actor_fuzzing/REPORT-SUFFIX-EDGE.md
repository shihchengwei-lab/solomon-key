# 第五輪：同時挑觸發和觀察，8/36，未達門檻

| 盲測流程 | 原巴欽 | 第一輪：分角色 | 第五輪：轉移與後綴配對 |
|---|---:|---:|---:|
| 紙風鈴 | 6/18 | 6/18 | 6/18 |
| 拼貼圖卡 | 2/18 | 2/18 | 2/18 |
| **合計** | **8/36** | **8/36** | **8/36** |

三版命中的「故障家族 × 種子」完全相同。這次新策略最多換到兩條；六個流程／種子組合合計換七條，未增加命中。18 組正確對照零誤判。三版同題打平且離 **26/36** 還差 18 分，不升版。這批新題與第四輪不同，不能把兩回分數直接當成退步。

```sh
python -m experiments.actor_fuzzing.compare --suffix-edge --fixtures experiments.actor_fuzzing.r5_holdout
```

[事前規則](PROTOCOL-SUFFIX-EDGE.md) · [封存題庫](r5_holdout.py) · [完整題單與結果](suffix-edge-result.json)

題庫 SHA-256：`ed129d4559b4a49da28fe81dd687e83af1b99a9fb8c6a3911393a1c47b758c6f`。
