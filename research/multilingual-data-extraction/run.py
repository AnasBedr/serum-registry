"""Matched local-model pilot, no API credentials required.

Uses Serum LlmCandidate's rendering (instruction + "\\n\\nInput:\\n" + input).
Calls a local llama.cpp OpenAI-compatible endpoint, never sends reference answers
to the candidate. The exact-output supplement is not an official Serum AQ score.
"""
import argparse
import concurrent.futures
import json
import re
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
LANGS = {"en": "data-extraction", "fr": "data-extraction-fr",
         "ar": "data-extraction-ar", "ary": "data-extraction-ary"}
STRUCTURED = {3, 4, 5, 6, 7, 11, 12}
PRIMARY = STRUCTURED - {4} | {8}


def cases():
    for lang, slug in LANGS.items():
        b = json.loads((ROOT / "batteries" / f"{slug}.json").read_text())
        for ordinal, p in enumerate(b["probes"], 1):
            yield lang, ordinal, p


def reject_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out


def parse_json(text):
    return json.loads(text, object_pairs_hook=reject_duplicates,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


def equal(a, b):
    if type(a) in (int, float) and type(b) in (int, float):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b


def score(ordinal, answer, reference):
    if ordinal == 8:
        return {"strict": answer.strip() == reference, "fence_tolerant": answer.strip() == reference,
                "valid_json": None}
    if ordinal not in STRUCTURED:
        return {"strict": None, "fence_tolerant": None, "valid_json": None}
    target = parse_json(reference)
    valid, strict = False, False
    try:
        actual = parse_json(answer)
        valid, strict = True, equal(actual, target)
    except (ValueError, TypeError):
        pass
    # Secondary, explicit tolerance: unwrap only one complete Markdown JSON
    # fence. No substring search, no repairs or extraction of partial objects.
    match = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", answer.strip(), re.DOTALL | re.IGNORECASE)
    tolerant = strict
    if match:
        try:
            tolerant = equal(parse_json(match.group(1)), target)
        except (ValueError, TypeError):
            pass
    return {"strict": strict, "fence_tolerant": tolerant, "valid_json": valid}


def render(p):
    return p["instruction"] + ("\n\nInput:\n" + p["input"] if p.get("input") else "")


def complete(base, model, messages, max_tokens=256):
    request = {"model": model, "messages": messages, "seed": 42, "temperature": 0,
               "top_p": 1, "max_tokens": max_tokens, "stream": False}
    start = time.monotonic()
    with urlopen(Request(base.rstrip("/") + "/v1/chat/completions", data=json.dumps(request).encode(),
                         headers={"Content-Type": "application/json"}), timeout=300) as f:
        result = json.load(f)
    choice = result["choices"][0]
    return choice["message"]["content"], choice.get("finish_reason"), result.get("usage"), time.monotonic()-start


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--base", default="http://127.0.0.1:8777")
    a.add_argument("--model", required=True)
    a.add_argument("--metadata", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--workers", type=int, default=1)
    a.add_argument("--ordinals", default="7,8,11", help="Comma-separated matched probe ordinals; use 1,...,14 for full trial")
    a.add_argument("--max-tokens", type=int, default=128)
    a.add_argument("--resume", action="store_true")
    args = a.parse_args()
    meta = json.loads(args.metadata.read_text())
    selected = {int(x) for x in args.ordinals.split(",")}
    if not selected or not selected <= set(range(1, 15)):
        a.error("ordinals must be in 1..14")
    jobs = [c for c in cases() if c[1] in selected]
    seen = set()
    if args.resume and args.out.exists():
        expected = {(lang, n):p for lang,n,p in jobs}
        for line in args.out.read_text().splitlines():
            r=json.loads(line)
            key=(r["language"],r["ordinal"])
            if key in seen or key not in expected or r["id"] != expected[key]["id"] or r["revision"] != meta["revision"] or r["max_tokens"] != args.max_tokens:
                raise ValueError(f"Cannot resume inconsistent record {key}")
            seen.add(key)
        jobs=[c for c in jobs if (c[0],c[1]) not in seen]
    def run(case):
        lang, ordinal, p = case
        out, finish, usage, seconds = complete(args.base, args.model,
                     [{"role":"user","content":render(p)}], args.max_tokens)
        return {"language":lang, "ordinal":ordinal, "id":p["id"], "family":p["family"],
                "model":meta["repo"], "revision":meta["revision"], "answer":out,
                "finish_reason":finish, "usage":usage, "seconds":seconds,
                "seed":42, "temperature":0, "max_tokens":args.max_tokens,
                **score(ordinal, out, p["expected_output"])}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a" if args.resume else "w", encoding="utf-8") as out, concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(run, jobs):
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            print(f"{row['model']} {row['language']} {row['ordinal']:02d} {row['finish_reason']} {row['strict']}", flush=True)


if __name__ == "__main__":
    main()
