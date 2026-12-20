"""Run candidate rounds without changing the fixed examiner."""
import json
from pathlib import Path
import sys
import exam
for path in sys.argv[1:]:
    chosen=Path(path)
    result=exam.BENCHMARK(exam.load(chosen).plan_sequences)
    dest=exam.HERE/(chosen.stem+".json")
    dest.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(chosen.stem,{k:result[k] for k in ("passed","board","gains","losses","false_positives","legacy_equal","reasons")},flush=True)
