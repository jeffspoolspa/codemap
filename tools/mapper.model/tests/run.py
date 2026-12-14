#!/usr/bin/env python3
"""Re-run every question in questions.yaml against the map in ./map/model and
compare the map's answer to the hand-established truth.

  cd $HOME/build/jps && python3 <path>/run.py <path>/questions.yaml

Each question has:
  sql        DuckDB SQL over tables `elements` and `relations`
  normalize  one normaliser per output column (see NORMALISERS); the
             normalised columns of a row are joined with '|' into one item
  truth      list of {item, evidence}; `item` is already in normalised form
The map's items and the truth items are compared as sets. A question passes
only if the two sets are equal. Exit status is 1 if any question fails.
"""
import re, sys
import duckdb, yaml


def member_short(x):
    """mem:M:Ns.Type.Method(Args) -> Type.Method ; mem:P:Ns.Type.Prop -> Type.Prop"""
    if x is None:
        return "None"
    s = re.sub(r"^(mem|type):[A-Z]:", "", str(x))
    s = re.sub(r"\(.*$", "", s)          # parameters
    s = re.sub(r"``\d+", "", s)          # generic arity
    parts = s.split(".")
    return ".".join(parts[-2:])


def strip_prefix(x):
    """tbl:/ext:/mod:/ent:/col: prefixes off; lay:Mod/Layer -> Layer"""
    if x is None:
        return "None"
    s = re.sub(r"^(tbl|ext|mod|ent|col):", "", str(x))
    s = re.sub(r"^lay:[^/]+/", "", s)
    return s


def type_short(x):
    """type:T:Ns.Type -> Type"""
    if x is None:
        return "None"
    s = re.sub(r"^type:T:", "", str(x))
    s = re.sub(r"`\d+.*$|\{.*$", "", s)
    return s.split(".")[-1]


def raw(x):
    return "None" if x is None else str(x)


NORMALISERS = {"member_short": member_short, "strip_prefix": strip_prefix,
               "type_short": type_short, "raw": raw}


def main(path):
    questions = yaml.safe_load(open(path))["questions"]
    con = duckdb.connect()
    con.execute("create table elements as select * from read_json_auto('map/model/elements.jsonl', union_by_name=true, sample_size=-1)")
    con.execute("create table relations as select * from read_json_auto('map/model/relations.jsonl', union_by_name=true, sample_size=-1)")
    failed = 0
    for q in questions:
        norms = [NORMALISERS[n] for n in q["normalize"]]
        try:
            rows = con.sql(q["sql"]).fetchall()
        except Exception as e:  # a query that no longer runs is a failure
            print(f"FAIL {q['id']}: sql error: {e}")
            failed += 1
            continue
        got = {"|".join(f(v) for f, v in zip(norms, row)) for row in rows}
        want = {str(t["item"]) for t in q["truth"]}
        extras, misses = sorted(got - want), sorted(want - got)
        if not extras and not misses:
            print(f"PASS {q['id']}: {q['question']}")
        else:
            failed += 1
            print(f"FAIL {q['id']}: {q['question']}")
            for x in misses:
                print(f"     missing (true, not in map): {x}")
            for x in extras:
                print(f"     extra   (in map, not true): {x}")
    print(f"\n{len(questions) - failed}/{len(questions)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
