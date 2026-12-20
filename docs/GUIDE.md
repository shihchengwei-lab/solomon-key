# 使用指南

[回首頁](../README.md) · [範例索引](../examples/README.md) · [English guide](OVERVIEW.en.md)

## 魔神分工

第一次跑示範，記住三件事就好：**你封契約、馬巴斯寫、歐若博司判。** 其他魔神各有差事，不必每次全召。

### 一、訂契約：先說清楚什麼叫對

| 角色 | 差事 |
|---|---|
| #71 但他林 Dantalion｜讀心 | 把口語需求寫成草稿。若兩種讀法會得出不同答案，拿一組輸入問你 A 或 B；你的答案會補進範例。 |
| #53 凱姆 Caim｜辯論 | 檢查契約本身。範例和規則互相衝突就擋下封印；看起來不對的答案也符合所有規則，則提示可能少了一條。 |
| 所羅門王（你）｜印戒 | 決定哪個答案才對，確認契約並封印。A 或 B 只是回答但他林的問題，不等於封印。 |

### 二、驗收實作：有人寫，有人跑，有人判

| 角色 | 差事 |
|---|---|
| #5 馬巴斯 Marbas｜工匠 | 依照規則文字和回報寫實作，也可以交出精煉候選版。 |
| #72 安德雷斐斯 Andromalius｜查核 | 查封印是否完好、交件有沒有違反執行限制；不判斷程式的答案對不對。 |
| #3 瓦沙克 Vassago｜找反例 | 跑範例、屬性測試和存下來的反例，回報實際看見的失敗。 |
| #55 歐若博司 Orobas｜裁決 | 依查核與試煉結果判定通過或退回，把失敗原因交還給工匠。 |
| #39 馬爾法斯 Malphas｜建造 | 走 Rust 路線時，把程式編成 WebAssembly，供後續查核和試煉。 |
| #61 扎岡 Zagan｜精煉 | 通過版先存，再試著改短；精煉版重新通過且確實更短，才取代原版。 |

### 三、狀態機題單：排題、改題、量題

這一組是選配，不是一般函式契約必經的關卡。

| 角色 | 差事 |
|---|---|
| #18 巴欽 Bathin｜移行 | 讀狀態表，排出要走的事件路線。工具鏈可用時走 Rust，否則用 Python。 |
| #50 弗卡斯 Furcas｜邏輯 | 在同一題量內重排 Python 巴欽的路線，補測「當下沒出事，下一步才露餡」的錯。用 `plan --strategy furcas` 選用。 |
| #49 克羅賽 Crocell｜量尺 | 量題庫裡已知的錯最少幾步才會露餡，標記題單漏掉的錯。診斷寫入報告，不參與裁決。 |

## 契約長什麼樣子

一份契約是一個 Python 檔，見 [`examples/offering/contract.py`](../examples/offering/contract.py)：

```python
NAME = "split_offering"
SIGNATURE = "def split_offering(total: int, temples: int) -> list[int]"
DESCRIPTION = "把 total 點香火值，分給排成一列的 temples 間廟……"
INPUTS = {"total": st.integers(0, 100_000), "temples": st.integers(1, 60)}   # 隨機輸入的範圍
RULES = [
    {"id": "R2", "text": "分出去的總和等於原本的香火值",            # 給人看的
     "check": lambda i, o: sum(o) == i["total"]},                  # 給機器看的
    ...
]
EXAMPLES = [({"total": 10, "temples": 3}, [4, 3, 3]), ...]
```

人只需要讀 `text` 和 `EXAMPLES`。`check` 寫錯的話，凱姆會發現它和你的範例對不上，拒絕封印。

### 這裡的「契約」是驗收規則

軟體工程裡的「契約式設計」（Design by Contract）是在每個函式上寫前置條件、後置條件和不變量，程式執行時隨時檢查。
這個工具的契約不一樣：它是**交貨前的驗收規則**，只從外面看一個函式「給這個輸入，回傳的東西要滿足什麼」，不管函式裡面怎麼寫，也不在正式執行時檢查。
一般契約適合「把一個定義清楚的函式交給 AI 寫」。要驗一連串操作（例如累積、升階、取消），用下面的有狀態契約。若已有明確的有限狀態表，也可以另外用 `solomon.py plan` 讓巴欽產生事件題單。

### 有狀態的契約（1.1.0 起）

契約寫上 `KIND = "machine"`，驗的就不是一次呼叫，而是一串操作。工匠交的是一組函式，狀態用一般資料（dict、list、數字）傳進傳出：

```python
start(thresholds)        -> 狀態                 # 起始設定
offer(state, amount)     -> (新狀態, 回傳值)     # 指令
stage(state)             -> 值                   # 查詢，不改狀態
```

契約列出起始設定（`INIT`）、指令和參數（`COMMANDS`）、查詢（`QUERIES`）、指令可以丟的錯（`ALLOWED_ERRORS`）。
瓦沙克隨機排出最多 `MAX_STEPS` 步的操作順序，每做一步就用全部查詢看一次狀態；規則看的是這一步「做之前看到什麼、做了什麼、回傳什麼、做之後看到什麼」。
找到錯時，反例會縮到最短的操作順序，例如「每第五次供奉會消失」的錯，回報的就是剛好五次供奉。

裁判每次都把狀態的複本交給函式，所以指令丟出允許的錯時，狀態自動留在原地；固定條款另外要求：只准丟列出的錯（M1）、同樣的操作順序結果要一樣（M2，模組層級的變數偷記東西會被抓到）、回傳型別對（M3）。
範例寫成「照順序做，每一步回傳什麼、做完後各查詢看到什麼」；凱姆會逐步改動範例裡的值，看規則擋不擋得下。
完整範例見 [`examples/incense_stage/contract.py`](../examples/incense_stage/contract.py)（香火累積、跨門檻升階，示範用，未封印）。

第一份封印的有狀態契約是《願行》的虔誠度五階段（[`examples/devotion/contract.py`](../examples/devotion/contract.py)）：隨行時依步數累積、每天最多換一次隨行、到達門檻升階（初應→聞願→收契→虔信→同行）、永不衰減。門檻當起始設定，示範用的數字取自《願行》的設定。
題庫在 `examples/devotion/bench`：12 個公開錯誤版本、8 個保留錯誤版本（另一個 AI 只看白話規格和正確版本寫的）、5 個寫法不同的正確版本。裁判每條規則隨機測 500 組時，錯誤版本 20/20 全部揭穿、正確版本 5/5 全部通過；把範例拿掉只靠隨機測試，也一樣 20/20、5/5。AI 工匠第 1 次就交出能過的版本，扎岡精煉後也過。
`python3 tools/score_bench.py <已封印的契約.py> <題庫資料夾>` 可以重算。

之後加了難題庫（`examples/devotion/bench_hard`，10 個只在長操作、跨日換隨行、剛好踩門檻時才露餡的錯；`bench_hard_heldout`，另一個 AI 只看規格寫的 8 個）。原本每條規則測 200 組時，公開難題漏 4 個、保留難題漏 4 個。
這份題庫封成考卷（[`examples/vassago_machine`](../examples/vassago_machine/contract.py)，使用者本人封印），讓 AI 寫「排操作的出題器」：它只拿到抽好的起始設定和參數，指令名稱換成代號，排出的操作補在隨機測試後面。
第 1 代（現在收在 `goetia/hunters/archive/vassago_machine_v1.py`）第 1 次就過關。裝上後同樣每條規則測 200 組：公開難題 9/10、保留難題 7/8（原本 6/10、4/8），出題器抓到的反例會一步步拿掉多餘操作再回報。
還漏的是「走 0 步會歸還換隨行次數」和「換日次數用一週七天循環算」兩個；另有一個要累積超過 999 萬步才看得出來的錯，契約最多 20 步碰不到，不計分。

### 真實案例：開源 PR 審查過的錯（1.1.0 之後）

用使用者審查過的開源 PR 當題目，縮成 Python 小模型（驗的是縮版，不是原本的 Java）：
- [`examples/block_cache`](../examples/block_cache/README.md)：apache/hbase PR #8939，快取換區塊、淘汰時扣錯大小。框架版 [`examples/block_cache_framed`](../examples/block_cache_framed/contract.py) 讓工匠只寫兩行。
- [`examples/index_cache`](../examples/index_cache/README.md)：apache/kafka PR #24292，還原失敗或關機後被淘汰的索引沒人關。框架版 [`examples/index_cache_framed`](../examples/index_cache_framed/contract.py) 一樣只剩兩行。

出題器第 2 代（`goetia/hunters/vassago_machine_v2.py`）由 AI 依第四份考卷 [`examples/vassago_machine4`](../examples/vassago_machine4/contract.py) 寫成：第 1 代排的每一串都原樣保留，只在短串尾巴接補強操作、把重複串換成新結構題。拿掉範例只看裁判時，Kafka 公開題 8/9→9/9，HBase 8/9 不退步，保留題 17→18/24。第三份考卷（HBase）上 8 次改良都沒過，第四份考卷第 3 次才過。

### 附框架的有狀態契約（1.1.0 起）

有狀態的契約可以附一段框架（`FRAME`，契約檔裡的程式碼字串，跟契約一起封印）和一張「框架已經保證的事」（`FRAME_TEXT`）。
工匠只寫 `HOOKS` 列的小函式；判題時把小函式和框架接成一份實作，照契約原本的規則和範例判。
小函式必須是純函式：安德雷斐斯會擋下函式外面放會變的東西（list、dict、呼叫的結果）、非常數的預設參數、類別和改屬性，這樣小函式沒辦法在呼叫之間偷記東西。
五階段的試驗（[`examples/devotion/frame`](../examples/devotion/frame/README.md)）：38 個錯誤版本有 29 個在框架下寫不出來；剩下的裡面，2 個偷記狀態的被安德雷斐斯擋下，其餘被裁判抓到。框架版契約在 [`examples/devotion_framed`](../examples/devotion_framed/contract.py)（使用者本人封印），AI 工匠第 1 次就交出能過的小函式。

框架還可以收得更多：[`examples/devotion_reached`](../examples/devotion_reached/contract.py)（使用者本人封印）的框架另外負責步數怎麼加、五個階段名稱和四個門檻怎麼數，工匠只寫 `reached(門檻, 虔誠度)`，AI 工匠交出一行就過。框架收得越多，工匠能寫錯的越少，但框架的對錯全靠封印前有人看過；推到最後，框架就是整份實作。小函式也不准用 `dict`、`type` 這類內建名稱當名字，免得框架呼叫內建時跑到工匠的程式。設計過程在 [`records/frame_round1`](../records/frame_round1/README.md)。

### 反例存檔

瓦沙克抓到的反例會存進契約旁的 `counterexamples.json`。之後每次試煉，先把存檔裡的反例全部重跑一遍，再做隨機測試。
隨機測試本身也固定了亂數種子，所以同一份契約和同一份實作，每次跑出的結果都一樣。

## 指令

```
python3 solomon.py grimoire                       # 列出魔神分工
python3 solomon.py interview "<口語需求>" --out examples/x/contract.py --medium inbox --inbox inbox/x
                                                  # 但他林：寫契約草稿（不封印），最多問一題
python3 solomon.py choose examples/x/contract.py A                # 回答那一題（A 或 B）
python3 solomon.py measure <契約.py> --current      # 克羅賽：量每個錯要幾步才看得出來，標出巴欽漏掉的錯
python3 solomon.py audit   <契約.py>               # 凱姆：只挑毛病
python3 solomon.py seal    <契約.py>               # 封印（會問 y/N）
python3 solomon.py unseal  <契約.py>               # 解封以修改
python3 solomon.py summon  <契約.py> --medium scripted --script <資料夾>   # 劇本模式
python3 solomon.py summon  <契約.py> --medium inbox --inbox <資料夾>       # 接任何 AI
python3 solomon.py summon  <契約.py> --medium inbox --inbox <資料夾> --base <現行版本.py>
                                                  # 改良模式：讓工匠在現行版本上加強
python3 solomon.py summon  <契約.py> --medium inbox --inbox <資料夾> --past <runs/時間>
                                                  # 帶入上一次沒通過的版本，讓工匠比對各自的錯
python3 solomon.py plan    <狀態表.json> --seed 7                        # 巴欽：照狀態表規劃題單
python3 solomon.py plan    <狀態表.json> --seed 7 --strategy furcas  # 弗卡斯：補測不該變動的欄位（Python 巴欽）
python3 solomon.py summon  <契約.py> --medium claude-cli                   # 用本機的 Claude Code（claude -p）
```

自己的試跑寫在契約旁，專案以前的試跑集中在[歷史紀錄](../records/README.md)。每次召喚的紀錄放在契約旁的 `runs/<時間>/`：每一版實作、`log.json`、`report.md`（含邊界漏洞報告與最終程式碼）。 一旦通過，先存成品和報告；就算後續精煉沒完成，也能拿到已通過的版本。

弗卡斯的測法與成績見[實驗索引](TRIALS.md#封存試煉)。

### 用 Claude Code 跑一整輪

先安裝 [Claude Code](https://claude.com/claude-code)，在終端機打一次 `claude` 登入。之後：

```sh
mkdir -p mine && cp examples/offering/contract.py mine/contract.py
python3 solomon.py audit  mine/contract.py      # 凱姆挑契約漏洞
python3 solomon.py seal   mine/contract.py      # 你讀過、同意後封印（會問 y/N）
python3 solomon.py summon mine/contract.py --medium claude-cli --max-attempts 3 --trials 200
```

紀錄會放在 `mine/runs/<時間>/`。換成你自己的契約時，照 `examples/offering/contract.py` 的格式寫，或先用 `interview` 請但他林起草（`--medium claude-cli` 也能用）。

- **工匠看得到什麼：** 每一題都用 `claude -p` 問一次，題目從標準輸入送進去。工具會關掉 Claude Code 的所有工具（`--tools ""`），並在空的暫存資料夾裡跑，所以工匠只看得到題目文字，看不到契約檔。
- **出錯時：** 沒登入、額度用完、沒裝 claude，工具會印出原因並停下（結束碼 2），不會把錯誤訊息當成工匠的答案。
- **選項：** `--model <名稱>` 指定模型；`--ai-timeout <秒>` 設定每題最多等多久（預設 600）。
- **用量：** 每次嘗試、每次精煉都是一次 Claude Code 呼叫，算在你的 Claude 用量裡。
- **驗證程度：** 叫法、讀法和出錯處理有自動測試（用假的 claude 程式）。工具的開發環境沒有登入 Claude Code，所以「登入後真的回答」這一段還沒在這裡實際跑過；本專案的實測都是用下面的信箱模式。

### 在 Claude Code 裡判題（MCP）

你在 Claude Code 裡寫自己的專案時，可以讓它隨時拿封印好的契約驗剛寫的程式，不用離開對話。在終端機加一次：

```sh
claude mcp add solomon -- solomon-mcp --root /你的專案資料夾
# 沒用 pip 安裝的話：claude mcp add solomon -- python3 /完整路徑/solomon-key/solomon_mcp.py --root /你的專案資料夾
```

之後 Claude Code 多了三個工具：

- **describe**：讀契約的規則、範例和封印狀態。
- **judge**：交一段 Python 實作，安德雷斐斯先查作弊，瓦沙克再跑範例和每條規則的隨機測試，歐若博司下判決；沒過就附上反例。新的反例會存進契約旁的 `counterexamples.json`，下次先重跑。
- **audit**：凱姆替契約草稿挑漏洞，草稿不用先封印。

刻意不開放的：

- **封印和解封**：契約只能由你本人封印。judge 只收已封印、指紋對得上的契約。
- **題庫評分**：帶題庫的契約是魔神自己改良用的，三個工具都會拒絕，免得呼叫工具的 AI 反覆試探題庫和保留題。
- **資料夾外面的檔案**：只認 `--root` 資料夾裡的契約。契約本身是 Python，會被執行。

Claude Code 本來就能讀你電腦上的檔案，所以 MCP 不負責把契約藏起來；它負責讓判決固定、可重跑，而且只有人能改契約。目前只判 Python 實作。

### 接上真的 AI：信箱模式

`--medium inbox` 會把每次的題目寫成 `prompt_1.md`、`prompt_2.md`……，等同一個資料夾出現對應的 `answer_N.md`。
題目裡只有白話規則、範例和之前失敗的原因，沒有契約原始碼、檢查程式和封印。誰來寫答案都行：任何 AI，或你自己。

這個專案的實測做法：每一題都開一個全新的 Claude，只准它讀那一份題目檔、寫那一份答案檔，不准用其他工具。

## 封印防什麼、不防什麼

封印做兩件事：把契約檔的 SHA-256 指紋記進 `contract.seal.json`，再把契約檔設成唯讀。

- **防得住：** 封印後契約被改過，不管是誰、有意還是不小心，下次召喚時指紋對不上，直接拒絕。每次試煉都在暫存複本上跑，跑之前再比一次複本的指紋。
- **防不住：** 能直接動這個資料夾的人或程式，可以解封、改完、再封一次。唯讀屬性在某些資料夾（例如雲端共用夾）也不一定保留，真正擋人的是指紋比對。
- **工匠為什麼碰不到契約：** 這點不是靠封印，而是靠工匠根本看不到檔案。工匠只拿到一份題目文字，沒有契約原始碼、檢查程式、題庫和封印檔，也沒有工具可以去讀。

所以封印是「被改過一定看得出來」，不是「沒人改得了」。誰封的、什麼時候封的，都寫在封印紀錄裡，方便事後查。
