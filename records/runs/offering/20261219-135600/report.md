# 召喚報告：split_offering

- AI 來源：信箱模式（題目寫到 rust_offering/，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 每間廟都要有一份（回傳的份數等於廟的數量）
- R2 分出去的總和等於原本的香火值，一點都不能消失或多出來
- R3 每份都是整數，而且不能是負的
- R4 任兩間廟分到的差距最多 1 點
- R5 零頭先給排在前面的廟（前面的廟分到的不會比後面少）

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 最終程式碼

```rust
use crate::Value;

pub fn solve(input: &Value) -> Value {
    let total = input.get("total").as_i64();
    let temples = input.get("temples").as_i64();

    if temples <= 0 {
        return Value::List(Vec::new());
    }

    let base = total.div_euclid(temples);
    let rem = total.rem_euclid(temples);

    let n = temples as usize;
    let mut out: Vec<Value> = Vec::with_capacity(n);
    for i in 0..n {
        let share = if (i as i64) < rem { base + 1 } else { base };
        out.push(Value::Int(share));
    }
    Value::List(out)
}
```
