"""Phase 10B development benchmark. Independent confirmatory seeds remain untouched."""
import argparse,csv,json,time
from pathlib import Path
import numpy as np
import phase3 as p
POLICIES=('cyclic','random','risk','hybrid','age_risk','access_only')
SCENARIOS=('external','insider','hidden')
ARMS=('informative','weak','misleading','neutral')

def choose(policy,w,cap,n,signals,access,rng,counts,last_checked):
    if policy=='cyclic':return list(map(int,(w*cap+np.arange(cap))%n))
    if policy=='random':return list(map(int,rng.choice(n,cap,replace=False)))
    recent=list(dict.fromkeys(map(int,access[::-1])))[:cap]
    if policy=='access_only':return recent
    risk=.55*signals[:,0]+.45*signals[:,1]-.08*np.minimum(counts,5)
    if policy=='age_risk':
        # Fixed policy: ceil(80% of quota) for least-recently-verified records;
        # remaining checks go to highest-risk records. Deterministic ties by ID.
        reserve=(4*cap+4)//5
        # Unchecked records (-1) sort first. Within same age, ID ascending.
        oldest=list(map(int,np.argsort(last_checked,kind='stable')[:reserve]))
        score=risk.copy();score[oldest]=-np.inf
        return oldest+list(map(int,np.argsort(-score,kind='stable')[:cap-reserve]))
    coverage=(cap+1)//2 if policy=='hybrid' else 0
    base=list(map(int,(w*coverage+np.arange(coverage))%n)) if coverage else []
    risk[base]=-np.inf
    return base+list(map(int,np.argsort(-risk,kind='stable')[:cap-coverage]))

def generate(seed,arm,scenario,windows,n,clean_fraction):
    rng=np.random.default_rng(np.random.SeedSequence([seed,41]))
    latent=rng.beta(2,3,n);activity=rng.beta(2,5,n)
    observed=[]
    for w in range(windows):
        noise=rng.normal(0,.18,(n,2))
        if arm=='informative':sig=np.clip(latent[:,None]+noise,0,1)
        elif arm=='weak':sig=np.clip(.35*latent[:,None]+.65*rng.random((n,2)),0,1)
        elif arm=='misleading':sig=np.clip(1-latent[:,None]+noise,0,1)
        else:sig=rng.random((n,2))
        accesses=rng.choice(n,size=min(12,n),replace=True,p=(activity+.01)/(activity+.01).sum())
        observed.append((sig,accesses))
    arng=np.random.default_rng(np.random.SeedSequence([seed,917,{'external':1,'insider':2,'hidden':3}[scenario]]))
    clean=bool(arng.random()<clean_fraction)
    onset=None if clean else int(arng.integers(2,windows-2))
    if clean:target=None
    elif scenario=='external':
        weights=np.exp(3*latent);target=int(arng.choice(n,p=weights/weights.sum()))
    elif scenario=='insider':
        weights=np.exp(2*activity+1.5*latent);target=int(arng.choice(n,p=weights/weights.sum()))
    else:target=int(arng.integers(n))
    return observed,clean,onset,target

def simulate(seed,arm,scenario,cap,windows=20,n=60,clean_fraction=.25):
    observed,clean,onset,target=generate(seed,arm,scenario,windows,n,clean_fraction)
    records=p.lb.make_records(n,seed+90000);chain=p.make_merkle_chain(records,'sha3_256')
    checkpoint=p.checkpoint_payload(chain,'sha3_256')
    altered=None if clean else dict(records[target])
    if altered is not None:altered['synthetic_measurement']+=1
    rows=[]
    for pi,policy in enumerate(POLICIES):
        counts=np.zeros(n,dtype=int);last_checked=np.full(n,-1,dtype=int)
        prng=np.random.default_rng(np.random.SeedSequence([seed,111,pi]))
        first=None;false_alerts=0;checks=0;elapsed=0;cpu=0;selections=[];coverage10=0
        for w,(signals,access) in enumerate(observed):
            t=time.perf_counter_ns();c=time.process_time_ns()
            picked=choose(policy,w,cap,n,signals,access,prng,counts,last_checked)
            assert len(picked)==len(set(picked)) and len(picked)<=cap
            if policy!='access_only':assert len(picked)==cap
            for ri in picked:
                counts[ri]+=1;last_checked[ri]=w;bi,ei=divmod(ri,2)
                tampered=not clean and w>=onset and ri==target
                rec=altered if tampered else records[ri]
                valid=p.verify_target(chain,rec,bi,ei,checkpoint,'sha3_256')
                if not valid and first is None:first=w
                if not valid and not tampered:false_alerts+=1
            checks+=len(picked);selections.append(';'.join(map(str,picked)))
            if w==9:coverage10=int(np.count_nonzero(counts))
            elapsed+=(time.perf_counter_ns()-t)/1e6;cpu+=(time.process_time_ns()-c)/1e6
        rows.append(dict(seed=seed,arm=arm,scenario=scenario,cap=cap,policy=policy,clean=int(clean),attack_window='' if clean else onset,target='' if clean else target,detected=int(first is not None),delay_windows='' if first is None else first-onset,checks=checks,false_integrity_alerts=false_alerts,elapsed_ms=round(elapsed,4),cpu_ms=round(cpu,4),unique_records=int(np.count_nonzero(counts)),unique_first10=coverage10,selected_by_window='|'.join(selections)))
    return rows

def write_csv(path,rows):
    with open(path,'w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--seed-start',type=int,default=0);ap.add_argument('--seeds',type=int,default=3)
    ap.add_argument('--windows',type=int,default=20);ap.add_argument('--records',type=int,default=60)
    ap.add_argument('--caps',type=int,nargs='+',default=[3,5]);ap.add_argument('--out',default='pilot')
    a=ap.parse_args()
    if a.seeds<1 or a.windows<6 or a.records<12 or a.records%2 or any(c<1 or c>a.records for c in a.caps):raise ValueError('invalid settings')
    if a.seed_start!=2000 or a.seeds!=20:raise ValueError('Phase 10D is frozen to reserved held-out seeds 2000-2019')
    rows=[r for cap in a.caps for arm in ARMS for scenario in SCENARIOS for seed in range(a.seed_start,a.seed_start+a.seeds) for r in simulate(seed,arm,scenario,cap,a.windows,a.records)]
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True);write_csv(out/'episodes.csv',rows)
    summary=[]
    for cap in a.caps:
        for arm in ARMS:
            for policy in POLICIES:
                group=[r for r in rows if r['cap']==cap and r['arm']==arm and r['policy']==policy]
                attacks=[r for r in group if not r['clean']]
                summary.append(dict(cap=cap,arm=arm,policy=policy,episodes=len(group),attacks=len(attacks),detected=sum(r['detected'] for r in attacks),detection_rate=round(sum(r['detected'] for r in attacks)/len(attacks),4) if attacks else '',mean_checks=round(float(np.mean([r['checks'] for r in group])),2),mean_cpu_ms=round(float(np.mean([r['cpu_ms'] for r in group])),4),mean_unique_first10=round(float(np.mean([r['unique_first10'] for r in group])),2),mean_unique20=round(float(np.mean([r['unique_records'] for r in group])),2)))
    write_csv(out/'summary.csv',summary)
    (out/'COMPLETE.json').write_text(json.dumps(dict(jobs=a.seeds*len(a.caps)*len(ARMS)*len(SCENARIOS),policy_episodes=len(rows),settings=vars(a),caveats=['Synthetic only','Independent held-out seeds 2000-2019; algorithm unchanged from Phase 10B','80% age quota selected before development run','Risk scores reflect stipulated synthetic latent variables','Access-only has unequal quota and is excluded from equal-budget comparisons','Trusted in-memory checkpoint; no rollback protection','No hard CPU budget']),indent=2))
    print('Completed',len(rows),'policy episodes')
if __name__=='__main__':main()
