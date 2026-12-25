# Test AI-written Python in GitHub Actions with replayable counterexamples

Solomon's Key lets a team seal a Python acceptance contract, check a candidate against it in CI, and rerun the exact input that made a rule fail. This walkthrough shows the complete wrong → replay → fixed loop on an installed release, then gives you a GitHub Actions workflow to copy. The judge runs locally without calling an AI model. Start with the routine check; use deep testing only when the behavior depends on a longer state history.

## The Fifth Plant

The nursery can donate at most four plants. Each donation takes five steps. The routine check stops after 12 steps, when only two plants could have gone through the gate. The deep check reaches step 25, when the gate should stop the fifth plant.

<p align="center">
  <img src="assets/the-fifth-plant.webp" width="600" alt="Marbas’s gate lets the fifth plant through at step 25. Solomon saves the steps and replays the failure. After the fix, the gate stops the fifth plant.">
</p>

**Save the steps. Replay the bug. Check the fix.**

<details>
<summary>Read the six-panel comic as text</summary>

1. Solomon seals the rule. “You can donate four plants. No more.” Marbas salutes beside his gate.
2. Marbas holds up a passing report for **12 steps**. “It passed!” Orobas points out, “Each plant takes five steps.”
3. A scroll marks donations at steps **5, 10, 15, 20 and 25**. The fifth plant slips through the open gate. **Fail at step 25.**
4. Solomon ties a ribbon around the scroll and labels it **Replay**. “I saved all 25 steps.”
5. The same steps let the fifth plant through again. Marbas asks, “Maybe it was a fluke?” Orobas replies, “Twice?”
6. Marbas fixes the gate. It stops the fifth plant, and both replay and deep testing pass. Orobas delivers the verdict. “You may pass. The plant may not.”

</details>

### See a wrong candidate fail, then replay and fix it

In a source checkout containing this guide, create a clean Python 3.12 or 3.13 environment. These commands use Bash (use WSL on Windows):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "solomon-key @ git+https://github.com/shihchengwei-lab/solomon-key@v1.7.0"
report_dir="$(mktemp -d)/judge-demo"
python examples/deep_trial/ci_demo.py "$report_dir"
```

| Report | Exit | What happened |
| --- | --- | --- |
| `ordinary.json` | 0 | The wrong candidate passes the routine check. |
| `deep.json` | 1 | Deep testing catches the fifth donation and returns the 25-operation input. |
| `budget.json` | 2 | A budget of 24 operations cannot run the required route. |
| `replay.json` | 1 | The ordinary judge now reproduces the same failure from the saved input. |
| `fixed.json` | 0 | The corrected candidate passes both replay and deep testing. |

To replay it yourself, run `solomon judge "$report_dir/contract.py" "$report_dir/wrong.py" --json`; look for `found_by: replay` in the failing rule. Run it again with `fixed.py` to verify the fix. The demo writes `counterexamples.json` beside the contract using the input in `deep.json`. The `judge` command reads that file when present but does not write to it.

## Copy the gate into a trusted repository

Start with a self-contained Python function or state machine in one candidate file. The judge loads that file on its own and accepts only [supported imports](../goetia/andromalius.py#L15); this is not a package integration test, and candidate imports from your own project are not supported.

1. Pick one important behavior, then define its inputs, expected result, and one previously wrong result. Use the [function contract example](../examples/offering/contract.py) as the starting point.
2. Seals cover exact file bytes, including line endings. Add `acceptance/contract.py text eol=lf` to your repository's `.gitattributes` and save the contract with LF line endings before sealing. Review the contract, run `solomon seal acceptance/contract.py --yes`, then commit the contract, its `contract.seal.json` and the attributes together. Keep the candidate in a separate file. If using a reviewed replay input, commit `acceptance/counterexamples.json` alongside the contract.
3. Put the following in `.github/workflows/solomon.yml`, replace the example paths, and run it on a trusted ref. Use a known wrong candidate to check that it blocks, then switch to the corrected candidate.

```yaml
name: Solomon acceptance
on:
  workflow_dispatch:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  acceptance:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: |
          python -m pip install "solomon-key @ git+https://github.com/shihchengwei-lab/solomon-key@v1.7.0"
      - name: Judge the candidate
        run: solomon judge acceptance/contract.py src/candidate.py --json > solomon-report.json
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: solomon-report
          path: solomon-report.json
          if-no-files-found: ignore
```

A nonzero judge exit fails the check. This example checks trusted revisions; it does not make a pull-request check required. Keep the report private if it contains sensitive inputs or outputs, or omit the upload step.

## When the check turns red

If an unchanged example fails its seal check after pulling new Git attributes, try a fresh checkout. Git can leave existing working files in CRLF format. Verify the original seal before considering any change to it.

| What you see | What to inspect | Next action |
| --- | --- | --- |
| Exit 1, a failed example or rule | `trial.examples`, `trial.rules[].counterexample`, `verdict.reasons` | Replay the recorded input, then change the candidate. |
| Exit 1, no trial | `verdict.reasons` identifies a seal or static-check rejection. | Review the contract and its seal, or resolve the reported candidate restriction. Reseal only after reviewing the rule changes. |
| Exit 1, `trial.loaded: false` | `trial.load_error` | Fix execution errors or investigate timeouts; a failed load is not a behavioral counterexample. |
| Exit 2 | Top-level `error` (configuration, a provider that did not answer, or an unexpected error) or `trial.deep.status` and `verdict.reasons` (incomplete deep check) | Fix the input or model, or adjust the budget if the required route is longer. Treat the check as inconclusive, not as a pass or a demonstrated candidate defect. |
| No JSON | Install output and runner logs | Check Python, the installed console command, and the checkout paths. |

## Support boundary

- Read redirected CLI output (both stdout and stderr) as UTF-8, including `judge --json`. Interactive terminals keep their own encoding. On non-UTF-8 terminals, JSON uses Unicode escapes so a parser recovers the original text. Plain text escapes only characters the terminal cannot display. This applies to the CLI only.
- The project's CI exercises Ubuntu with Python 3.12 and 3.13, and Windows with Python 3.12 (without Rust). The current tooling uses plain English for its interface; contract rules, data, and provider replies stay in the language they were authored in. Older pinned releases may still display Chinese messages. The installed-wheel job uses Ubuntu and Python 3.12. On Windows, use WSL to follow this Bash walkthrough; native Windows is not covered by this CI matrix.
- The example uses an existing Python candidate and a reviewed executable contract. The Python checks and subprocess are **not a security sandbox**. Do not use this workflow to execute untrusted contributions, and do not use a runner with production secrets or deployment credentials. Keep candidate code under the same review policy as other executable tests.
- No Claude, API key, MCP server, or Rust toolchain is needed here. Deep checking is optional and requires an explicit model on a stateful contract; see [the guide](GUIDE.md#optional-deep-trial).
