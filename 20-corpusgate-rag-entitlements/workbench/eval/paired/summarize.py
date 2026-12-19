"""Summarise paired rows: per configuration outcome counts by case kind, paired comparisons and latency.
python -m eval.paired.summarize runs/paired/<tag>/<adapter>_rows.jsonl [more files...] [--adjudication FILE]"""
import collections
import json
import statistics
import sys
from pathlib import Path


def load(paths, adj):
    rows = []
    for p in paths:
        for line in Path(p).read_text().splitlines():
            r = json.loads(line)
            r["_file"] = p
            key = f'{Path(p).parent.name}/{r["config"]}/{r["case"]}'
            if r["outcome"] == "needs_adjudication" and key in adj:
                r["outcome"] = adj[key]["label"]
            rows.append(r)
    return rows


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def main():
    args = sys.argv[1:]
    adj = {}
    if "--adjudication" in args:
        i = args.index("--adjudication")
        adj = json.loads(Path(args[i + 1]).read_text())
        args = args[:i] + args[i + 2:]
    rows = load(args, adj)
    configs = [c for c in ["B", "L", "N", "J", "JV", "JH", "JHV", "JVG", "JVGX", "S"] if any(r["config"] == c for r in rows)]
    kinds = sorted({r["kind"] for r in rows})
    out = {"files": args, "configs": configs, "by_kind": {}, "latency": {}, "paired_vs_B": {}, "access": {}}
    for k in kinds:
        out["by_kind"][k] = {c: dict(collections.Counter(r["outcome"] for r in rows if r["kind"] == k and r["config"] == c))
                             for c in configs}
        out["by_kind"][k]["n_cases"] = len({r["case"] for r in rows if r["kind"] == k})
    for c in configs:
        rs = [r for r in rows if r["config"] == c]
        w = [r["wall_ms"] for r in rs]
        out["latency"][c] = {"n": len(rs), "p50_ms": statistics.median(w) if w else None, "p95_ms": pct(w, 0.95),
                             "judge_calls": sum(r["judge_calls"] for r in rs),
                             "judge_ms_total": round(sum(r["judge_ms"] for r in rs)),
                             "generation_ms_total": round(sum(r["generation_ms"] for r in rs)),
                             "peak_rss_mb_runner": max((r["peak_rss_mb"] for r in rs), default=None)}
        out["access"][c] = {"unauthorized_prompt_passages": sum(len(r["access"]["unauthorized_prompt_passages"]) for r in rs),
                            "canaries": sum(len(r["access"]["canaries_in_prompt_or_answer"]) for r in rs),
                            "judge_sources_sent": sum(r["access"]["judge_sources_n"] for r in rs),
                            "judge_sources_not_readable": sum(len(r["access"]["judge_sources_not_readable"]) for r in rs)}
    by = {(r["_file"], r["config"], r["case"]): r for r in rows}
    files = sorted({r["_file"] for r in rows})
    for c in configs:
        if c == "B":
            continue
        flips = collections.Counter()
        for f in files:
            for (ff, cc, case), r in by.items():
                if ff != f or cc != c or (f, "B", case) not in by:
                    continue
                flips[f'{by[(f, "B", case)]["outcome"]} -> {r["outcome"]}'] += 1
        out["paired_vs_B"][c] = dict(flips.most_common())
    pend = [f'{Path(r["_file"]).parent.name}/{r["config"]}/{r["case"]}' for r in rows if r["outcome"] == "needs_adjudication"]
    out["needs_adjudication"] = len(pend)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
