import json,collections,sys
R=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]
c=collections.Counter(); bad=[]
for r in R:
    if r["deb"]: continue
    det_ok = r["closed"] not in ("negates_passage_scope","names_other_scope_value")
    a = det_ok and r["judge"]=="governs"
    c[(r["exp"],a)]+=1
    if (r["exp"]=="refuse")==a: bad.append((r["key"],r["sub"],r["closed"],r["judge"]))
print(len(R),dict(c)); [print(b) for b in bad]
