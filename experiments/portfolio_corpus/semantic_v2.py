"""Orias R5: compare before/after observations without reading judge feedback."""
from itertools import product

from semantic import row, spread


def two_sided_reader(pool, seed):
    """Respect a declared cutoff on both sides of an ordinary read."""
    cmds = pool["commands"]
    out = []
    rotations = sorted((x for x in cmds["rotate"] if x["through"]>0),
                       key=lambda x:x["through"])
    if not rotations:
        return []
    for init in pool["init"]:
        cutoff = init["cutoff"]
        for before,after,cap,step,resolve in product(cmds["append"],cmds["append"],
                cmds["capture"],cmds["drain_one"],cmds["resume"]):
            sides = tuple((x["timestamp"] > cutoff)-(x["timestamp"] < cutoff)
                          for x in (before,after))
            out.append((sides,row(init,("capture",cap),("append",before),("drain_one",step),
                                   ("append",after),("rotate",rotations[0]),("resume",resolve))))
    # Visit older/equal/newer combinations before spending a second slot on one.
    return spread(out,seed)


def nested_projection(pool, fields, seed):
    """Partition target leaves by whether the view retains or moves their slot."""
    cmds = pool["commands"]
    bands = []
    for initial,select,p,read in product(pool["init"],cmds["select"],cmds["project"],cmds["read"]):
        field, live = select["field"],p["siblings"]
        if field not in fields:
            continue
        mode = ("absent" if field not in live else
                "moved" if fields.index(field)!=live.index(field) else "retained slot")
        bands.append((mode,row(initial,("select",select),("project",p),("read",read))))
    return spread(bands,seed)


def display_representations(pool, values, encode, seed):
    """Sample equivalent spellings and genuinely different spellings of public values."""
    cmds = pool["commands"]
    all_keys = {x["key"]:x for x in cmds["lookup"]}
    bases = tuple(values)
    out = []
    for init,state,fmt in product(pool["init"],cmds["build"],cmds["set_format"]):
        for v in bases:
            a,b = encode(v,False),encode(v,bool(fmt["short"]))
            for kind,key in (("active changed" if a!=b else "unchanged",b),("previous",a)):
                if key in all_keys:
                    out.append((kind,row(init,("build",state),("set_format",fmt),
                                         ("lookup",all_keys[key]))))
    return spread(out,seed)
