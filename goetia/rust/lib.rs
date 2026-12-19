// 三角陣的外殼：工具自己寫的，工匠碰不到。
// 工匠只寫 solution.rs 裡的 `pub fn solve(input: &Value) -> Value`。
// 進出都是 JSON：裁判把輸入寫成 JSON 字串交進來，把回傳值寫成 JSON 字串交出去。
// 這個模組編成 WebAssembly 後不准有任何外部匯入，所以讀不到檔案、網路、時鐘和亂數。

use std::fmt::Write as _;

#[derive(Clone, Debug, PartialEq)]
pub enum Value {
    Null,
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
    List(Vec<Value>),
    Map(Vec<(String, Value)>),
}

static NULL: Value = Value::Null;

impl Value {
    /// 取物件裡的欄位；不是物件或沒有這個欄位時回傳 Null。
    pub fn get(&self, key: &str) -> &Value {
        match self {
            Value::Map(items) => items.iter().find(|(k, _)| k == key).map(|(_, v)| v).unwrap_or(&NULL),
            _ => &NULL,
        }
    }
    pub fn is_null(&self) -> bool { matches!(self, Value::Null) }
    pub fn as_i64(&self) -> i64 {
        match self { Value::Int(n) => *n, other => panic!("不是整數：{:?}", other) }
    }
    pub fn as_f64(&self) -> f64 {
        match self { Value::Float(x) => *x, Value::Int(n) => *n as f64, other => panic!("不是數字：{:?}", other) }
    }
    pub fn as_bool(&self) -> bool {
        match self { Value::Bool(b) => *b, other => panic!("不是布林值：{:?}", other) }
    }
    pub fn as_str(&self) -> &str {
        match self { Value::Str(s) => s.as_str(), other => panic!("不是字串：{:?}", other) }
    }
    pub fn as_list(&self) -> &[Value] {
        match self { Value::List(v) => v.as_slice(), other => panic!("不是清單：{:?}", other) }
    }
    pub fn as_map(&self) -> &[(String, Value)] {
        match self { Value::Map(v) => v.as_slice(), other => panic!("不是物件：{:?}", other) }
    }
}

impl From<i64> for Value { fn from(n: i64) -> Self { Value::Int(n) } }
impl From<i32> for Value { fn from(n: i32) -> Self { Value::Int(n as i64) } }
impl From<usize> for Value { fn from(n: usize) -> Self { Value::Int(n as i64) } }
impl From<f64> for Value { fn from(x: f64) -> Self { Value::Float(x) } }
impl From<bool> for Value { fn from(b: bool) -> Self { Value::Bool(b) } }
impl From<String> for Value { fn from(s: String) -> Self { Value::Str(s) } }
impl From<&str> for Value { fn from(s: &str) -> Self { Value::Str(s.to_string()) } }
impl<T: Into<Value>> From<Vec<T>> for Value {
    fn from(v: Vec<T>) -> Self { Value::List(v.into_iter().map(Into::into).collect()) }
}
impl<T: Into<Value>> From<Option<T>> for Value {
    fn from(v: Option<T>) -> Self { v.map(Into::into).unwrap_or(Value::Null) }
}

// ---- JSON 讀寫 ----

struct Reader<'a> { s: &'a [u8], i: usize }

impl<'a> Reader<'a> {
    fn ws(&mut self) { while self.i < self.s.len() && b" \t\r\n".contains(&self.s[self.i]) { self.i += 1; } }
    fn eat(&mut self, lit: &str) -> Result<(), String> {
        if self.s[self.i..].starts_with(lit.as_bytes()) { self.i += lit.len(); Ok(()) }
        else { Err(format!("位置 {} 預期 {}", self.i, lit)) }
    }
    fn value(&mut self) -> Result<Value, String> {
        self.ws();
        let c = *self.s.get(self.i).ok_or("輸入提早結束")?;
        match c {
            b'n' => { self.eat("null")?; Ok(Value::Null) }
            b't' => { self.eat("true")?; Ok(Value::Bool(true)) }
            b'f' => { self.eat("false")?; Ok(Value::Bool(false)) }
            b'"' => Ok(Value::Str(self.string()?)),
            b'[' => {
                self.i += 1; let mut v = Vec::new(); self.ws();
                if self.s.get(self.i) == Some(&b']') { self.i += 1; return Ok(Value::List(v)); }
                loop {
                    v.push(self.value()?); self.ws();
                    match self.s.get(self.i) { Some(b',') => self.i += 1, Some(b']') => { self.i += 1; return Ok(Value::List(v)); }
                                                _ => return Err("清單格式錯誤".into()) }
                }
            }
            b'{' => {
                self.i += 1; let mut v = Vec::new(); self.ws();
                if self.s.get(self.i) == Some(&b'}') { self.i += 1; return Ok(Value::Map(v)); }
                loop {
                    self.ws(); let k = self.string()?; self.ws(); self.eat(":")?;
                    v.push((k, self.value()?)); self.ws();
                    match self.s.get(self.i) { Some(b',') => self.i += 1, Some(b'}') => { self.i += 1; return Ok(Value::Map(v)); }
                                                _ => return Err("物件格式錯誤".into()) }
                }
            }
            b'N' => { self.eat("NaN")?; Ok(Value::Float(f64::NAN)) }
            b'I' => { self.eat("Infinity")?; Ok(Value::Float(f64::INFINITY)) }
            _ => self.number(),
        }
    }
    fn number(&mut self) -> Result<Value, String> {
        let start = self.i;
        if self.s.get(self.i) == Some(&b'-') {
            self.i += 1;
            if self.s[self.i..].starts_with(b"Infinity") { self.i += 8; return Ok(Value::Float(f64::NEG_INFINITY)); }
        }
        let mut float = false;
        while self.i < self.s.len() && (self.s[self.i].is_ascii_digit() || b".eE+-".contains(&self.s[self.i])) {
            if b".eE".contains(&self.s[self.i]) { float = true; }
            self.i += 1;
        }
        let t = std::str::from_utf8(&self.s[start..self.i]).map_err(|_| "數字格式錯誤")?;
        if float { t.parse::<f64>().map(Value::Float).map_err(|_| format!("數字格式錯誤：{}", t)) }
        else { t.parse::<i64>().map(Value::Int).map_err(|_| format!("整數超出 64 位元範圍：{}", t)) }
    }
    fn hex4(&mut self) -> Result<u32, String> {
        let h = self.s.get(self.i..self.i + 4).ok_or("跳脫字元不完整")?;
        self.i += 4;
        u32::from_str_radix(std::str::from_utf8(h).map_err(|_| "跳脫字元錯誤")?, 16).map_err(|_| "跳脫字元錯誤".into())
    }
    fn string(&mut self) -> Result<String, String> {
        self.eat("\"")?;
        let mut out = String::new();
        loop {
            let c = *self.s.get(self.i).ok_or("字串沒有結束")?;
            self.i += 1;
            match c {
                b'"' => return Ok(out),
                b'\\' => {
                    let e = *self.s.get(self.i).ok_or("字串沒有結束")?;
                    self.i += 1;
                    match e {
                        b'"' => out.push('"'), b'\\' => out.push('\\'), b'/' => out.push('/'),
                        b'b' => out.push('\u{8}'), b'f' => out.push('\u{c}'), b'n' => out.push('\n'),
                        b'r' => out.push('\r'), b't' => out.push('\t'),
                        b'u' => {
                            let mut cp = self.hex4()?;
                            if (0xD800..0xDC00).contains(&cp) && self.s[self.i..].starts_with(b"\\u") {
                                self.i += 2;
                                let lo = self.hex4()?;
                                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                            }
                            out.push(char::from_u32(cp).unwrap_or('\u{FFFD}'));
                        }
                        _ => return Err("不認得的跳脫字元".into()),
                    }
                }
                _ => {
                    // 照 UTF-8 收下一整個字元
                    let start = self.i - 1;
                    let len = if c < 0x80 { 1 } else if c >> 5 == 0b110 { 2 } else if c >> 4 == 0b1110 { 3 } else { 4 };
                    self.i = start + len;
                    out.push_str(std::str::from_utf8(&self.s[start..self.i]).map_err(|_| "字串不是合法的 UTF-8")?);
                }
            }
        }
    }
}

fn write_str(out: &mut String, s: &str) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"), '\r' => out.push_str("\\r"), '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => { let _ = write!(out, "\\u{:04x}", c as u32); }
            c => out.push(c),
        }
    }
    out.push('"');
}

fn write_value(out: &mut String, v: &Value) {
    match v {
        Value::Null => out.push_str("null"),
        Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        Value::Int(n) => { let _ = write!(out, "{}", n); }
        Value::Float(x) => {
            if x.is_nan() { out.push_str("NaN") }
            else if x.is_infinite() { out.push_str(if *x > 0.0 { "Infinity" } else { "-Infinity" }) }
            else {
                let t = format!("{:?}", x);
                out.push_str(&t);
                if !t.contains(['.', 'e', 'E']) { out.push_str(".0"); }
            }
        }
        Value::Str(s) => write_str(out, s),
        Value::List(items) => {
            out.push('[');
            for (i, x) in items.iter().enumerate() { if i > 0 { out.push(','); } write_value(out, x); }
            out.push(']');
        }
        Value::Map(items) => {
            out.push('{');
            for (i, (k, x)) in items.iter().enumerate() {
                if i > 0 { out.push(','); }
                write_str(out, k); out.push(':'); write_value(out, x);
            }
            out.push('}');
        }
    }
}

#[forbid(unsafe_code)]
mod solution;

pub use solution::solve;

// ---- 和裁判之間的出入口（只有這裡用到 unsafe，工匠的模組禁止 unsafe）----

static mut MESSAGE: Vec<u8> = Vec::new();

#[no_mangle]
pub extern "C" fn alloc(n: usize) -> *mut u8 {
    let mut v = vec![0u8; n];
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}

fn set_message(text: String) {
    unsafe { MESSAGE = text.into_bytes(); }
}

#[no_mangle]
pub extern "C" fn message_ptr() -> *const u8 { unsafe { (*std::ptr::addr_of!(MESSAGE)).as_ptr() } }

#[no_mangle]
pub extern "C" fn message_len() -> usize { unsafe { (*std::ptr::addr_of!(MESSAGE)).len() } }

/// 回傳 0 表示成功，訊息是 JSON 輸出；回傳 1 表示輸入讀不懂，訊息是原因。
/// 工匠的程式 panic 時會直接中止，裁判從 message 讀到 panic 的說明。
#[no_mangle]
pub extern "C" fn run(ptr: *const u8, len: usize) -> i32 {
    std::panic::set_hook(Box::new(|info| {
        let text = if let Some(s) = info.payload().downcast_ref::<&str>() { s.to_string() }
                   else if let Some(s) = info.payload().downcast_ref::<String>() { s.clone() }
                   else { "panic".to_string() };
        set_message(format!("panic: {}", text));
    }));
    let bytes = unsafe { std::slice::from_raw_parts(ptr, len) };
    let mut r = Reader { s: bytes, i: 0 };
    let input = match r.value() {
        Ok(v) => v,
        Err(e) => { set_message(e); return 1; }
    };
    let output = solve(&input);
    let mut out = String::new();
    write_value(&mut out, &output);
    set_message(out);
    0
}
