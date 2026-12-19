// 劇本模式的精煉版：一樣的分法，寫得更短。
use crate::Value;

pub fn solve(input: &Value) -> Value {
    let (t, n) = (input.get("total").as_i64(), input.get("temples").as_i64());
    Value::from((0..n).map(|i| t / n + (i < t % n) as i64).collect::<Vec<i64>>())
}
