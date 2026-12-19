# 瓦爾哈拉英靈殿 Valhalla

**正式英靈殿分支：`valhalla-ab`。** 從所羅門主線分出來，用軟體工程大神的分工發展自己的出題器。Lamport 定義哪些狀態是對的，Hughes 試著讓出題器抓到原本漏掉的錯，女武神決定哪版能留下。先在分支內迭代，再和魔神版比。

## 跑一輪試煉

Python 3.10 以上，在此分支的專案根目錄執行：

```sh
python -m pip install -r requirements.txt
python valhalla.py hall
python valhalla.py forge
python -m unittest discover -s tests -q
```

`forge` 會重跑出題器換代與跨工作流驗收，不需模型帳號。已知的重試題從 12/14 補到 14/14；凍結後在庫存批次與設備校準的合成題上，分別從 0/15 到 7/15、從 3/15 到 12/15，沒有丟掉基準題單原本抓到的案例。[試煉方法與完整戰報](experiments/einherjar/README.md)

## Ragnarok：最後才比

`main`（所羅門／魔神）和 `valhalla-ab`（英靈殿）各自凍結 commit 後，用雙方未見的新題、同一裁判與同樣的評分預算比較。已公開的分支內戰報是練兵成果，不是對戰結果。

- [`main`：所羅門主線與共用工具說明](../../tree/main)
- [`valhalla`：封存的早期實驗](../../tree/valhalla)
- [馬巴斯與 Ken Thompson：第一輪角色名 A/B](experiments/role_ab/README.md)

加練紀錄：[長序列與取消分支](experiments/einherjar/DEEP-TRIAL.md)。重跑：`python valhalla.py deep-trial`。

成對收尾加練：[同一路口，兩種收尾](experiments/einherjar/FORK-TRIAL.md)。重跑：`python valhalla.py fork-trial`。
