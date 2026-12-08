"""Kalendarz lotow (jak w Skyscannerze): skad (lotnisko, kilka, cala Polska) -> dokad (lotnisko, miasto, region, caly kraj),
miesiac, najnizsza cena na kazdy dzien osobno dla wylotu i powrotu, z lotniskami i zrodlem.

Zrodla:
- Google Flights (wszystkie linie): kalendarz cen w jedna strone dla jednej pary lotnisk (wiele lotnisk naraz Google
  w kalendarzu nie obsluguje - sprawdzone 2026-12-08). Dlatego najpierw ustalamy, ktore pary w ogole lataja:
  jedno wyszukiwanie dnia dla wielu lotnisk naraz (do 7x7) + trasy Ryanaira. Kalendarz liczymy tylko dla tych par.
- Ryanair: ceny na kazdy dzien miesiaca (jedno zapytanie na pare i kierunek), tanio i szybko.
Ceny w kalendarzu sa 'od' za 1 osobe. Konkretne loty i cene dla wszystkich potwierdza check()."""
import datetime as dt,json,logging,threading,time,uuid
import flights,geo,links,ryanair,store
log=logging.getLogger('fares')
JOBS={};_l=threading.Lock()
MAXPAIRS=14
_C=geo.load('countries.json',{})
REGIONS={'kanary':('Wyspy Kanaryjskie',['TFS','TFN','LPA','ACE','FUE','SPC']),'baleary':('Baleary',['PMI','IBZ','MAH']),
 'madera':('Madera',['FNC']),'azory':('Azory',['PDL','TER']),'sycylia':('Sycylia',['CTA','PMO','TPS','CIY']),'sardynia':('Sardynia',['CAG','OLB','AHO']),
 'kreta':('Kreta',['HER','CHQ']),'riwiera-turecka':('Riwiera Turecka (Antalya)',['AYT','GZP']),'riwiera-egejska':('Riwiera Egejska',['BJV','DLM','ADB']),
 'egipt-kurorty':('Egipt: kurorty nad Morzem Czerwonym',['HRG','SSH','RMF']),'algarve':('Algarve',['FAO']),'costa-del-sol':('Costa del Sol',['AGP']),
 'cypr':('Cypr',['LCA','PFO']),'malta':('Malta',['MLA'])}
def places():
    """Lista do wyszukiwarki 'dokad'."""
    A=geo.AIRPORTS;cc={}
    for a in A.values(): cc.setdefault(a['cc'],[]).append(a['iata'])
    return {'countries':sorted([[c,(_C.get(c) or {}).get('name',c),len(v)] for c,v in cc.items() if c!='PL'],key=lambda x:x[1]),
            'regions':[[k,n,[a for a in L if a in A]] for k,(n,L) in REGIONS.items()],
            'dests':[[d['id'],d['name'].split(' (')[0],[a for a in d.get('air') or [] if a in A]] for d in geo.DESTS if d['cc']!='PL' and d.get('air')],
            'airports':[[a['iata'],a.get('city') or '',a['name'],a['cc']] for a in sorted(A.values(),key=lambda a:a['iata'])],
            'pl':[[a['iata'],a.get('city') or a['name']] for a in sorted(A.values(),key=lambda a:a.get('city') or '') if a['cc']=='PL']}
def expand_to(t):
    """{'type','id'} -> (nazwa, lista lotnisk)."""
    A=geo.AIRPORTS;k=(t or {}).get('type');i=str((t or {}).get('id') or '')
    if k=='air' and i in A: return f"{A[i].get('city') or A[i]['name']} ({i})",[i]
    if k=='region' and i in REGIONS: n,L=REGIONS[i];return n,[a for a in L if a in A]
    if k=='dest' and i in geo.BYID:
        d=geo.BYID[i];return d['name'].split(' (')[0],[a for a in d.get('air') or [] if a in A]
    if k=='cc':
        L=[a for a in A.values() if a['cc']==i.upper()]
        big=[a['iata'] for a in L if a.get('large')] or [a['iata'] for a in L]
        return (_C.get(i.upper()) or {}).get('name',i),big
    raise ValueError('Wybierz, dokąd lecisz')
def expand_from(F):
    A=geo.AIRPORTS;pl=[a for a in A if A[a]['cc']=='PL']
    if not F or 'PL' in F: return pl
    F=list(F)+(['WMI','RDO'] if 'WAW' in F else [])      # Warszawa = Chopin + Modlin + Radom
    L=sorted({a for a in F if a in pl})
    if not L: raise ValueError('Wybierz lotnisko wylotu')
    return L
def _month(ym):
    import calendar
    y,m=int(ym[:4]),int(ym[5:7]);a=max(dt.date(y,m,1),dt.date.today()+dt.timedelta(days=1));e=dt.date(y,m,calendar.monthrange(y,m)[1])
    if e<a: raise ValueError('Ten miesiąc już minął')
    if (e-dt.date.today()).days>330: raise ValueError('Linie sprzedają bilety najwyżej na 11 miesięcy do przodu')
    return a,e
def _chunks(L,n=7): return [L[i:i+n] for i in range(0,len(L),n)]
def discover(O,D,day,stops=None):
    """Pary (skad,dokad) z lotami danego dnia i najnizsza cena, z Google (wiele lotnisk naraz) i z tras Ryanaira."""
    P={}
    for o in O:
        R=ryanair.routes(o)
        for d in D:
            if d in R: P[(o,d)]=min(P.get((o,d),9e9),1e6)   # cena nieznana: kolejnosc ustali kalendarz
    err=0
    # Kazde lotnisko wylotu osobno: przy wielu naraz Google pokazuje glownie najtansza pare i gubi pozostale
    for oc in _chunks(O,1 if len(O)<=15 else 3):
        for dc in _chunks(D):
            try: r,_=flights.oneway(oc,dc,day,1,0,stops)
            except flights.Unavailable: err+=1;continue
            for f in r:
                k=(f['legs'][0]['from'],f['legs'][-1]['to'])
                if k[0] in O and k[1] in D: P[k]=min(P.get(k,9e9),f['price'])
    return P,err
def _merge(dst,src,o,d,tag):
    for day,p in src.items():
        if p and p>0: dst.setdefault(day,[]).append([o,d,int(round(p)),tag])
def run(job,O,D,ym,stops):
    try:
        a,e=_month(ym);eb=e+dt.timedelta(days=21)        # powroty tez na poczatku nastepnego miesiaca
        job['label']='Sprawdzam, skąd i dokąd są loty'
        P={}
        days=sorted({min(e,a+dt.timedelta(days=k)) for k in ((3,12) if len(O)*len(D)<=14 else (7,))})
        for day in days:
            p,err=discover(O,D,day.isoformat(),stops)
            for k,v in p.items(): P[k]=min(P.get(k,9e9),v)
        if not P: job['state']='done';job['empty']=True;return
        pairs=sorted(P.items(),key=lambda x:x[1])[:MAXPAIRS]
        job['pairs']=[[o,d] for (o,d),_ in pairs];job['total']=len(pairs)*2;job['label']='Liczę ceny na każdy dzień'
        for (o,d),_ in pairs:
            if job.get('stop'): return
            out={};back={}
            if d in ryanair.routes(o) and stops in(None,0):
                try:
                    for ym2 in sorted({a.strftime('%Y-%m'),e.strftime('%Y-%m')}):
                        out.update({k:v['price'] for k,v in ryanair.month(o,d,ym2).items() if a.isoformat()<=k<=e.isoformat()})
                    for ym2 in sorted({a.strftime('%Y-%m'),eb.strftime('%Y-%m')}):
                        back.update({k:v['price'] for k,v in ryanair.month(d,o,ym2).items() if a.isoformat()<=k<=eb.isoformat()})
                except ryanair.Down: pass
            with job['lock']: _merge(job['out'],out,o,d,'FR');_merge(job['back'],back,d,o,'FR')
            try: g,_=flights.oneway_calendar([o],[d],a.isoformat(),e.isoformat(),1,0,stops)
            except flights.Unavailable: g={};job['gdown']=True
            with job['lock']: _merge(job['out'],g,o,d,'G')
            job['done']+=1
            try: g,_=flights.oneway_calendar([d],[o],a.isoformat(),eb.isoformat(),1,0,stops)
            except flights.Unavailable: g={};job['gdown']=True
            with job['lock']: _merge(job['back'],g,d,o,'G')
            job['done']+=1
    except ValueError as e: job['error']=str(e)
    except Exception: log.exception('fares');job['error']='Nie udało się pobrać cen. Spróbuj za chwilę.'
    finally: job['state']='done'
def start(q):
    O=expand_from(q.get('from'));name,D=expand_to(q.get('to'));ym=str(q.get('ym',''))[:7];_month(ym)
    if not D: raise ValueError('W tym miejscu nie znam lotniska')
    D=[d for d in D if d not in O][:21];stops=0 if q.get('direct') else None
    sig=(tuple(sorted(O)),tuple(sorted(D)),ym,stops)
    with _l:
        for k in [k for k,v in JOBS.items() if time.time()-v['t']>3*3600]: del JOBS[k]
        for v in JOBS.values():
            if v['sig']==sig and (v['state']=='running' or time.time()-v['t']<1800): return v['id']
        if sum(1 for v in JOBS.values() if v['state']=='running')>=3: raise ValueError('Serwer liczy już kilka kalendarzy. Spróbuj za minutę.')
        j={'id':uuid.uuid4().hex[:12],'sig':sig,'state':'running','t':time.time(),'lock':threading.Lock(),'out':{},'back':{},'done':0,'total':0,
           'label':'Start','pairs':[],'name':name,'from':O,'to':D,'ym':ym}
        JOBS[j['id']]=j
    threading.Thread(target=run,args=(j,O,D,ym,stops),daemon=True).start()
    return j['id']
def status(i):
    j=JOBS.get(i)
    if not j: raise KeyError('id')
    with j['lock']: out={k:sorted(v,key=lambda x:x[2]) for k,v in j['out'].items()};back={k:sorted(v,key=lambda x:x[2]) for k,v in j['back'].items()}
    return {k:j.get(k) for k in('id','state','done','total','label','pairs','name','from','to','ym','error','empty','gdown')}|{'out':out,'back':back}
def check(b):
    """Konkretne loty na wybrane daty (cena dla wszystkich osob) i linki do zakupu."""
    o,d,dep,ret=b['o'],b['d'],str(b['dep'])[:10],str(b['ret'])[:10];A=max(1,min(9,int(b.get('adults') or 1)))
    for x in (o,d):
        if x not in geo.AIRPORTS: raise ValueError('Nieznane lotnisko')
    if dt.date.fromisoformat(ret)<=dt.date.fromisoformat(dep): raise ValueError('Powrót musi być po wylocie')
    stops=0 if b.get('direct') else None;src='Google Flights'
    try:
        r,age=flights.roundtrip(o,d,dep,ret,A,0,5,stops)
        if not r: r=flights.separate(o,d,dep,ret,A,0,stops);age=0
    except flights.Unavailable: r=[];age=0
    if not r: r=ryanair.trip(o,d,dep,ret,A);src='Ryanair';age=0
    carrier=None
    if r:
        L=r[0]['out']['legs']+r[0]['back']['legs'];cs={l['airline'] for l in L}
        carrier=cs.pop() if len(cs)==1 else None
    return {'flights':[{'total':round(x['total']),'out':x['out'],'back':x['back'],'separate':x.get('separate',False)} for x in r[:5]],
            'source':src,'age':int(age or 0),'links':links.flight_links(o,d,dep,ret,A,0,carrier),'adults':A}
