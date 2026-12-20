import json, sys, re
WB="/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB); sys.dont_write_bytecode=True
from ewb import scope as sc
from wordfreq import zipf_frequency as zf
S=sc.ScopeIndex.load()
GOV={"policy","procedure","standard","minutes","plan"}
docs=json.load(open(WB+"/data/corpus.json"))["documents"]
TEXT={p["passage_id"]:(p["text"],d["title"]) for d in docs if d.get("status")=="current" and d.get("doc_type") in GOV for p in d["passages"]}
corpus_words=set()
for d in docs:
    corpus_words|=set(sc._words(d.get("title","")))
    for p in d["passages"]: corpus_words|=set(sc._words(p["text"]))
vocab_words=set()
for vals in S.vocabulary.values():
    for ts in vals.values():
        for t in ts: vocab_words|=set(sc._words(t))
for e in S.passages.values():
    for t in e.get("in_scope_terms",[]): vocab_words|=set(sc._words(t))
vocab_words|=set(S.abbreviations)
def probes():
    for l in open(WB+"/runs/checker_scope3/probes.jsonl"):
        p=json.loads(l)
        if p.get("debatable"): continue
        yield "S3",p["question"],p["target"],p["expected"]=="apply"
    for l in open(WB+"/runs/checker_scope1/probes.jsonl"):
        p=json.loads(l); yield "S1",p["question"],p["passage"],p["expect_applies"]
    for p in json.load(open(WB+"/runs/checker_scope2/results.json")):
        if p.get("debatable"): continue
        yield "S2",p["question"],p["passage"],p["expected"]=="A"
P=list(probes())
def run(Z, domain):
    orig=S.unexplained
    def unexplained(q,pid,text,title="",own=()):
        out=orig(q,pid,text,title,own)
        keep=[]
        for w in out:
            dom=(w in vocab_words) or (domain=="corpus" and w in corpus_words)
            if not w.isdigit() and not dom and zf(w,"en")>=Z: continue
            keep.append(w)
        return keep
    S.unexplained=unexplained
    res={}
    for src,q,pid,exp in P:
        if exp:
            r=S.check(q,pid,*TEXT[pid]) if pid in TEXT else {"applies":False}
            ok=r["applies"]
        else:
            # refuse expected: nothing applies (S3 semantics) / target doesn't apply (S1,S2)
            if src=="S3": ok=not any(S.check(q,x,*TEXT[x])["applies"] for x in TEXT)
            else: ok=not (S.check(q,pid,*TEXT[pid])["applies"] if pid in TEXT else False)
        k=(src,exp); a,n=res.get(k,(0,0)); res[k]=(a+ok,n+1)
    S.unexplained=orig
    return res
for Z,dom in [(99,"none"),(5.0,"corpus"),(4.5,"corpus"),(4.0,"corpus"),(5.0,"vocab"),(4.5,"vocab"),(4.0,"vocab")]:
    r=run(Z,dom); print(Z,dom," ".join(f"{s}{'in' if e else 'out'}={a}/{n}" for (s,e),(a,n) in sorted(r.items())))
print("--- H4 veto+negation only (layer 2 off)")
orig=S.unexplained
S.unexplained=lambda *a,**k: []
r=run(99,"none")
print(" ".join(f"{s}{'in' if e else 'out'}={a}/{n}" for (s,e),(a,n) in sorted(r.items())))
