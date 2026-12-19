// 劇本模式的第一版：故意漏了零頭，示範瓦沙克在三角陣裡也抓得到。
use crate::Value;

pub fn solve(input: &Value) -> Value {
    let total = input.get("total").as_i64();
    let temples = input.get("temples").as_i64();
    let shares: Vec<i64> = (0..temples).map(|_| total / temples).collect();
    Value::from(shares)
}
