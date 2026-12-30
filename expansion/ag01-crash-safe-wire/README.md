# AG-01 · A payment run that survives being killed

**Status: built and checked. The process kills are real; the bank and payment network are stand-ins. This is an expansion project, not one of the original 77.**

## Question

A bank's payment worker is partway through Nadia's $15,000 wire when its process is killed, by a deploy or an out-of-memory kill. It restarts. Does the money go out once, twice, or not at all?

**What gets reviewed:** every effect the run leaves outside the worker, after a kill and a restart. The run has five steps.

| Step | What it does | Who keeps the record | Safe to repeat? |
|---|---|---|---|
| 1 hold | reserve $15,000 | the bank's own ledger | yes: it ignores a repeated idempotency key |
| 2 debit | take $15,000 off the balance | the bank's own ledger | yes |
| 3 wire | send $15,000 to the payment network | outside network | **no**: it sends whatever it is given |
| 4 fee | charge the $25 fee | the bank's own ledger | yes |
| 5 notify | text the customer "wire sent" | outside SMS gateway | **no** |

**Decision rule (fixed before the run):**
- The journal passes only with 0 steps done twice and 0 steps lost over 200 kills.
- The baseline is counted and reported. It is not required to fail.
- Each of two deliberately broken versions must show failures, which proves the audit can see them.
- A damaged journal must stop the restart, with no new effects.

**n:** 10 kill points, each step's moment just before and just after its effect, with 20 runs at each point: 200 kills per method.

**Limits:**
- The process kills are real: SIGKILL, so no cleanup code runs. The databases are real SQLite files.
- The bank ledger, payment network and SMS gateway are stand-in tables.
- The design assumes the outside systems can answer "did reference X happen?". Real payment networks and gateways usually offer such a status query, but its speed and reliability are not modelled.
- This is a mechanism test. It shows the design closes the planted windows. It does not measure how often crashes happen.
- **Not tested:**
  - power loss or a host reboot, where a disk may lose writes the operating system reported as done;
  - two workers resuming the same run at once. A lease or lock would be needed: in the checker's test, two simultaneous resumers did send steps twice.
- **Tamper protection reaches only as far as the key.** Each journal row is sealed with a keyed hash (HMAC) that chains to the row before it. A separate head file holds the seal of the last row written, so rows cut from the end are caught, as long as the head itself is left alone. The head is not sealed: someone who can write to the folder can cut the last rows and move the head back, and the restart will not notice. In the checker's test that went undetected, but the outside lookup still held and each step was done once. The key and the head sit outside the journal file. Someone who holds the key can forge a "done" row; that step is then skipped, so it is lost rather than sent twice. Deleting the journal and the head together is caught only because the outside world already holds effects for that run.
- **Run IDs must be unique.** Two runs sharing an ID would be read as one run.
- **A run that is never killed still pays for lookups:** it asks the network about its two outside steps before sending them, 2 lookups per run.

## Run it

```bash
cd expansion/ag01-crash-safe-wire && python3 wire_run.py
```

It needs only the standard library and runs on Linux or macOS (it uses `os.fork`), in about 20 seconds. It prints:

```text
Killing a $15,000 wire run with SIGKILL at 10 points x 20 runs, then restarting.

restart method                       killed wires x2 texts x2  lost  extra $ out  lookups
idempotency keys only (baseline)        200      100       20     0    1,500,000        0
look up outside steps, no journal       200        0        0     0            0      400
journal + lookup before resend          200        0        0     0            0      440
planted bug: no lookup                  200       20       20     0      300,000        0
planted bug: 'done' before acting       200        0        0   100            0      240

Runs per kill point: hold:before_effect 20, hold:after_effect 20, debit:before_effect 20, debit:after_effect 20, wire:before_effect 20, wire:after_effect 20, fee:before_effect 20, fee:after_effect 20, notify:before_effect 20, notify:after_effect 20

Where the baseline goes wrong (kill point -> steps done twice, over 20 runs):
  wire:after_effect      20
  fee:before_effect      20
  fee:after_effect       20
  notify:before_effect   20
  notify:after_effect    40

Where the 'done before acting' bug loses steps (over 20 runs):
  hold:before_effect     20
  debit:before_effect    20
  wire:before_effect     20
  fee:before_effect      20
  notify:before_effect   20

Damaged journal on restart (run killed just after its wire went out):
  cut to a third    refused (exit 3), new effects 0
  cut to 0 bytes    refused (exit 3), new effects 0
  file deleted      refused (exit 3), new effects 0
  random bytes      refused (exit 3), new effects 0
  row edited        refused (exit 3), new effects 0
  middle row cut    refused (exit 3), new effects 0
  row forged        refused (exit 3), new effects 0
  last row cut      refused (exit 3), new effects 0
  key file deleted  refused (exit 3), new effects 0
  undamaged         completes (exit 0), new effects 2, wires sent 1

verdict: PASS  (journal 0 twice and 0 lost; each planted bug caught; every damaged journal refused; undamaged one completes)
```

Full counts are in `results/runs.json`.

A second, optional run kills the worker at a random moment instead of a planted one, including partway through a database write:

```bash
python3 wire_run.py --chaos
```

🟢 One recorded run: random-moment kills: 296 of 300 runs killed mid-run; steps not done exactly once: 0 (`results/chaos_output.txt`). This run depends on timing, so its counts change slightly from run to run.

## Worked example: the kill that costs $15,000

The worker sends the wire. The network accepts it. Then the process is killed before the worker can note that the wire went out.

- **Baseline (idempotency keys only).** On restart it starts again at step 1. The hold, debit and fee are ignored as repeats, but the network gets a second $15,000 wire. 🟢 Over 200 kills, 100 wires went out twice ($1,500,000) and 20 texts went out twice.
- **Journal.** Before each effect the worker writes "about to do step N", and after it writes "did step N". On restart, before sending any outside step that the journal has not marked done, it asks the network whether that reference already arrived. It learns the wire arrived, records it, and moves on. 🟢 0 steps done twice and 0 lost.

The two broken versions show why both halves matter. They stand in for the acceptance file's planted bugs: "journal disabled" is the baseline itself, and "idempotency check disabled" maps to "no lookup", which is the check that protects the outside steps.
- **No lookup.** Trusting the note without asking the network resends the wire and the text whenever the kill came after the effect.
- **"Done" written before acting.** This loses the step whenever the kill came in between. 🟢 100 steps were never done.

## What it shows

- 🟢 **Idempotency keys alone are not enough.** They protect the bank's own ledger. They cannot stop a repeat at a system that does not deduplicate.
- 🟢 **The lookup does the safety work. The journal does not save lookups.** Looking up the two outside steps with no journal was just as safe in this test: 0 done twice, 0 lost, with 400 lookups against the journal's 440. What the journal adds is a record of which runs were in flight and which internal steps finished, and the ability to detect damage. It is not cheaper.
- 🟢 **Damage is refused, not trusted.** All of these stopped the restart (exit 3) with no new effects:
  - a journal cut to a third, cut to 0 bytes, or deleted;
  - a journal overwritten with random bytes;
  - an edited row, a row cut from the middle, a forged row, or the last row cut;
  - the key file deleted.

  A cut or deleted journal no longer reaches the head file, so it is refused. An undamaged journal, the control, completes and sends the wire once.

## How it works

`wire_run.py` is about 390 lines:
- `World` holds the effects and answers lookups.
- `Journal` holds the sealed, sequenced notes.
- `worker` runs the five steps.
- `campaign` forks a worker, kills it at a planted point, restarts it, then counts every effect per run.
- `corruption_tests` damages the journal nine ways and runs an undamaged control.

The kill is `os.kill(os.getpid(), SIGKILL)` at the planted point, so the operating system ends the process right there. In `--chaos` mode the parent sends the signal instead, at a random moment.

## AI assistance

Claude (Anthropic) wrote this code and README under Vijay's direction. A separate Claude session reviewed it, so maker and checker share a model family.
