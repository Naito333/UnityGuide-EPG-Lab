import unittest
from regional import classify
class RegionalTests(unittest.TestCase):
 def test_markets(self):
  for call,market in [('KSTU','Salt Lake City'),('WABC','New York City'),('KTTV','Los Angeles'),('WLS','Chicago')]:
   self.assertEqual(classify({'feedId':call+'-DT.us_locals1'})['stationMarkets'],[market])
 def test_no_inference(self):
  self.assertEqual(classify({'name':'WABC','source':'us-epg-ut'})['stationMarkets'],[])
  self.assertEqual(classify({'name':'WABC','source':'epgtalk-local','platform':'plex'})['stationMarkets'],[])
  self.assertEqual(classify({'feedId':'CBET-DT.us_locals1'})['stationMarkets'],[])
