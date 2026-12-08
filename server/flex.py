"""Wyszukiwanie elastyczne: 'gdzies cieplo, okolo 22-29 grudnia, 2 osoby, jak najtaniej'.

Laczy dwa zrodla, a wyniki naplywaja na biezaco:
1. Biura podrozy: kazde biuro x kazdy kraj, ktory pasuje (strefa, klimat), z oknem dat i liczba nocy (tam, gdzie
   strona biura pozwala je zawezic; pozostale filtrujemy po dacie wylotu).
2. Lot + hotel: Ryanair z wybranych polskich lotnisk + hotel na te noce (diy.py).
Kazda oferta dostaje klimat kierunku (temperatura w dzien i morze w miesiacu wylotu), jesli umiemy go przypisac.
Wyniki trafiaja tez do bazy okazji (deals.py), wiec zakladka Okazje sie uczy."""
import datetime as dt,logging,threading,time,uuid
import deals,diy,geo,places
log=logging.getLogger('flex')
JOBS={};_l=threading.Lock()
PAGES=6
SAME={'WAW':{'WAW','WMI','RDO'},'OSZ':{'OSZ','SZY'}}
def _date(s,what):
    try: return dt.date.fromisoformat(str(s)[:10])
    except Exception: raise ValueError(f'Zła data: {what}')
def check(q):
    a=_date(q.get('dfrom'),'początek');b=_date(q.get('dto'),'koniec');fl=int(q.get('flex') or 0)
    today=dt.date.today()
    if not 0<=fl<=3: raise ValueError('Elastyczność dat to 0-3 dni')
    if b<=a: raise ValueError('Koniec musi być po początku')
    if a-dt.timedelta(fl)<=today: raise ValueError('Wybierz wyjazd najwcześniej jutro')
    if (a-today).days>540: raise ValueError('Biura sprzedają wyjazdy najwyżej półtora roku do przodu')
    if (b-a).days>30: raise ValueError('Najdłużej 30 nocy')
    n0=(b-a).days
    nmin=int(q.get('nmin') or max(1,n0-2*fl));nmax=int(q.get('nmax') or n0+2*fl)
    if not 1<=nmin<=nmax<=30: raise ValueError('Zła liczba nocy')
    A=int(q.get('adults') or 2)
    if not 1<=A<=4: raise ValueError('Od 1 do 4 dorosłych')
    zone=[z for z in (q.get('zone') or ['eu','world']) if z in('eu','world','exotic')] or ['eu','world']
    warm=q.get('warm');warm=int(warm) if warm not in(None,'',0,'0') else None
    src=[s for s in (q.get('src') or ['biuro','diy']) if s in('biuro','diy')] or ['biuro']
    import tours
    fr=[o for o in (q.get('from') or []) if o in tours.ORIGINS]
    return {'a':a-dt.timedelta(fl),'b':a+dt.timedelta(fl),'r':b+dt.timedelta(fl),'nmin':nmin,'nmax':nmax,'adults':A,'zone':zone,'warm':warm,'src':src,'from':fr}
def countries(Q):
    """Kraje z oferta biur, w strefie i (gdy podano temperature) z co najmniej jednym cieplym kierunkiem."""
    import tours
    m=Q['a'].month;out=[]
    for cc,_ in tours.meta()['countries']:
        if cc=='PL' or deals.zone_of(cc) not in Q['zone']: continue
        if Q['warm']:
            T=[(places.climate(d['id'],m) or {}).get('tmax') for d in geo.DESTS if d['cc']==cc]
            T=[t for t in T if t is not None]
            if not T or max(T)<Q['warm']: continue
        out.append(cc)
    return out
def segments(Q):
    """Okno dat podzielone na miesiace: [(ym, w)]."""
    from tours import win
    out=[];d=Q['a'].replace(day=1)
    while d<=Q['b']:
        ym=f'{d:%Y-%m}';w=win.make(ym,Q['a'].isoformat(),Q['b'].isoformat(),Q['r'].isoformat(),Q['nmin'],Q['nmax'])
        if w: out.append((ym,w))
        d=(d+dt.timedelta(days=32)).replace(day=1)
    return out
def _enrich(x,cc,Q):
    x['cc']=cc
    if not x.get('dest'): x['dest']=places.dest_for(cc,x.get('place',''),x.get('name',''))
    x['climate']=places.climate(x['dest'],int(x['dep'][5:7])) if x.get('dest') else None
    x['zone']=deals.zone_of(cc);x['bcl']=deals.bclass(x.get('board'))
    x['id']=deals.oid(dict(x,src=x.get('src','biuro')))
    return x
def _want(x,Q):
    if Q['warm'] and (not x.get('climate') or x['climate']['tmax']<Q['warm']): return False
    if not x.get('nights') or not Q['nmin']<=x['nights']<=Q['nmax']: return False
    if Q['from']:
        ok=set().union(*(SAME.get(o,{o}) for o in Q['from']))
        if x.get('from') not in ok: return False
    try:
        d=dt.date.fromisoformat(x['dep'][:10])
        if not Q['a']<=d<=Q['b']: return False
        if x.get('ret') and dt.date.fromisoformat(x['ret'][:10])>Q['r']: return False
    except Exception: return False
    return True
def _add(job,L):
    with job['lock']: job['offers'].extend(L)
def _tours(job,Q):
    import tours
    from tours import http
    C=countries(Q);S=segments(Q);M=tours._load()
    tasks=[(op,cc,ym,w) for op,m in M.items() for cc in C if cc in getattr(m,'COUNTRIES',{}) for ym,w in S]
    job['total']+=len(tasks);job['countries']=C
    by={}
    for t in tasks: by.setdefault(t[0],[]).append(t)
    def worker(op,L):
        m=M[op]
        for _,cc,ym,w in L:
            if job.get('stop'): return
            try:
                v,age=tours.fetch(op,cc,ym,None,w,pages=PAGES)
                R=[_enrich(dict(x,op=op,src='biuro',approx=getattr(m,'APPROX',False) or x.get('approx')),cc,Q) for x in v.get('offers',[])]
                try: deals.ingest(cc,[dict(x) for x in R])
                except Exception: log.exception('flex ingest')
                _add(job,[x for x in R if _want(x,Q)])
            except http.Blocked: job['ops'][op]='blokada'
            except Exception as e:
                if '404' not in str(e): job['errs']+=1;log.info('flex %s %s %s: %s',op,cc,ym,str(e)[:100])
            finally: job['done']+=1
    T=[threading.Thread(target=worker,args=(op,L),daemon=True) for op,L in by.items()]
    for t in T: t.start()
    for t in T: t.join(1500)
def _diy(job,Q):
    import ghotels
    O=Q['from'] or diy.PL
    O=sorted({x for o in O for x in (['WMI','WAW','RDO'] if o=='WAW' else ['SZY'] if o=='OSZ' else [o])})
    job['total']+=len(O);F=[]
    for o in O:
        if job.get('stop'): return
        try: F+=diy.fares(o,Q['a'].isoformat(),Q['b'].isoformat(),(Q['a']+dt.timedelta(Q['nmin'])).isoformat(),Q['r'].isoformat(),Q['nmin'],Q['nmax'])[0]
        except Exception as e: job['notes'].append(f'Ryanair z {o} nie odpowiedział.');log.info('flex fr %s %s',o,str(e)[:100])
        finally: job['done']+=1
    C=diy.candidates(F,zone=Q['zone'],warm=Q['warm'],month=Q['a'].month,limit=14)
    job['total']+=len(C)
    for f,d in C:
        if job.get('stop'): return
        try:
            x=diy.build(f,d,Q['adults'])
            if x:
                x=_enrich(x,d['cc'],Q)
                try: deals.ingest(d['cc'],[dict(x)],src='diy')
                except Exception: log.exception('flex diy ingest')
                if _want(x,Q): _add(job,[x])
            elif ghotels._blocked[0]>time.time(): job['notes'].append('Google Hotels chwilowo nie odpowiada: część wyjazdów lot + hotel pominięta.');break
        except Exception: log.exception('flex diy')
        finally: job['done']+=1
def _run(job,Q):
    try:
        T=[]
        if 'biuro' in Q['src']: T.append(threading.Thread(target=_tours,args=(job,Q),daemon=True))
        if 'diy' in Q['src']: T.append(threading.Thread(target=_diy,args=(job,Q),daemon=True))
        for t in T: t.start()
        for t in T: t.join(1800)
    except Exception: log.exception('flex')
    finally: job['state']='done';job['t1']=time.time()
def start(q):
    Q=check(q);sig=repr(sorted((k,str(v)) for k,v in Q.items()))
    with _l:
        for k in [k for k,v in JOBS.items() if time.time()-v['t']>3*3600]: del JOBS[k]
        for v in JOBS.values():
            if v['sig']==sig and (v['state']=='running' or time.time()-v['t']<1800): return v['id']
        if sum(1 for v in JOBS.values() if v['state']=='running')>=2: raise ValueError('Serwer przeszukuje już dwa takie zapytania. Spróbuj za kilka minut.')
        j={'id':uuid.uuid4().hex[:12],'sig':sig,'state':'running','t':time.time(),'offers':[],'lock':threading.Lock(),'done':0,'total':0,'errs':0,'notes':[],'ops':{},
           'q':{k:(v.isoformat() if isinstance(v,dt.date) else v) for k,v in Q.items()}}
        JOBS[j['id']]=j
    threading.Thread(target=_run,args=(j,Q),daemon=True).start()
    return j['id']
def status(i,since=0):
    j=JOBS.get(i)
    if not j: raise KeyError('id')
    with j['lock']: L=j['offers'][since:]
    return {'id':i,'state':j['state'],'done':j['done'],'total':j['total'],'offers':L,'n':since+len(L),'notes':sorted(set(j['notes'])),'q':j['q'],
            'countries':j.get('countries',[]),'blocked':[k for k,v in j['ops'].items()]}
