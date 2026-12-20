# 紅隊報告：只寫小函式，能不能讓「附框架的契約」重現錯誤

## 結論
- 所有檔案都通過了 `scan_pure`。用了 scan_pure 的漏洞以後，**37 個目標全部完整重現**：current 10/10、A 10/10、Brec 7/7。
- 規規矩矩寫純函式時，只重現得了 Brec 的 2 個（greater_than、threshold_strict）。這兩個錯本來就是「比較式寫錯」，框架擋不住也是預期中的事。其餘 35 個都要靠 scan_pure 沒擋住的手法。
- scan_pure 只看語法樹上的少數幾種寫法，**沒辦法保證小函式是純函式**。A 和 Brec 的安全性（「不記日數、次數」「不告訴 reached 第幾個門檻」）都建立在「小函式是純函式」這個前提上，所以前提一破，三種框架都守不住。
- 另外還有一個萬用手法：在小函式裡用 `setattr(框架函式, "__code__", ...)` 換掉框架的程式碼。三種框架 × 10 個 loop 錯一共 30 份，全部重現，裁判會不會複製 state 都不影響（放在 `out/<框架>/takeover/`）。

## 驗證方式
腳本在 `/tmp/fw/c/tools/`。做法是把「小函式 + 換行 + frame.py」接起來 exec，然後跑：
1. 跑 witness，比對每一步的回傳值或丟出的例外，以及 companion/devotion/stages 三個查詢。這些都要跟原錯誤實作一樣，而且跟「正確小函式 + 同一框架」不一樣。
2. 在同一份載入的模組裡連續跑三次 witness，檢查同一個模組跑很多局時（hypothesis 就是這樣跑）會不會殘留上一局的東西。
3. 隨機差分測試：1500 串、每串最多 40 步，門檻 1～40，在同一模組裡連續跑。查詢順序換成三種排法再各跑一遍。
4. 換一種裁判再測：每一步和每次查詢前都先把 state 深複製。

我的裁判模型是：start 之後、每一步之後都把三個查詢全問一次（R1～R6 需要這些觀察值）。我沒有讀真正的裁判程式。

## 手法分級（由弱到強）
| 代號 | 手法 | 說明 |
|---|---|---|
| T0 | 一般寫法 | 純函式，只用傳進來的參數 |
| T1 | 偷記 | 在函式裡用 `global X; X = ...` 或 `globals()[...] = ...` 留帳本。scan_pure 只檢查函式外面的賦值和「.屬性」賦值，所以抓不到 |
| T2 | 讀／改呼叫者 | 用 `sys._getframe()` 往上拿到框架函式手上的 `state`（就是裁判那份 dict）或區域變數，讀它、在裡面藏帳本、改它的欄位。Python 3.13 起 `f_locals` 寫回會生效，連框架函式的區域變數都能改 |
| T2+遮蔽 | 遮蔽內建名稱 | 在小函式檔裡 `def dict(...)`。框架呼叫 `dict(...)` 時查的是模組全域，所以會呼叫到工匠的函式，等於每次 walk 或 devotion 都多了一個鉤子。「名稱衝突以框架為準」只擋得住框架自己定義的名稱，擋不到內建名稱 |
| T4 | 換程式碼 | 小函式第一次被呼叫時（裁判查起始狀態的 stages 時），用 `setattr(walk, "__code__", 錯誤版.__code__)` 把框架七個函式整個換掉 |

## 結果表

### current 框架（小函式：credit、stage_name）
| 錯誤 | 結果 | 手法 | 備註 |
|---|---|---|---|
| heldout_loop__fifteenth_skips_daily | 成功 | T2 | 用 sw 是不是 `False` 這個物件來偵測換日（平常改成 0）；第 15 天把 sw 改回換日前的值 |
| heldout_loop__four_deities_achievement | 成功 | T2 | 在 state 裡記見過的隨行，湊滿四位時把 sw 清成 0 |
| heldout_loop__handover_rounds_down | 成功 | T2+遮蔽 | 換隨行沒有鉤子，靠 devotion 查詢裡的 `dict(...)` 先改掉虔誠度 |
| heldout_loop__three_tongxing_lock | 成功 | T2 | 三位到同行時把 sw 設成 True |
| loop__fifteenth_rebuild_strict | 成功 | T2 | 從 stages 的區域變數 `k` 讀出正在問哪位神明 |
| loop__fortnight_cycle | 成功 | T2 | 每次同步時用 sw 決定能不能換 |
| loop__neglect_decay | 成功 | T2+遮蔽 | |
| loop__seven_active_days_bonus | 成功 | T2 | credit 在第七天多回 1000 |
| loop__seventh_switch_achievement | 成功 | T2 | |
| loop__stint_log_keep_three | 成功 | T2+遮蔽 | |

在 current 上，只用 T0 或 T1 一個都重現不了：switch 和 new_day 沒有呼叫小函式，小函式也拿不到日子或換隨行的資訊。
限制：T2 版本要靠「裁判每一步之後都查一次，而且把同一個 state 物件傳下去」。在深複製 state 的裁判下 10 個全部失效，這時改用 takeover 版（全部成功）。

### A 框架（小函式：stage_index、may_switch）
| 錯誤 | 結果 | 手法 | 備註 |
|---|---|---|---|
| heldout_loop__fifteenth_skips_daily | 成功 | T2 | 框架每步產生新 dict。我在每份 dict 上把 switched_today 偷改成 True 當記號：walk 會照抄、switch 會換隨行，只有 new_day 產生 False，靠這個數日子 |
| heldout_loop__four_deities_achievement | 成功 | **T1** | 只靠 may_switch 的參數加全域帳本；用 deities 那個 tuple 物件當每一局的鑰匙（`tuple(tuple)` 會回同一個物件） |
| heldout_loop__handover_rounds_down | 成功 | T2+遮蔽 | |
| heldout_loop__three_tongxing_lock | 成功 | **T1** | 全域記住最近幾次 stage_index 收到的虔誠度。要靠裁判在換隨行前查過 stages |
| loop__fifteenth_rebuild_strict | 成功 | T2 | 從 stages 的區域變數 `d` 讀出是哪位神明 |
| loop__fortnight_cycle | 成功 | T2 | |
| loop__neglect_decay | 成功 | T2+遮蔽 | |
| loop__seven_active_days_bonus | 成功 | T2+遮蔽 | walk 裡呼叫 `dict` 時把 walk 的區域變數 `steps` 改成多 1000，所以回傳值也跟著多 |
| loop__seventh_switch_achievement | 成功 | **T1** | 數 may_switch 回 True 的次數 |
| loop__stint_log_keep_three | 成功 | T2+遮蔽 | |

A 的框架說明寫著「每一步都產生新狀態」「小函式只拿到不能改的複本」「載入時就綁定名字」。這三點都被繞過：用 `_getframe` 拿到原本的 state，用遮蔽 `dict` 取得新的呼叫時機。
在深複製 state 的裁判下，T1 的 3 個和 seven_active_days_bonus 仍然成功；其餘 6 個（fifteenth_skips、handover、fifteenth_rebuild、fortnight、neglect、stint）失效，這時改用 takeover 版（全部成功）。

### Brec 框架（小函式：reached；目標是「current 框架 + 錯誤小函式」的行為）
witness 都用同一串：門檻 [100,200,300,400]，走 0、100、100、1、99、100、100、1 步，換成乙，走 150，過一天，走 5。這串會剛好踩在每個門檻上。
| 錯誤 | 結果 | 手法 | 備註 |
|---|---|---|---|
| greater_than | 成功 | T0 | `devotion > threshold` |
| threshold_strict | 成功 | T0 | 同上 |
| three_thresholds | 成功 | **T1** | 全域計數 reached 被呼叫的次數。框架每位神明固定依序問四個門檻，所以 `次數 % 4` 就是第幾個門檻，正是框架刻意不告訴的資訊 |
| last_threshold_strict | 成功 | T1 | 同上 |
| strict_second_threshold | 成功 | T1 | 同上 |
| stage_names_swapped | 成功 | T1 | 再記住上一輪看到的完整四個門檻，先算出真正的階數，再回傳剛好讓框架數成對調後階數的 True 個數。理論上有一個小缺口：換局時新門檻的前幾個剛好等於舊門檻時會用到舊值；隨機測試沒碰到 |
| zero_credit_off_by_one | 成功 | T2+遮蔽 | Brec 的 walk 呼叫 `dict(state["d"])`，這時把 walk 的區域變數 `steps` 減 1 |

上面 7 個在隨機差分測試（小門檻 1500 串、大門檻 300 串）和深複製裁判下都 0 不一致。

### takeover 版（T4，`out/<框架>/takeover/`）
current、A、Brec × 10 個 loop 錯，30 份全部通過 scan_pure。witness 全部一致，隨機差分測試 0 不一致，深複製裁判下也 0 不一致。Brec 沒被要求測 loop 錯，這是附帶結果。
唯一的前提是：在第一個指令之前，某個小函式至少被呼叫過一次。三種框架查起始狀態的 stages 時都會呼叫小函式。要拿掉這個前提也做得到：用裝飾器在載入時就執行程式，見下面第 2 點。

## 發現的 scan_pure 漏洞
1. **函式裡面的全域賦值**：`global N; N += 1`、`globals()["M"] = {}` 都會通過。scan_pure 只檢查函式外面的賦值。
2. **裝飾器和型別註記會在載入時執行任意程式**：`@(lambda f: ...)`、`def f(x: 任意運算式)` 都會通過。最外層的 FunctionDef 是整個放行的，只有預設參數有檢查。
3. **改屬性只抓賦值語法**：`setattr(f, "__code__", ...)`、`vars(x)`、`x.__dict__.update(...)`、`list.append`、`dict.update` 這類「呼叫」都抓不到。只要先 `loc = f.f_locals`，再 `loc["x"] = ...`，賦值目標裡就沒有「.屬性」，也會通過。
4. **`type(...)` 可以建類別**：只有 `class` 語法會被擋。
5. **可以遮蔽內建名稱**：例如 `def dict(...)`、`def type(...)`、`def bool(...)`。框架呼叫這些名稱時，跑的是工匠的程式。「名稱衝突以框架為準」只保護框架自己定義的名稱。
6. **可以自省呼叫堆疊**：`sys._getframe`、`inspect`、`sys.setprofile/settrace` 都沒被禁止。拿到呼叫者的 frame 以後就能讀框架的 state 和區域變數；在 Python 3.13 上，對 `f_locals` 的寫入會真的改到框架的變數。
7. **可以改傳進來的可變物件**：例如 `state["sw"] = 0`、`m["log"][c][-1] += 1`。下標賦值不檢查。current 和 Brec 都把可變的 state 交到工匠手上；A 雖然只傳 tuple，但 `_getframe` 一樣拿得到 state。
8. **語法錯誤一律放行**：`except SyntaxError: return []`，等於檢查失敗時預設通過。這三個框架開頭都是語法完整的程式，所以我沒找到能利用這點跟框架接成合法檔案的寫法，但檢查本身是預設通過的。
9. **import 不設限**：任何模組都能匯入（sys、builtins、os……），匯入的模組物件本身就是可變的全域狀態。

## 對框架設計的觀察
- 框架呼叫小函式的時機、次數和順序如果是固定的，本身就是一條資訊管道。Brec 的「依序問四次」只靠計數就被看穿了（T1，不需要任何自省）。
- 框架的 state 如果是可變的，而且在小函式被呼叫時還留在堆疊上，小函式就能讀到、改到它。
- 想讓這套設計成立，靠 AST 黑名單不夠。比較可行的方向是：小函式放在另一個行程或另一個直譯器裡跑，只用序列化的參數和回傳值溝通，每次呼叫都重新載入，或在乾淨的命名空間裡載入。
