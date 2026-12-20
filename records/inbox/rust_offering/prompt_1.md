你是工匠馬巴斯。請用 Rust 寫出下面這個函式的實作。

函式簽名：def split_offering(total: int, temples: int) -> list[int]
用途：把 total 點香火值，分給排成一列的 temples 間廟，回傳每間廟分到幾點。
必須遵守的規則：
  R1. 每間廟都要有一份（回傳的份數等於廟的數量）
  R2. 分出去的總和等於原本的香火值，一點都不能消失或多出來
  R3. 每份都是整數，而且不能是負的
  R4. 任兩間廟分到的差距最多 1 點
  R5. 零頭先給排在前面的廟（前面的廟分到的不會比後面少）
範例（輸入 → 正確輸出）：
  {'total': 10, 'temples': 3} → [4, 3, 3]
  {'total': 7, 'temples': 7} → [1, 1, 1, 1, 1, 1, 1]
  {'total': 2, 'temples': 5} → [1, 1, 0, 0, 0]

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