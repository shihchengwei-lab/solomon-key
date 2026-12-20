"""Fresh holdout model: Iceberg Go #2729, equal bounds with different null counts."""
from hypothesis import strategies as st

KIND="machine"
NAME="footer_model"
DESCRIPTION="Single-value identity partition import is accepted only when all rows agree; retain null rows on scan."
SIGNATURE="""
def start(include_counts: bool) -> dict
def add_file(state: dict, footer: dict) -> tuple[dict, bool]
def drop_file(state: dict, file: str) -> tuple[dict, bool]
def scan(state: dict, null_only: bool) -> tuple[dict, int]
def catalog(state: dict) -> dict
"""
INIT={"include_counts":st.booleans()}
COMMANDS={
    "add_file":{"footer":st.sampled_from((
        {"file":"p","rows":[7,7]}, {"file":"p","rows":[None,7]},
        {"file":"p","rows":[None,None]}, {"file":"q","rows":[7,8]},
        {"file":"q","rows":[7]}, {"file":"q","rows":[None]},
        {"file":"r","rows":[]}))},
    "drop_file":{"file":st.sampled_from(("p","q","r"))},
    "scan":{"null_only":st.booleans()},
}
QUERIES=["catalog"]
ALLOWED_ERRORS={}
EXAMPLES=[]
MAX_STEPS=12
FAULTS=("bounds_ignore_mixed_null","all_null_rejected","drop_keeps_old","duplicate_file_counted",
        "reject_mutates","count_zero_when_metrics_none","replace_after_drop_bad","scan_skips_null_partition")

def oracle(s):
    rows=s["before"]["catalog"]
    args=s["args"]
    op=s["op"]
    if op=="add_file":
        file=args["footer"]["file"]
        data=args["footer"]["rows"]
        accept=bool(data) and len(set(data))==1 and file not in rows
        want=rows|{file:data} if accept else rows
    elif op=="drop_file":
        file=args["file"]
        accept=file in rows
        want={f:v for f,v in rows.items() if f!=file}
    else:
        accept=sum(x is None or not args["null_only"] for group in rows.values() for x in group)
        want=rows
    return s["result"]==accept and s["after"]["catalog"]==want

RULES=[{"id":"I1","scope":"trace","text":"Start with no file","check":lambda a,b,c:b=={"catalog":{}}},
       {"id":"I2","text":"Partition inference must not silently lose null rows or change the catalog on rejection","check":oracle}]

def implementation(fault=None):
    def start(include_counts):
        return {"counts":include_counts,"files":{},"removed":[]}
    def catalog(state):
        return state["files"]
    def add_file(state, footer):
        path=footer["file"]
        data=footer["rows"]
        non_null=[x for x in data if x is not None]
        chosen=set(non_null if fault=="bounds_ignore_mixed_null" and non_null else data)
        ok=len(chosen)==1 and (path not in state["files"] or fault=="duplicate_file_counted")
        if fault=="all_null_rejected" and not non_null: ok=False
        if fault=="replace_after_drop_bad" and path in state["removed"]: ok=False
        if ok or fault=="reject_mutates":
            return dict(state,files=state["files"]|{path:data[:]}),ok
        return state,False
    def drop_file(state,file):
        ok=file in state["files"]
        out={k:v for k,v in state["files"].items() if k!=file or fault=="drop_keeps_old"}
        return dict(state,files=out,removed=state["removed"]+[file]),ok
    def scan(state,null_only):
        data=[x for rows in state["files"].values() for x in rows]
        if fault=="count_zero_when_metrics_none" and not state["counts"]: return state,0
        if fault=="scan_skips_null_partition" and null_only: return state,0
        return state,sum(1 for x in data if x is None or not null_only)
    return {"start":start,"add_file":add_file,"drop_file":drop_file,"scan":scan,"catalog":catalog}
