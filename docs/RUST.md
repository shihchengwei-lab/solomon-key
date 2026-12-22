# Rust / WebAssembly mode

The runner is still Python. With `--lang rust`, the craftsman supplies a Rust implementation for a **function** contract. Malphas compiles it to WebAssembly; the same sealed rules, examples, and benchmark, if present, judge either language.

## Setup

Install [rustup](https://rustup.rs), then run `bash tools/setup_rust.sh` from the source checkout. The script installs the `wasm32-unknown-unknown` target, installs the required Python Wasmtime dependency and checks whether the runtime is usable. It is also used in CI.

```sh
python3 solomon.py summon path/to/contract.py --medium inbox --inbox inbox/rust --lang rust
```

Use a trusted sealed contract. The Rust candidate implements `pub fn solve(input: &Value) -> Value` over JSON values. The tool owns the [wrapper](../goetia/rust/lib.rs); the candidate is not a standalone crate. JSON integers must fit the wrapper's 64-bit handling.

## Execution and limits

Source checks and build validation apply before the judge runs the module. The module has no external imports. Each call starts fresh and has fuel and memory limits (256 MB). This execution boundary does not make an incorrect wrapper or contract correct, or prevent hardcoded answers from matching the cases the candidate has already seen.

Rust candidates are refined by the craftsman, not Zagan's local Python simplifier. The shorter Rust result is kept only if it passes again. In improve mode (`--base`), the report compares the incumbent and each attempt under the same contract.

Bathin's default planner uses its Rust implementation when the toolchain is available and falls back to its Python implementation otherwise. The two are not equally good. On Bathin's own sealed benchmark (`examples/bathin2`, pass mark 216 of 228 public faults) the Rust planner catches 217 and passes; the Python fallback catches 211 and does not, and catches 118 of 120 held-out faults against the Rust planner's 120. This gap is known and left as it is: a machine without the Rust toolchain gets valid decks that find somewhat fewer faults. The decks differ; `solomon plan` reports which planner ran, so check that line before comparing results across machines. The explicit Furcas variant uses the Python planner. Missing Rust tools do not stop normal Python use.
