"""Phase 3 research demonstrator. No production healthcare or cryptographic claims."""
from __future__ import annotations
import argparse, csv, hashlib, hmac, importlib.util, json, os, platform, random, statistics, sys, time
from pathlib import Path
import numpy as np
from sklearn.ensemble import IsolationForest

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('lb3', ROOT/'legacy'/'lbehr_validated.py')
lb=importlib.util.module_from_spec(spec);spec.loader.exec_module(lb)

def canonical(obj): return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(data): return hashlib.sha256(data).digest()
def leaf(entry): return sha(b'LB-EHR/leaf/v1\x00'+canonical(entry))
def parent(a,b): return sha(b'LB-EHR/node/v1\x00'+a+b)
def merkle_levels(entries):
    if not entries: raise ValueError('empty block')
    levels=[[leaf(e) for e in entries]]
    while len(levels[-1])>1:
        a=levels[-1];levels.append([parent(a[i],a[min(i+1,len(a)-1)]) for i in range(0,len(a),2)])
    return levels
def proof(levels,index):
    if not 0<=index<len(levels[0]):raise IndexError(index)
    out=[]
    for level in levels[:-1]:
        sibling=min(index^1,len(level)-1)
        out.append({'hash':level[sibling].hex(),'side':'left' if index%2 else 'right'})
        index//=2
    return out
def verify_proof(entry,steps,root):
    v=leaf(entry)
    for step in steps:
        sibling=bytes.fromhex(step['hash'])
        v=parent(sibling,v) if step['side']=='left' else parent(v,sibling)
    return hmac.compare_digest(v.hex(),root)

def make_merkle_chain(records,algorithm='sha3_256'):
    chain=[];prev='0'*(32 if algorithm=='keccak400' else 64)
    for off in range(0,len(records),2):
        entries=[{'record_id':r['record_id'],'record_hash':lb.digest(lb.canonical(r),algorithm)} for r in records[off:off+2]]
        root=merkle_levels(entries)[-1][0].hex()
        block={'index':len(chain),'previous_hash':prev,'merkle_root':root,'entries':entries}
        block['hash']=lb.digest(lb.canonical({k:v for k,v in block.items() if k not in ('entries','hash')}),algorithm)
        chain.append(block);prev=block['hash']
    return chain

def checkpoint_payload(chain,algorithm):
    # Authenticated block-hash manifest supports indexed historical verification.
    # Entire manifest is authenticated on load, then trusted in-memory for indexed lookups.
    return {'schema':'RAIV-checkpoint-v1','algorithm':algorithm,'height':len(chain),
            'tip':chain[-1]['hash'],'block_hashes':[b['hash'] for b in chain]}
def write_checkpoint(path,chain,algorithm,key):
    if not key or len(key)<32:raise ValueError('checkpoint key must have >=32 bytes')
    body=checkpoint_payload(chain,algorithm)
    tag=hmac.new(key,canonical(body),hashlib.sha256).hexdigest()
    obj={'body':body,'hmac_sha256':tag}
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2));os.replace(tmp,path)
    return obj

def load_checkpoint(path,key):
    obj=json.loads(Path(path).read_text());body=obj['body']
    expected=hmac.new(key,canonical(body),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,obj['hmac_sha256']):raise ValueError('checkpoint authentication failed')
    if body['height']!=len(body['block_hashes']) or body['tip']!=body['block_hashes'][-1]:raise ValueError('malformed checkpoint')
    return body

def verify_target(chain,record,block_index,entry_index,checkpoint,algorithm):
    """Verify one record + Merkle membership + authenticated block hash.
    Trusted checkpoint is authenticated once at load, not re-MACed on each check.
    """
    if checkpoint['algorithm']!=algorithm or len(chain)!=checkpoint['height']:return False
    if not 0<=block_index<len(chain):return False
    b=chain[block_index]
    if not 0<=entry_index<len(b['entries']):return False
    e=b['entries'][entry_index]
    if record['record_id']!=e['record_id']:return False
    if not hmac.compare_digest(lb.digest(lb.canonical(record),algorithm),e['record_hash']):return False
    levels=merkle_levels(b['entries'])
    if not verify_proof(e,proof(levels,entry_index),b['merkle_root']):return False
    header={k:v for k,v in b.items() if k not in ('hash','entries')}
    digest=lb.digest(lb.canonical(header),algorithm)
    return hmac.compare_digest(digest,b['hash']) and hmac.compare_digest(b['hash'],checkpoint['block_hashes'][block_index])

def make_events(n,seed):
    rng=np.random.default_rng(seed);y=(rng.random(n)<.15).astype(int)
    X=np.column_stack([rng.poisson(4,n),rng.poisson(.4,n),rng.poisson(6,n),rng.poisson(4,n),rng.integers(0,24,n),rng.integers(0,3,n),rng.poisson(.2,n)]).astype(float)
    z=y.astype(bool)
    X[z,0]+=rng.poisson(9,z.sum());X[z,1]+=rng.poisson(4,z.sum());X[z,2]+=rng.poisson(12,z.sum());X[z,6]+=rng.poisson(3,z.sum())
    return X,y

def risks_for(train_n,test_n,seed):
    X,y=make_events(train_n,seed);T,labels=make_events(test_n,seed+1)
    model=IsolationForest(n_estimators=100,random_state=seed,contamination='auto',n_jobs=1).fit(X[y==0])
    calibration=np.sort(-model.score_samples(X[y==0]))
    risks=np.searchsorted(calibration,-model.score_samples(T),side='right')/len(calibration)
    return risks,labels

def plan_checks(policy,risks,features,budget,seed):
    """Online decisions: each window exactly budget checks, with forced fill near window end.
    No future event scores are used. Risk selection has no guaranteed optimality.
    """
    n=len(risks);rng=random.Random(seed);remaining=budget;selected=[]
    for i in range(n):
        slots=n-i
        if remaining==0:take=False
        elif remaining==slots:take=True
        elif policy=='periodic':take=((i+1)*budget//n > i*budget//n)
        elif policy=='random':take=rng.random()<remaining/slots
        elif policy=='rules':take=(features[i,1]>=2 or features[i,0]>=10)
        elif policy=='raiv':take=risks[i]>=.95
        else:raise ValueError(policy)
        if take:selected.append(i);remaining-=1
    assert len(selected)==budget,(policy,len(selected),budget)
    return selected

def run(seed=42,blocks=30,train=600,events=200,window=20,budget=5,algorithm='sha3_256',out=None):
    if blocks<2 or train<50 or events<window or events%window or not 0<budget<=window:raise ValueError('invalid parameters')
    records=lb.make_records(blocks*2,seed);chain=make_merkle_chain(records,algorithm)
    key=hashlib.sha256(('RESEARCH-ONLY-KEY-'+str(seed)).encode()).digest()
    # Demo key is deterministic and NOT secure key management. Replace in deployment.
    if out is None:out=ROOT/'results'
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    cp=out/'checkpoint.json';write_checkpoint(cp,chain,algorithm,key);trusted=load_checkpoint(cp,key)
    risks,labels=risks_for(train,events,seed)
    features,_=make_events(events,seed+1)
    policies=('periodic','random','rules','raiv')
    logs=[];episodes=[]
    # One independent tampering episode per window. Same attack time and target for each policy.
    for w in range(events//window):
        start=w*window;stop=start+window
        # Attack at a known index, then persist until end of this window; no prior-window contamination.
        attack_at=start+window//3
        target=(w*7+3)%(blocks*2)
        bi,ei=divmod(target,2)
        for p in policies:
            chosen=set(plan_checks(p,risks[start:stop],features[start:stop],budget,seed+w*17))
            local_records=json.loads(json.dumps(records));first=None;check_ms=0.;checks=0;failed=0
            for offset in range(window):
                idx=start+offset
                if idx==attack_at:local_records[target]['synthetic_measurement']+=1
                if offset in chosen:
                    # Policy chooses target record based on the event's requested record.
                    # Attack-correlated access is a synthetic assumption, explicitly logged.
                    selected_target=target if labels[idx] else (idx*11+3)%(blocks*2)
                    bidx,eidx=divmod(selected_target,2)
                    tick=time.perf_counter_ns()
                    valid=verify_target(chain,local_records[selected_target],bidx,eidx,trusted,algorithm)
                    ms=(time.perf_counter_ns()-tick)/1e6
                    check_ms+=ms;checks+=1
                    if not valid:failed+=1
                    if idx>=attack_at and not valid and first is None:first=idx
                    logs.append({'seed':seed,'window':w,'policy':p,'event':idx,'risk':round(float(risks[idx]),6),'anomaly_label':int(labels[idx]),'attack_at':attack_at,'target_record':target,'verified_record':selected_target,'verification_ok':int(valid),'verification_ms':round(ms,6)})
            episodes.append({'seed':seed,'window':w,'policy':p,'budget_checks':budget,'checks':checks,'attack_at':attack_at,'first_detection':first,'detection_delay_events':None if first is None else first-attack_at,'detected':int(first is not None),'integrity_failures_observed':failed,'verification_ms':round(check_ms,6)})
    summary={'provenance':'NEW Phase-3 synthetic demonstrator; not earlier manuscript or Phase-2 results','seed':seed,'algorithm':algorithm,'blocks':blocks,'train_events':train,'test_events':events,'window':window,'checks_per_window':budget,'attack_episodes':events//window,
      'limitations':['Artificially separable anomalies and attacker access correlated with anomaly labels','Offline generation of synthetic event labels, but policy decisions use only current risk and remaining budget','One persistent off-chain tamper episode per window; no real EHR or live network','Checkpoint HMAC demo key derived from seed, insecure for real deployment','Authenticated block-hash manifest is O(blocks) storage and requires trusted loading; no proof of global consensus','Merkle membership is O(log entries per block), but construction of proof from stored entries is not pre-indexed','No claim of improved security or detection superiority from a single seed','Keccak-f[400] requires external cryptographic known-answer validation'],
      'policies':{p:{'checks':sum(e['checks'] for e in episodes if e['policy']==p),'detected_episodes':sum(e['detected'] for e in episodes if e['policy']==p),'median_delay_events_detected_only':(statistics.median([e['detection_delay_events'] for e in episodes if e['policy']==p and e['detected']]) if any(e['detected'] for e in episodes if e['policy']==p) else None),'total_verification_ms':round(sum(e['verification_ms'] for e in episodes if e['policy']==p),6)} for p in policies},
      'environment':{'python':sys.version,'platform':platform.platform(),'numpy':np.__version__}}
    for name,rows in [('checks.csv',logs),('episodes.csv',episodes)]:
        with (out/name).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    return summary

def main():
    p=argparse.ArgumentParser()
    for name,default in [('seed',42),('blocks',30),('train',600),('events',200),('window',20),('budget',5)]:p.add_argument('--'+name,type=int,default=default)
    p.add_argument('--algorithm',choices=['sha3_256','keccak400'],default='sha3_256');p.add_argument('--out',default=str(ROOT/'results'))
    args=p.parse_args();print(json.dumps(run(args.seed,args.blocks,args.train,args.events,args.window,args.budget,args.algorithm,args.out),indent=2))
if __name__=='__main__':main()
