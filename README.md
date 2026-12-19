# Ragnarok 賽場｜出題器賽道

這條分支只放共用裁判與接線，不是第三個參賽者。參賽者是
[所羅門／魔神](https://github.com/shihchengwei-lab/solomon-key/tree/main) 和
[瓦爾哈拉／英靈殿](https://github.com/shihchengwei-lab/solomon-key/tree/valhalla-ab)。
兩邊各自的 RSI 戰報不拿來互相比。本賽道判的是**哪個出題器能找出更多新功能錯誤**，
不是哪個角色比較強，也不是整套工具或 LLM 工匠的評比。

## 公開彩排

```sh
python -m arena.referee rehearsal
python -m unittest arena.test_referee -q
```

公開玩具只校驗裁判：等價正確版必須通過，終態一樣但中間觀測錯的版本必須被抓。
兩個內建題單是故意設成不同，彩排畫面不代表任何一方的真實成績。

## 正式流程（尚未開題）

1. 雙方各確認一個 Git 提交，裁判也鎖定自身版本。先寫至少三個彼此不同的新功能契約，
   不使用任何公開戰報的例子，也不只換以前的參數。排入不同型態：
   純輸入輸出用「一個操作加後續空步」編成有限題，另有真正靠中間狀態區分的時序題。
   目前賽道只支援能用有限狀態表表達的功能。
2. 公開 `board.json` 給雙方：`mode: "ragnarok"`、`protocol: "ragnarok-generator-v1"`、
   `pins`（`main` 和 `valhalla-ab` 的完整 SHA）、三個整數亂數種子 `seeds`、
   以及以任務名為鍵的 `tasks`。每個任務有單字元 `alphabet`（含空步 `.`）及正常的
   `model`（`start`、`observe` 可見輸出、`edges` 完整轉移表）。
3. 裁判私下另備 `private.json`：`board` 是公開題板的摘要；
   `cases` 是每個任務的正確控制版與功能錯版，個別列 `id`、`family`（正確控制版填
   `null`）、`model`。收題前公開私題包摘要，不公開內容。不可見差異或 12 步內
   無法到達的錯版，裁判在計分前拒收。
4. 在同一台機器、同一 Python 版本、獨立程序各跑一次。每個參賽者最多 120 秒出題，
   評分預算固定每任務 × 亂數種子 14 條、每條 12 步；重複題仍佔一格。
   這是相同上限，不聲稱雙方實際運算量一樣。所羅門轉接採現有兩路生成器各 7 條
   （舊 Hypothesis 與 Vassago v3 各半）；英靈殿轉接採已選出的 `profile_one`。
   這是搬到同一規則下的參賽入口，不把完整產品的歷史反例或內建裁判一起算進來。
5. 鎖定兩份提交才揭私題；不根據結果補題、換指標或換版本。功能錯版依「錯誤家族」
   計分，同一機制的多個變形不會灌分。先平均種子，再平均任務；一樣就平手。
   報告留每個種子抓到的案例與控制結果。任何錯擋正確控制版，該輪作廢。

```sh
# 主辦先發布這兩個摘要，並將私題包摘要存入 PACKET_DIGEST。私題檔只由裁判持有。
python -m arena.referee digest board.json
python -m arena.referee digest private.json

# 使用乾淨、獨立且已固定 commit 的 checkout；準備環境須安裝 hypothesis==6.177.1。
# 請把裁判及私題留在主辦端；參賽程序只需要轉接、公開題板和參賽者檢出。
timeout 120s python -m arena.submit board.json main /path/to/main > main-entry.json
timeout 120s python -m arena.submit board.json valhalla-ab /path/to/valhalla > valhalla-entry.json

# 出題完成，兩份結果固定後才由裁判端打開私題包。
python -m arena.referee score --expect-packet "$PACKET_DIGEST" \
  board.json private.json main-entry.json valhalla-entry.json
```

**凍結與開題分開。** 目前有公開彩排，正式題與正式參賽提交要等雙方確認。
