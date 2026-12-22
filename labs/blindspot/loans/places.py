"""Look up each property's coordinates (US Census geocoder) and flood zone (FEMA flood hazard layer).

Both are free government services. Only the public property address is sent. Results are cached.

    python3 places.py LOANS.duckdb CACHE.json [seconds]
"""
import csv, io, json, os, re, sys, time, urllib.parse, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor
import history

CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
FEMA = "https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28/query"


def key(s):
    parts = [str(s.get(k) or "").strip() for k in ("address", "city", "state", "zip")]
    parts[3] = re.sub(r"\D.*", "", parts[3]).zfill(5) if re.match(r"\d", parts[3]) else ""
    if not re.match(r"\d", parts[0]) or not parts[1] or len(parts[2]) != 2:
        return None  # "Various", or no street number: not something a geocoder can place
    return "|".join(p.upper() for p in parts)


def simpler(k):
    """For an address the geocoder missed: the first street number and the street only, placed by ZIP code instead of city."""
    street, _, state, zipcode = k.split("|")
    m = re.match(r"(\d+)[\s\-–]*(?:(?:,|&|AND|-|–|\s)*\d+(?!\w)[\s,]*)*(.*)", street)
    rest = re.split(r"\s+(?:&|AND)\s+(?=\d)|[;,(]|\s+\d{3,}\b", m[2].strip(" ,&-"))[0].strip() if m else ""
    return f"{m[1]} {rest}||{state}|{zipcode}" if rest and zipcode else None


def geocode(keys):
    buf = io.StringIO()
    w = csv.writer(buf)
    for i, k in enumerate(keys):
        w.writerow([i, *k.split("|")])
    mark = uuid.uuid4().hex
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="benchmark"\r\n\r\nPublic_AR_Current\r\n--{mark}\r\n'
            f'Content-Disposition: form-data; name="addressFile"; filename="a.csv"\r\nContent-Type: text/csv\r\n\r\n'
            f'{buf.getvalue()}\r\n--{mark}--\r\n').encode()
    req = urllib.request.Request(CENSUS, body, {"Content-Type": f"multipart/form-data; boundary={mark}"})
    out = {k: None for k in keys}
    for r in csv.reader(io.StringIO(urllib.request.urlopen(req, timeout=280).read().decode())):
        if len(r) > 5 and r[2] == "Match" and r[5]:
            out[keys[int(r[0])]] = {"xy": [float(v) for v in r[5].split(",")], "exact": r[3] == "Exact"}
    return out


def zone(xy):
    q = urllib.parse.urlencode({"geometry": f"{xy[0]},{xy[1]}", "geometryType": "esriGeometryPoint", "inSR": 4326,
                                "spatialRel": "esriSpatialRelIntersects", "outFields": "FLD_ZONE,ZONE_SUBTY,SFHA_TF",
                                "returnGeometry": "false", "f": "json"})
    for _ in range(3):
        try:
            d = json.load(urllib.request.urlopen(f"{FEMA}?{q}", timeout=30))
            if "features" in d:
                a = [f["attributes"] for f in d["features"]]
                if not a:
                    return {"zone": None}  # FEMA has no digital map here
                a = max(a, key=lambda x: x["SFHA_TF"] == "T")
                return {"zone": a["FLD_ZONE"], "sub": a["ZONE_SUBTY"], "sfha": a["SFHA_TF"] == "T"}
        except Exception:
            time.sleep(2)
    return None


def main():
    path, seconds = sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
    end = time.time() + seconds
    cache = json.load(open(path)) if os.path.exists(path) else {}
    want = sorted({k for l in history.load(sys.argv[1]) for s in l["sites"] if (k := key(s))})
    todo = [k for k in want if k not in cache]
    with ThreadPoolExecutor(4) as pool:
        for got in pool.map(geocode, [todo[i:i + 1000] for i in range(0, len(todo), 1000)]):
            cache.update(got)
        again = {k: s for k in want if k in cache and cache[k] is None and (s := simpler(k))}
        short = sorted(set(again.values()))
        found = {}
        for got in pool.map(geocode, [short[i:i + 1000] for i in range(0, len(short), 1000)]):
            found.update(got)
        for k, s in again.items():
            if found.get(s):
                cache[k] = dict(found[s], simplified=True)
        json.dump(cache, open(path, "w"))
        need = [k for k in want if cache.get(k) and "flood" not in cache[k]]

        def look(k):
            if time.time() < end and (z := zone(cache[k]["xy"])) is not None:
                cache[k]["flood"] = z
        list(pool.map(look, need))
    json.dump(cache, open(path, "w"))
    have = [cache[k] for k in want if cache.get(k)]
    print(f"addresses {len(want)}, placed {len(have)}, flood looked up {sum('flood' in h for h in have)}, "
          f"in a special flood hazard area {sum(bool(h.get('flood', {}).get('sfha')) for h in have)}, "
          f"no digital map {sum(h.get('flood', {}).get('zone', 0) is None for h in have)}")


if __name__ == "__main__":
    main()
