"""A payment run that survives being killed.

Question: a bank's payment worker is sending Nadia's $15,000 wire when the process
is killed (a deploy, an out-of-memory kill, a host reboot). It restarts. Does the
money go out once, twice, or not at all?

The run has five steps. Three touch the bank's own ledger, which ignores a repeated
request with the same idempotency key. Two touch the outside world, which does not:
the payment network sends whatever it is given, and a text message cannot be unsent.

    1 hold     reserve $15,000 on the account          (internal, idempotent)
    2 debit    take the $15,000 off the balance        (internal, idempotent)
    3 wire     send $15,000 to the payment network     (external, NOT idempotent)
    4 fee      charge the $25 wire fee                 (internal, idempotent)
    5 notify   text the customer "wire sent"           (external, NOT idempotent)

We kill the worker with SIGKILL (no cleanup, no exception handler runs) at each of
10 points: immediately before each step's effect (after any "about to" note is
written) and immediately after it (before "done" is written). 20 runs per point,
200 runs, then a restart.

Three ways to restart:
  baseline  idempotency keys only, restart from step 1 (what most code does)
  journal   write "about to do step N" before acting and "did step N" after; on restart,
            an unfinished step is looked up in the outside system by its reference
            before anything is resent
  planted   two deliberately broken journals, to prove the audit can see failures

Standard library only, Linux or macOS (uses os.fork). Run:  python3 wire_run.py
Optional, timing-dependent:  python3 wire_run.py --chaos
"""
import hashlib, hmac, json, os, signal, sqlite3, sys, tempfile

STEPS = [("hold", False), ("debit", False), ("wire", True), ("fee", False), ("notify", True)]
AMOUNT = {"hold": 15000, "debit": 15000, "wire": 15000, "fee": 25, "notify": 0}
KILL_POINTS = [(i, w) for i in range(len(STEPS)) for w in ("before_effect", "after_effect")]
RUNS_PER_POINT = 20


# ---------- the world: the bank ledger plus the outside systems ----------

class World:
    """Everything outside the worker. Each row is one real effect."""
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS effects (run TEXT, step TEXT, ref TEXT, amount INT)")
        self.lookups = 0

    def apply(self, run, step, external):
        ref = f"{run}-{step}"                        # idempotency key / end-to-end reference
        if not external:                             # our own ledger dedupes by key
            if self.db.execute("SELECT 1 FROM effects WHERE ref=?", (ref,)).fetchone():
                return
        self.db.execute("INSERT INTO effects VALUES (?,?,?,?)", (run, step, ref, AMOUNT[step]))

    def lookup(self, run, step):
        """Did this effect happen? Payment networks and SMS gateways answer status queries
        by reference even though they do not refuse a repeat."""
        self.lookups += 1
        ref = f"{run}-{step}"
        return self.db.execute("SELECT 1 FROM effects WHERE ref=?", (ref,)).fetchone() is not None

    def any_effect(self, run):
        return self.db.execute("SELECT 1 FROM effects WHERE run=?", (run,)).fetchone() is not None

    def count(self, run, step):
        return self.db.execute("SELECT COUNT(*) FROM effects WHERE run=? AND step=?", (run, step)).fetchone()[0]


# ---------- the journal ----------

class JournalCorrupt(Exception):
    pass


class Journal:
    """Rows in sequence, each sealed with a keyed hash (HMAC) of the row and the row before it.
    The key lives outside the journal file. An edited, forged, reordered or deleted row breaks
    the chain, and the journal is refused instead of trusted."""
    def __init__(self, path, key, head_path):
        self.key, self.head_path = key, head_path
        try:
            self.db = sqlite3.connect(path, isolation_level=None)
            ok = self.db.execute("PRAGMA integrity_check").fetchone()[0]
            self.db.execute("CREATE TABLE IF NOT EXISTS journal (seq INT, run TEXT, step TEXT, status TEXT, seal TEXT)")
            rows = self.db.execute("SELECT * FROM journal ORDER BY seq").fetchall()
        except sqlite3.DatabaseError as e:
            raise JournalCorrupt(f"journal unreadable: {e}")
        if ok != "ok":
            raise JournalCorrupt(f"journal failed integrity check: {ok}")
        names = {s for s, _ in STEPS} | {"run"}
        prev = "start"
        for n, (seq, run, step, status, seal) in enumerate(rows):
            if seq != n or step not in names or status not in ("started", "intent", "done") \
                    or seal != self.seal(prev, seq, run, step, status):
                raise JournalCorrupt(f"journal row {n} does not verify ({run} {step} {status})")
            prev = seal
        self.prev, self.next_seq = prev, len(rows)
        # The head file, kept outside the journal, holds the seal of the last row written. A journal
        # that ends before the head was cut. One row past the head is the crash window between
        # writing a row and moving the head, and is accepted.
        head = open(head_path).read().strip() if os.path.exists(head_path) else "start"
        seals = ["start"] + [r[4] for r in rows]
        if head not in seals:
            raise JournalCorrupt("journal does not reach the recorded head: rows were cut")
        if len(seals) - 1 - seals.index(head) > 1:
            raise JournalCorrupt("journal runs more than one row past the recorded head")
        self.move_head()

    def move_head(self):
        tmp = self.head_path + ".tmp"
        with open(tmp, "w") as f:
            f.write(self.prev)
        os.replace(tmp, self.head_path)

    def seal(self, prev, seq, run, step, status):
        return hmac.new(self.key, f"{prev}|{seq}|{run}|{step}|{status}".encode(), hashlib.sha256).hexdigest()[:32]

    def write(self, run, step, status):
        seal = self.seal(self.prev, self.next_seq, run, step, status)
        self.db.execute("INSERT INTO journal VALUES (?,?,?,?,?)", (self.next_seq, run, step, status, seal))
        self.prev, self.next_seq = seal, self.next_seq + 1
        self.move_head()

    def status(self, run, step):
        rows = {r[0] for r in self.db.execute("SELECT status FROM journal WHERE run=? AND step=?", (run, step))}
        for st in ("done", "intent", "started"):
            if st in rows:
                return st
        return None


# ---------- the worker ----------

def die_here(kill, i, where):
    if kill == (i, where):
        os.kill(os.getpid(), signal.SIGKILL)         # the process ends on this line


def worker(mode, dbdir, run, kill=None, stats=None):
    world = World(os.path.join(dbdir, "world.db"))
    journal = None
    if mode not in ("baseline", "lookup_only"):
        try:
            with open(os.path.join(dbdir, "journal.key"), "rb") as f:
                key = f.read()
        except OSError as e:
            raise JournalCorrupt(f"journal key unavailable: {e}")
        if len(key) < 16:
            raise JournalCorrupt("journal key unavailable: too short")
        journal = Journal(os.path.join(dbdir, "journal.db"), key, os.path.join(dbdir, "journal.head"))
        if journal.status(run, "run") is None:
            if world.any_effect(run):                # effects exist but the journal never heard of this run
                raise JournalCorrupt(f"journal has no record of run {run}, but the outside world has its effects")
            journal.write(run, "run", "started")
    for i, (step, external) in enumerate(STEPS):
        if journal:
            st = journal.status(run, step)
            if st == "done":
                continue
            # An unfinished step, or any outside step not marked done, is looked up before acting:
            # the outside system, not the journal, is the authority on whether money moved.
            if (st == "intent" or external) and mode != "planted_no_lookup" and world.lookup(run, step):
                journal.write(run, step, "done")     # it happened before the crash: record it, don't resend
                continue
        if mode == "lookup_only" and external and world.lookup(run, step):
            continue                                 # no journal: ask the outside system about its own steps
        if journal and mode == "planted_done_first":
            journal.write(run, step, "done")         # bug: claims success before acting
        elif journal:
            journal.write(run, step, "intent")
        die_here(kill, i, "before_effect")
        world.apply(run, step, external)
        die_here(kill, i, "after_effect")
        if journal and mode != "planted_done_first":
            journal.write(run, step, "done")
    if stats is not None:
        with open(stats, "a") as f:
            f.write(f"{world.lookups}\n")


def run_in_child(fn, *args):
    pid = os.fork()
    if pid == 0:
        try:
            fn(*args)
            os._exit(0)
        except JournalCorrupt as e:
            sys.stderr.write(f"refused: {e}\n")
            os._exit(3)
        except BaseException as e:                   # never let a forked child fall through into parent code
            sys.stderr.write(f"worker error: {e!r}\n")
            os._exit(4)
    _, status = os.waitpid(pid, 0)
    if os.WIFSIGNALED(status):
        return f"killed by signal {os.WTERMSIG(status)}"
    return os.WEXITSTATUS(status)


# ---------- the experiment ----------

def new_workspace(d):
    with open(os.path.join(d, "journal.key"), "wb") as f:   # the secret lives outside the journal file
        f.write(os.urandom(32))


def campaign(mode):
    with tempfile.TemporaryDirectory() as d:
        new_workspace(d)
        stats = os.path.join(d, "lookups.txt")
        killed, by_point = 0, {}
        for p, (i, where) in enumerate(KILL_POINTS):
            for r in range(RUNS_PER_POINT):
                run = f"P{p:02d}R{r:02d}"
                first = run_in_child(worker, mode, d, run, (i, where))
                killed += first == f"killed by signal {signal.SIGKILL}"
                assert run_in_child(worker, mode, d, run, None, stats) == 0, "restart did not complete"
                by_point.setdefault(f"{STEPS[i][0]}:{where}", []).append(run)
        world = World(os.path.join(d, "world.db"))
        totals = {"duplicated_steps": 0, "lost_steps": 0, "duplicated_dollars": 0,
                  "wires_sent_twice": 0, "texts_sent_twice": 0}
        per_point = {}
        for point, runs in by_point.items():
            pd = pl = 0
            for run in runs:
                for step, _ in STEPS:
                    c = world.count(run, step)
                    if c > 1:
                        pd += 1
                        totals["duplicated_dollars"] += (c - 1) * AMOUNT[step]
                        totals["wires_sent_twice"] += step == "wire"
                        totals["texts_sent_twice"] += step == "notify"
                    if c == 0:
                        pl += 1
            per_point[point] = {"runs": len(runs), "duplicated": pd, "lost": pl}
            totals["duplicated_steps"] += pd
            totals["lost_steps"] += pl
        with open(stats) as f:
            lookups = sum(int(x) for x in f)
        return dict(totals, runs=len(KILL_POINTS) * RUNS_PER_POINT, sigkilled=killed,
                    lookups_on_restart=lookups, by_kill_point=per_point)


def corruption_tests():
    """A damaged journal must stop the restart, not be silently ignored. The run is killed
    just after the wire went out, so a restart that trusts a damaged journal would resend it."""
    results = {}
    with tempfile.TemporaryDirectory() as d:
        new_workspace(d)
        assert run_in_child(worker, "journal", d, "C1", (2, "after_effect")) != 0
        jpath = os.path.join(d, "journal.db")
        good = open(jpath, "rb").read()

        def sql(q):
            open(jpath, "wb").write(good)
            sqlite3.connect(jpath, isolation_level=None).execute(q)

        unkeyed = hashlib.sha256(b"forged").hexdigest()[:32]
        cases = {
            "cut to a third": lambda: open(jpath, "wb").write(good[: len(good) // 3]),
            "cut to 0 bytes": lambda: open(jpath, "wb").write(b""),
            "file deleted": lambda: os.remove(jpath),
            "random bytes": lambda: open(jpath, "wb").write(os.urandom(len(good))),
            "row edited": lambda: sql("UPDATE journal SET status='done' WHERE step='wire'"),
            "middle row cut": lambda: sql("DELETE FROM journal WHERE step='debit' AND status='intent'"),
            "row forged": lambda: sql(f"INSERT INTO journal VALUES (99,'C1','wire','done','{unkeyed}')"),
            "last row cut": lambda: sql("DELETE FROM journal WHERE seq=(SELECT MAX(seq) FROM journal)"),
        }
        world = World(os.path.join(d, "world.db"))
        for name, damage in cases.items():
            before = world.db.execute("SELECT COUNT(*) FROM effects").fetchone()[0]
            damage()
            code = run_in_child(worker, "journal", d, "C1")
            after = world.db.execute("SELECT COUNT(*) FROM effects").fetchone()[0]
            results[name] = {"exit": code, "refused": code == 3, "new_effects": after - before}
    # Two cases in fresh workspaces: an undamaged journal must complete (the control), and a
    # deleted key file must be refused cleanly.
    for name, cut in (("undamaged (control)", None), ("key file deleted", "key")):
        with tempfile.TemporaryDirectory() as d:
            new_workspace(d)
            assert run_in_child(worker, "journal", d, "C1", (2, "after_effect")) != 0
            if cut:
                os.remove(os.path.join(d, "journal.key"))
            world = World(os.path.join(d, "world.db"))
            before = world.db.execute("SELECT COUNT(*) FROM effects").fetchone()[0]
            code = run_in_child(worker, "journal", d, "C1")
            results[name] = {"exit": code, "refused": code == 3, "wires": world.count("C1", "wire"),
                             "new_effects": world.db.execute("SELECT COUNT(*) FROM effects").fetchone()[0] - before}
    return results


def chaos(n=300, seed=1):
    """Optional: the parent kills the worker at a random moment, wherever it happens to be,
    including inside a database write. Timing-dependent, so not byte-reproducible."""
    import random, time
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory() as d:
        new_workspace(d)
        t0 = time.perf_counter()
        run_in_child(worker, "journal", d, "T0")
        span = time.perf_counter() - t0
        killed = 0
        for k in range(n):
            run = f"X{k:03d}"
            pid = os.fork()
            if pid == 0:
                worker("journal", d, run)
                os._exit(0)
            time.sleep(rng.random() * span)
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _, status = os.waitpid(pid, 0)
            killed += os.WIFSIGNALED(status)
            assert run_in_child(worker, "journal", d, run) == 0
        world = World(os.path.join(d, "world.db"))
        bad = sum(1 for k in range(n) for st, _ in STEPS if world.count(f"X{k:03d}", st) != 1)
    return {"runs": n, "killed_mid_run": killed, "steps_not_exactly_once": bad}


def main():
    if "--chaos" in sys.argv:
        r = chaos()
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "results", "chaos.json"), "w") as f:
            json.dump(r, f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"random-moment kills: {r['killed_mid_run']} of {r['runs']} runs killed mid-run; "
              f"steps not done exactly once: {r['steps_not_exactly_once']}")
        return 0 if r["steps_not_exactly_once"] == 0 else 1
    modes = ["baseline", "lookup_only", "journal", "planted_no_lookup", "planted_done_first"]
    out = {"question": "After a SIGKILL mid-payment and a restart, does each step happen exactly once?",
           "decision_rule": "the journal passes only with 0 duplicated and 0 lost steps over 200 kills; the "
                            "baseline is counted and reported, not required to fail; each planted bug must "
                            "show > 0 failures; every damaged journal must be refused with 0 new effects",
           "kill_points": len(KILL_POINTS), "runs_per_point": RUNS_PER_POINT}
    for m in modes:
        out[m] = campaign(m)
    out["corruption"] = corruption_tests()
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "results"), exist_ok=True)
    with open(os.path.join(here, "results", "runs.json"), "w") as f:
        json.dump(out, f, indent=2, sort_keys=True)
        f.write("\n")

    j = out["journal"]
    print(f"Killing a $15,000 wire run with SIGKILL at {len(KILL_POINTS)} points x {RUNS_PER_POINT} runs, "
          f"then restarting.\n")
    print(f"{'restart method':<36}{'killed':>7}{'wires x2':>9}{'texts x2':>9}{'lost':>6}{'extra $ out':>13}"
          f"{'lookups':>9}")
    labels = {"baseline": "idempotency keys only (baseline)", "lookup_only": "look up outside steps, no journal",
              "journal": "journal + lookup before resend", "planted_no_lookup": "planted bug: no lookup",
              "planted_done_first": "planted bug: 'done' before acting"}
    for m in modes:
        r = out[m]
        print(f"{labels[m]:<36}{r['sigkilled']:>7}{r['wires_sent_twice']:>9}{r['texts_sent_twice']:>9}"
              f"{r['lost_steps']:>6}{r['duplicated_dollars']:>13,}{r['lookups_on_restart']:>9}")
    print("\nRuns per kill point:", ", ".join(f"{k} {v['runs']}" for k, v in j["by_kill_point"].items()))
    print(f"\nWhere the baseline goes wrong (kill point -> steps done twice, over {RUNS_PER_POINT} runs):")
    for point, v in out["baseline"]["by_kill_point"].items():
        if v["duplicated"]:
            print(f"  {point:<22} {v['duplicated']}")
    print(f"\nWhere the 'done before acting' bug loses steps (over {RUNS_PER_POINT} runs):")
    for point, v in out["planted_done_first"]["by_kill_point"].items():
        if v["lost"]:
            print(f"  {point:<22} {v['lost']}")
    print("\nDamaged journal on restart (run killed just after its wire went out):")
    special = ("undamaged (control)",)
    damaged = {k: v for k, v in out["corruption"].items() if k not in special}
    for name, v in damaged.items():
        print(f"  {name:<17} {'refused' if v['refused'] else 'NOT refused'} (exit {v['exit']}), "
              f"new effects {v['new_effects']}")
    c = out["corruption"]["undamaged (control)"]
    print(f"  {'undamaged':<17} completes (exit {c['exit']}), new effects {c['new_effects']}, wires sent {c['wires']}")
    ok = j["duplicated_steps"] == 0 and j["lost_steps"] == 0 and \
        all(out[m]["duplicated_steps"] + out[m]["lost_steps"] > 0 for m in modes[3:]) and \
        all(v["refused"] and v["new_effects"] == 0 for v in damaged.values()) and \
        c["exit"] == 0 and c["wires"] == 1
    print(f"\nverdict: {'PASS' if ok else 'FAIL'}  (journal 0 twice and 0 lost; each planted bug caught; "
          f"every damaged journal refused; undamaged one completes)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
