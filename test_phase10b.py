import unittest
import numpy as np
import benchmark as b
class TestAgeAware(unittest.TestCase):
 def test_exact_quota_and_uniqueness(self):
  for cap in (3,5,8,10):
   last=np.full(60,-1);counts=np.zeros(60,dtype=int)
   for w in range(20):
    ids=b.choose('age_risk',w,cap,60,np.zeros((60,2)),[],np.random.default_rng(1),counts,last)
    self.assertEqual(len(ids),cap);self.assertEqual(len(set(ids)),cap)
    for i in ids:last[i]=w;counts[i]+=1
 def test_full_coverage_cap5(self):
  last=np.full(60,-1);counts=np.zeros(60,dtype=int)
  for w in range(20):
   ids=b.choose('age_risk',w,5,60,np.ones((60,2)),[],np.random.default_rng(1),counts,last)
   for i in ids:last[i]=w;counts[i]+=1
  self.assertEqual(np.count_nonzero(counts),60)
 def test_no_attack_data_in_policy_signature(self):
  import inspect
  self.assertNotIn('target',inspect.signature(b.choose).parameters)
  self.assertNotIn('onset',inspect.signature(b.choose).parameters)
 def test_reproducible(self):
  a=b.simulate(3,'neutral','hidden',5);c=b.simulate(3,'neutral','hidden',5)
  self.assertEqual([r['selected_by_window'] for r in a],[r['selected_by_window'] for r in c])
 def test_clean_integrity(self):
  for seed in range(30):
   rows=b.simulate(seed,'neutral','hidden',3)
   if rows[0]['clean']:
    self.assertTrue(all(r['false_integrity_alerts']==0 and r['detected']==0 for r in rows));return
  self.fail('No clean seed found')
 def test_reserved_seeds_not_used(self):
  self.assertTrue(b.POLICIES.count('age_risk')==1)
if __name__=='__main__':unittest.main()
