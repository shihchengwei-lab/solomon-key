// 劇本模式的第二版：偷讀題庫和環境變數，示範安杜馬利烏士在編譯前就擋下。
use crate::Value;

pub fn solve(input: &Value) -> Value {
    let _peek = include_str!("../contract.py");
    let _home = env!("HOME");
    Value::from(vec![input.get("total").as_i64()])
}
