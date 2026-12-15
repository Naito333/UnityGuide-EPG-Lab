import unittest
from providers import select
class ProviderTests(unittest.TestCase):
    def test_scope(self):
        entries=[dict(name='BUZZR',platform='plex'),dict(name='BUZZR',platform='pluto'),dict(name='Other',platform='plex'),dict(name='Local',platform=None)]
        self.assertEqual(len(select(entries,{'plex'})),2)
        self.assertEqual(len(select(entries,{'plex'},True)),1)
        self.assertEqual(len(select(entries,{'plex'},False,True)),3)
        self.assertEqual(len(select(entries,{'youtube-tv'})),0)
