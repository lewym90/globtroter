"""Okazje, okno dat, dopasowanie miejsc, lot + hotel i wyszukiwanie elastyczne: bez sieci."""
import datetime as dt,json,os,sys,tempfile,time,types,unittest
os.environ.setdefault('GLOBTROTER_DATA',tempfile.mkdtemp())
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','server'))
import deals,places,diy,flex,tours
from tours import win
D=lambda n:(dt.date.today()+dt.timedelta(days=n)).isoformat()
def off(**k):
    o={'op':'itaka','name':'Hotel A','stars':4,'place':'Wyspy Kanaryjskie, Teneryfa, Costa Adeje','dep':D(30),'ret':D(37),'nights':7,'board':'All inclusive',
       'from':'KTW','ppp':3000,'adults':2,'total':6000,'url':'https://www.itaka.pl/x'}
    o.update(k);return o
def clean():
    with deals._l:
        for t in('offers','hist','scan','alerts','asent','owatch'): deals._c.execute(f'DELETE FROM {t}')
        deals._c.commit()
    deals._cm.clear()
class Window(unittest.TestCase):
    def test_default_is_month(self):
        self.assertEqual(win.span('2027-02'),(dt.date(2027,2,1),dt.date(2027,2,28),dt.date(2027,2,28)))
        self.assertFalse(win.active());self.assertTrue(win.ok('2027-03-05'))
    def test_window_clipped_to_month(self):
        w=win.make('2026-12','2026-12-20','2027-01-03','2027-01-06',5,8)
        self.assertEqual(w,(dt.date(2026,12,20),dt.date(2026,12,31),dt.date(2027,1,6),5,8))
        self.assertIsNone(win.make('2027-02','2026-12-20','2026-12-24','2026-12-31'))
        t=win.use(w)
        try:
            self.assertEqual(win.span('2026-12'),w[:3]);self.assertEqual(win.nights(),(5,8))
            self.assertTrue(win.ok('2026-12-24'));self.assertFalse(win.ok('2026-12-19'))
        finally: win.reset(t)
        self.assertFalse(win.active())
    def test_bad_nights(self):
        with self.assertRaises(ValueError): win.make('2026-12','2026-12-20','2026-12-24','2026-12-31',8,5)
    def test_itaka_url_uses_window(self):
        from tours import itaka
        t=win.use(win.make('2026-12','2026-12-21','2026-12-23','2026-12-30',5,8))
        try: u=itaka.list_url('ES','2026-12',None)
        finally: win.reset(t)
        self.assertIn('dateFrom=21.12.2026',u);self.assertIn('dateTo=30.12.2026',u);self.assertIn('durationMin=6',u);self.assertIn('durationMax=9',u)
        self.assertIn('dateTo=14.01.2027',itaka.list_url('ES','2026-12',None))   # bez okna: jak dotad
    def test_core_filters_window(self):
        mod=types.SimpleNamespace(NAME='A',SITE='https://x',COUNTRIES={'ES':'es'})
        def search(cc,ym,o,limit_pages=40):
            a,b,r=win.span(ym);mod.seen=(a,b,r)
            L=[off(dep='2026-12-05',ret='2026-12-12'),off(name='B',dep='2026-12-22',ret='2026-12-29'),off(name='C',dep='2026-12-22',ret='2027-01-05',nights=14)]
            return {'offers':L,'total':3,'complete':True,'url':'https://x'}
        mod.search=search
        tours._done[0]=True;tours.MODS.clear();tours.MODS['a']=mod
        import store;store._c.execute('DELETE FROM kv');store._c.commit()
        w=win.make('2026-12','2026-12-21','2026-12-23','2026-12-30',5,8)
        v,_=tours.fetch('a','ES','2026-12',None,w)
        self.assertEqual([x['name'] for x in v['offers']],['B']);self.assertEqual(mod.seen,w[:3])
        self.assertFalse(win.active())
        tours.MODS.clear();tours._done[0]=False
class Places(unittest.TestCase):
    def test_match(self):
        self.assertEqual(places.dest_for('ES','Costa del Sol, Fuengirola'),'malaga')
        self.assertEqual(places.dest_for('ES','Wyspy Kanaryjskie, La Palma'),'gran-canaria')
        self.assertEqual(places.dest_for('TR','Riwiera Turecka, Side-Colakli'),'side')
        self.assertEqual(places.dest_for('EG','Marsa Alam, El Quseir'),'marsa-alam')
        self.assertEqual(places.dest_for('PT','Porto Santo'),'madera-funchal')
        self.assertIsNone(places.dest_for('IT','Val di Fiemme'))
    def test_climate(self):
        c=places.climate('teneryfa',12);self.assertEqual(c['name'],'Teneryfa');self.assertGreaterEqual(c['tmax'],18)
        self.assertIsNone(places.climate(None,12))
class Deals(unittest.TestCase):
    def setUp(self): clean()
    def test_ingest_history_and_id(self):
        deals.ingest('ES',[off()]);deals.ingest('ES',[off(url='https://www.itaka.pl/y')]);deals.ingest('ES',[off(ppp=2700,total=5400)])
        with deals._l: n=deals._c.execute('SELECT COUNT(*) FROM offers').fetchone()[0];h=deals._c.execute('SELECT ppp FROM hist ORDER BY t').fetchall()
        self.assertEqual(n,1);self.assertEqual([x[0] for x in h],[3000,2700])
        x=deals.query({})['offers'][0];self.assertEqual(x['dest'],'teneryfa');self.assertEqual(x['bc'],'AI')
    def test_rejects_bad(self):
        self.assertEqual(deals.ingest('ES',[off(ppp=50),off(dep=D(-2)),off(url='')]),0)
    def test_score_vs_peers_same_destination(self):
        L=[off(name=f'H{i}',ppp=3000+i*50,total=6000+i*100) for i in range(10)]+[off(name='Tani',ppp=1800,total=3600)]
        L+=[off(name=f'P{i}',place='Porto',ppp=900,total=1800) for i in range(10)]    # inny kierunek nie psuje porownania
        deals.ingest('ES',L);deals.rescore()
        top=deals.query({'cat':'top'})['offers']
        self.assertEqual(top[0]['name'],'Tani');self.assertTrue(any('taniej niż typowa' in w and 'Teneryfa' in w for w in top[0]['why']))
    def test_drop_detected(self):
        deals.ingest('ES',[off()]);deals.ingest('ES',[off(ppp=2700,total=5400)]);deals.rescore()
        x=deals.query({'cat':'drop'})['offers'];self.assertEqual(len(x),1);self.assertEqual(x[0]['dropv'],300)
    def test_filters(self):
        deals.ingest('ES',[off(),off(name='B',board='Śniadania',ppp=900,total=1800,nights=3,ret=D(33),**{'from':'WMI'})])
        self.assertEqual([x['name'] for x in deals.query({'board':'BB'})['offers']],['B'])
        self.assertEqual([x['name'] for x in deals.query({'from':'WAW'})['offers']],['B'])     # Warszawa = Chopin + Modlin + Radom
        self.assertEqual([x['name'] for x in deals.query({'cat':'u1000'})['offers']],['B'])
        self.assertEqual([x['name'] for x in deals.query({'nmin':5})['offers']],['Hotel A'])
        self.assertEqual(len(deals.query({'warm':30})['offers']),0)
    def test_dedupe_alts(self):
        deals.ingest('ES',[off(),off(dep=D(40),ret=D(47),ppp=3200,total=6400)])
        r=deals.query({'sort':'price'});self.assertEqual(r['n'],1);self.assertEqual(r['offers'][0]['more'],1)
    def test_stale_hidden_and_pruned(self):
        deals.ingest('ES',[off()],now=time.time()-deals.FRESH-10)
        self.assertEqual(deals.query({})['n'],0)
        deals.ingest('ES',[off(name='Old')],now=time.time()-deals.KEEP-10);deals.prune()
        with deals._l: self.assertEqual(deals._c.execute("SELECT COUNT(*) FROM offers WHERE name='Old'").fetchone()[0],0)
class Alerts(unittest.TestCase):
    def setUp(self):
        clean();import trips,push
        self.dev='urzadzenie-testowe-1'
        with trips._l: trips._c.execute('INSERT OR REPLACE INTO devices VALUES(?,?,?)',(self.dev,json.dumps({'endpoint':'https://x','keys':{'p256dh':'a','auth':'b'}}),time.time()));trips._c.commit()
        self.sent=[];push.set_sender(lambda sub,p:self.sent.append(p) or True)
    def tearDown(self):
        import push;push.set_sender(None)
    def test_alert_only_new_offers(self):
        deals.ingest('ES',[off()])
        i=deals.alert_add(self.dev,'Teneryfa',{'q':'Teneryfa'})
        deals._alerts_tick();self.assertEqual(self.sent,[])             # to, co juz bylo, nie jest nowe
        with deals._l: deals._c.execute('UPDATE alerts SET last=0');deals._c.commit()
        deals.ingest('ES',[off(name='Nowy',ppp=2500,total=5000)]);deals._alerts_tick()
        self.assertEqual(len(self.sent),1);self.assertIn('Nowy',self.sent[0]['body'])
        deals._alerts_tick();self.assertEqual(len(self.sent),1)          # najwyzej raz na 6 h
        deals.alert_del(self.dev,i);self.assertEqual(deals.alert_list(self.dev),[])
    def test_alert_needs_push(self):
        with self.assertRaises(ValueError): deals.alert_add('inne-urzadzenie-99','x',{})
    def test_watch_drop(self):
        deals.ingest('ES',[off()]);i=deals.query({})['offers'][0]['id']
        deals.watch_offer(self.dev,i);deals.ingest('ES',[off(ppp=2980,total=5960)]);deals._alerts_tick();self.assertEqual(self.sent,[])   # za maly spadek
        deals.ingest('ES',[off(ppp=2600,total=5200)]);deals._alerts_tick();self.assertEqual(len(self.sent),1);self.assertIn('2600',self.sent[0]['body'])
        w=deals.watched(self.dev)[0];self.assertEqual((w['first'],w['now']),(3000,2600))
class Scanner(unittest.TestCase):
    def test_plan_and_specials(self):
        P=deals.plan();self.assertTrue(P)
        S=deals.specials(dt.date(2026,12,8))
        self.assertIn('2026-12',[s[1] for s in S])
        for name,ym,w in S: self.assertEqual(f'{w[0]:%Y-%m}',ym);self.assertEqual(f'{w[1]:%Y-%m}',ym)
    def test_months(self):
        self.assertEqual(deals.months(3,dt.date(2026,12,28)),['2027-01','2027-02','2027-03'])
        self.assertEqual(deals.months(2,dt.date(2026,12,8)),['2026-12','2027-01'])
class Diy(unittest.TestCase):
    def test_pick_hotel(self):
        H=[{'name':'Tani Hostel','totalPln':500,'rating':4.6,'reviews':300,'stars':3},{'name':'Kiepski','totalPln':600,'rating':3.5,'reviews':900,'stars':3},
           {'name':'Daydream El Medano Coliving','totalPln':550,'rating':4.6,'reviews':145,'stars':3},{'name':'MEININGER Venezia Mestre','totalPln':560,'rating':4.5,'reviews':1876,'stars':3},
           {'name':'Guest House Bradas','totalPln':570,'rating':4.3,'reviews':60,'stars':3},{'name':'Bez gwiazdek','totalPln':580,'rating':4.6,'reviews':60},
           {'name':'Dobry','totalPln':900,'rating':4.2,'reviews':120,'stars':3},{'name':'Bardzo dobry','totalPln':1100,'rating':4.6,'reviews':80,'stars':4},{'name':'Malo opinii','totalPln':400,'rating':5,'reviews':3,'stars':4}]
        a,b=diy.pick_hotel(H);self.assertEqual(a['name'],'Dobry');self.assertEqual(b['name'],'Bardzo dobry')
        self.assertEqual(diy.pick_hotel([]),(None,None))
    def test_build_price(self):
        import ghotels
        old=ghotels.search;ghotels.search=lambda d,ci,co:[{'name':'Hotel X','totalPln':1200,'nightPln':240,'rating':4.4,'reviews':200,'stars':3,'breakfast':'free'}]
        try:
            f={'o':'KTW','d':'TFS','dep':D(20)+'T06:00','arr':D(20)+'T11:00','no':'FR1','p1':300,'bdep':D(25)+'T12:00','barr':D(25)+'T18:00','bno':'FR2','p2':350,'pp':650}
            x=diy.build(f,places.geo.BYID['teneryfa'])
        finally: ghotels.search=old
        self.assertEqual(x['total'],650*2+1200);self.assertEqual(x['ppp'],1250);self.assertEqual(x['nights'],5);self.assertEqual(x['board'],'Śniadania')
        self.assertTrue(x['url'].startswith('https://www.ryanair.com/'));self.assertEqual(x['extra']['flight']['total'],1300)
    def test_candidates_warm_and_zone(self):
        F=[{'d':'TFS','pp':900,'dep':D(20)+'T06:00'},{'d':'TFS','pp':700,'dep':D(21)+'T06:00'},{'d':'OSL','pp':200,'dep':D(20)+'T06:00'},{'d':'XXX','pp':50,'dep':D(20)+'T06:00'}]
        C=diy.candidates(F,zone=['eu'],warm=18,month=12)
        self.assertEqual([(d['id'],f['pp']) for f,d in C],[('teneryfa',700)])
class Flex(unittest.TestCase):
    def test_check(self):
        Q=flex.check({'dfrom':D(20),'dto':D(27),'flex':1})
        self.assertEqual((Q['a'].isoformat(),Q['b'].isoformat(),Q['r'].isoformat()),(D(19),D(21),D(28)))
        self.assertEqual((Q['nmin'],Q['nmax']),(5,9));self.assertEqual(Q['zone'],['eu','world'])
        for bad in({'dfrom':D(0),'dto':D(5)},{'dfrom':D(10),'dto':D(9)},{'dfrom':D(10),'dto':D(50)},{'dfrom':D(10),'dto':D(15),'flex':5}):
            with self.assertRaises(ValueError): flex.check(bad)
    def test_segments_split_months(self):
        Q=flex.check({'dfrom':'2027-01-30','dto':'2027-02-06','flex':2}) if dt.date.today()<dt.date(2027,1,20) else None
        if Q:
            S=flex.segments(Q);self.assertEqual([s[0] for s in S],['2027-01','2027-02'])
    def test_want(self):
        Q=flex.check({'dfrom':D(20),'dto':D(27),'flex':0,'warm':18,'from':['WAW']})
        x=flex._enrich(off(dep=D(20),ret=D(27),**{'from':'WMI'}),'ES',Q)
        self.assertTrue(flex._want(x,Q))
        self.assertFalse(flex._want(dict(x,**{'from':'KTW'}),Q))
        self.assertFalse(flex._want(dict(x,nights=3),Q))
        self.assertFalse(flex._want(dict(x,climate={'tmax':12}),Q))
if __name__=='__main__': unittest.main()
