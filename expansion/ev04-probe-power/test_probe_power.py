"""Checks that the exact power numbers match brute-force simulation of the same tests.

Run:  python -m unittest test_probe_power   (about 15 seconds)
"""
import random, unittest
import probe_power as pp

SIMS = 100000  # >= 20,000 required; 20,000 gave a 2.9-SE miss (1.005 pt) on one point, so the run uses 100,000 (SE ~0.16 pt) with the same seeds


def sim_two_run(n, p, drop, rng):
    hits = 0
    for _ in range(SIMS):
        k1 = sum(rng.random() < p for _ in range(n))
        k2 = sum(rng.random() < p - drop for _ in range(n))
        hits += abs(pp.two_run_z(k1, k2, n)) > pp.ALPHA_Z
    return hits / SIMS


def sim_vector(trials, base, drop, rng):
    hits = 0
    rates = [max(b - drop, 0.0) for b in base]
    for _ in range(SIMS):
        x = sum(sum(rng.random() < r for _ in range(t)) for t, r in zip(trials, rates))
        hits += abs(pp.baseline_test(trials, base, x)) > pp.ALPHA_Z
    return hits / SIMS


class ExactMatchesSimulation(unittest.TestCase):
    def test_two_run_design(self):
        rng = random.Random(4)
        g = pp.gate_04()
        points = [(g["n"], g["base_rate"], 0.03), (g["n"], g["base_rate"], 0.15),
                  (30, 0.93, 0.05), (30, 0.97, 0.10), (100, 0.90, 0.08), (20, 0.95, 0.20)]
        for n, p, d in points:
            exact, sim = pp.two_run_power(n, p, d), sim_two_run(n, p, d, rng)
            self.assertLessEqual(abs(exact - sim), 0.01, (n, p, d, exact, sim))

    def test_baseline_vector_design(self):
        rng = random.Random(40)
        h = pp.gate_40()
        trials = [h["trials_per_probe"]] * h["probes"]
        base = h["base"]
        for d in (0.0, 0.03, 0.045):
            exact, sim = pp.vector_power(trials, base, d), sim_vector(trials, base, d, rng)
            self.assertLessEqual(abs(exact - sim), 0.01, (d, exact, sim))
        small = [0.95] * 10
        for d in (0.0, 0.05):
            exact, sim = pp.vector_power([10] * 10, small, d), sim_vector([10] * 10, small, d, rng)
            self.assertLessEqual(abs(exact - sim), 0.01, ("n=100", d, exact, sim))

    def test_clustered_variant(self):
        # Beta-binomial trials within each probe-run; the data show no extra spread, so the
        # clustered code path is exercised at a positive correlation it must also handle.
        rng = random.Random(41)
        h = pp.gate_40()
        trials = [h["trials_per_probe"]] * h["probes"]
        base = h["base"]
        rho = 0.05
        deff = 1 + (trials[0] - 1) * rho
        a_b = 1 / rho - 1
        for d in (0.0, 0.045):
            exact = pp.clustered_power(trials, base, d, rho)
            hits = 0
            for _ in range(SIMS // 5):
                x = 0
                for t, b in zip(trials, base):
                    m = max(b - d, 0.0)
                    r = rng.betavariate(m * a_b, (1 - m) * a_b) if 0 < m < 1 else m
                    x += sum(rng.random() < r for _ in range(t))
                hits += abs(pp.baseline_test(trials, base, x, var_scale=deff)) > pp.ALPHA_Z
            sim = hits / (SIMS // 5)
            self.assertLessEqual(abs(exact - sim), 0.01, ("clustered", d, exact, sim))
        self.assertAlmostEqual(sum(pp.betabinom_pmf(10, 0.9, rho)), 1.0, places=12)

    def test_pmf_sums_to_one(self):
        self.assertAlmostEqual(sum(pp.binom_pmf(60, 0.94)), 1.0, places=12)
        self.assertAlmostEqual(sum(pp.sum_of_binomials_pmf([10] * 30, [0.9] * 30)), 1.0, places=10)

    def test_known_value(self):
        # A fair coin, 10 flips: P(K = 5) = 252/1024.
        self.assertAlmostEqual(pp.binom_pmf(10, 0.5)[5], 252 / 1024, places=15)


if __name__ == "__main__":
    unittest.main()
