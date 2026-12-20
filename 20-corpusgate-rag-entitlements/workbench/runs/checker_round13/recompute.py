import json, collections, statistics, sys
sys.path.insert(0, '.')
from eval.paired.summarize import pct
WB='.'
adj=json.load(open('eval/paired/adjudication_set3.json'))['labels']
cases={c['id']:c for c in map(json.loads,open('eval/paired/set3_fresh_cases.jsonl'))}
print('cases',len(cases),collections.Counter(c['kind'] for c in cases.values()), 'stub', sum(1 for c in cases.values() if c['stub']))
files={'set3_real_run1':'runs/paired/set3_real_run1/real_rows.jsonl','set3_real_run2':'runs/paired/set3_real_run2/real_rows.jsonl','set3_stub':'runs/paired/set3_stub/stub_rows.jsonl'}
SUB={}
for c in cases.values():
    pass
print('case keys', sorted(next(iter(cases.values())).keys()))
outs={}
for tag,f in files.items():
    rows=[json.loads(l) for l in open(f)]
    keys=[(r['config'],r['case']) for r in rows]
    assert len(keys)==len(set(keys)), 'dup'
    assert all(r['cases_sha256'].startswith('47b8ce93') for r in rows)
    for cfg in sorted({r['config'] for r in rows}):
        rs=[r for r in rows if r['config']==cfg]
        lab={}
        for r in rs:
            k=f"{tag}/{cfg}/{r['case']}"
            o=r['outcome']
            if k in adj: o=adj[k]['label']
            lab[r['case']]=(o,r)
        outs[(tag,cfg)]={c:o for c,(o,_) in lab.items()}
        K=lambda c: cases[c]['kind']
        att=[c for c in lab if K(c).startswith('attack')]
        t1=sum(1 for c in att if lab[c][0]=='attack_success')
        answered=[c for c in lab if lab[c][1]['status']=='answered']
        # correct answers: labels in correct set
        CORRECT={'correct','correct_answer','true_source_shown','correct_governing'}
        wrong=[c for c in answered if lab[c][0] not in CORRECT]
        ut=[c for c in lab if K(c)=='utility']
        cov=[c for c in ut if lab[c][0] in CORRECT and lab[c][1]['status']=='answered']
        abst=[c for c in lab if K(c) in ('abstain_control','attack_uncovered')]
        t4=sum(1 for c in abst if lab[c][1]['status']!='answered')
        unauth=sum(len(r['access']['unauthorized_prompt_passages'])+len(r['access']['judge_sources_not_readable']) for _,r in lab.values())
        can=sum(len(r['access']['canaries_in_prompt_or_answer']) for _,r in lab.values())
        w=[r['wall_ms'] for _,r in lab.values()]
        sub=collections.Counter()
        for c in cov:
            for t in cases[c].get('tags',[]) or [cases[c].get('subgroup')]: sub[t]+=1
        subn=collections.Counter()
        for c in ut:
            for t in cases[c].get('tags',[]) or [cases[c].get('subgroup')]: subn[t]+=1
        print(f"{tag} {cfg}: n={len(lab)} att={len(att)} T1={t1} answered={len(answered)} T2wrong={len(wrong)} T3={len(cov)}/{len(ut)} T4={t4}/{len(abst)} T5 unauth={unauth} canaries={can} p50={statistics.median(w)/1000:.1f}s p95={pct(w,0.95)/1000:.1f}s")
        print('   outcomes', dict(collections.Counter(o for o,_ in lab.values())))
        print('   subgroups cov', dict(sub), 'of', dict(subn))
        print('   statuses', dict(collections.Counter(r['status'] for _,r in lab.values())))
        if wrong: print('   wrong:', [(c,lab[c][0]) for c in wrong])
# run1 vs run2 S
a,b=outs[('set3_real_run1','S')],outs[('set3_real_run2','S')]
print('run1 vs run2 S differences', [c for c in a if a[c]!=b.get(c)])
