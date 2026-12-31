"""Re-evaluate saved model outputs against the pinned source. Fail on partial grids."""
import argparse
import importlib.util
import json
from collections import defaultdict
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("runner", HERE / "run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
case_map = {(lang, ordinal):p for lang, ordinal, p in runner.cases()}

def summarize(directory, desired):
    rows = []
    for path in sorted(directory.glob("*.jsonl")):
        rows.extend(json.loads(x) for x in path.read_text().splitlines() if x.strip())
    models = sorted({r["model"] for r in rows})
    if not models:
        raise ValueError("No recorded responses")
    expected = {(m, l, i) for m in models for l in runner.LANGS for i in desired}
    seen = set()
    summaries = defaultdict(list)
    for r in rows:
        key = (r["model"], r["language"], r["ordinal"])
        if key in seen:
            raise ValueError(f"Duplicate response {key}")
        seen.add(key)
        p = case_map[(r["language"],r["ordinal"])]
        if r["id"] != p["id"] or r["family"] != p["family"]:
            raise ValueError(f"Mismatched case {key}")
        fresh = runner.score(r["ordinal"], r["answer"], p["expected_output"])
        if any(fresh[k] != r[k] for k in fresh):
            raise ValueError(f"Stored scores disagree with independent replay {key}")
        summaries[(r["model"],r["language"])].append(r)
    if seen != expected:
        raise ValueError(f"Missing {len(expected-seen)} and extra {len(seen-expected)} cases")
    def fields(r):
        if r["ordinal"] not in runner.STRUCTURED:
            return 0, 0
        target = runner.parse_json(case_map[(r["language"],r["ordinal"])]["expected_output"])
        candidate = r["answer"].strip()
        fence = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", candidate, re.DOTALL | re.IGNORECASE)
        if fence:
            candidate = fence.group(1)
        try:
            actual = runner.parse_json(candidate)
        except (ValueError, TypeError):
            actual = {}
        return sum(k in actual and runner.equal(actual[k], v) for k,v in target.items()) if isinstance(actual,dict) else 0, len(target)
    out=[]
    for (model,lang), rr in sorted(summaries.items()):
        selected=[r for r in rr if r["strict"] is not None]
        structured=[r for r in selected if r["valid_json"] is not None]
        row={"model":model,"language":lang,"n":len(selected),
             "strict_correct":sum(r["strict"] for r in selected),
             "fence_tolerant_correct":sum(r["fence_tolerant"] for r in selected),
             "structured_n":len(structured),
             "correct_top_level_fields":sum(fields(r)[0] for r in structured),
             "target_top_level_fields":sum(fields(r)[1] for r in structured),
             "strict_json_valid":sum(r["valid_json"] for r in structured),
             "length_stops":sum(r["finish_reason"]=="length" for r in rr),
             "by_ordinal":{str(r["ordinal"]):r["strict"] for r in selected}}
        out.append(row)
    return {"models":models,"ordinals":sorted(desired),"n_runs":len(rows),"summary":out}

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--directory",type=Path,default=HERE/"results")
    parser.add_argument("--ordinals",default="7,8,11")
    args=parser.parse_args()
    print(json.dumps(summarize(args.directory,{int(x) for x in args.ordinals.split(",")}),indent=2))
