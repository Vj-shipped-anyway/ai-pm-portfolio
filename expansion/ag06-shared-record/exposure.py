"""AG-06: several agents add exposure to one borrower's record at once. Does any addition get lost?

Each agent books facilities for the same borrower: it reads the borrower's aggregate exposure, adds the new
facility, and writes the total back. Three ways to write it:
  naive        read, then write, as two separate statements (last write wins)
  optimistic   write only if the record's version is still the one read; otherwise read again and retry
  locking      take the write lock first (BEGIN IMMEDIATE), then read and write
plus a planted bug: optimistic with the version check left out of the UPDATE.

Part 1 (deterministic): real SQLite connections, driven one statement at a time through every interleaving.
Part 2 (--stress): real OS processes running freely on one SQLite file. Timing-dependent.
Standard library only. Runs on Linux or macOS.
"""
import itertools, json, multiprocessing as mp, os, sqlite3, sys, tempfile, time

ARMS = ["naive", "optimistic", "locking", "planted_no_version_check"]
RETRY_CAP = 100_000
SCRATCH = "/dev/shm" if os.path.isdir("/dev/shm") else None   # local memory-backed disk when there is one

def setup(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE exposure (borrower TEXT PRIMARY KEY, cents INTEGER, version INTEGER, facilities TEXT)")
    db.execute("INSERT INTO exposure VALUES ('B-1', 0, 0, '')")
    db.close()

def connect(path, busy_ms, fast=False):
    db = sqlite3.connect(path, isolation_level=None, timeout=busy_ms / 1000)
    db.execute(f"PRAGMA busy_timeout={busy_ms}")
    if fast: db.execute("PRAGMA synchronous=OFF")   # part 1 only: no crash is simulated there
    return db

class Busy(Exception):
    pass

def agent(arm, db, increments, committed):
    """A generator: it yields just before each database statement, so a driver can interleave agents.
    `committed` gets an increment only after its COMMIT (or autocommit statement) has returned."""
    def run(sql, args=()):
        try: return db.execute(sql, args)
        except sqlite3.OperationalError as e:
            if "locked" in str(e) or "busy" in str(e): raise Busy()
            raise
    for inc in increments:
        tries = 0
        while True:
            tries += 1
            if tries > RETRY_CAP: committed.append(("abandoned", inc)); break
            if arm == "locking":
                yield "begin"
                while True:
                    try: run("BEGIN IMMEDIATE"); break
                    except Busy: yield "blocked"
            yield "read"
            cents, ver, fac = run("SELECT cents, version, facilities FROM exposure WHERE borrower='B-1'").fetchall()[0]
            yield "write"
            new = (cents + inc, fac + f"{inc},")
            if arm == "optimistic":
                cur = run("UPDATE exposure SET cents=?, facilities=?, version=version+1 WHERE borrower='B-1' AND version=?",
                          (*new, ver))
                if cur.rowcount == 0:                    # someone else wrote first: read again
                    committed.append(("retry", inc)); continue
            elif arm == "planted_no_version_check":
                cur = run("UPDATE exposure SET cents=?, facilities=?, version=version+1 WHERE borrower='B-1'", new)
                if cur.rowcount == 0: continue
            else:
                t0 = time.perf_counter()
                after = run("UPDATE exposure SET cents=?, facilities=?, version=version+1 WHERE borrower='B-1' "
                            "RETURNING version", new).fetchall()[0][0]
                # writes by others between this agent's read and its write; and how long the write waited
                committed.append(("gap", after - ver - 1, round((time.perf_counter() - t0) * 1000, 1)))
            if arm == "locking":
                yield "commit"
                run("COMMIT")
            committed.append(("committed", inc))
            break

def audit(path, intended, committed):
    db = sqlite3.connect(path)
    cents, fac = db.execute("SELECT cents, facilities FROM exposure WHERE borrower='B-1'").fetchall()[0]
    db.close()
    in_record = [int(x) for x in fac.split(",") if x]
    said = [x[1] for x in committed if x[0] == "committed"]
    return {"lost_cents": sum(intended) - cents,
            "lost_updates": sorted(set(intended) - set(in_record)),
            "abandoned": sum(1 for x in committed if x[0] == "abandoned"),
            "reported_but_missing": sorted(set(said) - set(in_record)),
            "total_matches_facilities": cents == sum(in_record),
            "agents_in_record": len({x // 100_000 for x in in_record})}

# ---------- part 1: every interleaving, one statement at a time ----------
def replay(arm, plan, schedule, d):
    """Fresh database, one connection per agent; step agents in `schedule` order.
    Returns (state, committed, done flags) or None if the last step was blocked on the lock."""
    path = os.path.join(d, f"r{replay.n}.db"); replay.n += 1
    setup(path)
    conns = [connect(path, 0, fast=True) for _ in plan]
    committed = [[] for _ in plan]
    gens = [agent(arm, c, incs, committed[i]) for i, (c, incs) in enumerate(zip(conns, plan))]
    done = [False] * len(plan)
    for g_i, g in enumerate(gens):                    # advance each agent to its first statement
        try: next(g)
        except StopIteration: done[g_i] = True
    blocked = False
    for step, i in enumerate(schedule):
        try: label = next(gens[i])
        except StopIteration: done[i] = True; label = None
        blocked = label == "blocked"
        if blocked and step < len(schedule) - 1: raise RuntimeError("blocked step inside a prefix")
    result = (path, [x for c in committed for x in c], done, blocked)
    for c in conns: c.close()
    return result
replay.n = 0

def step_autocommit(arm, db, st, incs):
    """One statement of an autocommit agent (naive, optimistic, planted), as an explicit state machine,
    so the search can save and restore it. Same SQL as agent(). Returns the new state."""
    i, phase, seen = st
    if phase == "read":
        return (i, "write", db.execute("SELECT cents, version, facilities FROM exposure WHERE borrower='B-1'").fetchall()[0])
    cents, ver, fac = seen; inc = incs[i]; new = (cents + inc, fac + f"{inc},")
    if arm == "optimistic":
        ok = db.execute("UPDATE exposure SET cents=?, facilities=?, version=version+1 WHERE borrower='B-1' AND version=?",
                        (*new, ver)).rowcount == 1
    else:
        ok = db.execute("UPDATE exposure SET cents=?, facilities=?, version=version+1 WHERE borrower='B-1'", new).rowcount == 1
    return (i + 1, "read", None) if ok else (i, "read", None)

def enumerate_autocommit(arm, plan):
    """Every order of statements, counted exactly. Two orders that reach the same database row and the
    same agent states continue identically, so each distinct (row, states) is explored once and its
    count reused. Every transition still runs as a real SQLite statement."""
    intended = [x for p in plan for x in p]
    memo = {}
    with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
        path = os.path.join(d, "x.db"); setup(path)
        conns = [connect(path, 0, fast=True) for _ in plan]
        admin = connect(path, 0, fast=True)
        def count(states):
            row = admin.execute("SELECT cents, version, facilities FROM exposure").fetchall()[0]
            key = (row, tuple(states))
            if key in memo: return memo[key]
            live = [a for a, st in enumerate(states) if st[0] < len(plan[a])]
            if not live:
                in_record = [int(x) for x in row[2].split(",") if x]
                missing = len(set(intended) - set(in_record))
                res = (1, int(sum(intended) != row[0]), missing)
            else:
                res = (0, 0, 0)
                for a in live:
                    new = list(states); new[a] = step_autocommit(arm, conns[a], states[a], plan[a])
                    r = count(new)
                    res = tuple(x + y for x, y in zip(res, r))
                    admin.execute("UPDATE exposure SET cents=?, version=?, facilities=?", row)
            memo[key] = res
            return res
        n, lost, missing = count([(0, "read", None) for _ in plan])
        for c in conns + [admin]: c.close()
    return {"interleavings": n, "with_lost_update": lost, "abandoned": 0, "missing_from_record": missing,
            "distinct_states": len(memo)}

def enumerate_arm(arm, n_agents, per_agent):
    plan = [[(a + 1) * 1000 + k + 1 for k in range(per_agent)] for a in range(n_agents)]
    if arm != "locking": return enumerate_autocommit(arm, plan)
    intended = [x for p in plan for x in p]
    counts = {"interleavings": 0, "with_lost_update": 0, "abandoned": 0, "reported_but_missing": 0}
    with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
        def dfs(schedule):
            path, committed, done, blocked = replay(arm, plan, schedule, d)
            if blocked: os.remove(path); return             # this agent could not take the lock here
            if all(done):
                r = audit(path, intended, committed)
                counts["interleavings"] += 1
                counts["with_lost_update"] += r["lost_cents"] != 0
                counts["abandoned"] += r["abandoned"]
                counts["reported_but_missing"] += len(r["reported_but_missing"])
                os.remove(path); return
            os.remove(path)
            for i in range(n_agents):
                if not done[i]: dfs(schedule + [i])
        dfs([])
    return counts

# ---------- part 2: free-running processes ----------
def worker(arm, path, incs, out, start):
    db = connect(path, 30_000)
    committed = []
    start.wait()
    g = agent(arm, db, incs, committed)
    for label in g:
        if label == "blocked": time.sleep(0.0005)
    with open(out, "w") as f: json.dump(committed, f)

def stress(arm, n_agents, total, d, rep):
    path = os.path.join(d, f"{arm}-{n_agents}-{rep}.db"); setup(path)
    plan = [[a * 100_000 + k + 1 for k in range(total // n_agents)] for a in range(n_agents)]
    start = mp.Event(); outs = [os.path.join(d, f"o{a}.json") for a in range(n_agents)]
    procs = [mp.Process(target=worker, args=(arm, path, plan[a], outs[a], start)) for a in range(n_agents)]
    for p in procs: p.start()
    t = time.time(); start.set()
    for p in procs: p.join()
    secs = time.time() - t
    committed = [tuple(x) for o in outs for x in json.load(open(o))]
    committed = [x if x[0] == "gap" else (x[0], x[1]) for x in committed]
    r = audit(path, [x for p in plan for x in p], committed)
    gaps = [x for x in committed if x[0] == "gap"]
    r["writes_after_a_stale_read"] = sum(1 for g in gaps if g[1] > 0)
    r["longest_write_wait_ms"] = max((g[2] for g in gaps), default=0)
    return dict(r, lost=len(r["lost_updates"]), retries=sum(1 for x in committed if x[0] == "retry"), seconds=round(secs, 2), exit_codes=[p.exitcode for p in procs])

def main():
    out = {"part1": {}, "part2": []}
    print("Part 1: every interleaving of real SQLite connections, one statement at a time")
    print(f"{'arm':<26}{'agents x updates':>17}{'interleavings':>15}{'lose an update':>16}{'abandoned':>11}")
    for n, k in ((2, 1), (3, 2)):
        for arm in ARMS:
            c = enumerate_arm(arm, n, k)
            out["part1"][f"{arm} {n}x{k}"] = c
            print(f"{arm:<26}{f'{n} x {k}':>17}{c['interleavings']:>15}{c['with_lost_update']:>16}{c['abandoned']:>11}")
    if "--stress" in sys.argv:
        print("\nPart 2: free-running processes, 1,000 updates per run, WAL, busy_timeout 30 s (timing-dependent)")
        print(f"{'arm':<26}{'agents':>7}{'repeat':>7}{'lost':>6}{'abandoned':>10}{'retries':>9}{'agents kept':>13}{'stale writes':>14}{'longest wait ms':>17}{'seconds':>9}")
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            for arm in ARMS:
                for n in (2, 4, 8):
                    for rep in range(3):
                        r = stress(arm, n, 1000, d, rep)
                        out["part2"].append(dict(arm=arm, agents=n, repeat=rep, lost=r["lost"], abandoned=r["abandoned"], retries=r["retries"], agents_in_record=r["agents_in_record"],
                                                 stale_writes=r["writes_after_a_stale_read"], longest_wait_ms=r["longest_write_wait_ms"],
                                                 seconds=r["seconds"], reported_but_missing=len(r["reported_but_missing"])))
                        print(f"{arm:<26}{n:>7}{rep:>7}{r['lost']:>6}{r['abandoned']:>10}{r['retries']:>9}{r['agents_in_record']:>13}{r['writes_after_a_stale_read'] if arm == 'naive' else '-':>14}{r['longest_write_wait_ms'] if arm == 'naive' else '-':>17}{r['seconds']:>9}")
    os.makedirs("results", exist_ok=True)
    name = "stress.json" if "--stress" in sys.argv else "interleavings.json"
    with open(os.path.join("results", name), "w") as f:
        json.dump(out if "--stress" in sys.argv else out["part1"], f, indent=1); f.write("\n")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    main()
