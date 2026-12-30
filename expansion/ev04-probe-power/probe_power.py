"""Is the probe set big enough?

Two gates in this repo raise REVIEW when a model's pass rate drops more than
3 points (04 EvalForge, 40 Eval Gate). This script asks one question of each:
with the number of probes it actually runs, could it reliably see a 3-point
drop at all, and how often does its 3-point line fire when nothing changed?

Everything is computed exactly (binomial enumeration, no normal approximation
in the headline numbers), from the gates' own data files, read-only.
Standard library only. Run:  python probe_power.py
"""
import csv, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
ALPHA_Z = 1.959964  # two-sided alpha 0.05
POWER = 0.80
TARGET_PP = 3.0     # the regression both gates name


# ---------- exact distributions ----------

def binom_pmf(n, p):
    """P(K = k) for k = 0..n."""
    p = min(max(p, 0.0), 1.0)
    return [math.comb(n, k) * p**k * (1 - p)**(n - k) for k in range(n + 1)]


def sum_of_binomials_pmf(ns, ps):
    """Exact distribution of the total passes over probes with different rates."""
    dist = [1.0]
    for n, p in zip(ns, ps):
        step = binom_pmf(n, p)
        new = [0.0] * (len(dist) + n)
        for i, a in enumerate(dist):
            if a:
                for k, b in enumerate(step):
                    new[i + k] += a * b
        dist = new
    return dist


# ---------- design 1: two runs compared (gate 04) ----------

def two_run_z(k1, k2, n):
    """Pooled two-proportion z statistic, run 2 minus run 1."""
    pbar = (k1 + k2) / (2 * n)
    if pbar in (0.0, 1.0):
        return 0.0
    return (k2 - k1) / n / math.sqrt(pbar * (1 - pbar) * 2 / n)


def two_run_power(n, p_base, drop, z=None):
    """Exact power of the two-sided z-test when the new run's true rate is p_base - drop.
    With z given, a one-sided test of a drop at that critical value."""
    a, b = binom_pmf(n, p_base), binom_pmf(n, p_base - drop)
    if z is not None:
        return sum(a[i] * b[j] for i in range(n + 1) for j in range(n + 1) if two_run_z(i, j, n) < -z)
    return sum(a[i] * b[j] for i in range(n + 1) for j in range(n + 1)
               if abs(two_run_z(i, j, n)) > ALPHA_Z)


def two_run_line_rate(n, p_base, drop, line_pp):
    """P(observed drop > line) for the gate's own rule (new minus baseline < -line)."""
    a, b = binom_pmf(n, p_base), binom_pmf(n, p_base - drop)
    return sum(a[i] * b[j] for i in range(n + 1) for j in range(n + 1)
               if (j - i) / n < -line_pp / 100 - 1e-12)


def two_run_power_normal(n, p_base, drop):
    """Textbook normal approximation, shown only to compare with the exact value."""
    p2 = p_base - drop
    se0 = math.sqrt(2 * ((p_base + p2) / 2) * (1 - (p_base + p2) / 2) / n)
    se1 = math.sqrt((p_base * (1 - p_base) + p2 * (1 - p2)) / n)
    if se1 == 0:
        return 1.0
    phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return phi((drop - ALPHA_Z * se0) / se1) + phi((-drop - ALPHA_Z * se0) / se1)


# ---------- design 2: one run against a stored per-probe baseline (gate 40) ----------

def baseline_test(trials, base, observed_total, var_scale=1.0):
    mean0 = sum(t * b for t, b in zip(trials, base))
    var0 = var_scale * sum(t * b * (1 - b) for t, b in zip(trials, base))
    return (observed_total - mean0) / math.sqrt(var0)


def vector_power(trials, base, drop, var_scale=1.0):
    """Exact power: every probe's true rate falls by `drop` (floored at 0)."""
    dist = sum_of_binomials_pmf(trials, [max(b - drop, 0.0) for b in base])
    return sum(pr for x, pr in enumerate(dist)
               if abs(baseline_test(trials, base, x, var_scale)) > ALPHA_Z)


def vector_line_rate(trials, base, drop, line_pp):
    """P(mean pass rate is more than `line_pp` points under mean baseline), per gate 40's rule."""
    dist = sum_of_binomials_pmf(trials, [max(b - drop, 0.0) for b in base])
    nprobe = len(base)
    mb = sum(base) / nprobe
    t = trials[0]
    return sum(pr for x, pr in enumerate(dist) if x / (t * nprobe) - mb < -line_pp / 100 - 1e-12)


# ---------- clustered variant: trials within one probe-run share a rate ----------

def betabinom_pmf(n, mean, rho):
    """Beta-binomial: n trials whose common rate varies run to run; rho is the intra-cluster correlation."""
    mean = min(max(mean, 0.0), 1.0)
    if rho <= 0 or mean in (0.0, 1.0):
        return binom_pmf(n, mean)
    a, b = mean * (1 / rho - 1), (1 - mean) * (1 / rho - 1)
    lb = lambda x, y: math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)
    return [math.exp(math.log(math.comb(n, k)) + lb(k + a, n - k + b) - lb(a, b)) for k in range(n + 1)]


def clustered_power(trials, base, drop, rho):
    """Exact power when passes are beta-binomial with correlation rho, and the test
    correctly inflates its variance by the design effect 1 + (m - 1) * rho."""
    dist = [1.0]
    for t, b in zip(trials, base):
        step = betabinom_pmf(t, max(b - drop, 0.0), rho)
        new = [0.0] * (len(dist) + t)
        for i, x in enumerate(dist):
            if x:
                for k, y in enumerate(step):
                    new[i + k] += x * y
        dist = new
    deff = 1 + (trials[0] - 1) * max(rho, 0.0)
    return sum(pr for x, pr in enumerate(dist)
               if abs(baseline_test(trials, base, x, var_scale=deff)) > ALPHA_Z)


def intra_probe_correlation(cells, trials):
    """Overdispersion of per-probe pass counts across clean runs, turned into an
    intra-cluster correlation: phi = observed / binomial variance, rho = (phi - 1) / (m - 1)."""
    obs = exp = 0.0
    for counts in cells.values():
        r = len(counts)
        phat = sum(counts) / (r * trials)
        if 0 < phat < 1:
            mu = sum(counts) / r
            obs += sum((c - mu) ** 2 for c in counts) / (r - 1)
            exp += trials * phat * (1 - phat)
    phi = obs / exp
    return (phi - 1) / (trials - 1)


def null_rho_range(cells, trials, reps=2000, seed=40):
    """What the estimator gives when there is no extra spread: simulate plain binomial
    counts at each probe's observed rate, same number of runs, and re-estimate rho.
    Returns the central 95% range and the simulated draws."""
    import random
    rng = random.Random(seed)
    runs = len(next(iter(cells.values())))
    rates = {p: sum(c) / (runs * trials) for p, c in cells.items()}
    vals = []
    for _ in range(reps):
        sim = {p: [sum(rng.random() < r for _ in range(trials)) for _ in range(runs)] for p, r in rates.items()}
        vals.append(intra_probe_correlation(sim, trials))
    vals.sort()
    return vals[int(0.025 * reps)], vals[int(0.975 * reps) - 1], vals


def readme_says(path, phrases):
    """Does the source project's README state the counts this script read? (exact phrase match)"""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return {ph: ph in text for ph in phrases}


def mde(power_fn, lo=0.0, hi=0.6, step=0.001):
    """Smallest drop (in points) at which power reaches 80%."""
    d = lo
    while d <= hi:
        if power_fn(d) >= POWER:
            return round(d * 100, 1)
        d += step
    return None


# ---------- reading the gates' data ----------

def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def sha256(path):
    import hashlib
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def gate_04():
    path = os.path.join(REPO, "04-evalforge-llm-eval-platform", "data", "eval_runs.csv")
    rows = read_csv(path)
    latest = rows[-1]["probe_set_version"]
    on_latest = [r for r in rows if r["probe_set_version"] == latest]
    n = int(on_latest[-1]["n_probes"])
    passes = [r for r in on_latest if r["ci_gate_verdict"] == "PASS"]
    base = float(passes[-1]["pass_rate"])
    readme = os.path.join(REPO, "04-evalforge-llm-eval-platform", "README.md")
    return {"gate": "04 EvalForge", "file": os.path.relpath(path, REPO), "sha256": sha256(path),
            "readme_states": readme_says(readme, [f"{len(rows)}-run"]),
            "rows": len(rows), "probe_set_version": latest, "n": n, "base_rate": base,
            "rule": "REVIEW if new run's pass rate is > 3 points under the last green run"}


def gate_40():
    ppath = os.path.join(REPO, "40-eval-gate", "data", "probes.csv")
    rpath = os.path.join(REPO, "40-eval-gate", "data", "runs.csv")
    tpath = os.path.join(REPO, "40-eval-gate", "data", "run_truth.csv")
    probes = read_csv(ppath)
    base = [float(p["baseline_rate"]) for p in probes]
    truth = {r["run_id"]: r["planted_kind"] for r in read_csv(tpath)}
    runs = {}
    for r in read_csv(rpath):
        runs.setdefault(r["run_id"], []).append(r)
    trials = int(next(iter(runs.values()))[0]["trials"])
    clean = [rid for rid, k in truth.items() if k == "clean"]
    mb = sum(base) / len(base)
    clean_drops, cells = [], {}
    for rid in clean:
        rr = runs[rid]
        mean = sum(int(x["passes"]) for x in rr) / sum(int(x["trials"]) for x in rr)
        clean_drops.append((mean - mb) * 100)
        for x in rr:
            cells.setdefault(x["probe_id"], []).append(int(x["passes"]))
    nrows = sum(len(v) for v in runs.values())
    readme = os.path.join(REPO, "40-eval-gate", "data", "README.md")
    return {"gate": "40 Eval Gate", "file": [os.path.relpath(p, REPO) for p in (ppath, rpath, tpath)],
            "sha256": [sha256(p) for p in (ppath, rpath, tpath)],
            "probes": len(base), "trials_per_probe": trials, "n_trials": len(base) * trials,
            "mean_baseline": round(mb, 4), "base": base, "clean_runs": len(clean),
            "clean_drops_pp": [round(d, 2) for d in clean_drops], "clean_cells": cells,
            "row_counts": {"probes.csv": len(probes), "runs.csv": nrows, "run_truth.csv": len(truth),
                           "runs": len(runs)},
            "readme_states": readme_says(readme, [f"{len(base)} probes", f"{len(runs)} candidate deploys",
                                                  f"clean {len(clean)}"]),
            "rule": "REVIEW if mean pass rate is > 3 points under the mean stored baseline"}


def main():
    out = {"question": "Can each gate detect a 3-point regression at alpha 0.05 (two-sided) and 80% power?",
           "decision_rule": "A gate can detect a 3-point regression only if its minimum detectable effect is <= 3.0 points.",
           "method": "exact binomial enumeration of the stated test; Monte Carlo cross-check in test_probe_power.py",
           "not_applicable": {"38 Injection Pack": "gates on any single flipped case, not on a rate",
                              "42 Trajectory Eval": "grades 240 runs one by one; no pass-rate regression gate"}}

    g = gate_04()
    n, p = g["n"], g["base_rate"]
    g["mde_pp"] = mde(lambda d: two_run_power(n, p, d))
    g["power_at_3pp"] = round(two_run_power(n, p, 0.03), 3)
    g["mde_pp_one_sided"] = mde(lambda d: two_run_power(n, p, d, z=1.644854))
    g["power_at_3pp_normal_approx"] = round(two_run_power_normal(n, p, 0.03), 3)
    g["review_line_fires_when_nothing_changed"] = round(two_run_line_rate(n, p, 0.0, 3.0), 3)
    g["review_line_fires_on_true_3pp_drop"] = round(two_run_line_rate(n, p, 0.03, 3.0), 3)
    # probes needed: smallest n with MDE <= 3 points
    lo, hi = n, 5000
    while lo < hi:
        mid = (lo + hi) // 2
        if two_run_power_normal(mid, p, 0.03) >= POWER:
            hi = mid
        else:
            lo = mid + 1
    g["probes_needed_for_3pp_normal_approx"] = lo
    g["verdict"] = "can detect" if g["mde_pp"] is not None and g["mde_pp"] <= TARGET_PP else "cannot detect"
    out["gate_04"] = g

    h = gate_40()
    trials = [h["trials_per_probe"]] * h["probes"]
    base = h["base"]
    h["mde_pp"] = mde(lambda d: vector_power(trials, base, d))
    h["power_at_3pp"] = round(vector_power(trials, base, 0.03), 3)
    # Is there extra spread beyond binomial sampling? Measured on the 25 clean runs,
    # per probe: do the 10-trial counts vary more across runs than binomial sampling predicts?
    rho = intra_probe_correlation(h["clean_cells"], h["trials_per_probe"])
    lo_rho, hi_rho, draws = null_rho_range(h["clean_cells"], h["trials_per_probe"])
    below = sum(1 for v in draws if v <= rho) / len(draws)
    m = h["trials_per_probe"]
    h["intra_probe_correlation"] = round(rho, 4)
    h["null_95_range_no_extra_spread"] = [round(lo_rho, 4), round(hi_rho, 4)]
    h["share_of_null_draws_at_or_below_observed"] = round(below, 3)
    h["design_effect"] = round(1 + (m - 1) * max(rho, 0.0), 2)
    h["design_effect_at_null_upper"] = round(1 + (m - 1) * max(hi_rho, 0.0), 2)
    # Spread below binomial is not credited: effective trials never exceed the nominal count.
    h["effective_trials"] = round(h["n_trials"] / h["design_effect"])
    h["mde_pp_with_design_effect"] = mde(lambda d: clustered_power(trials, base, d, max(rho, 0.0)))
    h["mde_pp_at_null_upper"] = mde(lambda d: clustered_power(trials, base, d, max(hi_rho, 0.0)))
    nt = h["n_trials"]
    pred_var = sum(t * b * (1 - b) for t, b in zip(trials, base)) / nt**2
    drops = [d / 100 for d in h["clean_drops_pp"]]
    mean_d = sum(drops) / len(drops)
    h["predicted_sd_clean_pp"] = round(math.sqrt(pred_var) * 100, 2)
    h["observed_sd_clean_pp"] = round(math.sqrt(sum((x - mean_d) ** 2 for x in drops) / (len(drops) - 1)) * 100, 2)
    h["observed_mean_clean_pp"] = round(mean_d * 100, 2)
    h["review_line_fires_when_nothing_changed"] = round(vector_line_rate(trials, base, 0.0, 3.0), 3)
    h["review_line_fires_on_true_3pp_drop"] = round(vector_line_rate(trials, base, 0.03, 3.0), 3)
    h["clean_runs_over_3pp_observed"] = sum(1 for d in h["clean_drops_pp"] if d < -3.0)
    h["mde_pp_by_trials_per_probe"] = {str(t): mde(lambda d, t=t: vector_power([t] * h["probes"], base, d))
                                       for t in (20, 30)}
    h["verdict"] = "can detect" if h["mde_pp"] is not None and h["mde_pp"] <= TARGET_PP else "cannot detect"
    del h["base"], h["clean_cells"]
    out["gate_40"] = h

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "power.json"), "w") as f:
        json.dump(out, f, indent=2, sort_keys=True)
        f.write("\n")

    # ---------- the human-readable answer ----------
    print("Is the probe set big enough to see a 3-point drop?  (5% false-alarm level, two-sided; 80% power)\n")
    print(f"Files read (sha256 in results/power.json): 04 {g['rows']} runs; 40 {h['row_counts']}")
    print(f"Counts stated in the source READMEs: 04 {g['readme_states']}; 40 {h['readme_states']}\n")
    print(f"04 EvalForge   {g['n']} probes, one run vs the last green run (base {g['base_rate']:.2f})")
    print(f"  smallest drop it can reliably see : {g['mde_pp']} points")
    print(f"  same, one-sided test of a drop    : {g['mde_pp_one_sided']} points")
    print(f"  chance it flags a real 3-pt drop  : {g['power_at_3pp']:.0%} by test, "
          f"{g['review_line_fires_on_true_3pp_drop']:.0%} by its own 3-pt line")
    print(f"  3-pt line fires with no change    : {g['review_line_fires_when_nothing_changed']:.0%} of runs")
    print(f"  probes needed for 3 points        : about {g['probes_needed_for_3pp_normal_approx']} (normal approx.)")
    print(f"  verdict: {g['verdict']} a 3-point regression\n")
    print(f"40 Eval Gate   {h['probes']} probes x {h['trials_per_probe']} trials vs a stored baseline "
          f"(mean {h['mean_baseline']:.2f})")
    print(f"  smallest drop it can reliably see : {h['mde_pp']} points if trials were independent")
    lo, hi = h["null_95_range_no_extra_spread"]
    print(f"  clean runs: sd {h['observed_sd_clean_pp']} pts observed vs {h['predicted_sd_clean_pp']} predicted")
    print(f"  extra spread within a probe       : correlation {h['intra_probe_correlation']}; "
          f"plain binomial gives {lo} to {hi} (95%),")
    print(f"                                      {h['share_of_null_draws_at_or_below_observed']:.1%} "
          f"of binomial draws at or below it -> treated as noise, design effect {h['design_effect']}")
    print(f"  smallest drop, with that spread   : {h['mde_pp_with_design_effect']} points; "
          f"{h['mde_pp_at_null_upper']} if correlation were {hi}")
    print(f"  chance it flags a real 3-pt drop  : {h['power_at_3pp']:.0%} by test, "
          f"{h['review_line_fires_on_true_3pp_drop']:.0%} by its own 3-pt line")
    print(f"  3-pt line fires with no change    : {h['review_line_fires_when_nothing_changed']:.0%} predicted; "
          f"{h['clean_runs_over_3pp_observed']} of {h['clean_runs']} clean runs observed")
    more = h["mde_pp_by_trials_per_probe"]
    print(f"  with 20 or 30 trials per probe    : {more['20']} or {more['30']} points")
    print(f"  verdict: {h['verdict']} a 3-point regression\n")
    print("Not applicable: 38 (fails on any single flipped case), 42 (no pass-rate gate).")
    print("Data: the gates' own files, which are synthetic. The math is exact; the noise is whatever")
    print("their generators planted. Full numbers: results/power.json")


if __name__ == "__main__":
    sys.exit(main())
