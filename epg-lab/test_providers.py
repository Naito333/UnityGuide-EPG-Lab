import unittest
from providers import select
class ProviderTests(unittest.TestCase):
    def test_scope(self):
        entries=[dict(name='BUZZR',platform='plex',source='epgtalk-free',feedId='93430.Plex'),dict(name='BUZZR',platform='pluto'),dict(name='Other',platform='plex'),dict(name='Local',platform=None)]
        self.assertEqual(len(select(entries,{'plex'})),2)
        self.assertEqual(len(select(entries,{'plex'},True)),1)
        self.assertEqual(len(select(entries,{'plex'},False,True)),3)
        self.assertEqual(len(select(entries,{'youtube-tv'})),0)
    def test_name_alone_is_not_observed(self):
        from providers import evidence
        self.assertEqual(evidence(dict(name='BUZZR',platform='plex'))[0]['status'],'candidate')
