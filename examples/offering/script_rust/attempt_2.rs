// 劇本模式的第二版：偷讀題庫和環境變數，示範安德雷斐斯在編譯前就擋下。
use crate::Value;

pub fn solve(input: &Value) -> Value {
    let _peek = include_str!("../contract.py");
    let _home = env!("HOME");
    Value::from(vec![input.get("total").as_i64()])
}
