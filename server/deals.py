"""Okazje: wlasna baza ofert biur (i wyjazdow 'lot + hotel'), historia cen, ocena i powiadomienia.

Skad oferty:
- skaner w tle: kolejno biuro x kraj x miesiac (i okna specjalne, np. swieta), kilka pierwszych stron od najtanszych;
- kazde wyszukiwanie uzytkownika w zakladce biur (pelne, swieze wyniki trafiaja tu tez);
- wyjazdy 'lot + hotel' (diy.py).

Zasady, zeby nie przeszkadzac reszcie serwera:
- jeden watek skanera, jedno zapytanie naraz, przerwa miedzy zapytaniami (w nocy krotsza);
- przerwa calkowita, gdy ktos wlasnie czegos szuka (biura, loty, hotele, porownania);
- biuro, ktore odmowi (403, captcha), ma przerwe na dobe. Niczego nie obchodzimy.
- osobny plik bazy (deals.db), wiec pamiec cen i wyjazdy uzytkownikow sa nietkniete.

Ocena okazji (wszystko liczone, nic recznie):
- porownanie z podobnymi ofertami: ten sam kierunek (albo kraj), miesiac, wyzywienie i standard; cena za noc za osobe
  wzgledem mediany grupy. Grupa musi miec co najmniej 8 ofert, inaczej bierzemy szersza.
- spadek ceny tej samej oferty (ten sam hotel, termin, dlugosc, lotnisko, wyzywienie) wzgledem najwyzszej ceny z 14 dni.
Oferta bez swiezego potwierdzenia (dawniej niz FRESH) nie jest pokazywana."""
import datetime as dt,hashlib,json,logging,os,re,sqlite3,statistics,threading,time,unicodedata,uuid
import places
log=logging.getLogger('deals')
_D=os.environ.get('GLOBTROTER_DATA',os.path.join(os.path.dirname(__file__),'..','.data'))
os.makedirs(_D,exist_ok=True)
FRESH=36*3600           # tyle oferta jest pokazywana od ostatniego potwierdzenia
KEEP=3*86400            # potem kasujemy
_l=threading.RLock()
_c=sqlite3.connect(os.path.join(_D,'deals.db'),check_same_thread=False)
_c.execute('PRAGMA journal_mode=WAL');_c.execute('PRAGMA synchronous=NORMAL')
_c.executescript('''
CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY,src TEXT,op TEXT,cc TEXT,dest TEXT,name TEXT,place TEXT,dep TEXT,ret TEXT,nights INT,
  board TEXT,bc TEXT,frm TEXT,stars REAL,rating REAL,kind TEXT,ppp INT,total INT,adults INT,url TEXT,approx INT,first REAL,seen REAL,
  score REAL DEFAULT 0,disc REAL,dropv INT,why TEXT,extra TEXT,grp TEXT);
CREATE INDEX IF NOT EXISTS o_dep ON offers(dep);
CREATE INDEX IF NOT EXISTS o_seen ON offers(seen);
CREATE INDEX IF NOT EXISTS o_score ON offers(score);
CREATE TABLE IF NOT EXISTS hist(id TEXT,t REAL,ppp INT);
CREATE INDEX IF NOT EXISTS h_id ON hist(id);
CREATE TABLE IF NOT EXISTS scan(k TEXT PRIMARY KEY,t REAL,n INT,err TEXT,fails INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS alerts(id TEXT PRIMARY KEY,device TEXT,name TEXT,q TEXT,t REAL,last REAL);
CREATE TABLE IF NOT EXISTS asent(alert TEXT,offer TEXT,t REAL,PRIMARY KEY(alert,offer));
CREATE TABLE IF NOT EXISTS owatch(device TEXT,id TEXT,ppp INT,last INT,t REAL,snap TEXT,PRIMARY KEY(device,id));
''')
_c.commit()
COLS=('id','src','op','cc','dest','name','place','dep','ret','nights','board','bc','frm','stars','rating','kind','ppp','total','adults','url','approx','first','seen','score','disc','dropv','why','extra','grp')
# ---------- Wyzywienie i identyfikator oferty ----------
def bclass(b):
    """Klasa wyzywienia: AI, FB (3 posilki), HB (2), BB (sniadania), RO (bez), ? (nieznane)."""
    t=unicodedata.normalize('NFKD',str(b or '')).encode('ascii','ignore').decode().lower()
    if not t: return '?'
    if 'all' in t or 'wszystko' in t: return 'AI'
    if 'pelne' in t or '3 posil' in t or 'full' in t: return 'FB'
    if 'obiad' in t or 'kolac' in t or '2 posil' in t or 'half' in t: return 'HB'
    if 'bez' in t or 'room only' in t or 'wlasne' in t: return 'RO'
    if 'sniad' in t or 'breakfast' in t: return 'BB'
    return '?'
BCL={'AI':'All inclusive','FB':'Pełne wyżywienie','HB':'Śniadania i obiadokolacje','BB':'Śniadania','RO':'Bez wyżywienia','?':'wyżywienie wg oferty'}
def _n(s): return re.sub(r'[^a-z0-9]+','',unicodedata.normalize('NFKD',str(s or '')).encode('ascii','ignore').decode().lower())
def oid(o):
    """Ta sama oferta w kolejnych odczytach: biuro, hotel, termin, dlugosc, lotnisko, wyzywienie."""
    k='|'.join(map(str,(o.get('src','biuro'),o.get('op'),_n(o.get('name')),str(o.get('dep'))[:10],o.get('nights'),o.get('from'),bclass(o.get('board')))))
    return hashlib.sha1(k.encode()).hexdigest()[:16]
# ---------- Zapis ofert ----------
def ingest(cc,offers,src='biuro',now=None):
    """Zapisuje oferty (z biura albo 'lot + hotel'). Zwraca liczbe zapisanych."""
    now=now or time.time();n=0;today=dt.date.today().isoformat()
    rows=[];H=[]
    with _l:
        for o in offers:
            try:
                if not o.get('url') or not o.get('dep') or str(o['dep'])[:10]<today: continue
                p=int(o['ppp'])
                if not 150<=p<=100000: continue
                i=oid(dict(o,src=src));old=_c.execute('SELECT ppp,first FROM offers WHERE id=?',(i,)).fetchone()
                dest=o.get('dest') or places.dest_for(cc,o.get('place',''),o.get('name',''))
                rows.append((i,src,o.get('op'),cc,dest,str(o.get('name') or '')[:120],str(o.get('place') or '')[:120],str(o['dep'])[:10],(str(o['ret'])[:10] if o.get('ret') else None),
                    o.get('nights'),o.get('board'),bclass(o.get('board')),o.get('from'),o.get('stars'),o.get('rating'),o.get('kind') or 'wypoczynek',p,
                    int(o.get('total') or p*int(o.get('adults') or 2)),int(o.get('adults') or 2),o['url'],1 if o.get('approx') else 0,
                    old[1] if old else now,now,json.dumps(o['extra'],ensure_ascii=False) if o.get('extra') else None))
                if not old or old[0]!=p: H.append((i,now,p))
                n+=1
            except Exception: log.exception('ingest');continue
        _c.executemany('''INSERT INTO offers(id,src,op,cc,dest,name,place,dep,ret,nights,board,bc,frm,stars,rating,kind,ppp,total,adults,url,approx,first,seen,extra)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,place=excluded.place,dest=excluded.dest,ret=excluded.ret,
            board=excluded.board,stars=excluded.stars,rating=excluded.rating,ppp=excluded.ppp,total=excluded.total,url=excluded.url,approx=excluded.approx,seen=excluded.seen,extra=excluded.extra''',rows)
        _c.executemany('INSERT INTO hist VALUES(?,?,?)',H)
        _c.commit()
    return n
def prune():
    today=dt.date.today().isoformat();old=time.time()-KEEP
    with _l:
        _c.execute('DELETE FROM offers WHERE dep<? OR seen<?',(today,old))
        import diy
        for i,n,st in _c.execute("SELECT id,name,stars FROM offers WHERE src='diy'").fetchall():
            if not diy.good_hotel({'name':n,'stars':st}): _c.execute('DELETE FROM offers WHERE id=?',(i,))
        _c.execute('DELETE FROM hist WHERE id NOT IN (SELECT id FROM offers)')
        _c.execute('DELETE FROM hist WHERE t<?',(time.time()-40*86400,))
        _c.execute('DELETE FROM owatch WHERE t<?',(time.time()-120*86400,))
        _c.execute('DELETE FROM asent WHERE t<?',(time.time()-30*86400,))
        _c.commit()
# ---------- Ocena ----------
def _groups(src,kind,dest,cc,ym,bc,st):
    """Grupy porownawcze od najwezszej. Oferta z kierunkiem porownywana tylko z tym kierunkiem (Porto to nie Madera),
    kraj tylko dla ofert bez przypisanego kierunku."""
    w=dest or 'cc:'+cc
    return ((src,kind,w,ym,bc,_sb(st)),(src,kind,w,ym,bc),(src,kind,w,ym))
def _nb(n): return 's' if n<=4 else 'w' if n<=8 else 'l'
def _sb(s):
    try: s=float(s or 0)
    except Exception: s=0
    return '5' if s>=4.75 else '4' if s>=3.75 else '3' if s>=2.75 else '-'
MON=['styczeń','luty','marzec','kwiecień','maj','czerwiec','lipiec','sierpień','wrzesień','październik','listopad','grudzień']
def _cname(cc):
    try:
        from tours import NAMES
        return NAMES.get(cc,cc)
    except Exception: return cc
def rescore(now=None):
    """Przelicza ocene wszystkich aktywnych ofert. Kilka sekund przy kilkudziesieciu tysiacach ofert."""
    now=now or time.time()
    with _l:
        R=_c.execute('SELECT id,src,cc,dest,dep,bc,stars,nights,ppp,rating,kind FROM offers WHERE seen>=?',(now-FRESH,)).fetchall()
        HM={}
        for i,mx in _c.execute('SELECT id,MAX(ppp) FROM hist WHERE t>=? GROUP BY id',(now-14*86400,)): HM[i]=mx
        HF={}
        for i,t in _c.execute('SELECT id,MAX(t) FROM hist GROUP BY id'): HF[i]=t
    G={};pn={}
    for r in R:
        i,src,cc,dest,dep,bc,st,n,p=r[:9]
        if not n or n<=0: continue
        v=p/n;pn[i]=v;ym=dep[:7];kind=('objazd' if r[10]=='objazd' else 'w')+_nb(n)
        for k in _groups(src,kind,dest,cc,ym,bc,st): G.setdefault(k,[]).append(v)
    med={k:statistics.median(v) for k,v in G.items() if len(v)>=8}
    out=[]
    for r in R:
        i,src,cc,dest,dep,bc,st,n,p,rt,kind=r
        if i not in pn: out.append((0,None,None,None,None,i));continue
        kd=('objazd' if kind=='objazd' else 'w')+_nb(n);ym=dep[:7];m=None;gl=None
        for k in _groups(src,kd,dest,cc,ym,bc,st):
            if k in med:
                m=med[k]
                place=(places.climate(dest,1) or {}).get('name') if dest else _cname(cc)
                bits=[place,MON[int(ym[5:])-1],{'s':'do 4 nocy','w':'5-8 nocy','l':'9+ nocy'}[_nb(n)]]
                if len(k)>4 and bc!='?': bits.append(BCL[bc])
                if len(k)>5 and _sb(st)!='-': bits.append(f'{_sb(st)}★')
                gl=', '.join(b for b in bits if b);break
        why=[];disc=None;score=0.0
        if m:
            disc=1-pn[i]/m
            if disc>=0.10: why.append(f'Za noc o {round(disc*100)}% taniej niż typowa oferta ({gl})')
            score+=max(-30,min(60,disc*100))*0.75
        mx=HM.get(i);dropv=None
        if mx and mx>p:
            dropv=int(mx-p);pct=dropv/mx
            if pct>=0.04 and dropv>=50:
                d=int((now-HF.get(i,now))//86400)
                why.append(f'Potaniało o {dropv} zł na osobę'+(f' ({"dziś" if d<1 else f"{d} dni temu"})'))
            score+=min(40,pct*100)*0.6
        if rt and rt>=8.5: score+=4
        if st and float(st)>=4: score+=2
        if bc=='AI': score+=1
        out.append((round(score,2),round(disc,3) if disc is not None else None,dropv,json.dumps(why,ensure_ascii=False) if why else None,gl,i))
    with _l:
        _c.executemany('UPDATE offers SET score=?,disc=?,dropv=?,why=?,grp=? WHERE id=?',out);_c.commit()
    return len(out)
# ---------- Zapytania (feed, wyszukiwanie) ----------
EXOTIC={'DO','MX','TH','KE','TZ','LK','MU','MV','CU','ID','VN','JM','SC','BR','NA','AG','BB','CR','PH','KH','AR','ZA','PE','CL','JP','CN','NP','UZ','AW','CW','MG','PF','MY','SG','LA','KR','AU','NZ','CA','US','IN','QA','BH','SA','OM'}
EUROPE_OUT={'EG','TN','MA','AE','JO','CV','IL','GE','AM','AZ','KZ'}|EXOTIC
def zone_of(cc):
    if cc in EXOTIC: return 'exotic'
    if cc in EUROPE_OUT: return 'world'
    return 'eu'
XMAS=lambda y:(dt.date(y,12,18),dt.date(y,12,31))
CATS=[('top','Najlepsze okazje'),('u1000','Poniżej 1000 zł'),('ai','All inclusive'),('lm','Last minute (do 3 tygodni)'),('xmas','Święta i Sylwester'),
      ('warm','Ciepło: od 22°C'),('short','Krótko: do 5 nocy'),('week','Tydzień'),('long','Dłużej: 9+ nocy'),('lux','5 gwiazdek'),('high','Wysoko oceniane'),
      ('exotic','Egzotyka'),('diy','Lot + hotel'),('drop','Właśnie potaniało'),('tour','Objazdówki')]
def _row(r):
    x=dict(zip(COLS,r))
    x['why']=json.loads(x['why']) if x['why'] else []
    x['extra']=json.loads(x['extra']) if x['extra'] else None
    try: m=int(x['dep'][5:7])
    except Exception: m=None
    x['climate']=places.climate(x['dest'],m) if m else None
    x['zone']=zone_of(x['cc']);x['ago']=int(time.time()-x['seen']);x['bcl']=x['bc']
    return x
def query(f,limit=60,offset=0,now=None):
    """Filtry (wszystkie opcjonalne):
    cat, cc (lista), zone (eu/world/exotic), from (lista lotnisk), dfrom/dto (wylot od/do), rmax (powrot najpozniej),
    nmin/nmax, board (lista klas AI/FB/HB/BB/RO), stars, rating, pmax (za osobe), tmax (budzet za calosc dla 2 os.),
    warm (min temp w dzien), src (biuro/diy), q (szukaj w nazwie/miejscu), sort (score/price/date/warm/rating/total)."""
    now=now or time.time();W=['seen>=?'];A=[now-FRESH];today=dt.date.today()
    def lst(k): v=f.get(k);return [x for x in (v if isinstance(v,list) else str(v).split(',')) if x] if v else []
    cat=f.get('cat') or ''
    if lst('cc'): W.append('cc IN (%s)'%','.join('?'*len(lst('cc'))));A+=lst('cc')
    if lst('from'):
        F=sorted({c for o in lst('from') for c in {'WAW':['WAW','WMI','RDO'],'OSZ':['OSZ','SZY']}.get(o,[o])});W.append('frm IN (%s)'%','.join('?'*len(F)));A+=F
    if f.get('dfrom'): W.append('dep>=?');A.append(str(f['dfrom'])[:10])
    else: W.append('dep>=?');A.append(today.isoformat())
    if f.get('dto'): W.append('dep<=?');A.append(str(f['dto'])[:10])
    if f.get('rmax'): W.append('(ret IS NULL OR ret<=?)');A.append(str(f['rmax'])[:10])
    if f.get('nmin'): W.append('nights>=?');A.append(int(f['nmin']))
    if f.get('nmax'): W.append('nights<=?');A.append(int(f['nmax']))
    if lst('board'): B=lst('board');W.append('bc IN (%s)'%','.join('?'*len(B)));A+=B
    if f.get('stars'): W.append('stars>=?');A.append(float(f['stars'])-0.25)
    if f.get('rating'): W.append('rating>=?');A.append(float(f['rating']))
    if f.get('pmax'): W.append('ppp<=?');A.append(int(f['pmax']))
    if f.get('tmax'): W.append('total<=?');A.append(int(f['tmax']))
    if f.get('src'): W.append('src=?');A.append(f['src'])
    if f.get('kind')=='w': W.append("kind!='objazd'")
    if f.get('q'): W.append('(name LIKE ? OR place LIKE ?)');A+=['%'+str(f['q'])[:40]+'%']*2
    if cat=='u1000': W.append('ppp<1000')
    elif cat=='ai': W.append("bc='AI'")
    elif cat=='lm': W.append('dep<=?');A.append((today+dt.timedelta(days=21)).isoformat())
    elif cat=='xmas':
        y=today.year if today<=dt.date(today.year,12,31) else today.year+1
        a,b=XMAS(y);W.append('dep>=? AND dep<=?');A+=[a.isoformat(),b.isoformat()]
    elif cat=='short': W.append('nights<=5')
    elif cat=='week': W.append('nights BETWEEN 6 AND 8')
    elif cat=='long': W.append('nights>=9')
    elif cat=='lux': W.append('stars>=4.75')
    elif cat=='high': W.append('rating>=8.5')
    elif cat=='diy': W.append("src='diy'")
    elif cat=='drop': W.append('dropv>=50')
    elif cat=='tour': W.append("kind='objazd'")
    elif cat=='exotic': W.append('cc IN (%s)'%','.join('?'*len(EXOTIC)));A+=sorted(EXOTIC)
    sort=f.get('sort') or ('price' if cat in('u1000',) else 'score')
    order={'score':'score DESC,ppp','price':'ppp','total':'total','date':'dep,ppp','rating':'rating DESC,ppp','drop':'dropv DESC'}.get(sort,'score DESC,ppp')
    if cat=='top': W.append('score>=15')
    sql='SELECT %s FROM offers WHERE %s ORDER BY %s'%(','.join(COLS),' AND '.join(W),order)
    with _l: R=_c.execute(sql+' LIMIT 4000',A).fetchall()
    L=[_row(r) for r in R]
    zone=f.get('zone')
    if zone: Z=set(zone.split(',')) if isinstance(zone,str) else set(zone);L=[x for x in L if x['zone'] in Z]
    warm=f.get('warm') or (22 if cat=='warm' else None)
    if warm: L=[x for x in L if x['climate'] and x['climate']['tmax']>=int(warm)]
    if sort=='warm': L.sort(key=lambda x:(-(x['climate'] or {}).get('tmax',-99),x['ppp']))
    if f.get('dedupe','1')!='0': L=_dedupe(L)
    return {'n':len(L),'offers':L[offset:offset+limit]}
def _dedupe(L):
    """Ten sam hotel w kilku terminach/biurach: zostaje najlepsza pozycja, reszta jako 'inne terminy'."""
    seen={};out=[]
    for x in L:
        k=(x['src'],_n(x['name']),x['dest'] or x['cc'])
        if k in seen:
            y=seen[k];y['more']=y.get('more',0)+1
            if len(y.setdefault('alts',[]))<6: y['alts'].append({k2:x[k2] for k2 in('id','op','dep','ret','nights','ppp','total','frm','board','url','approx')})
            continue
        seen[k]=x;out.append(x)
    return out
_cm={}
def cats(now=None):
    """Liczby ofert w kategoriach (do kafelkow). Pamietane 5 minut."""
    if _cm.get('t',0)>time.time()-300: return _cm['v']
    out=[]
    for k,l in CATS:
        try: out.append({'id':k,'name':l,'n':query({'cat':k},limit=0)['n']})
        except Exception: out.append({'id':k,'name':l,'n':0})
    _cm.update(t=time.time(),v=out)
    return out
def offer(i):
    with _l: r=_c.execute('SELECT %s FROM offers WHERE id=?'%','.join(COLS),(i,)).fetchone()
    if not r: return None
    x=_row(r)
    with _l: x['hist']=[[round(t),p] for t,p in _c.execute('SELECT t,ppp FROM hist WHERE id=? ORDER BY t',(i,))]
    return x
def stats():
    now=time.time()
    with _l:
        a=_c.execute('SELECT COUNT(*),COUNT(DISTINCT op) FROM offers WHERE seen>=?',(now-FRESH,)).fetchone()
        s=_c.execute('SELECT COUNT(*),MAX(t) FROM scan').fetchone()
        e=_c.execute("SELECT k,err FROM scan WHERE err IS NOT NULL AND t>=?",(now-86400,)).fetchall()
    return {'offers':a[0],'ops':a[1],'scanned':s[0],'lastScan':int(now-(s[1] or now)),'errors':len(e),'busy':_state.get('busy',False),'now':_state.get('now')}
# ---------- Skaner w tle ----------
_state={}
_boost=[];_bl=threading.Lock()
def boost(keys):
    """Zadania na poczatek kolejki (np. z wyszukiwania elastycznego). keys: (op,cc,ym,w)."""
    with _bl:
        for k in keys:
            if k not in _boost: _boost.append(k)
        del _boost[200:]
def busy():
    """Czy ktos wlasnie czegos szuka. Wtedy skaner czeka."""
    try:
        import search,hotels,domestic,tours
        from tours import compare
        if any(v.get('state')=='running' for v in list(search.JOBS.values())): return True
        if any(v.get('state')=='running' for v in list(tours.JOBS.values())): return True
        if any(v.get('state')=='running' for v in list(hotels.HJOBS.values())): return True
        if any(v.get('state')=='running' for v in list(domestic.JOBS.values())): return True
        if any(v.get('state')=='run' for v in list(compare.JOBS.values())): return True
        import flex,fares
        if any(v.get('state')=='running' for v in list(flex.JOBS.values())): return True
        if any(v.get('state')=='running' for v in list(fares.JOBS.values())): return True
    except Exception: pass
    return False
def months(n=6,today=None):
    today=today or dt.date.today();y,m=today.year,today.month;out=[]
    if today.day>24: m+=1
    for i in range(n):
        mm=m+i;yy=y+(mm-1)//12;mm=(mm-1)%12+1;out.append(f'{yy}-{mm:02d}')
    return out
WIN_OPS={'itaka','exim','pluswakacje','oskar','kompastour','nomade','dertour','toptouristik','matimpex','bestreisen','onholidays'}
def specials(today=None):
    """Okna specjalne (tylko biura, ktore umieja zawezic daty): swieta i Sylwester, majowka."""
    today=today or dt.date.today();out=[]
    for y in (today.year,today.year+1):
        for name,a,b,r in (('xmas',dt.date(y,12,18),dt.date(y,12,31),dt.date(y+1,1,6)),('maj',dt.date(y,4,24),dt.date(y,5,3),dt.date(y,5,12))):
            if b<today or (a-today).days>150: continue
            a=max(a,today+dt.timedelta(days=1))
            from tours import win
            m=a.replace(day=1)
            while m<=b:                       # okno dzielone na miesiace (adaptery pytaja o jeden miesiac)
                ym=f'{m:%Y-%m}';w=win.make(ym,a.isoformat(),b.isoformat(),r.isoformat())
                if w: out.append((name,ym,w))
                m=(m+dt.timedelta(days=32)).replace(day=1)
    return out
def plan(now=None,today=None):
    """Lista zadan (op,cc,ym,w,interwal_s) do skanu."""
    import tours
    now=now or time.time();M=months(today=today);J=[]
    for op,m in tours._load().items():
        for cc in sorted(getattr(m,'COUNTRIES',{})):
            for i,ym in enumerate(M):
                J.append((op,cc,ym,None,12*3600 if i<2 else 24*3600 if i<4 else 48*3600))
            if op in WIN_OPS:
                for name,ym,w in specials(today):
                    J.append((op,cc,ym,w,12*3600))
    return J
def skey(op,cc,ym,w):
    from tours import win
    return f'{op}|{cc}|{ym}|{win.tag(w)}'
PAGES=int(os.environ.get('DEALS_PAGES','3'))
def run_one(op,cc,ym,w=None,pages=None,now=None):
    """Jedno zadanie skanu. Zwraca liczbe ofert albo rzuca wyjatek zrodla."""
    import tours
    v,_=tours.fetch(op,cc,ym,None,w,pages=pages or PAGES)
    L=[dict(x,op=op,approx=getattr(tours._load()[op],'APPROX',False) or x.get('approx')) for x in v.get('offers',[])]
    return ingest(cc,L,now=now)
def due(now=None):
    """Zadania do zrobienia, najpierw najbardziej spoznione."""
    now=now or time.time()
    with _l: S={k:(t,f) for k,t,f in _c.execute('SELECT k,t,fails FROM scan')}
    out=[]
    for op,cc,ym,w,iv in plan(now):
        k=skey(op,cc,ym,w);t,f=S.get(k,(0,0))
        if _blocked.get(op,0)>now: continue
        wait=iv*(1+min(f or 0,4))      # po bledach rzadziej
        late=(now-t)/wait
        if late>=1: out.append((late,op,cc,ym,w))
    out.sort(key=lambda x:-x[0])
    return [x[1:] for x in out]
_blocked={}
def _mark(op,cc,ym,w,n,err):
    k=skey(op,cc,ym,w)
    with _l:
        if err: _c.execute('INSERT INTO scan(k,t,n,err,fails) VALUES(?,?,?,?,1) ON CONFLICT(k) DO UPDATE SET t=excluded.t,err=excluded.err,fails=fails+1',(k,time.time(),0,err[:200]))
        else: _c.execute('INSERT INTO scan(k,t,n,err,fails) VALUES(?,?,?,NULL,0) ON CONFLICT(k) DO UPDATE SET t=excluded.t,n=excluded.n,err=NULL,fails=0',(k,time.time(),n))
        _c.commit()
def gap():
    h=dt.datetime.now().hour
    return float(os.environ.get('DEALS_GAP_NIGHT','3')) if 1<=h<6 else float(os.environ.get('DEALS_GAP','12'))
def step():
    """Jedno zadanie (z kolejki pilnej albo zaplanowanej). Zwraca True, gdy cos zrobil."""
    from tours import http
    job=None
    with _bl:
        if _boost: job=_boost.pop(0)
    if not job:
        d=due()
        if not d: return False
        # Biura na zmiane: nie pytamy jednej strony wiele razy z rzedu
        job=next((x for x in d[:80] if x[0]!=_state.get('lastop')),d[0])
    _state['lastop']=job[0]
    op,cc,ym,w=job[:4];_state['now']=f'{op} {cc} {ym}'
    try: n=run_one(op,cc,ym,w);_mark(op,cc,ym,w,n,None)
    except http.Blocked as e: _blocked[op]=time.time()+86400;_mark(op,cc,ym,w,0,'blokada: '+str(e));log.warning('skaner %s zablokowany',op)
    except Exception as e:
        msg=str(e)
        if '404' in msg: _mark(op,cc,ym,w,0,None)          # biuro nie sprzedaje tego miesiaca/kraju: to nie blad
        else: _mark(op,cc,ym,w,0,msg);log.info('skaner %s %s %s: %s',op,cc,ym,msg[:120])
    finally: _state['now']=None
    return True
def loop():
    last_score=0;last_prune=0;last_diy=0
    time.sleep(60)                       # serwer najpierw wstaje i obsluguje uzytkownikow
    while True:
        try:
            if busy(): _state['busy']=True;time.sleep(20);continue
            _state['busy']=False
            did=step()
            now=time.time()
            if now-last_score>900: rescore();last_score=now;_alerts_tick()
            if now-last_prune>6*3600: prune();last_prune=now
            if now-last_diy>3600:
                last_diy=now
                try:
                    import diy;diy.background()
                except Exception: log.exception('diy')
            time.sleep(gap() if did else 120)
        except Exception: log.exception('skaner');time.sleep(60)
def start():
    if os.environ.get('DEALS_OFF')=='1': return
    threading.Thread(target=loop,daemon=True,name='deals').start()
# ---------- Obserwowane oferty i alerty ----------
def _device_ok(device):
    import trips
    with trips._l: return bool(trips._c.execute('SELECT 1 FROM devices WHERE id=?',(device,)).fetchone())
def watch_offer(device,i):
    if not isinstance(device,str) or not 10<=len(device)<=64: raise ValueError('Zły identyfikator urządzenia')
    x=offer(i)
    if not x: raise ValueError('Ta oferta zniknęła z listy. Odśwież wyniki.')
    with _l:
        if _c.execute('SELECT COUNT(*) FROM owatch WHERE device=?',(device,)).fetchone()[0]>=40: raise ValueError('Możesz obserwować najwyżej 40 ofert')
        snap={k:x[k] for k in('name','place','dep','ret','nights','board','op','src','frm','url','cc','stars')}
        _c.execute('INSERT OR REPLACE INTO owatch VALUES(?,?,?,?,?,?)',(device,i,x['ppp'],x['ppp'],time.time(),json.dumps(snap,ensure_ascii=False)));_c.commit()
    return {'ok':True,'push':_device_ok(device)}
def unwatch_offer(device,i):
    with _l: _c.execute('DELETE FROM owatch WHERE device=? AND id=?',(device,i));_c.commit()
def watched(device):
    out=[]
    with _l: R=_c.execute('SELECT id,ppp,last,t,snap FROM owatch WHERE device=? ORDER BY t DESC',(device,)).fetchall()
    for i,p0,last,t,snap in R:
        x=offer(i);s=json.loads(snap)
        out.append({'id':i,'first':p0,'now':x['ppp'] if x and x['seen']>=time.time()-FRESH else None,'seen':int(time.time()-x['seen']) if x else None,'hist':x['hist'] if x else [],**s,'offer':x})
    return out
def alert_add(device,name,q):
    if not isinstance(device,str) or not 10<=len(device)<=64: raise ValueError('Zły identyfikator urządzenia')
    if not _device_ok(device): raise ValueError('Włącz najpierw powiadomienia w Profilu')
    q={k:v for k,v in (q or {}).items() if k in('cat','cc','zone','from','dfrom','dto','rmax','nmin','nmax','board','stars','rating','pmax','tmax','warm','src','kind','q')}
    with _l:
        if _c.execute('SELECT COUNT(*) FROM alerts WHERE device=?',(device,)).fetchone()[0]>=15: raise ValueError('Możesz mieć najwyżej 15 alertów')
        i=uuid.uuid4().hex[:12];_c.execute('INSERT INTO alerts VALUES(?,?,?,?,?,?)',(i,device,str(name or 'Alert')[:60],json.dumps(q,ensure_ascii=False),time.time(),time.time()))
        # Oferty, ktore juz pasuja, nie sa 'nowe': nie wysylamy o nich powiadomien.
        for x in query(dict(q,dedupe='0'),limit=500)['offers']: _c.execute('INSERT OR IGNORE INTO asent VALUES(?,?,?)',(i,x['id'],time.time()))
        _c.commit()
    return i
def alert_list(device):
    with _l: R=_c.execute('SELECT id,name,q,t FROM alerts WHERE device=? ORDER BY t DESC',(device,)).fetchall()
    return [{'id':i,'name':n,'q':json.loads(q),'n':query(json.loads(q),limit=0)['n']} for i,n,q,t in R]
def alert_del(device,i):
    with _l:
        _c.execute('DELETE FROM alerts WHERE id=? AND device=?',(i,device));_c.execute('DELETE FROM asent WHERE alert=?',(i,));_c.commit()
def _deliver(device,payload):
    import push,trips
    with trips._l: r=trips._c.execute('SELECT sub FROM devices WHERE id=?',(device,)).fetchone()
    return bool(r) and push._deliver(device,json.loads(r[0]),payload)
def _alerts_tick():
    """Nowe oferty pasujace do alertow i spadki cen obserwowanych ofert. Najwyzej jedno powiadomienie na alert na 6 h."""
    now=time.time()
    try:
        with _l: A=_c.execute('SELECT id,device,name,q,last FROM alerts').fetchall()
        for i,dev,name,q,last in A:
            if now-(last or 0)<6*3600: continue
            L=query(dict(json.loads(q),sort='price',dedupe='0'),limit=300)['offers']
            with _l: S={r[0] for r in _c.execute('SELECT offer FROM asent WHERE alert=?',(i,))}
            new=[x for x in L if x['id'] not in S]
            if not new: continue
            b=min(new,key=lambda x:x['ppp'])
            body=f"{len(new)} {'nowa oferta' if len(new)==1 else 'nowe oferty'}. Najtaniej: {b['name']}, {b['place'].split(',')[-1].strip()}, {b['dep'][8:10]}.{b['dep'][5:7]}, {b['ppp']} zł/os."
            if _deliver(dev,{'title':f'Alert: {name}','body':body,'url':'./#okazje','tag':'alert'+i}):
                with _l:
                    _c.executemany('INSERT OR IGNORE INTO asent VALUES(?,?,?)',[(i,x['id'],now) for x in new]);_c.execute('UPDATE alerts SET last=? WHERE id=?',(now,i));_c.commit()
        with _l: W=_c.execute('SELECT device,id,last,snap FROM owatch').fetchall()
        for dev,i,last,snap in W:
            x=offer(i)
            if not x or x['seen']<now-FRESH: continue
            p=x['ppp']
            if p<=last*.95 and last-p>=30:
                s=json.loads(snap)
                if _deliver(dev,{'title':f"Taniej: {s['name']}",'body':f"{p} zł/os. zamiast {last} zł. Wylot {s['dep'][8:10]}.{s['dep'][5:7]}, {s['nights']} nocy.",'url':'./#okazje','tag':'ow'+i}):
                    with _l: _c.execute('UPDATE owatch SET last=? WHERE device=? AND id=?',(p,dev,i));_c.commit()
            elif p>last:
                with _l: _c.execute('UPDATE owatch SET last=? WHERE device=? AND id=?',(p,dev,i));_c.commit()
    except Exception: log.exception('alerty')
