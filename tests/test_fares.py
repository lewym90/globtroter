"""Kalendarz lotow: bez sieci."""
import os,sys,tempfile,unittest
os.environ.setdefault('GLOBTROTER_DATA',tempfile.mkdtemp())
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','server'))
import fares,flights,ryanair
class Fares(unittest.TestCase):
    def test_expand_from(self):
        self.assertIn('KRK',fares.expand_from([]));self.assertIn('WMI',fares.expand_from(['PL']))
        self.assertEqual(fares.expand_from(['WAW']),['RDO','WAW','WMI'])
        with self.assertRaises(ValueError): fares.expand_from(['TFS'])
    def test_expand_to(self):
        n,L=fares.expand_to({'type':'region','id':'kanary'});self.assertEqual(n,'Wyspy Kanaryjskie');self.assertIn('TFS',L)
        n,L=fares.expand_to({'type':'cc','id':'ES'});self.assertEqual(n,'Hiszpania');self.assertIn('AGP',L)
        n,L=fares.expand_to({'type':'dest','id':'teneryfa'});self.assertTrue(L)
        with self.assertRaises(ValueError): fares.expand_to({'type':'x','id':'y'})
    def test_places(self):
        p=fares.places();self.assertTrue(p['countries'] and p['regions'] and p['dests'] and p['pl'])
        self.assertFalse(any(c=='PL' for c,_,_ in p['countries']))
    def test_discover(self):
        old=flights.oneway,ryanair.routes
        def ow(o,d,day,a=1,c=0,st=None):
            return [{'price':300,'legs':[{'from':'KRK','to':'TFS'}]},{'price':200,'legs':[{'from':'KRK','to':'WAW'},{'from':'WAW','to':'LPA'}]},{'price':50,'legs':[{'from':'BER','to':'TFS'}]}],0
        flights.oneway=ow;ryanair.routes=lambda o:{'FUE'} if o=='KTW' else set()
        try: P,err=fares.discover(['KRK','KTW'],['TFS','LPA','FUE'],'2026-12-10')
        finally: flights.oneway,ryanair.routes=old
        self.assertEqual(P[('KRK','TFS')],300);self.assertEqual(P[('KRK','LPA')],200);self.assertIn(('KTW','FUE'),P);self.assertNotIn(('BER','TFS'),P)
if __name__=='__main__': unittest.main()
