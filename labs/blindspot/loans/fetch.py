"""Download real CMBS loan filings (SEC Form ABS-EE, exhibit 102) from a public mirror.

The mirror is the Hugging Face account DenyTranDFW, one dataset per trust, one folder per
SEC accession number. We take about one filing per quarter, plus the first and last.
Re-running skips files already on disk. No account, key or contact address is sent.

    python3 fetch.py OUT_DIR [seconds]
    python3 fetch.py OUT_DIR --gaps GAPS.json
"""
import json, os, re, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

OWNER = "DenyTranDFW"
HUB = "https://huggingface.co"
NOT_CMBS = re.compile(r"auto|leas|receivable|vehicle|owner_trust|equipment|carmax|ford|honda|toyota|nissan|"
                      r"hyundai|santander|drive|world_omni|carvana|exeter|verizon|harley|bmw|usaa|FSN|SEC_|"
                      r"lookup|powerbi|_(?:inc|llc|corp|l_p)_\d+$|xbrl|fifth_third|california_rep|gnmag|efcar|sensub", re.I)
stop_at = [0.0]
resume = [0.0]
lock = threading.Lock()


def get(url):
    for _ in range(8):
        while (wait := resume[0] - time.time()) > 0:
            time.sleep(min(wait, 5))
            if time.time() > stop_at[0]:
                raise TimeoutError
        if time.time() > stop_at[0]:
            raise TimeoutError
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read(), r.headers
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            m = re.search(r"t=(\d+)", e.headers.get("ratelimit") or "")
            with lock:
                resume[0] = max(resume[0], time.time() + int(m.group(1) if m else 60) + 1)
            print("rate limited, waiting", m.group(1) if m else 60, "s", flush=True)
        except (urllib.error.URLError, ConnectionError):
            time.sleep(2)
    raise RuntimeError("gave up on " + url)


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def trusts(out):
    path = os.path.join(out, "trusts.json")
    if os.path.exists(path):
        return json.load(open(path))
    ids, url = [], f"{HUB}/api/datasets?author={OWNER}&limit=1000"
    while url:
        body, headers = get(url)
        ids += [d["id"].split("/")[1] for d in json.loads(body)]
        m = re.search(r'<([^>]+)>;\s*rel="next"', headers.get("Link") or "")
        url = m and m.group(1)
    ids = sorted(i for i in ids if not NOT_CMBS.search(i))
    save(path, json.dumps(ids).encode())
    return ids


def plan(out, trust):
    """About one filing per quarter: every third in filing order, plus the first and the last two.

    Trusts file monthly. Accession numbers are AGENT-YY-SEQUENCE, so sorting by year then
    sequence is filing order for one agent. The reader takes the true date from inside the file.
    """
    path = os.path.join(out, trust, "plan.json")
    if os.path.exists(path):
        return json.load(open(path))
    names = [s["rfilename"] for s in json.loads(get(f"{HUB}/api/datasets/{OWNER}/{trust}")[0])["siblings"]]
    acc = sorted({n.split("/")[0] for n in names if n.endswith("/exh_102.parquet")}, key=lambda a: (a[10:12], a[:10], a[12:]))
    keep = sorted(set(acc[::3]) | set(acc[:1]) | set(acc[-2:]))
    save(path, json.dumps({"listed": len(acc), "chosen": keep}).encode())
    return {"listed": len(acc), "chosen": keep}


def follow_up(out, gaps):
    """Quarterly sampling can skip the one filing that says how a loan ended. Fetch the two filings after each gap."""
    wanted = json.load(open(gaps))  # {trust: [last accession in which a loan was seen, ...]}

    def one(item):
        trust, seen = item
        names = [s["rfilename"] for s in json.loads(get(f"{HUB}/api/datasets/{OWNER}/{trust}")[0])["siblings"]]
        acc = sorted({n.split("/")[0] for n in names if n.endswith("/exh_102.parquet")}, key=lambda a: (a[10:12], a[:10], a[12:]))
        n = 0
        for s in seen:
            i = acc.index(s) if s in acc else len(acc)
            for a in acc[i + 1:i + 3]:
                path = os.path.join(out, trust, f"{a}.parquet")
                if not os.path.exists(path):
                    save(path, get(f"{HUB}/datasets/{OWNER}/{trust}/resolve/main/{a}/exh_102.parquet")[0])
                    n += 1
        return n
    with ThreadPoolExecutor(8) as pool:
        print("trusts", len(wanted), "extra filings", sum(pool.map(one, wanted.items())))


def main():
    if len(sys.argv) > 3 and sys.argv[2] == "--gaps":
        stop_at[0] = time.time() + 1e9
        return follow_up(sys.argv[1], sys.argv[3])
    out, seconds = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1e9
    stop_at[0] = time.time() + seconds
    failed = []

    def one(job):
        trust, acc = job
        path = os.path.join(out, trust, f"{acc}.parquet")
        if os.path.exists(path):
            return 1
        try:
            save(path, get(f"{HUB}/datasets/{OWNER}/{trust}/resolve/main/{acc}/exh_102.parquet")[0])
            return 1
        except TimeoutError:
            return 0
        except Exception as e:
            failed.append((trust, acc, str(e)))
            return 0

    def planned(t):
        try:
            return t, plan(out, t)
        except TimeoutError:
            return t, None
        except Exception as e:
            failed.append((t, "plan", str(e)))
            return t, None

    ids = trusts(out)
    with ThreadPoolExecutor(8) as pool:
        plans = [p for p in pool.map(planned, ids) if p[1]]
        jobs = [(t, a) for t, p in plans for a in p["chosen"]]
        done = sum(pool.map(one, jobs))
    print(f"trusts {len(ids)}, planned {len(plans)}, filings listed {sum(p['listed'] for _, p in plans)}, "
          f"wanted {len(jobs)}, on disk {done}, failed {len(failed)}")
    for f in failed[:10]:
        print("failed", *f)


if __name__ == "__main__":
    main()
