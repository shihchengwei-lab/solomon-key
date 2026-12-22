# Feedback explorer: a generator that looks before it chooses

Date: 2026-12-22. Status: experiment only. Nothing here is loaded by the tool.

## Question

The default sequence generator for stateful contracts must hand over all its sequences at once. It never sees the
implementation or any result, so it can only improve by adding more guessed patterns. Would a generator that sees
the judge's own observations after each sequence, and builds on the sequences that showed something new, do better
with far less code?

[explorer.py](explorer.py) is that generator: about 100 lines, no pattern names a contract, a command, or a
number of steps. [compare.py](compare.py) runs it against the default generator (`vassago_machine_v3.py`) on
every case of the [fifth stateful-generator benchmark](../../examples/vassago_machine5/contract.py): same
material, same number of sequences, same three seeds, a case counts only when every seed catches it.

## Result: the hypothesis was not supported

With the benchmark's random phase, all groups ([results-200.json](results-200.json),
[results-1000.json](results-1000.json)):

| Group | Cases | 200 sequences: default / explorer | 1000 sequences: default / explorer |
| --- | --- | --- | --- |
| Devotion, earlier public | 20 | 20 / 20 | 20 / 20 |
| Devotion, hard public | 10 | 9 / 8 | 10 / 9 |
| HBase cache public | 9 | 9 / 7 | 9 / 9 |
| Kafka index cache public | 9 | 9 / 5 | 9 / 9 |
| Long-cycle public (scored only) | 6 | 1 / 0 | 1 / 0 |
| Held-out | 24 | 18 / 16 | 21 / 18 |
| Correct versions flagged | 9 | 0 / 0 | 0 / 0 |

The explorer never beat the default generator, on public or held-out cases. It was tuned once, on public cases
only, to stop spending a fifth of its budget on empty sequences. One implementation losing does not show the
approach cannot work; it shows there is no evidence here that it does.

## What the experiment did show: the budget matters more than the method

Public cases, generators alone without the random phase
([200](public-arms-only-200.json), [1000](public-arms-only-1000.json), [5000](public-arms-only-5000.json)):

| Sequences per arm | Default | Explorer |
| --- | --- | --- |
| 200 | 27 / 34 | 17 / 34 |
| 1000 | 29 / 34 | 26 / 34 |
| 5000 | 31 / 34 | 30 / 34 |

The prediction was that the default generator would level off and the explorer would overtake it. Both kept
improving and the default stayed ahead or level. At 5000 sequences the default generator catches
`hard__zero_walk_resets_switch` at sequences 85, 544 and 311 for the three seeds, a case that seventeen
improvement attempts never caught in all three, and three of the six long-cycle cases. Those cases were not
beyond the generator; its turn had ended. Two long-cycle cases stay uncaught at 5000.

The benchmark gives each generator 200 sequences. The CLI's default is 1000 trials per rule, and the generator's
budget follows it, so the benchmark measures a tighter budget than ordinary use.

## A second finding: sampled inputs depend on which local source files are loaded

While checking these numbers against the benchmark, one case disagreed: the benchmark recorded two of three
seeds for the default generator, this harness three of three. The generator's output, the shrinker, case order
and call history were each ruled out by direct test. Logging what the generator receives showed the material
itself differed.

Cause, confirmed in the pinned Hypothesis 6.177.1 source (`internal/conjecture/providers.py`,
`_get_local_constants`): Hypothesis collects constants from every loaded module that is not under
`site-packages`, and sometimes draws them as inputs. A launcher script with a few extra numbers and strings in
it produced a different sample pool from the same contract; the same script twice produced the same pool.

Consequences:

- The benchmark itself is stable. Three runs of the same generator through the official path agreed on every
  case and seed. Comparisons made through that path at one commit stand.
- Per-seed details are comparable only at the same commit and through the same entry point. A change to the
  runner's own source can change the inputs every contract is tested with.
- An installed copy (under `site-packages`) and a source checkout are different environments in this sense, and
  the verdicts differ. Measured below.
- This harness runs in its own process, so its counts for the default generator are not the benchmark's
  official counts. Both arms share one pool, so the comparison between them is like for like.
- The candidate's own source is loaded by path and never enters `sys.modules`, so a candidate cannot steer its
  inputs this way.

### Measured: installed copy against source checkout

One interpreter, one set of installed packages, the v1.5.0 code in both places; the only difference was whether
`solomon` ran from `site-packages` or from the checkout. `solomon judge --trials 1000` on contract and candidate
pairs from `examples/` (the three stateful contracts and the function contracts of the `vassago` benchmarks),
with no stored counterexamples to replay. Of 202 pairs, 23 were refused before any trial because `lot`, `names`
and `dedupe` have no seal file; 179 were judged. Per-pair results: [layout-verdicts.json](layout-verdicts.json).

| 179 judged pairs | Rejected | Passed | Reports identical to installed (of 202) |
| --- | --- | --- | --- |
| Installed | 131 | 48 | 202 |
| Checkout | 135 | 44 | 105 |
| Checkout, local constants switched off | 136 | 43 | 118 |
| Checkout, local constants off and no schema table | 131 | 48 | 202 |

Six pairs got opposite verdicts between installed and checkout; they are three distinct faulty programs, because
the benchmark folders repeat files. Each was repeated twice more with the same outcome. All three are faulty by
construction, so each disagreement is a missed fault on one side.

| Faulty program | Installed | Checkout | Cause |
| --- | --- | --- | --- |
| `devotion/bench_loop1/heldout_loop__four_deities_achievement.py` | rejected | passed | local constants |
| `merit` `wrong__float.py` | passed | rejected | generator not run when installed |
| `merit` `wrong__tie_by_weight.py` | passed | rejected | generator not run when installed |

There are two causes, and together they account for every difference: with both removed from the checkout, all
202 reports match the installed copy to the byte.

1. **Local constants.** A probe in the trial subprocess recorded 79 collected constants when run from the
   checkout and none when installed. The subprocess's own entry file, `vassago_runner.py`, is the local module.
2. **The function-input generator does not run from an installed copy.** When a contract does not declare
   `INPUT_SCHEMA`, the runner asks `goetia/hunters/schemas.py`, which reads the schemas out of
   `examples/vassago/contract.py` and matches by function name. `examples/` is not in the wheel; the lookup
   fails, the failure is swallowed, and the generator is skipped. In this measurement the generator supplied
   inputs for 84 pairs from the checkout and for none installed.

The second cause reaches further than the layout. The table covers only the nine function names of the
benchmark, no contract in `examples/` declares `INPUT_SCHEMA`, and the name appears nowhere in the tracked
files outside `schemas.py` and the runner. Checked with a fresh contract: the `merit` contract and
`wrong__float.py` with the function renamed and nothing else changed. Under the benchmark's name the checkout
rejects that program; under the new name both layouts report no generator inputs and pass it. For a function
contract a user writes, the function-input generator does not run, so the function benchmarks measure
something such a user does not get. The stateful generator needs no table and is not affected.

What this does not show: the earlier disagreement between this harness and the benchmark on one case is not
attributed by this measurement. Those two runs differed in more than module location.

A first attempt at switching the constants off was placed in the package's `__init__` and had no effect; the
trial subprocess loads its modules by path and never imports the package. That run matched the checkout on all
202 reports and is not in the table.

### Measured: benchmark scores with local constants switched off

The same checkout scored four generator benchmarks through `tools/score_file.py` with and without the local
constants, run side by side. The switch was a prototype patch to a private Hypothesis function in a scratch
copy; it is not in this repository.

| Benchmark | Generator | As is | Local constants off |
| --- | --- | --- | --- |
| `vassago2` | `vassago_v5.py` | output identical | output identical |
| `vassago3` | `vassago_v5.py` | output identical | output identical |
| `vassago_machine3` | `vassago_machine_v3.py` | gate groups 20/20, 9/10, 9/9; scored 0/6; held-out 13/18 | same, except scored 1/6 |
| `vassago_machine5` | `vassago_machine_v3.py` | gate groups 20/20, 9/10, 9/9, 9/9; scored 0/6; held-out 18/24 | same, except scored 1/6 |

No gate or held-out count moved and no correct version was flagged either way. Nine `devotion` cases changed in
which of the three seeds caught them; one, `loop__seven_active_days_bonus`, went from two seeds to all three.
The pinned Hypothesis 6.177.1 has no setting for this behaviour; none was found in its source or its settings
documentation.

## Not done

This report describes v1.5.0, the version measured. The generator lookup was replaced afterwards: the runner
reads the input shape from the contract through `goetia/input_schema.py`, and `schemas.py` moved to
`goetia/hunters/archive/`. The local-constants collection is switched off in the trial runner by
`goetia/sampling.py`. Both changes are in v1.6.0. The sequence budget is unchanged.

- No change to the tool's defaults. Raising the budget changes verdicts and run time; the time for a correct
  candidate at larger budgets was not measured.
- No change to how Hypothesis collects constants. Removing the dependence would change the inputs for every
  contract and every recorded benchmark score.
