import unittest
from directory import build
class DirectoryTests(unittest.TestCase):
    def test_separate_and_persistent(self):
        r={'asOf':1,'sources':[{'id':'a','inventory':[{'feedId':'x','names':['FOX'],'matches':['local-1']},{'feedId':'y','names':['FOX (Plex)'],'matches':['local-1'],'platform':'plex'}],'blockedAssociations':[{'feedId':'y','targetIds':['local-1']}]}]}
        d,v=build(r,[]); self.assertEqual(len(d['entries']),2); self.assertEqual(len(d['groups'][0]['members']),2)
        v['entries'][0].update(status='Confirmed independent',notes='checked'); r['asOf']=2
        _,v=build(r,[],v); self.assertEqual(v['entries'][0]['notes'],'checked'); self.assertEqual(v['entries'][0]['occurrences'],2)
        _,w=build(r,[],v); self.assertEqual(w,v)
    def test_pending_first_and_reopen(self):
        r={'asOf':1,'sources':[{'id':'a','blockedAssociations':[{'feedId':'x','targetIds':['a','b']}]}]}
        _,v=build(r,[]); v['entries'][0]['status']='Resolved'; r['asOf']=2
        _,v=build(r,[],v); self.assertEqual(v['entries'][0]['status'],'Pending')
        r['sources']=[]; r['asOf']=3; _,v=build(r,[],v)
        r['sources']=[{'id':'a','blockedAssociations':[{'feedId':'x','targetIds':['a','b']}]}]; r['asOf']=4
        _,v=build(r,[],v); self.assertTrue(all(x['status']=='Pending' for x in v['entries']))
