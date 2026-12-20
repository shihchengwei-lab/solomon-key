# 實驗原始紀錄

想看結果，先讀[實測索引](../docs/TRIALS.md)；想看每輪為什麼改，讀[開發紀錄](../docs/HISTORY.md)。這裡是歷史材料，不是新的試跑輸出。

| 位置 | 收錄 |
|---|---|
| [`runs/`](runs/) | 過去的試跑、候選版本和判決。依 `<範例>/<時間>/` 查找，例如[香火分配](runs/offering/)。有 `report.md` 就先讀報告；部分中斷的試跑只留下候選檔。 |
| [`inbox/`](inbox/) | 歷史信箱原件。每個資料夾對應一次召喚，`prompt_N.md` 是題目，`answer_N.md` 是回覆。 |
| [`frame_round1/`](frame_round1/README.md) | 第一輪框架試煉：候選方案、來源與驗證結果。 |
| [`loop1/`](loop1/) | 第一輪改善迴圈保留的基準與參考實作。 |

原本的 `examples/<範例>/runs/<時間>/` 已搬到 `records/runs/<範例>/<時間>/`，原件內容不變。歷史資料寫著舊的 `inbox/…` 時，請到 `records/inbox/…` 找原件。需要查舊路徑，可看[整理前的版本](https://github.com/shihchengwei-lab/solomon-key/tree/4dd0303e5734fafa3aee843a7344853aa4be96ce/examples)。

自己試跑時，工具仍會在契約旁輸出 `runs/<時間>/`。若要用 `summon --past` 接續已封存且有 `log.json` 的試跑，把新的封存目錄路徑傳給它；契約仍從原本的範例路徑讀取。新的信箱輸出請放根目錄的 `inbox/`。
