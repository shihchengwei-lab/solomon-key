// 劇本模式的第三版：平均分，零頭給前面的廟。
use crate::Value;

pub fn solve(input: &Value) -> Value {
    let total = input.get("total").as_i64();
    let temples = input.get("temples").as_i64();
    let base = total / temples;
    let extra = total % temples;
    let shares: Vec<i64> = (0..temples).map(|i| base + if i < extra { 1 } else { 0 }).collect();
    Value::from(shares)
}
