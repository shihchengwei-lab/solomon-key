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
