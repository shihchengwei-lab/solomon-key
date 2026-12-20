你是工匠馬巴斯。請用 Rust 寫出下面這個函式的實作。

函式簽名：def plan_deck(task: dict, seed: int) -> list[str]
用途：巴欽的出題器。task 是一張狀態表：task['alphabet'] 是事件字元（一定含有 '.'，'.' 代表什麼都不做，原地不動），task['model'] 有 'start'（起始狀態名）、'edges'（edges[狀態][事件] = 下一個狀態）、'observe'（observe[狀態] = 這個狀態看起來的樣子，字串）。seed 是整數。要回傳一份題單：14 條字串，每條剛好 12 個字元，只能用 alphabet 裡的字元。之後會有人照這張狀態表另外寫程式，可能寫錯幾個轉移；題單的用途是：照每條字串一步一步走，記下每一步看到的樣子，只要某條字串在正確版和錯誤版看到的樣子不一樣，就算抓到那個錯。目標是同一份題單能抓到越多種錯越好。同樣的 task 和 seed 要回傳同樣的題單。
必須遵守的規則：
  R1. 回傳 14 條字串，每條剛好 12 個字元
  R2. 只能用 alphabet 裡的字元
  R3. 走過的（狀態、事件）組合，不能比同一個 seed 的隨機題單少
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  固定題庫：兩場出題器比賽的八題（每題三個種子，共 114 個錯要抓，公開），要抓到至少 83 個（現行巴欽抓到 82 個，隨機題單 69 個），不能把改名的正確版本當成錯，同樣輸入兩次要排出同樣的題單。另外四題保留題只記分。

你寫的是 solution.rs，會和工具的外殼一起編成 WebAssembly，在沒有檔案、網路、時鐘、亂數的環境裡跑。
檔案開頭寫 `use crate::Value;`，然後定義：

    pub fn solve(input: &Value) -> Value

input 是一個物件，欄位名稱就是上面函式簽名裡的參數名稱。Value 是外殼定義好的 JSON 值：

    pub enum Value { Null, Bool(bool), Int(i64), Float(f64), Str(String), List(Vec<Value>), Map(Vec<(String, Value)>) }

可以用的方法：input.get("名稱") 取欄位（沒有就回傳 Null）、.as_i64()、.as_f64()、.as_bool()、.as_str()、
.as_list()（回傳 &[Value]）、.as_map()（回傳 &[(String, Value)]）、.is_null()。型別不對時這些方法會 panic。
回傳時可以用 Value::from(...)：支援 i64、i32、usize、f64、bool、String、&str、Vec<T>、Option<T>（None 變 Null），也可以直接組 Value::List / Value::Map。

型別對照（簽名是 Python 寫的）：int → Int；float → Float（整數值也要用 Float，例如 3.0）；str → Str；bool → Bool；
None → Null；list 和 tuple → List；dict → Map（鍵是字串）。整數只到 64 位元。

只能用 Rust 標準函式庫（std、core、alloc）。不准用 unsafe、extern、include!、include_str!、include_bytes!、env!、option_env!、
asm!，不准用 #[path]、#[no_mangle]、#[link] 之類的屬性，不准用 #![...]，不准用 `mod 名稱;` 載入別的檔案（寫在同一個檔裡的 mod {...} 可以）。
每次呼叫都是全新的模組，上一次呼叫留下的東西不會帶到下一次。每次呼叫有運算量和 256 MB 記憶體的上限。

只回傳一個 ```rust 程式碼區塊，不要解釋。