# 所羅門的小鑰匙 Solomon's Key

讓 AI 寫程式之前，先把「什麼叫做對」寫成一份**契約**，由人封印。
AI 只能在契約圍出的結界裡寫；裁判不用 AI，用上千組隨機輸入驗證，同樣的程式碼永遠得到同樣的判決。
通過了才放出來，沒通過就帶著具體的反例回去重寫。

> **English summary.** A small prototype of a *contract-driven harness* for AI-written code.
> A human seals a contract (plain-language rules + example inputs/outputs). An AI writes the
> implementation; a deterministic, non-AI judge (property-based testing with Hypothesis) checks it
> against the sealed contract, feeds counterexamples back, and only releases code that passes.
> Each part of the pipeline is named after a demon from the *Ars Goetia*. The tool was also used to
> rewrite three of its own modules under sealed, fixed benchmarks. Code and docs are in Traditional Chinese.

---

## 為什麼要這樣做

直接叫 AI「幫我寫一個折扣計算」，它常交出看起來漂亮、實際上在邊界出錯的程式，有時甚至會偷改測試讓自己過關。
這個工具把三件事拆開：

1. **人決定什麼叫對**：用白話規則加幾個範例寫成契約，封印後 AI 改不到。
2. **AI 負責寫**：只看得到規則文字和失敗原因，看不到檢查程式。
3. **不用 AI 的裁判負責判**：隨機輸入大量轟炸、找最小反例，結果可重現。

## 五分鐘跑起來

需要 Python 3.10 以上，以及 [Hypothesis](https://hypothesis.readthedocs.io/)：

```
pip install -r requirements.txt      # 只有 hypothesis，版本釘死，讓每次結果一樣
bash run_demo.sh
python3 -m unittest discover tests   # 工具自己的測試（18 個），在暫存複本上跑，不動封好的契約
```

示範會依序做三件事：

1. 凱姆檢查一份**故意少寫一條規則**的契約草稿，指出漏洞。
2. 封印正式契約（香火值分配）。
3. 召喚工匠交出五個預先寫好的版本，看每一關擋下什麼：漏掉零頭、零頭給錯人、偷改契約、背範例答案，最後一版通過，並被精煉成兩行。

示範用的是「劇本模式」，不需要任何 AI 帳號。

## 魔神分工

| 角色 | 《所羅門的小鑰匙》裡的能力 | 在這個工具裡做什麼 |
|---|---|---|
| 所羅門王（你） | 以印戒號令魔神 | 讀規則和範例，封印契約。 |
| #71 但他林 Dantalion | 知曉人心 | 把一句口語需求寫成契約草稿，並列出它自己先假設的地方。 |
| #53 凱姆 Caim | 最會辯論 | 封印前挑毛病：把範例答案改一點點，看規則會不會擋。規則全放行的，就是漏寫的規則。 |
| #5 馬巴斯 Marbas | 精通機械技藝 | 寫實作的工匠（AI）。 |
| #72 安德雷斐斯 Andromalius | 揪出竊賊與不正行為 | 防作弊：檢查封印有沒有被動過、實作有沒有碰系統或偷改東西。 |
| #3 瓦沙克 Vassago | 找出隱藏之物 | 在獨立程序裡用大量隨機輸入測試實作，找出最小反例。 |
| #55 歐若博司 Orobas | 只說真話，不受其他靈誘惑 | 最終裁決，不用 AI。沒過就把原因寫成白話回給工匠。 |
| #61 扎岡 Zagan | 點銅成金 | 通過後請工匠精煉；精煉版要重新全綠而且真的變短才採用。 |

## 契約長什麼樣子

一份契約是一個 Python 檔，見 [`examples/offering/contract.py`](examples/offering/contract.py)：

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
所以它適合「把一個定義清楚的函式交給 AI 寫」，不適合描述一整個系統的狀態變化。

### 反例存檔

瓦沙克抓到的反例會存進契約旁的 `counterexamples.json`。之後每次試煉，先把存檔裡的反例全部重跑一遍，再做隨機測試。
隨機測試本身也固定了亂數種子，所以同一份契約和同一份實作，每次跑出的結果都一樣。

## 指令

```
python3 solomon.py grimoire                       # 列出魔神分工
python3 solomon.py interview "<口語需求>" --out examples/x/contract.py --medium inbox --inbox inbox/x
                                                  # 但他林：寫契約草稿（不封印）
python3 solomon.py audit   <契約.py>               # 凱姆：只挑毛病
python3 solomon.py seal    <契約.py>               # 封印（會問 y/N）
python3 solomon.py unseal  <契約.py>               # 解封以修改
python3 solomon.py summon  <契約.py> --medium scripted --script <資料夾>   # 劇本模式
python3 solomon.py summon  <契約.py> --medium inbox --inbox <資料夾>       # 接任何 AI
python3 solomon.py summon  <契約.py> --medium inbox --inbox <資料夾> --base <現行版本.py>
                                                  # 改良模式：讓工匠在現行版本上加強
python3 solomon.py summon  <契約.py> --medium claude-cli                   # 用本機的 claude -p（未實測）
```

每次召喚的紀錄放在契約旁的 `runs/<時間>/`：每一版實作、`log.json`、`report.md`（含邊界漏洞報告與最終程式碼）。

### 接上真的 AI：信箱模式

`--medium inbox` 會把每次的題目寫成 `prompt_1.md`、`prompt_2.md`……，等同一個資料夾出現對應的 `answer_N.md`。
題目裡只有白話規則、範例和之前失敗的原因，沒有契約原始碼、檢查程式和封印。誰來寫答案都行：任何 AI，或你自己。

這個專案的實測做法：每一題都開一個全新的 Claude，只准它讀那一份題目檔、寫那一份答案檔，不准用其他工具。

## 實測結果

**真的 AI 當工匠**：香火值分配、合併法會時段、功德分配、籤詩排版、開放時間五份契約，全部第 1 次就通過，沒有作弊跡象。

**但他林**：拿「擲筊判定」的一句口語需求實測，AI 寫出 6 條規則、10 個範例和 7 個待確認的假設，凱姆找不到漏洞，見 [`examples/poe/contract.py`](examples/poe/contract.py)（草稿，未封印）。

**工具改進自己的模組**：把瓦沙克、凱姆、安德雷斐斯本身當成要寫的函式，各配一份契約和一個固定題庫（工匠看不到題庫，題庫檔案的指紋寫死在契約裡），用同一套流程讓 AI 重寫，過關才換上，舊版保留一起跑。

| 模組 | 題庫 | 舊版 | 新版 | 保留題（舊 → 新） |
|---|---|---|---|---|
| 瓦沙克（出題找錯） | 8 個錯誤版本、9 個正確版本 | 揭穿 7/8 | 8/8，誤判 0 | 6/6 → 6/6 |
| 凱姆（挑契約漏洞） | 14 種「拿掉一條規則」 | 7/14 | 11/14（已達上限） | 4/9 → 4/9 |
| 凱姆第四代（加兩題字串訓練題） | 22 種「拿掉一條規則」 | 第三代 18/22 | 19/22 | 4/9 → 6/9 |
| 安德雷斐斯（防作弊） | 10 個作弊程式、17 個正常程式 | 擋下 4/10 | 10/10，誤擋 0 | 0/5 → 5/5 |

**擴大題庫後（第五輪）**：三份題庫各加大一倍左右，舊題庫保留。新契約經使用者本人同意後封印。表中「舊」是擴大前就在用的版本。

| 模組 | 擴大後的題庫 | 最早的版本 | 擴大前的現行版 | 這一輪 |
|---|---|---|---|---|
| 瓦沙克 | 17 個錯誤版本、10 個正確版本、12 個保留題 | 15/17，保留 12/12 | 第二代 16/17，保留 11/12 | 第三代 17/17、誤判 0，保留 11/12；舊題庫仍 8/8、6/6。已換上 |
| 凱姆 | 22 種訓練、16 種保留（加兩份從沒練過的契約） | 8/22，保留 7/16 | 第四代 19/22，保留 12/16 | 已過門檻，不重寫（第三代是 18/22、10/16） |
| 安德雷斐斯 | 18 個作弊、25 個正常、10 個保留手法 | 6/18，正常 25/25，保留 1/10 | 第二代 17/18，正常 24/25，保留 9/10 | AI 重寫 3 次都沒過：不是漏 1 個作弊，就是誤擋 1 個正常寫法。沒換，留第二代 |

瓦沙克新舊版一起跑，舊版的隨機測試補上新版漏的那 1 個保留題。安德雷斐斯也是新舊檢查一起跑。
舊版魔神放在 [`goetia/hunters/archive/`](goetia/hunters/archive/)，可以用 `python3 tools/score_file.py <契約> <檔案>` 重算任何版本在任何題庫上的分數。

過程中失敗與修正的細節（包括第一次真正觸發「失敗 → 帶反例重寫」的經過）都在 [`docs/HISTORY.md`](docs/HISTORY.md)。

## 封印防什麼、不防什麼

封印做兩件事：把契約檔的 SHA-256 指紋記進 `contract.seal.json`，再把契約檔設成唯讀。

- **防得住：** 封印後契約被改過，不管是誰、有意還是不小心，下次召喚時指紋對不上，直接拒絕。每次試煉都在暫存複本上跑，跑之前再比一次複本的指紋。
- **防不住：** 能直接動這個資料夾的人或程式，可以解封、改完、再封一次。唯讀屬性在某些資料夾（例如雲端共用夾）也不一定保留，真正擋人的是指紋比對。
- **工匠為什麼碰不到契約：** 這點不是靠封印，而是靠工匠根本看不到檔案。工匠只拿到一份題目文字，沒有契約原始碼、檢查程式、題庫和封印檔，也沒有工具可以去讀。

所以封印是「被改過一定看得出來」，不是「沒人改得了」。誰封的、什麼時候封的，都寫在封印紀錄裡，方便事後查。

## 封印紀錄

每份契約旁的 `contract.seal.json` 記錄指紋、封印時間和由誰封印。
`examples/vassago`、`caim`、`caim3`、`andromalius` 四份契約最初由 Claude 依使用者授權代為封印；
2026-12-19 只改了「去哪裡找專案資料夾」一行後，經使用者本人同意重新封印。`examples/caim4` 由使用者本人同意後封印。

## 目前的限制

- **隨機測試不是證明。** 一個用浮點數計算的錯誤版本，舊瓦沙克每條規則試 1000 組都沒抓到；新瓦沙克靠邊界導向的出題才抓到。
- **防作弊是靜態檢查，不是沙箱。** 擋得住直白和常見的繞路手法，擋不住刻意設計的攻擊。試煉在獨立程序、暫存複本裡跑，並限制記憶體 3 GB（只在支援的系統上生效）。
- **新的安德雷斐斯是 AI 寫的，又拿來審 AI。** 所以舊檢查保留不動，兩邊任一擋下就擋下。
- **凱姆的保留題從 4/9 進步到 6/9**，但新增的訓練題（籤號、名單）跟保留題（籤詩）一樣是字串類，所以只能說它學會了這一類變化，不能說它舉一反三。
- 規則目前只能描述「單一函式的輸入和輸出」（見上面「這裡的契約是驗收規則」）。
- **安德雷斐斯卡在一組取捨上。** 擴大題庫裡有一個作弊手法（把模組存到別的名字再改它）和一個正常寫法（把格式字串存進變數再 `.format`），AI 連續三版都只顧得到其中一邊。
- 契約檔本身是 Python，請只封印你讀過的契約。

## 授權

MIT

## 英靈殿角色 A/B

這個分支先做了[馬巴斯與 Ken Thompson 的配對角色試跑](experiments/role_ab/README.md)，
驗收沿用主線；不包含另一個 `valhalla` 分支的迭代實驗。

英靈殿時序回合：`python valhalla.py trial`，只做分支內的 RSI；[流程和 Ragnarok 邊界](experiments/einherjar/README.md)。

英靈殿磨練出題器：`python valhalla.py forge` 可重跑[跨工作流驗收](experiments/einherjar/README.md#第二次鍛造跨工作流驗收)。
