# AG-06 · Two loan agents, one borrower record

**Status: built; an independent check accepted it with low fixes, which are applied. Real SQLite, real processes; the borrower and amounts are made up. This is an expansion project, not one of the original 77.**

## Question

Two loan agents book two facilities for the same borrower at the same moment. Each one reads the borrower's total exposure ($4.0M), adds its facility, and writes the total back. If both read before either writes, the second write erases the first: the record shows one facility, and the bank believes it is less exposed to that borrower than it is. Lending limits are checked against that number. **How often does a write get lost, and do the two standard fixes close it completely?**

**What gets reviewed:** the borrower's exposure in cents, against the sum of every facility the agents meant to add. Every facility has a distinct cent value, and the record also keeps the list of facilities, so each lost one can be named.

**Decision rule (from the acceptance file, fixed before the build):** "Optimistic concurrency (version check with retry) and locking (BEGIN IMMEDIATE) each PASS only with 0 lost updates and 0 abandoned updates in every run. Naive last-write-wins is the baseline and must lose updates, or the test does not discriminate and is FAIL."

| Method | How it writes |
|---|---|
| naive | read, then write, as two separate statements: last write wins |
| optimistic | write only if the record's version is still the one it read; otherwise read again and retry |
| locking | take SQLite's write lock first (`BEGIN IMMEDIATE`), then read and write |
| planted bug | optimistic, but the version check is left out of the `UPDATE` |

**n:**
- Part 1 (deterministic): every interleaving of statements, at 2 agents × 1 update and at 3 agents × 2 updates.
- Part 2: free-running processes at 2, 4 and 8 agents. Each run makes 1,000 updates, and each setting is repeated 3 times.

**Data:** synthetic. One made-up borrower record.

**Limits:**
- SQLite 3.53.1 in WAL mode, on local disk. Part 1 uses a memory-backed scratch disk with `synchronous=OFF` and `busy_timeout=0`, because nothing crashes there; Part 2 uses `busy_timeout` 30 s. Other databases lock differently, and a server database at "read committed" isolation behaves like the naive row here unless the code asks for more.
- **Part 1 counts orders exactly but does not run each one separately.** Two orders that reach the same database row and agent states continue identically, so each distinct state is run once on real SQLite and its count is reused. For example, optimistic at 3 × 2 has 240,040,122 orders but only 1,652 distinct states.
- **The locking arm is counted differently:** an agent that would wait for the lock is not stepped there, so only orders that SQLite allows are counted.
- **Optimistic retries can starve.** The retry cap is 100,000, and nothing was abandoned here. Under heavy, steady contention, a real system needs a backoff and a cap that raises an alert.
- Part 1 runs naive, optimistic and the planted bug through `step_autocommit`, which repeats the SQL of `agent()` as an explicit state machine; only the locking arm runs `agent()` itself. Part 2 runs `agent()` for every arm.
- One record only. Updates that span several records, such as two borrowers in one group, need a transaction across both.

## Run it

```bash
cd expansion/ag06-shared-record
python3 exposure.py            # Part 1, deterministic, about 3 seconds
python3 exposure.py --stress   # Part 1 again plus Part 2, about 15 seconds, timing-dependent
```

Standard library only. Part 1 writes `results/interleavings.json` and prints `results/run_output.txt`. Part 2 writes `results/stress.json`, and the recorded output is `results/stress_output.txt`.

## Worked example: the order that loses $250,000

The borrower is at $4,000,000. Agent 1 books $250,000 and agent 2 books $400,000, so the right total is $4,650,000.

1. Agent 1 reads $4,000,000.
2. Agent 2 reads $4,000,000.
3. Agent 1 writes $4,250,000.
4. Agent 2 writes $4,400,000.

The record now says $4,400,000. Agent 1's $250,000 is gone, and both agents reported success.

- **Optimistic:** agent 2's write says "only if the version is still 0". It is now 1, so the write changes no row. Agent 2 reads $4,250,000 again and writes $4,650,000.
- **Locking:** agent 2 cannot start until agent 1 has committed, so it reads $4,250,000.

## Results

Part 1, every interleaving (`results/run_output.txt`):

| Method | 2 agents × 1: orders | lose an update | 3 agents × 2: orders | lose an update |
|---|---|---|---|---|
| naive | 6 | 4 | 34,650 | 34,560 |
| optimistic | 6 | 0 | 240,040,122 | 0 |
| locking | 2 | 0 | 90 | 0 |
| planted bug | 6 | 4 | 34,650 | 34,560 |

Part 2, free-running processes (`results/stress_output.txt`; lost updates out of 1,000, per repeat):

| Method | 2 agents | 4 agents | 8 agents |
|---|---|---|---|
| naive | 500, 500, 499 | 750, 750, 750 | 875, 875, 875 |
| optimistic | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| locking | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| planted bug | 499, 500, 500 | 750, 750, 750 | 875, 875, 875 |

- 🟢 **Naive loses an update in nearly every order.** At 3 × 2 only 90 orders lose nothing (34,650 − 34,560): those in which no other write lands between any update's read and its write.
- 🔴 **In free-running processes, a few slow writes erased whole batches.** With 8 agents, 875 of 1,000 facilities vanished and the record kept only one agent's facilities, yet every agent reported every update as committed. The runs were almost serial, though. Only 1 to 15 of the 1,000 naive writes landed on a stale read (the "stale writes" column). But each of those writes had waited up to 431 ms for the lock, and in that time other agents had committed hundreds of updates, which the late write then overwrote. SQLite's lock wait does not take turns fairly, so this happens. The size of the loss comes from short runs and that unfair wait; it is not a typical loss rate. The point it shows is that a single delayed write can erase a large amount of work.
- 🟢 **Optimistic and locking: 0 lost, 0 abandoned** in every interleaving and every run. Optimistic needed between 1 and 21 retries per 1,000 updates.
- 🟢 **The audit sees the failure:** with the version check removed, the optimistic code loses exactly as much as naive.

**What this establishes:** the check-then-write gap is easy to hit with agents that act in parallel, and the result looks normal, because every agent reports success. A version check or a write lock closes it completely on one SQLite record. Neither is faster here, so this test does not separate them.

## How it works

`exposure.py` is about 230 lines:
- `agent` is a generator that pauses before each statement, so a driver can interleave agents.
- `enumerate_autocommit` and `replay` walk every order. The first serves naive, optimistic and the planted bug, and reuses states already seen. The second serves locking, and replays each order on fresh connections.
- `stress` starts real processes behind a shared start signal.
- `audit` compares the record with what was intended and with what each agent reported as committed.

## AI assistance

Claude (Anthropic) wrote this code and README under Vijay's direction. A separate Claude session reviews it, so maker and checker share a model family.
