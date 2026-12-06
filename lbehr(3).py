#!/usr/bin/env python3
"""Reproducible LB-EHR research prototype. Synthetic records only.

Keccak-f[400] sponge: r=144 bits, c=256 bits, output=128 bits,
legacy Keccak pad10*1 (domain suffix 0x01), 20 permutation rounds.
This is NOT SHA3-256 and is NOT a validated production EHR design.
"""
import argparse
import csv
import hashlib
import json
import random
import statistics
import time
import tracemalloc
from pathlib import Path

ROT = ((0,36,3,41,18),(1,44,10,45,2),(62,6,43,15,61),(28,55,25,21,56),(27,20,39,8,14))
MASK = 0xffff

def rol16(v, n):
    n %= 16
    return ((v << n) | (v >> (16-n if n else 16))) & MASK

def keccak_f400(state):
    """20 rounds, 25 16-bit lanes, standard Keccak lane mapping."""
    a = [[int.from_bytes(state[2*(x+5*y):2*(x+5*y)+2], 'little') for y in range(5)] for x in range(5)]
    rc_lfsr = 0x01
    for _ in range(20):
        c = [a[x][0]^a[x][1]^a[x][2]^a[x][3]^a[x][4] for x in range(5)]
        d = [c[(x-1)%5]^rol16(c[(x+1)%5],1) for x in range(5)]
        for x in range(5):
            for y in range(5): a[x][y] ^= d[x]
        b = [[0]*5 for _ in range(5)]
        for x in range(5):
            for y in range(5): b[y][(2*x+3*y)%5] = rol16(a[x][y], ROT[x][y])
        for x in range(5):
            for y in range(5): a[x][y] = b[x][y]^((~b[(x+1)%5][y])&b[(x+2)%5][y])
        rc = 0
        for j in range(7):
            bit = rc_lfsr & 1
            if rc_lfsr & 0x80: rc_lfsr = ((rc_lfsr << 1) ^ 0x71) & 0xff
            else: rc_lfsr = (rc_lfsr << 1) & 0xff
            if bit:
                pos = (1<<j)-1
                if pos < 16: rc ^= (1<<pos)
        a[0][0] ^= rc
    out = bytearray(50)
    for x in range(5):
        for y in range(5): out[2*(x+5*y):2*(x+5*y)+2] = a[x][y].to_bytes(2,'little')
    return out

def keccak400_digest(message):
    """Keccak sponge: 18-byte rate, 32-byte capacity, 16-byte digest."""
    rate = 18
    padded = bytearray(message)
    padded.append(0x01)
    while len(padded) % rate != rate-1: padded.append(0)
    padded.append(0x80)
    state = bytearray(50)
    for offset in range(0, len(padded), rate):
        for i, v in enumerate(padded[offset:offset+rate]): state[i] ^= v
        state = keccak_f400(state)
    return bytes(state[:16])

def digest(data, algorithm):
    if algorithm == 'keccak400': return keccak400_digest(data).hex()
    if algorithm == 'sha3_256': return hashlib.sha3_256(data).hexdigest()
    raise ValueError(algorithm)

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')

def make_records(count, seed):
    rng = random.Random(seed)
    records = []
    for i in range(count):
        records.append({'record_id': f'R{i:05d}', 'patient_pseudonym': f'P{rng.randrange(100000):05d}',
                        'event_type': rng.choice(['visit','lab','prescription']),
                        'synthetic_measurement': rng.randrange(50, 200)})
    return records

def make_chain(records, algorithm):
    chain = []
    previous = '0' * (32 if algorithm == 'keccak400' else 64)
    for i in range(0, len(records), 2):
        entries = [{'record_id': record['record_id'], 'record_hash': digest(canonical(record), algorithm)}
                   for record in records[i:i+2]]
        block = {'index': len(chain), 'previous_hash': previous, 'entries': entries}
        block['hash'] = digest(canonical(block), algorithm)
        chain.append(block)
        previous = block['hash']
    return chain

def verify_chain(chain, records, algorithm):
    lookup = {r['record_id']:r for r in records}
    previous = '0' * (32 if algorithm == 'keccak400' else 64)
    for i, block in enumerate(chain):
        if block['index'] != i or block['previous_hash'] != previous: return False
        content = {k:v for k,v in block.items() if k != 'hash'}
        if digest(canonical(content), algorithm) != block['hash']: return False
        for entry in block['entries']:
            record = lookup.get(entry['record_id'])
            if record is None or digest(canonical(record), algorithm) != entry['record_hash']: return False
        previous = block['hash']
    return True

def benchmark_hash(algorithm, sizes_kb, repeats, seed):
    rng = random.Random(seed)
    results = []
    for kb in sizes_kb:
        payload = rng.randbytes(kb*1024)
        times = []
        digest(payload, algorithm)  # warm-up
        for _ in range(repeats):
            start = time.perf_counter_ns()
            digest(payload, algorithm)
            times.append((time.perf_counter_ns()-start)/1e6)
        results.append({'algorithm':algorithm, 'size_kb':kb, 'repetitions':repeats,
                        'mean_ms':round(statistics.mean(times),6),
                        'median_ms':round(statistics.median(times),6),
                        'std_ms':round(statistics.stdev(times),6) if repeats>1 else 0,
                        'throughput_mb_s':round((kb/1024)/(statistics.mean(times)/1000),6)})
    return results

def run_anomaly(seed):
    try:
        import numpy as np
        from sklearn.ensemble import IsolationForest
        from sklearn.metrics import confusion_matrix, accuracy_score, precision_score, recall_score, f1_score
        from sklearn.model_selection import train_test_split
    except ImportError:
        return {'status':'skipped', 'reason':'Install numpy and scikit-learn to enable AI evaluation'}
    rng = np.random.default_rng(seed)
    n = 5000
    labels = (rng.random(n) < 0.15).astype(int)
    X = np.column_stack([rng.poisson(5,n), rng.poisson(.5,n), rng.poisson(8,n),
                         rng.poisson(6,n), rng.integers(0,24,n), rng.integers(0,3,n), rng.poisson(.3,n)]).astype(float)
    anomaly = labels == 1
    X[anomaly, 0] += rng.poisson(14, anomaly.sum())
    X[anomaly, 1] += rng.poisson(5, anomaly.sum())
    X[anomaly, 2] += rng.poisson(22, anomaly.sum())
    X[anomaly, 6] += rng.poisson(3, anomaly.sum())
    xtrain, xtest, ytrain, ytest = train_test_split(X,labels,test_size=.2,random_state=seed,stratify=labels)
    model = IsolationForest(n_estimators=100,contamination=.15,random_state=seed)
    train_start=time.perf_counter()
    model.fit(xtrain)
    train_seconds=time.perf_counter()-train_start
    predict_start=time.perf_counter()
    predicted=(model.predict(xtest)==-1).astype(int)
    predict_seconds=time.perf_counter()-predict_start
    tn,fp,fn,tp=confusion_matrix(ytest,predicted,labels=[0,1]).ravel()
    return {'status':'completed', 'dataset':'newly generated synthetic access events, not original manuscript dataset',
            'samples':n,'test_samples':len(ytest),'train_seconds':train_seconds,
            'test_inference_seconds':predict_seconds,'tp':int(tp),'tn':int(tn),'fp':int(fp),'fn':int(fn),
            'accuracy':accuracy_score(ytest,predicted),'precision':precision_score(ytest,predicted,zero_division=0),
            'recall':recall_score(ytest,predicted,zero_division=0),'f1':f1_score(ytest,predicted,zero_division=0)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',default='results',help='Output directory')
    parser.add_argument('--blocks',type=int,default=100)
    parser.add_argument('--repeats',type=int,default=5)
    parser.add_argument('--sizes',type=int,nargs='+',default=[1,4,16],help='Payload sizes in KB (Keccak400 pure Python is slow)')
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--with-ai',action='store_true')
    args=parser.parse_args()
    if args.blocks<1 or args.repeats<1 or any(s<1 for s in args.sizes): parser.error('positive sizes/counts required')
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    records=make_records(args.blocks*2,args.seed)
    (out/'synthetic_records.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
    report={'configuration':{'blocks':args.blocks,'entries_per_block':2,'seed':args.seed,'repeats':args.repeats,
             'keccak400':{'state_bits':400,'rate_bits':144,'capacity_bits':256,'output_bits':128,'rounds':20,'padding':'legacy Keccak pad10*1 (suffix 0x01)'},
             'disclaimer':'NEW synthetic measurements; do not attribute to earlier manuscript experiments'},'chains':{}}
    for algo in ('keccak400','sha3_256'):
        tracemalloc.start()
        start=time.perf_counter()
        chain=make_chain(records,algo)
        chain_seconds=time.perf_counter()-start
        _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        valid=verify_chain(chain,records,algo)
        tampered=json.loads(json.dumps(chain))
        tampered[-1]['entries'][0]['record_hash']='0'*len(tampered[-1]['entries'][0]['record_hash'])
        tamper_detected=not verify_chain(tampered,records,algo)
        (out/f'chain_{algo}.json').write_text(json.dumps(chain,indent=2),encoding='utf-8')
        report['chains'][algo]={'blocks':len(chain),'valid':valid,'tamper_detected':tamper_detected,
                                'build_seconds':chain_seconds,'peak_python_alloc_bytes':peak}
    rows=[]
    for algo in ('keccak400','sha3_256'):
        rows.extend(benchmark_hash(algo,args.sizes,args.repeats,args.seed))
    with (out/'hash_benchmark.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    if args.with_ai: report['anomaly_detection']=run_anomaly(args.seed)
    (out/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    print('Benchmark CSV:',out/'hash_benchmark.csv')

if __name__=='__main__': main()
