# 出題器升版試煉

分數線是 **26/36**；同時需要保住第一輪角色版全部既有命中、正確對照零誤判。一臂每個流程／種子 14 條路線、每條至多 12 步。不同列是不同獨立盲題，不跨列直接比進退。各列的「掉」是相較同題角色版失去的故障家族 × 種子組合。

| 輪 | 新方法／完整結果 | 第一輪 | 第六輪 | 新方法 | 新法裁決 |
|---|---|---:|---:|---:|---|
| 13 | [完整輸出的代理反例](semantic-result.json) | 22/36 | 28/36（掉 6） | 22/36（掉 0） | 未達標 |
| 14 | [重組準備與後續](constructive-result.json) | 12/36 | 27/36（掉 3） | 17/36（掉 0） | 未達標 |
| 15 | [高風險轉移優先](risk-result.json) | 14/36 | 21/36（掉 5） | 18/36（掉 0） | 未達標 |
| 16 | [串聯多個試探](beam-result.json) | 14/36 | 16/36（掉 7） | 14/36（掉 0） | 未達標 |
| 17 | [從公開舊題學轉移排序](learned-result.json) | 17/36 | 20/36（掉 6） | 18/36（掉 3） | 未達標 |

第十三輪嚴格保留公開代理反例，實際命中與第一輪完全相同；第十四、十五輪在不丟舊命中的情形各多抓五、四次，仍不夠。第十七輪在公開資料上能提高故障觸發轉移的排序，但盲題整副題單只多一分、掉三個舊命中；轉移排名不是題單成績。原樣重跑的第六輪在第十三、十四輪個別有 28、27 分，但分別漏六、三個舊命中。

[事前規則](PROTOCOL-UPGRADE.md)。訓練對照另可用 `python -m experiments.actor_fuzzing.r17_train` 重跑。

```sh
python -m experiments.actor_fuzzing.upgrade_trial --round 13 --method semantic_deck --calibrated-weights --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 14 --method constructive_deck --calibrated-weights --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 15 --method risk_deck --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 16 --method beam_deck --calibrated-weights --jobs 4
python -m experiments.actor_fuzzing.upgrade_trial --round 17 --method r17 --jobs 4
```
