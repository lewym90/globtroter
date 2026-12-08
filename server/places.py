"""Dopasowanie miejsca z oferty biura ('Costa del Sol, Fuengirola', 'Riwiera Turecka, Side') do naszego kierunku.

Kierunek daje klimat (temperatura w dzien, morze) i zdjecie. Dopasowanie po slowach w nazwie miejsca, w obrebie
kraju oferty. Gdy miejsce to tylko ogolny region (np. 'Wyspy Kanaryjskie, La Palma'), bierzemy najblizszy kierunek
z tym samym klimatem i mowimy wprost, od ktorego kierunku jest klimat ('klimat jak w: Gran Canaria').
Brak dopasowania = None: wtedy nie pokazujemy temperatury zamiast zgadywac."""
import re,unicodedata
import geo
def norm(t):
    t=unicodedata.normalize('NFKD',str(t or '').replace('ł','l').replace('Ł','L')).encode('ascii','ignore').decode().lower()
    return ' '+re.sub(r'[^a-z0-9]+',' ',t).strip()+' '
# Dodatkowe nazwy (kurorty, regiony) -> id kierunku. Slowa jak w ofertach biur, po polsku i po angielsku.
ALIAS={
 'ES':{'teneryfa':'tenerife|teneryfa|costa adeje|adeje|playa de las americas|los cristianos|puerto de la cruz|la gomera|el hierro',
       'gran-canaria':'gran canaria|maspalomas|playa del ingles|meloneras|san agustin|mogan|puerto rico gran canaria|la palma|wyspy kanaryjskie|kanary|canary islands',
       'lanzarote':'lanzarote|puerto del carmen|costa teguise|playa blanca',
       'fuerteventura':'fuerteventura|corralejo|caleta de fuste|costa calma|jandia|morro jable',
       'malaga':'costa del sol|malaga|torremolinos|benalmadena|fuengirola|marbella|nerja|torrox|mijas|estepona|almunecar|costa tropical|costa de almeria|almeria|roquetas',
       'alicante':'costa blanca|alicante|albir|el albir|calpe|altea|torrevieja|la manga|costa calida|murcia',
       'benidorm':'benidorm',
       'salou':'costa dorada|salou|cambrils|la pineda|tarragona',
       'lloret-de-mar':'costa brava|lloret|blanes|tossa|malgrat|santa susanna|costa del maresme|calella|pineda de mar',
       'palma-de-mallorca':'majorka|mallorca|palma|alcudia|cala d or|magaluf|cala millor|can picafort|playa de muro|santa ponsa|minorka|menorca',
       'ibiza':'ibiza|san antonio|santa eulalia|formentera',
       'barcelona':'barcelona','madryt':'madryt|madrid','sewilla':'sewilla|sevilla|andaluzja','walencja':'walencja|valencia|costa del azahar|costa azahar|peniscola|oropesa|gandia|cullera',
       'grenada':'grenada|granada','bilbao':'bilbao'},
 'PT':{'madera-funchal':'madera|madeira|funchal|canico|porto santo','faro-algarve':'algarve|albufeira|portimao|vilamoura|lagos|faro|praia da rocha|armacao|alvor|carvoeiro|monte gordo|tavira',
       'lizbona':'lizbona|lisboa|lisbon|estoril|cascais|costa de lisboa|wybrzeze lizbonskie|carcavelos|caparica|sintra','porto':'porto','ponta-delgada-azory':'azory|azores|ponta delgada|sao miguel'},
 'GR':{'kreta-heraklion':'heraklion|hersonissos|chersonissos|malia|stalis|agia pelagia|gouves|analipsi|kokkini hani|amoudara|lasithi|elounda|agios nikolaos|ierapetra|kreta wschodnia|kreta',
       'kreta-chania':'chania|platanias|agia marina|kolymbari|rethymno|rethymnon|georgioupolis|kreta zachodnia|almyrida|kavros',
       'rodos':'rodos|rhodes|faliraki|kallithea|lindos|ixia|ialyssos|kolymbia|kiotari|lardos|afandou|kremasti|theologos',
       'kos':'kos|kardamena|tigaki|kefalos|marmari|mastichari|psalidi','korfu':'korfu|corfu|dassia|kavos|sidari|acharavi|gouvia|kassiopi|moraitika|benitses',
       'zakynthos':'zakynthos|zante|laganas|tsilivi|kalamaki|alykes|argassi','kefalonia':'kefalonia|cephalonia|lassi|skala|lixouri|argostoli',
       'chalkidiki':'chalkidiki|halkidiki|kassandra|sithonia|kallithea chalkidiki|hanioti|pefkohori|polichrono|riwiera olimpijska|olympic riviera|katerini|paralia',
       'santoryn':'santoryn|santorini|thira|kamari|perissa','mykonos':'mykonos','ateny':'ateny|athens|attyka|riwiera atenska|loutraki|peloponez|tolo|nafplio',
       'saloniki':'saloniki|thessaloniki'},
 'CY':{'larnaka':'larnaka|larnaca|ayia napa|agia napa|protaras|limassol|cypr polnocny|kyrenia|girne|famagusta|vokolida|dilo|bafra|iskele|esentepe|lapta','pafos':'pafos|paphos|coral bay|polis|latchi'},
 'MT':{'valletta':'malta|gozo|valletta|st julian|sliema|qawra|bugibba|mellieha|st paul|marsascala|marsaskala'},
 'TR':{'antalya':'antalya|lara|kemer|konyaalti|beldibi|tekirova|camyuva|kiris|goynuk|riwiera turecka','side':'side|manavgat|colakli|kizilagac|evrenseki|sorgun|titreyengol|kumkoy',
       'alanya':'alanya|okurcalar|avsallar|konakli|mahmutlar|incekum|turkler|kargicak|oba','belek':'belek|bogazkent|kadriye',
       'bodrum':'bodrum|gumbet|turgutreis|torba|bitez|yalikavak|gundogan|riwiera egejska|kusadasi|didim|ozdere|cesme|izmir|dalaman|fethiye|oludeniz|sarigerme',
       'marmaris':'marmaris|icmeler|turunc','stambul':'stambul|istanbul'},
 'EG':{'hurghada':'hurghada|el gouna|sahl hasheesh|safaga|soma bay|hurgada','makadi-bay':'makadi','marsa-alam':'marsa alam|el quseir|quseir|port ghalib|abu dabbab|berenice|wadi lahami',
       'szarm-el-szejk':'sharm|szarm|naama|nabq|ras nasrani|taba|dahab|nuweiba'},
 'TN':{'dzerba':'dzerba|djerba|zarzis','sousse-i-monastir':'sousse|monastir|port el kantaoui|skanes|kantaoui','hammamet':'hammamet|yasmine|nabeul','mahdia':'mahdia|mahdijja'},
 'MA':{'agadir':'agadir|taghazout|essaouira','marrakesz':'marrakesz|marakesz|marrakech|marrakesh'},
 'AE':{'dubaj':'dubaj|dubai|ras al khaimah|abu dhabi|abu zabi|fujairah|fudzajra|sharjah|szardza|ajman|adzman|umm al quwain|emiraty'},
 'CV':{'sal':'sal|santa maria','boa-vista':'boa vista'},
 'BG':{'sloneczny-brzeg':'sloneczny brzeg|sunny beach|nessebar|nesebyr|sveti vlas|swiety wlas|elenite|ravda|pomorie|obzor|sozopol|primorsko','warna':'warna|varna|zlote piaski|golden sands|albena|kranevo|sw konstantin|riviera|balchik|balczik',
       'burgas':'burgas','sofia':'sofia','bansko':'bansko'},
 'HR':{'makarska':'makarska|tucepi|baska voda|brela|podgora|riwiera makarska','split':'split|trogir|omis|riwiera splicka','dubrownik':'dubrownik|dubrovnik|cavtat|mlini',
       'zadar':'zadar|biograd|vodice|sibenik|primosten','hvar':'hvar','rovinj':'rovinj|porec|umag|istria','pula':'pula|medulin','rijeka':'rijeka|opatija|crikvenica|krk'},
 'ME':{'budva':'budva|becici|petrovac|sveti stefan|ulcinj|bar|rafailovici|przno','kotor':'kotor|herceg novi|tivat'},
 'AL':{'saranda':'saranda|sarande|ksamil','tirana':'tirana|durres|durazzo|golem|vlora|wlora|riwiera albanska'},
 'IT':{'sardynia-cagliari':'cagliari|villasimius|pula sardynia|chia','sardynia-olbia':'olbia|costa smeralda|san teodoro|budoni|sardynia|sardegna',
       'palermo':'palermo|cefalu|sycylia zachodnia|trapani','katania':'katania|catania|taormina|giardini naxos|sycylia|sicilia','neapol':'neapol|napoli|sorrento|kalabria|calabria|tropea|amalfi|ischia|capri',
       'bari':'bari|apulia|puglia|salento','rimini':'rimini|riccione|cattolica','rzym':'rzym|roma','wenecja':'wenecja|venezia|lido di jesolo|jesolo|bibione|caorle|lignano',
       'florencja':'florencja|firenze|toskania|toscana','mediolan':'mediolan|milano'},
 'FR':{'ajaccio-korsyka':'korsyka|corse|corsica|ajaccio|porto vecchio','nicea':'nicea|nice|lazurowe|cote d azur|cannes|antibes|menton','paryz':'paryz|paris'},
 'JO':{'akaba':'akaba|aqaba'},
}
_IDX={}
def _index():
    if _IDX: return _IDX
    for d in geo.DESTS:
        if d.get('cc')=='PL': continue
        L=_IDX.setdefault(d['cc'],[])
        for w in {d['name'].split(' (')[0],d.get('en',''),d['id'].replace('-',' ')}:
            n=norm(w).strip()
            if len(n)>=3: L.append((n,d['id']))
    for cc,m in ALIAS.items():
        L=_IDX.setdefault(cc,[])
        for i,ws in m.items():
            if i not in geo.BYID: continue
            for w in ws.split('|'):
                n=norm(w).strip()
                if n: L.append((n,i))
    for cc in _IDX: _IDX[cc].sort(key=lambda x:-len(x[0]))      # najdluzsze (najbardziej szczegolowe) najpierw
    return _IDX
_cache={}
def dest_for(cc,place,name=''):
    """Id kierunku dla miejsca oferty albo None."""
    k=(cc,place,name)
    if k in _cache: return _cache[k]
    L=_index().get(cc) or [];t=norm(place);r=None
    # Najpierw najbardziej szczegolowa czesc miejsca (ostatnia po przecinku), potem cale miejsce, na koncu nazwa hotelu.
    parts=[norm(p) for p in reversed(str(place or '').split(','))]+[t,norm(name)]
    for p in parts:
        for w,i in L:
            if f' {w} ' in p: r=i;break
        if r: break
    if len(_cache)>20000: _cache.clear()
    _cache[k]=r
    return r
def climate(dest,month):
    """{'tmax','sea','name'} dla kierunku i miesiaca (1-12) albo None."""
    d=geo.BYID.get(dest or '')
    c=(d or {}).get('climate')
    if not c or not c.get('tmax'): return None
    s=(c.get('sea') or [None]*12)[month-1]
    return {'tmax':round(c['tmax'][month-1]),'sea':round(s) if s is not None else None,'name':d['name'].split(' (')[0],'id':d['id']}
