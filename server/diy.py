"""Wyjazdy 'lot + hotel' skladane samemu: loty Ryanair z polskich lotnisk + hotel z Google Hotels na te same noce.

Ryanair ma zapytanie 'najtansze loty w obie strony z lotniska X do kazdego kierunku' dla okna dat i dlugosci pobytu
(jedno zapytanie na lotnisko). Ceny sa takie jak na stronie Ryanaira: za osobe, bilet z malym plecakiem pod fotel.
Hotel: najtanszy z dobrymi opiniami (Google: co najmniej 4,0/5 i 30 opinii) na noce od dnia przylotu do dnia wylotu.
Cena wyjazdu = bilety dla wszystkich + hotel za caly pobyt. Bagaz kabinowy podajemy osobno jako szacunek.
Niczego nie zgadujemy: brak hotelu z cena na te noce = brak oferty."""
import datetime as dt,logging,os,threading,time
import geo,net,store
log=logging.getLogger('diy')
PL=['WMI','WAW','KRK','KTW','GDN','WRO','POZ','RZE','LUZ','BZG','LCJ','SZZ','SZY','RDO']
API='https://services-api.ryanair.com/farfnd/v4/roundTripFares'
BAG=130         # szacunek: walizka kabinowa 10 kg w jedna strone za osobe (jak w search.py)
_air={}
def air2dest():
    if not _air:
        for d in geo.DESTS:
            if d.get('cc')=='PL': continue
            for a in d.get('air') or []: _air.setdefault(a,d)
    return _air
def fares(o,a,b,ra,rb,dmin,dmax):
    """Najtansze loty w obie strony z o do kazdego kierunku: wylot a..b, powrot ra..rb, pobyt dmin..dmax dni.
    Zwraca (lista, wiek_s). Pusta lista = brak lotow. Awaria zrodla = wyjatek (nie udajemy braku lotow)."""
    import ryanair
    k=f'frrt:{o}:{a}:{b}:{ra}:{rb}:{dmin}:{dmax}'
    v,age=store.get(k)
    if v is not None: return v,age
    url=(f'{API}?departureAirportIataCode={o}&outboundDepartureDateFrom={a}&outboundDepartureDateTo={b}'
         f'&inboundDepartureDateFrom={ra}&inboundDepartureDateTo={rb}&durationFrom={dmin}&durationTo={dmax}&currency=PLN&market=pl-pl')
    with ryanair._l:
        w=ryanair._last[0]+ryanair.GAP-time.time()
        if w>0: time.sleep(w)
        ryanair._last[0]=time.time()
    j=net.fetch_json(url,tries=2,timeout=15,cache=False,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
    out=[]
    for f in j.get('fares') or []:
        try:
            ob,ib,s=f['outbound'],f['inbound'],f['summary']
            if s['price']['currencyCode']!='PLN' or not s['price']['value']: continue
            out.append({'o':o,'d':ob['arrivalAirport']['iataCode'],'city':ob['arrivalAirport'].get('name'),'cc':(ob['arrivalAirport'].get('city') or {}).get('countryCode','').upper(),
                'dep':ob['departureDate'][:16],'arr':ob['arrivalDate'][:16],'no':ob.get('flightNumber'),'p1':float(ob['price']['value']),
                'bdep':ib['departureDate'][:16],'barr':ib['arrivalDate'][:16],'bno':ib.get('flightNumber'),'p2':float(ib['price']['value']),
                'pp':round(float(s['price']['value']))})
        except (KeyError,TypeError): continue
    store.put(k,out,6*3600)
    return out,0
def link(o,d,dep,ret,A=2):
    return (f'https://www.ryanair.com/pl/pl/trip/flights/select?adults={A}&teens=0&children=0&infants=0&dateOut={dep}&dateIn={ret}'
            f'&isConnectedFlight=false&isReturn=true&originIata={o}&destinationIata={d}')
def hotel_link(name,city,ci,co,A=2):
    import links
    return links.hotel_links(name,city,ci,co,A,0)['Google']
# Tylko prawdziwe hotele: bez hosteli, colivingow, pensjonatow i pokoi goscinnych (tam bywaja wspolne lazienki).
BAD=('hostel','dorm','coliving','co-living','co living','cowork','camping','kemping','capsule','meininger','a&o ','generator ','guest house','guesthouse',
     'pension','pensjonat','pokoje','rooms','room ','b&b','bed and breakfast','bed & breakfast','affittacamere','habitaciones','zimmer','backpack','youth')
def good_hotel(h):
    t=f" {h.get('name','')} {h.get('kind') or ''} ".lower()
    try: st=float(h.get('stars') or 0)
    except (TypeError,ValueError): st=0
    return st>=3 and not any(w in t for w in BAD)
def pick_hotel(H):
    """Najtanszy hotel co najmniej 3* (klasa wg Google) z dobrymi opiniami (0-5). Bez hosteli, colivingow i pensjonatow."""
    ok=[h for h in H or [] if h.get('totalPln') and (h.get('rating') or 0)>=4.0 and (h.get('reviews') or 0)>=30 and good_hotel(h)]
    if not ok: return None,None
    best=min(ok,key=lambda h:h['totalPln'])
    good=[h for h in ok if (h.get('rating') or 0)>=4.4 and h is not best and h['totalPln']<=best['totalPln']*1.4]
    return best,(min(good,key=lambda h:h['totalPln']) if good else None)
def build(f,d,A=2):
    """Lot + hotel jako oferta w formacie ofert biur. None, gdy nie ma hotelu z cena."""
    import ghotels
    ci=f['arr'][:10];co=f['bdep'][:10]
    n=(dt.date.fromisoformat(co)-dt.date.fromisoformat(ci)).days
    if n<1: return None
    H=ghotels.search(d,ci,co)
    h,alt=pick_hotel(H)
    if not h: return None
    city=d['name'].split(' (')[0];fl=f['pp']*A;tot=round(fl+h['totalPln'])
    bf=h.get('breakfast')=='free'
    hx=lambda h:{'name':h['name'],'stars':h.get('stars'),'rating':h.get('rating'),'reviews':h.get('reviews'),'total':h['totalPln'],'night':h.get('nightPln'),
                 'breakfast':h.get('breakfast'),'amen':(h.get('amen') or [])[:6],'url':hotel_link(h['name'],city,ci,co,A),'image':h.get('image')}
    return {'op':'ryanair','src':'diy','name':h['name'],'place':city,'dest':d['id'],'dep':f['dep'][:10],'ret':f['bdep'][:10],'nights':n,
        'board':'Śniadania' if bf else 'Bez wyżywienia','from':f['o'],'stars':h.get('stars'),'rating':round(h['rating']*2,1) if h.get('rating') else None,
        'kind':'lot + hotel','ppp':round(tot/A),'total':tot,'adults':A,'url':link(f['o'],f['d'],f['dep'][:10],f['bdep'][:10],A),
        'extra':{'flight':{'from':f['o'],'to':f['d'],'toName':f.get('city'),'dep':f['dep'],'arr':f['arr'],'no':f['no'],'bdep':f['bdep'],'barr':f['barr'],'bno':f['bno'],
                 'pp':f['pp'],'total':round(fl),'airline':'Ryanair','url':link(f['o'],f['d'],f['dep'][:10],f['bdep'][:10],A)},
                 'hotel':hx(h),'alt':hx(alt) if alt else None,'bag':BAG*2*A,'checked':int(time.time())}}
def candidates(F,zone=None,warm=None,month=None,limit=12):
    """Najtansze loty do roznych kierunkow, ktore mamy w bazie (z klimatem i hotelami)."""
    import deals,places
    A=air2dest();best={}
    for f in F:
        d=A.get(f['d'])
        if not d: continue
        if zone and deals.zone_of(d['cc']) not in zone: continue
        if warm:
            c=places.climate(d['id'],month or int(f['dep'][5:7]))
            if not c or c['tmax']<warm: continue
        k=d['id']
        if k not in best or f['pp']<best[k][0]['pp']: best[k]=(f,d)
    return sorted(best.values(),key=lambda x:x[0]['pp'])[:limit]
# ---------- Tlo: okazje 'lot + hotel' do zakladki Okazje ----------
_bg={'i':0}
def windows(today=None):
    """Okna do sprawdzania: weekendy (czw-sob -> nd-pon, 2-4 dni) przez 10 tygodni, tygodnie (6-8 dni) przez 8 tygodni, swieta."""
    today=today or dt.date.today();out=[]
    for k in range(10):
        th=today+dt.timedelta(days=(3-today.weekday())%7+7*k)
        if th<=today: continue
        out.append((th,th+dt.timedelta(2),th+dt.timedelta(3),th+dt.timedelta(5),2,4))
    for k in range(1,9):
        mo=today+dt.timedelta(days=(0-today.weekday())%7+7*k)
        out.append((mo,mo+dt.timedelta(6),mo+dt.timedelta(6),mo+dt.timedelta(14),6,8))
    y=today.year if today<=dt.date(today.year,12,20) else today.year+1
    a=dt.date(y,12,19)
    if a>today: out.append((a,dt.date(y,12,26),dt.date(y,12,25),dt.date(y+1,1,4),4,9))
    return out
def background(budget=None):
    """Jedno przejscie co godzine: kilka okien x lotniska, potem hotele dla najlepszych kierunkow. Ograniczone, zeby nie obciazac Google."""
    import deals
    budget=budget or int(os.environ.get('DIY_HOTELS','5'))
    W=windows();
    if not W: return 0
    w=W[_bg['i']%len(W)];_bg['i']+=1
    a,b,ra,rb,dmin,dmax=w;F=[]
    for o in PL:
        if deals.busy(): return 0
        try: F+=fares(o,a.isoformat(),b.isoformat(),ra.isoformat(),rb.isoformat(),dmin,dmax)[0]
        except Exception as e: log.info('ryanair %s: %s',o,str(e)[:100]);continue
    C=candidates(F,limit=budget);n=0;rows={}
    for f,d in C:
        if deals.busy(): break
        try: x=build(f,d)
        except Exception: log.exception('diy build');continue
        if x: rows.setdefault(d['cc'],[]).append(x)
    for cc,L in rows.items(): n+=deals.ingest(cc,L,src='diy')
    return n
