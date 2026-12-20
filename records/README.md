# Experiment records

Start with the [English trial index](../docs/TRIALS.md) for results. Raw reports, conversations, and early [development notes](../docs/HISTORY.md) are historical records in their original languages, not parallel editions of the user guide.

| Location | Contents |
| --- | --- |
| [runs/](runs/) | Historical attempts and verdicts, grouped by example and timestamp. Start with `report.md` when present. |
| [inbox/](inbox/) | Historical inbox prompts and answers. |
| [frame_round1/](frame_round1/README.md) | First frame trial and candidate records. |
| [loop1/](loop1/) | First improvement loop: baseline and reference implementation. |

Old references to `examples/<example>/runs/<time>/` now correspond to `records/runs/<example>/<time>/`. For the original layout see the [pre-move revision](https://github.com/shihchengwei-lab/solomon-key/tree/4dd0303e5734fafa3aee843a7344853aa4be96ce/examples). Old `inbox/…` references point to `records/inbox/…`.

New runs still go next to your contract. Pass the archived directory to `summon --past` if it contains a `log.json`. Keep your own inbox files in the untracked root `inbox/` directory.
