import pandas as pd, numpy as np
from pathlib import Path
D=Path(__file__).parent; df=pd.read_csv(D/'heldout/episodes.csv'); out=[]; rng=np.random.default_rng(104)
for cap in [3,5,8,10]:
 for arm in ['informative','weak','misleading','neutral']:
  sub=df[(df.cap==cap)&(df.arm==arm)&(df.clean==0)]
  piv=sub.pivot(index=['seed','scenario'],columns='policy',values='detected')
  delta=piv.age_risk-piv.cyclic
  seeds=np.array(sorted(piv.index.get_level_values('seed').unique()))
  by_seed=delta.groupby(level='seed').mean().reindex(seeds).to_numpy()
  draws=rng.choice(len(seeds),(10000,len(seeds)),replace=True)
  boot=by_seed[draws].mean(axis=1)
  out.append(dict(cap=cap,arm=arm,attacks=len(piv),cyclic_detected=int(piv.cyclic.sum()),age_risk_detected=int(piv.age_risk.sum()),cyclic_rate=round(piv.cyclic.mean(),4),age_risk_rate=round(piv.age_risk.mean(),4),paired_difference_pp=round(100*delta.mean(),2),seed_bootstrap_ci_low_pp=round(100*np.quantile(boot,.025),2),seed_bootstrap_ci_high_pp=round(100*np.quantile(boot,.975),2)))
pd.DataFrame(out).to_csv(D/'paired_comparisons.csv',index=False)
print(pd.DataFrame(out).query('cap==5').to_string(index=False))
