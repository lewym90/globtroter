"""Okno dat dla jednego zapytania do biura (np. swieta: wylot 21-24.12, powrot do 30.12).

Bez okna kazdy adapter pyta o caly miesiac, tak jak dotad. Okno jest zawsze w jednym miesiacu (wyszukiwanie
elastyczne dzieli dluzsze okna na miesiace) i ustawia je watek, ktory wola adapter: contextvars nie przechodza
do nowych watkow, wiec kazdy watek ustawia je sam (tours._one).

span(ym) -> (a, b, r): a..b to dozwolone daty WYLOTU, r to najpozniejszy POWROT.
Strony biur, ktore pozwalaja zawezic daty, dostaja a/b albo a/r (zaleznie od tego, co znacza ich pola).
Te, ktore nie pozwalaja (Rainbow, TUI, Grecos, Regent, Sun&Fun), pytamy o miesiac, a wynik filtrujemy po dacie wylotu.
"""
import calendar,contextvars,datetime as dt
_W=contextvars.ContextVar('tours_win',default=None)
def use(w):
    """w=(a,b,r) jako daty albo None. Zwraca znacznik do reset()."""
    return _W.set(w)
def reset(tok): _W.reset(tok)
def active(): return _W.get() is not None
def month(ym):
    y,m=map(int,ym.split('-'));return dt.date(y,m,1),dt.date(y,m,calendar.monthrange(y,m)[1])
def span(ym):
    w=_W.get()
    if w: return w[:3]
    a,b=month(ym);return a,b,b
def nights():
    """(od, do) liczby nocy albo None. Tylko czesc biur umie to zawezic u siebie (Exim, Best Reisen, OnHolidays)."""
    w=_W.get()
    return (w[3],w[4]) if w and len(w)>4 and w[3] else None
def ok(dep):
    """Czy data wylotu (RRRR-MM-DD...) miesci sie w oknie. Bez okna zawsze True."""
    w=_W.get()
    if not w: return True
    try: d=dt.date.fromisoformat(str(dep)[:10])
    except ValueError: return False
    return w[0]<=d<=w[1]
def make(ym,a,b,r,n1=None,n2=None):
    """Sprawdza i przycina okno do miesiaca ym. a,b,r jako 'RRRR-MM-DD', n1..n2 liczba nocy (opcjonalnie).
    Zwraca (a,b,r,n1,n2) albo None (cale okno poza miesiacem)."""
    ma,mb=month(ym)
    a=max(dt.date.fromisoformat(a),ma);b=min(dt.date.fromisoformat(b),mb);r=dt.date.fromisoformat(r)
    if a>b or r<a: return None
    if n1 is not None and n2 is not None:
        n1,n2=int(n1),int(n2)
        if not(1<=n1<=n2<=30): raise ValueError('nights')
    else: n1=n2=None
    return a,b,max(r,b),n1,n2
def tag(w):
    if not w: return '*'
    return f'{w[0]:%m%d}-{w[1]:%m%d}-{w[2]:%m%d}'+(f'-n{w[3]}-{w[4]}' if len(w)>4 and w[3] else '')
