# Ragnarok 第二場：英靈殿再贏出題器賽道

照第一場同一套協定：同一個機械裁判（`c82ce62`），四個雙方都沒看過的新契約，每題三個共用種子（613、701、787），
每邊 14 條 × 12 步的題單／每題每種子，送出上限 120 秒。題板與私題指紋在兩邊產生題單之前就推上
（`dbc525a`）。兩邊都沒有誤判任何正確控制組。

| 契約 | 所羅門（`main`） | 英靈殿（`valhalla-ab`） |
|---|---:|---:|
| 停車費（停車時數 × 平假日，有首小時免費、週末加成、上限） | 14/15 | 15/15 |
| 溫度分級（邊界值落在哪一級） | 11/15 | 15/15 |
| 販賣機（投幣、購買、退幣、上鎖、售完） | 4/15 | 5/15 |
| 電梯（樓層、門、維修模式） | 8/15 | 15/15 |
| **先平均種子、再平均四題** | **61.7%（37/60）** | **83.3%（5/6）** |

分母是錯誤家族 × 種子；每題有 5 個錯誤家族和 1 個改名的正確控制組。兩邊各有 12 次正確控制檢查，誤判 0。

## 和第一場比

| | 第一場 | 第二場 |
|---|---:|---:|
| 所羅門 | 55.4% | 61.7% |
| 英靈殿 | 63.3% | 83.3% |
| 所羅門領先的題 | 1 題（閱覽室） | 0 題 |

- 兩邊用的 commit 都和第一場一樣（雙方各自的最新版本），所以分數差別來自題目本身。
- 英靈殿用題板的狀態表規劃題單，在停車費、溫度分級、電梯三題拿滿分。所羅門照原本接法從事件表隨機生成，沒有用到狀態表。
- 販賣機是兩邊都難的題：要先投到 3～4 個幣、上鎖、或賣完兩次才碰得到錯誤，最深的一個要 12 步。兩邊都只抓到一成多。

## 可重現紀錄

- [公開題板](board.json) · [開跑前公布的私題承諾](commitment.json)
- [所羅門題單](main-entry.json) · [英靈殿題單](valhalla-entry.json) · [裁判逐題結果](result.json)
- [揭曉後公開的題板／私題產生器](prepare_match.py)

凍結版本：所羅門 `21ba002007bb596522d36338fe7380d484f66d93`、英靈殿 `7e0230d27b25a01998f85812ac6ea4d0908277d2`、
裁判 `c82ce62f4e2ae4517d8332c5352ec30b54c864f1`。出題器在乾淨 checkout 中各執行一次（所羅門 0.4 秒、英靈殿 1.2 秒），
Python 3.13.18（第一場是 3.12.16），Hypothesis 6.177.1。

重跑：

```
PYTHONPATH=. python3 arena/matches/2026-12-19-2/prepare_match.py <main SHA> <valhalla SHA> <referee SHA> <輸出資料夾>
python3 -m arena.submit arena/matches/2026-12-19-2/board.json main <所羅門 checkout>
python3 -m arena.submit arena/matches/2026-12-19-2/board.json valhalla-ab <英靈殿 checkout>
python3 -m arena.referee score --expect-packet <commitment 裡的 private_packet> board.json private.json main-entry.json valhalla-entry.json
```

出題的人：這一場的四題和私題由所羅門這邊的 Claude 寫，在兩邊產生題單之前寫好並推上指紋，之後沒改。
