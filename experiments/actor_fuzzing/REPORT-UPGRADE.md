# 出題器升版試煉

分數線是 **26/36**；同時需要保住第一輪角色版全部既有命中、正確對照零誤判。一臂每個流程／種子 14 條路線、每條至多 12 步。不同列是不同獨立盲題，不跨列直接比進退。各列的「掉」是相較同題角色版失去的故障家族 × 種子組合。事後合計是兩臂命中聯集，不是額外的盲測分數。

| 輪 | 新方法／完整結果 | 第一輪 | 第六輪 | 新方法 | 第一、六輪事後合計 | 新法裁決 |
|---|---|---:|---:|---:|---|
| 13 | [完整輸出的代理反例](semantic-result.json) | 22/36 | 28/36（掉 6） | 22/36（掉 0） | 34/36 | 未達標 |
| 14 | [重組準備與後續](constructive-result.json) | 12/36 | 27/36（掉 3） | 17/36（掉 0） | 30/36 | 未達標 |
| 15 | [高風險轉移優先](risk-result.json) | 14/36 | 21/36（掉 5） | 18/36（掉 0） | 26/36 | 未達標 |
| 16 | [串聯多個試探](beam-result.json) | 14/36 | 16/36（掉 7） | 14/36（掉 0） | 23/36 | 未達標 |
| 17 | [從公開舊題學轉移排序](learned-result.json) | 17/36 | 20/36（掉 6） | 18/36（掉 3） | 26/36 | 未達標 |
| 18 | [局部與共享輸出分道](strata-result.json) | 12/36 | 16/36（掉 5） | 4/36（掉 9） | 21/36 | 未達標 |
| 19 | [全副選牌與回歸保護](global-result.json) | 17/36 | 24/36（掉 4） | 20/36（掉 0） | 28/36 | 未達標 |
| 20 | [直接合成辨識見證](witness-result.json) | 23/36 | 28/36（掉 5） | 23/36（掉 0） | 33/36 | 未達標 |
| 21 | [契約宣告的公開行為義務](obligations-result.json) | 17/36 | 19/36（掉 4） | 17/36（掉 5） | 23/36 | 未達標 |
| 22 | [公開義務法不調參重跑](obligations-repeat-result.json) | 11/36 | 21/36（掉 3） | 16/36（掉 6） | 24/36 | 未達標 |
| 23 | [完整單轉移反例覆蓋](exact-result.json) | 17/36 | 22/36（掉 1） | 17/36（掉 0） | 23/36 | 未達標 |
| 24 | [保留覆蓋，整組換牌](global-exact-result.json) | 20/36 | 21/36（掉 5） | 20/36（掉 0） | 26/36 | 未達標 |

第十三輪嚴格保留公開代理反例，實際命中與第一輪完全相同；第十四、十五輪在不丟舊命中的情形各多抓五、四次，仍不夠。第十七輪在公開資料上能提高故障觸發轉移的排序，但盲題整副題單只多一分、掉三個舊命中；轉移排名不是題單成績。原樣重跑的第六輪在第十三、十四輪個別有 28、27 分，但分別漏六、三個舊命中。

第二十一、二十二輪將公開行為義務先於故障寫入、同法重跑；不能將覆蓋到一項公開義務視為等同保住它在舊題單的所有實際命中。

[事前規則](PROTOCOL-UPGRADE.md)。訓練對照另可用 `python -m experiments.actor_fuzzing.r17_train` 重跑。

```sh
python -m experiments.actor_fuzzing.upgrade_trial --round 13 --method semantic_deck --calibrated-weights --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 14 --method constructive_deck --calibrated-weights --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 15 --method risk_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 16 --method beam_deck --calibrated-weights --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 17 --method r17 --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 18 --method strata_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 19 --method r19 --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 20 --method witness_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 21 --method contract_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 22 --method contract_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 23 --method exact_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 24 --method global_exact_deck --jobs 4
```

## 精確保留後的瓶頸

第二十三輪的一、兩條交換，與第二十四輪一次重組三到六條的有限搜尋，都在各自六組新題完整保留第一輪的精確代理覆蓋，卻沒有換掉任何一條路線。這不是全域不可行證明。至少在這兩個有限候選池，單靠換牌欠缺足夠的替代路線。

下一個可獨立驗證的改動：找出只靠一條舊路線維持的辨識能力，針對該能力**直接合成可替代路線**，讓同一條新路可以保住舊反例，順路觸發新的行為。先用已開封題做可行性測量，只有出現真正的新路線才送另一份封存盲題，避免重複用不同盲題試同一種會卡死的選牌。

第 25 輪已完成[公開題前測](REPORT-TARGETED-PREFLIGHT.md)：12 組題單完全未變，沒有繼續送新盲題。

[第 26 輪：保留可觀察行為類別](REPORT-INVARIANT.md) 在新盲題拿 14/36；相較第一輪增三次、漏三次。

[第 27 輪前測](REPORT-EPISODE-PREFLIGHT.md)：知道故障時，公開題可在原預算捕捉 36/36；不看故障的出題器仍為 14/36，未開新題。

[固定前綴、選後續的公開對照](REPORT-FIXED-SUFFIX.md)：原題 210／468；只靠公開參考表選到 247，但失去六個原命中。保護共享狀態後無掉點，僅多一次。
