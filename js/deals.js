// Okazje i wyszukiwanie elastyczne (zakładka biur podróży).
// Okazje: baza ofert biur i wyjazdów lot + hotel, którą serwer odświeża sam przez cały dzień, z oceną „ile taniej niż podobne”.
// Kiedy i dokąd: okno dat (np. święta), dowolny kierunek, temperatura, wyniki napływają na bieżąco.
export function initDeals(X) {
  const { S, app, $, $$, esc, url, zl, toast, api, load, save, I, IMG, photoOf, dateL, nightsL, starsL, pageTop, tabbar, bindNav, setBackdrop, heroNow, data, LV, cmpHtml, compareOffer, MONTHS, km } = X;
  const BC = [['AI', 'All inclusive'], ['FB', 'Pełne'], ['HB', 'Śniadania i kolacje'], ['BB', 'Śniadania'], ['RO', 'Bez wyżywienia']];
  const BCL = { AI: 'All inclusive', FB: 'Pełne wyżywienie', HB: 'Śniadania i obiadokolacje', BB: 'Śniadania', RO: 'Bez wyżywienia' };
  const ZONES = [['eu', 'Europa'], ['world', 'Poza Europą'], ['exotic', 'Egzotyka']];
  const ago = (s) => (s < 3600 ? `${Math.max(1, Math.round(s / 60))} min temu` : s < 86400 ? `${Math.round(s / 3600)} h temu` : `${Math.round(s / 86400)} d. temu`);
  const opName = (op) => (op === 'ryanair' ? 'Lot + hotel' : S.tmeta?.ops.find((o) => o.id === op)?.name || op);
  const cname = (cc) => S.tmeta?.countries.find(([c]) => c === cc)?.[1] || cc;
  const fromL = (c) => (/^[A-Z]{3}$/.test(c || '') ? S.tmeta?.origins.find(([k]) => k === c)?.[1] || S.airports.find((a) => a.iata === c)?.city || c : c || '');
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const addD = (s, n) => { const d = new Date(s + 'T12:00'); d.setDate(d.getDate() + n); return iso(d); };
  const today = () => iso(new Date());
  const meta = async () => { if (!S.tmeta) { await data(); S.tmeta = await api('/api/tours/meta'); } return S.tmeta; };
  const modeSeg = (m) => `<div class="seg dmode">${[['deals', 'Okazje'], ['flex', 'Kiedy i dokąd'], ['month', 'Kraj i miesiąc']].map(([k, l]) => `<button data-dm="${k}" aria-pressed="${m === k}">${l}</button>`).join('')}</div>`;
  const bindMode = (go) => $$('[data-dm]').forEach((b) => { b.onclick = () => { save('tmode', b.dataset.dm); go(b.dataset.dm); }; });

  /* ---------- Karta oferty (wspólna dla Okazji i wyszukiwania) ---------- */
  function card(x, i) {
    const p = x.dest ? photoOf(x.dest, 700) : null; const c = x.climate; const diy = x.src === 'diy'; const e = x.extra || {};
    const disc = x.disc != null && x.disc >= 0.1 ? `−${Math.round(x.disc * 100)}% od typowej` : '';
    const f = e.flight; const h = e.hotel;
    return `<article class="dcard" id="dc${i}">
      <div class="dph">${p ? IMG(p.src, p.n) : `<img src="art/e/biura.jpg" alt="">`}
        <div class="dbadges">${disc ? `<span class="dbad hot">${disc}</span>` : ''}${x.dropv >= 50 ? `<span class="dbad drop">Potaniało</span>` : ''}${diy ? `<span class="dbad diy">Lot + hotel</span>` : ''}</div>
        ${c ? `<span class="dclim" title="Średnia z wielu lat${c.id && c.id !== x.dest ? '' : ''}">☀ ${c.tmax}°C${c.sea != null ? ` · morze ${c.sea}°C` : ''}</span>` : ''}
        <button class="heart dw ${S.dwatch?.has(x.id) ? 'on' : ''}" data-dw="${i}" aria-label="Obserwuj cenę">${I.bell}</button>
      </div>
      <div class="dbody">
        <div class="th"><div><h3>${esc(x.name)}</h3><p class="ts">${starsL(x.stars)} ${esc(x.place || '')}${x.cc ? `, ${esc(cname(x.cc))}` : ''}</p></div><span class="tbo">${esc(opName(x.op))}</span></div>
        ${(x.why || []).length ? `<ul class="dwhy">${x.why.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>` : ''}
        <div class="tg"><span>${I.cal}${dateL(x.dep)}${x.ret ? ` – ${dateL(x.ret)}` : ''}${x.nights ? `, ${nightsL(x.nights)}` : ''}</span>
          <span>${I.fork}${esc(diy ? (x.board === 'Śniadania' ? 'Śniadania w cenie hotelu' : 'Bez wyżywienia (sam hotel)') : x.board || 'wyżywienie wg oferty')}</span>
          ${x.frm || x.from ? `<span>${I.plane}wylot: ${esc(fromL(x.frm || x.from))}</span>` : ''}
          ${x.rating ? `<span>${I.star}ocena ${String(x.rating).replace('.', ',')}/10</span>` : ''}
          ${x.kind === 'objazd' ? `<span>${I.map}objazd</span>` : ''}
          ${c && !x.dest ? '' : c && c.name && !esc(x.place || '').toLowerCase().includes(c.name.toLowerCase()) ? `<span class="mute">klimat jak w: ${esc(c.name)}</span>` : ''}</div>
        ${diy && f ? `<div class="dparts"><div class="kv"><span>${I.plane} Ryanair ${esc(f.from)} → ${esc(f.to)}<br><small>${esc(f.dep.slice(11))} ${esc(f.no || '')}, powrót ${dateL(f.bdep)} ${esc(f.bdep.slice(11))} ${esc(f.bno || '')}</small></span><a href="${url(f.url)}" target="_blank" rel="noopener"><b>${zl(f.total)}</b></a></div>
          ${h ? `<div class="kv"><span>${I.bed} ${esc(h.name)}${h.stars ? ` ${starsL(h.stars)}` : ''}<br><small>${h.rating ? `opinie Google ${String(h.rating).replace('.', ',')}/5 (${h.reviews})` : ''}${h.amen?.length ? `, ${esc(h.amen.slice(0, 3).join(', '))}` : ''}</small></span><a href="${url(h.url)}" target="_blank" rel="noopener"><b>${zl(h.total)}</b></a></div>` : ''}
          <p class="hint">Bilety z małym plecakiem pod fotel. Walizka kabinowa to około ${zl(e.bag || 520)} więcej za wszystkich (szacunek, sprawdź u Ryanaira). Transfer z lotniska we własnym zakresie. Hotel co najmniej 3★, bez hosteli i pensjonatów; rodzaj pokoju wybierasz przy rezerwacji.</p></div>` : ''}
        <div class="tp"><div><b>${zl(x.total)}</b> <small>za ${x.adults || 2} ${(x.adults || 2) === 1 ? 'osobę' : 'osoby'}</small><p class="hint">${zl(x.ppp)} za osobę${x.approx ? ', cena orientacyjna' : ''}</p></div>
          <a class="btn small" href="${url(x.url)}" target="_blank" rel="noopener">${diy ? 'Kup lot' : 'Zobacz w biurze'}</a></div>
        <div class="tacts">${x.more ? `<button class="sm tbuy" data-alt="${i}">Inne terminy (${x.more})</button>` : ''}<button class="sm tbuy" data-hist="${i}">Historia ceny</button>${!diy ? `<button class="sm tbuy" data-cmp2="${i}">Ile wyjdzie samemu?</button>` : ''}</div>
        <div class="dx" id="dx${i}"></div>
        <p class="dago">${x.ago != null ? `Cena sprawdzona ${ago(x.ago)}. ` : ''}Ostateczna cena zawsze na stronie ${diy ? 'linii i hotelu' : 'biura'}.</p>
      </div></article>`;
  }
  function spark(H) {
    if (!H || H.length < 2 || new Set(H.map((h) => h[1])).size < 2) return '<p class="hint">Na razie mamy jedną cenę tej oferty. Historia pojawi się, gdy cena się zmieni.</p>';
    const W = 300, Hh = 64; const t0 = H[0][0], t1 = H[H.length - 1][0] || t0 + 1; const ps = H.map((h) => h[1]); const lo = Math.min(...ps), hi = Math.max(...ps);
    const X = (t) => ((t - t0) / Math.max(1, t1 - t0)) * (W - 8) + 4; const Y = (p) => (hi === lo ? Hh / 2 : 6 + ((hi - p) / (hi - lo)) * (Hh - 12));
    let d = ''; H.forEach(([t, p], k) => { d += `${k ? 'L' : 'M'}${X(t).toFixed(1)},${Y(p).toFixed(1)} `; if (k < H.length - 1) d += `L${X(H[k + 1][0]).toFixed(1)},${Y(p).toFixed(1)} `; });
    const dt = (t) => { const d0 = new Date(t * 1000); return `${d0.getDate()}.${String(d0.getMonth() + 1).padStart(2, '0')}`; };
    return `<svg class="dspark" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Historia ceny"><path d="${d}" fill="none" stroke="currentColor" stroke-width="2.5"/></svg>
      <div class="kv"><span>Najniżej</span><b>${zl(lo)} / os.</b></div><div class="kv"><span>Najwyżej</span><b>${zl(hi)} / os.</b></div><p class="hint">Obserwujemy od ${dt(t0)}. Wykres zmienia się tylko wtedy, gdy biuro zmieni cenę.</p>`;
  }
  function bindCards(L, redraw) {
    $$('[data-dw]').forEach((b) => { b.onclick = async (ev) => { ev.stopPropagation(); const x = L[+b.dataset.dw]; await toggleWatch(x); b.classList.toggle('on', S.dwatch.has(x.id)); }; });
    $$('[data-alt]').forEach((b) => { b.onclick = () => {
      const x = L[+b.dataset.alt]; const el = $(`#dx${b.dataset.alt}`); if (el.dataset.k === 'alt') { el.innerHTML = ''; el.dataset.k = ''; return; } el.dataset.k = 'alt';
      el.innerHTML = `<div class="cmpbox"><p class="hint">Ten sam hotel w innych terminach lub biurach:</p>${(x.alts || []).map((a) => `<div class="kv"><span>${dateL(a.dep)}${a.ret ? ` – ${dateL(a.ret)}` : ''}, ${nightsL(a.nights)}<br><small>${esc(opName(a.op))}, wylot ${esc(fromL(a.frm))}${a.board ? `, ${esc(a.board)}` : ''}</small></span><a href="${url(a.url)}" target="_blank" rel="noopener"><b>${zl(a.ppp)}</b>/os.</a></div>`).join('')}${x.more > (x.alts || []).length ? `<p class="hint">I jeszcze ${x.more - x.alts.length} w liście po zawężeniu filtrów.</p>` : ''}</div>`;
    }; });
    $$('[data-hist]').forEach((b) => { b.onclick = async () => {
      const x = L[+b.dataset.hist]; const el = $(`#dx${b.dataset.hist}`); if (el.dataset.k === 'hist') { el.innerHTML = ''; el.dataset.k = ''; return; } el.dataset.k = 'hist';
      el.innerHTML = '<p class="hint"><span class="tspin"></span> Wczytuję…</p>';
      try { const o = await api('/api/deals/offer?id=' + encodeURIComponent(x.id)); const H = [...(o.hist || [])]; if (H.length && o.seen > H[H.length - 1][0]) H.push([Math.round(o.seen), o.ppp]); el.innerHTML = `<div class="cmpbox">${spark(H)}</div>`; } catch (e) { el.innerHTML = `<p class="hint">${esc(e.message)}</p>`; }
    }; });
    $$('[data-cmp2]').forEach((b) => { b.onclick = () => {
      const k = +b.dataset.cmp2; const x = L[k]; const el = $(`#dx${k}`); el.dataset.k = 'cmp'; el.innerHTML = `<div class="tcmp" id="cmp${'d' + k}"></div>`;
      const fake = { ...x, from: x.frm || x.from }; x._cmpView = fake;
      compareOffer(fake, 'd' + k);
    }; });
  }
  async function loadWatch() {
    if (S.dwatch) return;
    S.dwatch = new Set(load('dwatch', []));
  }
  async function toggleWatch(x) {
    await loadWatch();
    try {
      if (S.dwatch.has(x.id)) { await api('/api/deals/watch/del', { device: LV.device(), id: x.id }); S.dwatch.delete(x.id); toast('Nie obserwuję już tej oferty.'); }
      else { const r = await api('/api/deals/watch/add', { device: LV.device(), id: x.id }); S.dwatch.add(x.id); toast(r.push ? 'Obserwuję. Dam znać, gdy cena spadnie o co najmniej 5% i 30 zł.' : 'Obserwuję. Żeby dostać powiadomienie o spadku ceny, włącz powiadomienia w Profilu.'); }
      save('dwatch', [...S.dwatch]);
    } catch (e) { toast(e.message); }
  }

  /* ---------- Okazje ---------- */
  const DQ0 = () => ({ cat: 'top', sort: 'score', f: {} });
  async function viewDeals(go) {
    setBackdrop({ photo: heroNow()?.src, dim: true, strong: true });
    const dq = S.dq || (S.dq = load('dq', null) || DQ0());
    app.innerHTML = `<section class="tabpage">${pageTop('Biura podróży', 'Okazje, wyszukiwanie po dacie i ofertach biur. Rezerwujesz na stronie biura albo linii.')}${modeSeg('deals')}
      <div id="dstat" class="dstat"><span class="tspin"></span> Wczytuję okazje…</div>
      <div class="pills" id="dcats"></div>
      <div class="drow"><button class="btn line small lightb" id="dflt">${I.filter} Filtry${nf(dq.f) ? ` (${nf(dq.f)})` : ''}</button>
        <select id="dsort" aria-label="Sortowanie">${[['score', 'Największa okazja'], ['price', 'Najtaniej za osobę'], ['total', 'Najtaniej za całość'], ['date', 'Najbliższy termin'], ['rating', 'Najlepsze opinie'], ['warm', 'Najcieplej']].map(([k, l]) => `<option value="${k}" ${dq.sort === k ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="drow2"><button class="sm tbuy light" id="dal">Zapisz te filtry jako alert</button><button class="sm tbuy light" id="dmy">Obserwowane i alerty</button></div>
      <div id="dres"></div></section>${tabbar('tours')}`;
    bindNav(); bindMode(go); app.scrollTop = 0;
    await loadWatch();
    try { await meta(); } catch (e) { $('#dstat').textContent = e.message; return; }
    $('#dsort').onchange = () => { dq.sort = $('#dsort').value; save('dq', dq); dealsList(true); };
    $('#dflt').onclick = () => filterSheet(dq.f, (f) => { dq.f = f; save('dq', dq); viewDeals(go); }, 'deals');
    $('#dal').onclick = () => alertAdd(dealsParams(dq), catName(dq.cat));
    $('#dmy').onclick = () => viewMine(go);
    api('/api/deals/cats').then((r) => {
      S.dcats = r.cats; const st = r.stats;
      $('#dstat').innerHTML = st.offers ? `Baza: <b>${st.offers.toLocaleString('pl-PL')}</b> ofert z ${st.ops} źródeł. Serwer sprawdza biura przez cały dzień${st.lastScan < 7200 ? `, ostatnio ${ago(st.lastScan)}` : ''}.` : 'Baza okazji dopiero się zapełnia: serwer sprawdza biura po kolei przez cały dzień. Zajrzyj za kilka godzin albo użyj wyszukiwania „Kiedy i dokąd”.';
      drawCats();
    }).catch((e) => { $('#dstat').textContent = e.message; });
    dealsList(true);
  }
  const catName = (k) => S.dcats?.find((c) => c.id === k)?.name || 'Okazje';
  function drawCats() {
    const dq = S.dq; const el = $('#dcats'); if (!el || !S.dcats) return;
    el.innerHTML = S.dcats.filter((c) => c.n || c.id === dq.cat || c.id === 'top').map((c) => `<button data-dc="${c.id}" class="${dq.cat === c.id ? 'on' : ''}">${esc(c.name)} <small>${c.n >= 4000 ? '4000+' : c.n}</small></button>`).join('');
    $$('[data-dc]').forEach((b) => { b.onclick = () => { dq.cat = b.dataset.dc; if (dq.cat === 'u1000' && dq.sort === 'score') dq.sort = 'price'; save('dq', dq); $('#dsort').value = dq.sort; drawCats(); dealsList(true); }; });
  }
  const nf = (f) => Object.values(f || {}).filter((v) => v !== '' && v != null && !(Array.isArray(v) && !v.length)).length;
  function dealsParams(dq) {
    const f = dq.f || {}; const p = { cat: dq.cat === 'top' ? 'top' : dq.cat, sort: dq.sort };
    for (const [k, v] of Object.entries(f)) if (v !== '' && v != null && !(Array.isArray(v) && !v.length)) p[k] = Array.isArray(v) ? v.join(',') : v;
    return p;
  }
  async function dealsList(reset) {
    const dq = S.dq; const el = $('#dres'); if (!el) return;
    if (reset) { S.dl = { L: [], off: 0, n: 0 }; el.innerHTML = '<div class="wcard"><p class="hint"><span class="tspin"></span> Szukam okazji…</p></div>'; }
    const R = S.dl; const p = new URLSearchParams({ ...dealsParams(dq), limit: 30, offset: R.off });
    try {
      const r = await api('/api/deals?' + p.toString()); if (S.dl !== R) return;
      R.L.push(...r.offers); R.n = r.n; R.off += r.offers.length;
      el.innerHTML = R.L.length ? `<p class="hint light">${R.n >= 4000 ? 'Ponad 4000' : R.n} ofert${R.L.length < R.n ? `, pokazuję ${R.L.length}` : ''}. Ceny dla 2 dorosłych.</p>${R.L.map(card).join('')}${R.L.length < R.n ? '<button class="btn line small lightb" id="dmore">Pokaż kolejne</button>' : ''}`
        : `<div class="wcard emptyc"><img src="art/e/brak.jpg" alt="" onerror="this.remove()"><h3>Nic tu jeszcze nie ma</h3><p>${nf(dq.f) ? 'Zmień filtry albo kategorię.' : 'Serwer zbiera oferty po kolei przez cały dzień. Wybierz inną kategorię albo zajrzyj później.'}</p></div>`;
      bindCards(R.L);
      const m = $('#dmore'); if (m) m.onclick = () => { m.disabled = true; dealsList(false); };
    } catch (e) { el.innerHTML = `<div class="wcard"><p>${esc(e.message)}</p></div>`; }
  }

  /* ---------- Filtry (wspólne) ---------- */
  function filterSheet(f0, done, ctx) {
    const f = JSON.parse(JSON.stringify(f0 || {})); const M = S.tmeta;
    const multi = (k, v) => { const a = new Set(f[k] || []); a.has(v) ? a.delete(v) : a.add(v); f[k] = [...a]; };
    document.body.insertAdjacentHTML('beforeend', '<div class="modal" id="dmod"><div class="sheet dsheet" id="dsh"></div></div>');
    $('#dmod').onclick = (e) => { if (e.target.id === 'dmod') close(); };
    const close = () => $('#dmod')?.remove();
    const pill = (k, v, l, on) => `<button class="chip" data-fk="${k}" data-fv="${esc(v)}" aria-pressed="${on}">${esc(l)}</button>`;
    const draw = () => {
      $('#dsh').innerHTML = `<h1>Filtry</h1>
        <h4>Wylot z</h4><div class="chips">${pill('from', '', 'Dowolne lotnisko', !(f.from || []).length)}${M.origins.map(([c, n]) => pill('from', c, n, (f.from || []).includes(c))).join('')}</div>
        ${ctx === 'deals' ? `<h4>Wylot między</h4><div class="two"><input type="date" id="fdf" value="${esc(f.dfrom || '')}" min="${today()}"><input type="date" id="fdt" value="${esc(f.dto || '')}" min="${today()}"></div>
        <h4>Liczba nocy</h4><div class="two"><input type="number" id="fn1" inputmode="numeric" min="1" max="30" placeholder="od" value="${esc(f.nmin || '')}"><input type="number" id="fn2" inputmode="numeric" min="1" max="30" placeholder="do" value="${esc(f.nmax || '')}"></div>
        <h4>Dokąd</h4><div class="chips">${ZONES.map(([k, l]) => pill('zone', k, l, (f.zone || []).includes(k))).join('')}</div>
        <div class="chips">${M.countries.filter(([c]) => c !== 'PL').map(([c, n]) => pill('cc', c, n, (f.cc || []).includes(c))).join('')}</div>` : ''}
        <h4>Temperatura w dzień (średnia w miesiącu)</h4><div class="chips">${[['', 'Dowolna'], ['15', '15°C+'], ['18', '18°C+'], ['20', '20°C+'], ['22', '22°C+'], ['25', '25°C+']].map(([v, l]) => pill('warm', v, l, String(f.warm || '') === v)).join('')}</div>
        <h4>Wyżywienie</h4><div class="chips">${pill('board', '', 'Każde', !(f.board || []).length)}${BC.map(([k, l]) => pill('board', k, l, (f.board || []).includes(k))).join('')}</div>
        <h4>Standard hotelu</h4><div class="chips">${[['', 'Każdy'], ['3', '3★ i więcej'], ['4', '4★ i więcej'], ['5', '5★']].map(([v, l]) => pill('stars', v, l, String(f.stars || '') === v)).join('')}</div>
        <h4>Opinie gości</h4><div class="chips">${[['', 'Dowolne'], ['8', '8/10 i więcej'], ['8.5', '8,5 i więcej'], ['9', '9 i więcej']].map(([v, l]) => pill('rating', v, l, String(f.rating || '') === v)).join('')}</div>
        <h4>Cena</h4><div class="two"><input type="number" id="fpm" inputmode="numeric" placeholder="za osobę do (zł)" value="${esc(f.pmax || '')}"><input type="number" id="ftm" inputmode="numeric" placeholder="za całość do (zł)" value="${esc(f.tmax || '')}"></div>
        ${ctx === 'deals' ? `<h4>Rodzaj</h4><div class="chips">${[['', 'Wszystko'], ['biuro', 'Biura podróży'], ['diy', 'Lot + hotel']].map(([v, l]) => pill('src', v, l, String(f.src || '') === v)).join('')}${pill('kind', 'w', 'Bez objazdówek', f.kind === 'w')}</div>
        <h4>Nazwa hotelu lub miejsce</h4><input type="search" id="fq" value="${esc(f.q || '')}" placeholder="np. Teneryfa, Hurghada, Iberostar">` : ''}
        <div class="acts dacts"><button class="btn line small" id="fclr">Wyczyść</button><button class="btn small" id="fok">Pokaż</button></div>`;
      $$('[data-fk]', $('#dsh')).forEach((b) => { b.onclick = () => {
        readInputs(); const k = b.dataset.fk; const v = b.dataset.fv;
        if (['from', 'board', 'zone', 'cc'].includes(k)) { if (!v) f[k] = []; else multi(k, v); } else if (k === 'kind') f.kind = f.kind === 'w' ? '' : 'w'; else f[k] = v;
        draw();
      }; });
      $('#fclr').onclick = () => { for (const k of Object.keys(f)) delete f[k]; draw(); };
      $('#fok').onclick = () => { readInputs(); close(); done(f); };
    };
    const readInputs = () => {
      const v = (id) => $(id)?.value?.trim() ?? undefined; const n = (id) => { const x = v(id); return x ? String(Math.max(0, Math.round(+x))) : ''; };
      if ($('#fdf')) { f.dfrom = v('#fdf') || ''; f.dto = v('#fdt') || ''; f.nmin = n('#fn1'); f.nmax = n('#fn2'); f.q = v('#fq') || ''; }
      f.pmax = n('#fpm'); f.tmax = n('#ftm');
    };
    draw();
  }

  /* ---------- Obserwowane i alerty ---------- */
  async function alertAdd(q, name) {
    const nm = prompt('Nazwa alertu (dostaniesz powiadomienie o nowych ofertach):', name || 'Okazje');
    if (nm === null) return;
    try { await api('/api/deals/alert/add', { device: LV.device(), name: nm || 'Okazje', q }); toast('Alert zapisany. Powiadomię o nowych ofertach, najwyżej raz na 6 godzin.'); }
    catch (e) { toast(e.message); }
  }
  async function viewMine(go) {
    app.innerHTML = `<section class="tabpage">${pageTop('Obserwowane i alerty', 'Powiadomienia przychodzą, gdy cena spadnie albo pojawią się nowe oferty.')}${modeSeg('deals')}
      ${LV.pushHtml()}<div id="mw" class="wcard"><h3>Obserwowane oferty</h3><p class="hint"><span class="tspin"></span> Wczytuję…</p></div><div id="ma" class="wcard"><h3>Alerty</h3><p class="hint"><span class="tspin"></span> Wczytuję…</p></div>
      <button class="btn line small lightb" id="mback">Wróć do okazji</button></section>${tabbar('tours')}`;
    bindNav(); bindMode(go); LV.bindPush(() => viewMine(go)); $('#mback').onclick = () => go('deals'); app.scrollTop = 0;
    await meta().catch(() => {});
    try {
      const { list } = await api('/api/deals/watch?device=' + encodeURIComponent(LV.device()));
      S.dwatch = new Set(list.map((w) => w.id)); save('dwatch', [...S.dwatch]);
      $('#mw').innerHTML = `<h3>Obserwowane oferty</h3>${list.length ? list.map((w) => `<div class="kv"><span><b>${esc(w.name)}</b><br><small>${esc(w.place || '')}, ${dateL(w.dep)}, ${nightsL(w.nights)}, ${esc(opName(w.op))}</small><br><small>${w.now == null ? 'Oferta zniknęła z list biura albo nie była sprawdzana od ponad doby.' : w.now < w.first ? `Taniej o ${zl(w.first - w.now)} niż przy dodaniu` : w.now > w.first ? `Drożej o ${zl(w.now - w.first)} niż przy dodaniu` : 'Cena bez zmian'}</small></span><span class="mwr">${w.now != null ? `<a href="${url(w.url)}" target="_blank" rel="noopener"><b>${zl(w.now)}</b>/os.</a>` : ''}<button class="sm tbuy" data-uw="${esc(w.id)}">Usuń</button></span></div>`).join('') : '<p class="hint">Nie obserwujesz jeszcze żadnej oferty. Dotknij dzwonka na zdjęciu oferty.</p>'}`;
      $$('[data-uw]').forEach((b) => { b.onclick = async () => { await api('/api/deals/watch/del', { device: LV.device(), id: b.dataset.uw }).catch(() => {}); S.dwatch.delete(b.dataset.uw); save('dwatch', [...S.dwatch]); viewMine(go); }; });
    } catch (e) { $('#mw').innerHTML = `<h3>Obserwowane oferty</h3><p>${esc(e.message)}</p>`; }
    try {
      const { list } = await api('/api/deals/alerts?device=' + encodeURIComponent(LV.device()));
      $('#ma').innerHTML = `<h3>Alerty</h3>${list.length ? list.map((a) => `<div class="kv"><span><b>${esc(a.name)}</b><br><small>${esc(alertDesc(a.q))}</small><br><small>Teraz pasuje: ${a.n} ofert</small></span><span class="mwr"><button class="sm tbuy" data-ao="${esc(JSON.stringify(a.q))}">Pokaż</button><button class="sm tbuy" data-ad="${esc(a.id)}">Usuń</button></span></div>`).join('') : '<p class="hint">Brak alertów. W Okazjach ustaw filtry i dotknij „Zapisz te filtry jako alert”. W wyszukiwaniu „Kiedy i dokąd” możesz zapisać alert z wynikami.</p>'}`;
      $$('[data-ad]').forEach((b) => { b.onclick = async () => { await api('/api/deals/alert/del', { device: LV.device(), id: b.dataset.ad }).catch(() => {}); viewMine(go); }; });
      $$('[data-ao]').forEach((b) => { b.onclick = () => { const q = JSON.parse(b.dataset.ao); const { cat, sort, ...f } = q; const L = ['from', 'board', 'zone', 'cc']; for (const k of L) if (typeof f[k] === 'string') f[k] = f[k].split(','); S.dq = { cat: cat || 'top', sort: sort || 'score', f }; save('dq', S.dq); go('deals'); }; });
    } catch (e) { $('#ma').innerHTML = `<h3>Alerty</h3><p>${esc(e.message)}</p>`; }
  }
  function alertDesc(q) {
    const b = [];
    if (q.cat && q.cat !== 'top') b.push(catName(q.cat));
    if (q.dfrom || q.dto) b.push(`wylot ${q.dfrom ? dateL(q.dfrom) : ''} – ${q.dto ? dateL(q.dto) : ''}`);
    if (q.nmin || q.nmax) b.push(`${q.nmin || 1}–${q.nmax || 30} nocy`);
    if (q.from) b.push('z: ' + String(q.from).split(',').map(fromL).join(', '));
    if (q.cc) b.push(String(q.cc).split(',').map(cname).join(', '));
    if (q.zone) b.push(String(q.zone).split(',').map((z) => ZONES.find(([k]) => k === z)?.[1] || z).join(', '));
    if (q.warm) b.push(`od ${q.warm}°C`);
    if (q.board) b.push(String(q.board).split(',').map((k) => BCL[k] || k).join(', '));
    if (q.stars) b.push(`${q.stars}★+`);
    if (q.pmax) b.push(`do ${zl(+q.pmax)}/os.`);
    if (q.tmax) b.push(`do ${zl(+q.tmax)} za całość`);
    return b.join(' · ') || 'wszystkie okazje';
  }

  /* ---------- Kiedy i dokąd (wyszukiwanie elastyczne) ---------- */
  function presets() {
    const t = new Date(); const y = t.getMonth() === 11 && t.getDate() > 22 ? t.getFullYear() + 1 : t.getFullYear(); const out = [];
    const add = (k, l, a, b) => { if (a > today()) out.push([k, l, a, b]); };
    add('xmas', 'Święta', `${y}-12-22`, `${y}-12-29`);
    add('nye', 'Sylwester', `${y}-12-28`, `${y + 1}-01-03`);
    const ny = t.getMonth() > 4 || (t.getMonth() === 4 && t.getDate() > 1) ? t.getFullYear() + 1 : t.getFullYear();
    add('maj', 'Majówka', `${ny}-04-30`, `${ny}-05-04`);
    const th = new Date(t); th.setDate(t.getDate() + ((4 - t.getDay() + 7) % 7 || 7)); add('we', 'Najbliższy weekend', iso(th), addD(iso(th), 3));
    const mo = new Date(t); mo.setDate(t.getDate() + ((8 - t.getDay()) % 7 || 7) + 7); add('wk', 'Tydzień za 2 tygodnie', iso(mo), addD(iso(mo), 7));
    return out;
  }
  const FQ0 = () => { const p = presets()[0]; return { dfrom: p ? p[2] : addD(today(), 14), dto: p ? p[3] : addD(today(), 21), flex: 1, from: [], zone: ['eu'], warm: '', src: ['biuro', 'diy'] }; };
  async function viewFlex(go) {
    setBackdrop({ photo: heroNow()?.src, dim: true, strong: true });
    const fq = S.fq || (S.fq = load('fq', null) || FQ0());
    if (!fq.dfrom || fq.dfrom <= today()) Object.assign(fq, FQ0());
    app.innerHTML = `<section class="tabpage">${pageTop('Biura podróży', 'Okazje, wyszukiwanie po dacie i ofertach biur. Rezerwujesz na stronie biura albo linii.')}${modeSeg('flex')}
      <div class="wcard tform" id="fform"><p class="hint"><span class="tspin"></span> Wczytuję…</p></div><div id="fres"></div></section>${tabbar('tours')}`;
    bindNav(); bindMode(go); app.scrollTop = 0;
    await loadWatch();
    try { await meta(); } catch (e) { $('#fform').innerHTML = `<p>${esc(e.message)}</p>`; return; }
    drawForm(go);
    if (S.fres && S.fres.key === fkey(fq)) drawFlex(); else if (S.fres) S.fres = null;
  }
  const fkey = (q) => JSON.stringify([q.dfrom, q.dto, q.flex, q.nmin, q.nmax, q.from, q.zone, q.warm, q.src]);
  function nightsRange(q) { const n = Math.round((new Date(q.dto) - new Date(q.dfrom)) / 864e5); const fl = +q.flex || 0; return [Math.max(1, n - 2 * fl), Math.min(30, n + 2 * fl)]; }
  function drawForm(go) {
    const fq = S.fq; const M = S.tmeta; const P = presets(); const [n1, n2] = nightsRange(fq);
    const chip = (k, v, l, on) => `<button class="chip" data-qk="${k}" data-qv="${esc(v)}" aria-pressed="${on}">${esc(l)}</button>`;
    $('#fform').innerHTML = `
      <div class="chips">${P.map(([k, l, a, b]) => `<button class="chip" data-pre="${k}" aria-pressed="${fq.dfrom === a && fq.dto === b}">${esc(l)}</button>`).join('')}</div>
      <div class="two"><label>Wylot<input type="date" id="qa" value="${esc(fq.dfrom)}" min="${addD(today(), 1)}"></label><label>Powrót<input type="date" id="qb" value="${esc(fq.dto)}" min="${addD(today(), 2)}"></label></div>
      <label>Daty są przybliżone?</label><div class="seg">${[[0, 'Dokładnie'], [1, '± 1 dzień'], [2, '± 2 dni'], [3, '± 3 dni']].map(([v, l]) => `<button data-fl="${v}" aria-pressed="${+fq.flex === v}">${l}</button>`).join('')}</div>
      <p class="hint">Szukam wylotów od ${dateL(addD(fq.dfrom, -fq.flex))} do ${dateL(addD(fq.dfrom, +fq.flex))}, powrót najpóźniej ${dateL(addD(fq.dto, +fq.flex))}, pobyt ${n1 === n2 ? nightsL(n1) : `${n1}–${nightsL(n2)}`}. Ceny dla 2 dorosłych.</p>
      <label>Wylot z</label><div class="chips">${chip('from', '', 'Dowolne lotnisko', !fq.from.length)}${M.origins.map(([c, n]) => chip('from', c, n, fq.from.includes(c))).join('')}</div>
      <label>Dokąd</label><div class="chips">${ZONES.map(([k, l]) => chip('zone', k, l, fq.zone.includes(k))).join('')}</div>
      <label>Temperatura w dzień</label><div class="chips">${[['', 'Bez znaczenia'], ['15', '15°C+'], ['18', '18°C+'], ['20', '20°C+'], ['22', '22°C+'], ['25', '25°C+']].map(([v, l]) => chip('warm', v, l, String(fq.warm || '') === v)).join('')}</div>
      <label>Co pokazać</label><div class="chips">${chip('src', 'biuro', 'Biura podróży', fq.src.includes('biuro'))}${chip('src', 'diy', 'Lot + hotel (Ryanair)', fq.src.includes('diy'))}</div>
      <button class="btn" id="qgo">${I.search} Szukaj wszędzie</button>
      <p class="hint">Sprawdzam wszystkie biura we wszystkich pasujących krajach i loty Ryanaira z polskich lotnisk z hotelem. Pierwsze wyniki są po kilkunastu sekundach, pełne po kilku minutach.</p>`;
    const rd = () => { fq.dfrom = $('#qa').value || fq.dfrom; fq.dto = $('#qb').value || fq.dto; if (fq.dto <= fq.dfrom) fq.dto = addD(fq.dfrom, 1); save('fq', fq); };
    $('#qa').onchange = () => { rd(); drawForm(go); }; $('#qb').onchange = () => { rd(); drawForm(go); };
    $$('[data-pre]').forEach((b) => { b.onclick = () => { const p = P.find((x) => x[0] === b.dataset.pre); fq.dfrom = p[2]; fq.dto = p[3]; save('fq', fq); drawForm(go); }; });
    $$('[data-fl]').forEach((b) => { b.onclick = () => { rd(); fq.flex = +b.dataset.fl; save('fq', fq); drawForm(go); }; });
    $$('[data-qk]').forEach((b) => { b.onclick = () => {
      rd(); const k = b.dataset.qk; const v = b.dataset.qv;
      if (k === 'warm') fq.warm = v;
      else if (k === 'from') { if (!v) fq.from = []; else fq.from = fq.from.includes(v) ? fq.from.filter((x) => x !== v) : [...fq.from, v]; }
      else { const a = fq[k].includes(v) ? fq[k].filter((x) => x !== v) : [...fq[k], v]; if (a.length) fq[k] = a; else return toast(k === 'zone' ? 'Wybierz przynajmniej jeden kierunek.' : 'Wybierz przynajmniej jedno źródło.'); }
      save('fq', fq); drawForm(go);
    }; });
    $('#qgo').onclick = () => { rd(); flexSearch(); };
  }
  async function flexSearch() {
    const fq = S.fq; const key = fkey(fq); const my = Symbol(); const [n1, n2] = nightsRange(fq);
    S.fres = { key, offers: [], state: 'running', done: 0, total: 0, tok: my, sort: S.fres?.sort || 'price', board: '', stars: 0, src: '', dest: '', show: 30, notes: [] };
    drawFlex();
    try {
      const { id } = await api('/api/flex', { dfrom: fq.dfrom, dto: fq.dto, flex: fq.flex, nmin: n1, nmax: n2, from: fq.from, zone: fq.zone, warm: fq.warm || null, src: fq.src });
      let n = 0;
      for (let i = 0; i < 600; i++) {
        if (S.fres?.tok !== my) return;
        const j = await api(`/api/flex/job?id=${id}&n=${n}`);
        if (S.fres?.tok !== my) return;
        n = j.n; S.fres.offers.push(...j.offers); Object.assign(S.fres, { state: j.state, done: j.done, total: j.total, notes: j.notes, countries: j.countries });
        if ($('#fres')) drawFlex();
        if (j.state === 'done') return;
        await new Promise((r) => setTimeout(r, 3000));
      }
    } catch (e) { if (S.fres?.tok === my) { S.fres.state = 'error'; S.fres.err = e.message; if ($('#fres')) drawFlex(); } }
  }
  function dedupe(L) {
    const seen = new Map(); const out = [];
    for (const x of L) {
      const k = `${x.src}|${(x.name || '').toLowerCase().replace(/[^a-z0-9]/g, '')}|${x.dest || x.cc}`;
      const y = seen.get(k);
      if (y) { y.more = (y.more || 0) + 1; (y.alts ||= []).length < 6 && y.alts.push({ id: x.id, op: x.op, dep: x.dep, ret: x.ret, nights: x.nights, ppp: x.ppp, frm: x.from, board: x.board, url: x.url }); continue; }
      const c = { ...x, frm: x.from, alts: [], more: 0 }; seen.set(k, c); out.push(c);
    }
    return out;
  }
  function drawFlex() {
    const R = S.fres; const el = $('#fres'); if (!el || !R) return;
    const SORT = { price: (a, b) => a.total - b.total, warm: (a, b) => (b.climate?.tmax ?? -99) - (a.climate?.tmax ?? -99) || a.total - b.total, rating: (a, b) => (b.rating || 0) - (a.rating || 0) || a.total - b.total, night: (a, b) => a.total / a.nights - b.total / b.nights, date: (a, b) => a.dep.localeCompare(b.dep) || a.total - b.total };
    let L = R.offers.filter((x) => (!R.board || x.bcl === R.board) && (!R.stars || (x.stars || 0) >= R.stars - 0.25) && (!R.src || x.src === R.src) && (!R.dest || (x.dest || 'cc:' + x.cc) === R.dest));
    L = [...L].sort(SORT[R.sort]); L = dedupe(L);
    // Ranking kierunków: najtańsza oferta w każdym miejscu, z temperaturą
    const G = new Map();
    for (const x of R.offers) { const k = x.dest || 'cc:' + x.cc; const g = G.get(k); if (!g || x.total < g.total) G.set(k, { k, total: x.total, name: x.climate?.name || cname(x.cc), c: x.climate, n: (g?.n || 0) + 1 }); else g.n++; }
    const D = [...G.values()].sort((a, b) => (b.c?.tmax ?? -99) - (a.c?.tmax ?? -99) || a.total - b.total).slice(0, 14);
    const busy = R.state === 'running'; const pct = R.total ? Math.round((R.done / R.total) * 100) : 3;
    el.innerHTML = `<div class="wcard tbar">
      ${busy ? `<p class="hint"><span class="tspin"></span> Sprawdzam źródła: ${R.done} z ${R.total || '…'}. Znalezione: ${R.offers.length}. Możesz już przeglądać.</p><div class="bar dbar"><i style="width:${pct}%"></i></div>` : ''}
      ${R.state === 'error' ? `<p class="hint">${esc(R.err)}</p>` : ''}
      ${!busy && R.state === 'done' ? `<p class="hint">Sprawdzone ${R.total} źródeł${R.countries?.length ? ` w krajach: ${R.countries.map(cname).join(', ')}` : ''}. ${R.offers.length} ofert.</p>` : ''}
      ${(R.notes || []).map((n) => `<p class="hint">${esc(n)}</p>`).join('')}
      ${D.length ? `<h3>Gdzie najcieplej i za ile</h3><div class="drank">${D.map((g) => `<button data-gd="${esc(g.k)}" class="${R.dest === g.k ? 'on' : ''}"><span>${esc(g.name)}</span><span>${g.c ? `☀ ${g.c.tmax}°C${g.c.sea != null ? ` · morze ${g.c.sea}°C` : ''}` : '<small>brak danych o klimacie</small>'}</span><b>od ${zl(g.total)}</b></button>`).join('')}</div>${R.dest ? '<button class="sm tbuy" id="gdall">Pokaż wszystkie kierunki</button>' : ''}` : ''}
      <div class="seg" id="fsort">${[['price', 'Najtaniej'], ['warm', 'Najcieplej'], ['rating', 'Opinie'], ['night', 'Za noc']].map(([k, l]) => `<button data-fs="${k}" aria-pressed="${R.sort === k}">${l}</button>`).join('')}</div>
      <div class="pills dark">${[['', 'Każde'], ...BC].map(([k, l]) => `<button data-fb="${k}" class="${R.board === k ? 'on' : ''}">${l}</button>`).join('')}</div>
      <div class="pills dark">${[[0, 'Każdy hotel'], [3, '3★+'], [4, '4★+'], [5, '5★']].map(([k, l]) => `<button data-fst="${k}" class="${R.stars === k ? 'on' : ''}">${l}</button>`).join('')}${[['', 'Wszystko'], ['biuro', 'Biura'], ['diy', 'Lot + hotel']].map(([k, l]) => `<button data-fsr="${k}" class="${R.src === k ? 'on' : ''}">${l}</button>`).join('')}</div>
      <p class="hint">${L.length} ${L.length === 1 ? 'oferta' : 'ofert'} (ten sam hotel w kilku terminach liczę raz). Cena za całość dla 2 dorosłych.</p>
      ${!busy && R.offers.length ? '<button class="sm tbuy" id="falert">Powiadamiaj mnie o nowych ofertach w tych datach</button>' : ''}</div>
      ${!L.length && !busy ? `<div class="wcard emptyc"><img src="art/e/brak.jpg" alt="" onerror="this.remove()"><h3>Nic nie znalazłem</h3><p>Poszerz daty (± dni), wybierz więcej lotnisk albo obniż próg temperatury.</p></div>` : ''}
      ${L.slice(0, R.show).map(card).join('')}
      ${L.length > R.show ? `<button class="btn line small lightb" id="fmore">Pokaż kolejne (${L.length - R.show})</button>` : ''}`;
    $$('[data-fs]').forEach((b) => { b.onclick = () => { R.sort = b.dataset.fs; drawFlex(); }; });
    $$('[data-fb]').forEach((b) => { b.onclick = () => { R.board = b.dataset.fb; R.show = 30; drawFlex(); }; });
    $$('[data-fst]').forEach((b) => { b.onclick = () => { R.stars = +b.dataset.fst; R.show = 30; drawFlex(); }; });
    $$('[data-fsr]').forEach((b) => { b.onclick = () => { R.src = b.dataset.fsr; R.show = 30; drawFlex(); }; });
    $$('[data-gd]').forEach((b) => { b.onclick = () => { R.dest = R.dest === b.dataset.gd ? '' : b.dataset.gd; R.show = 30; drawFlex(); }; });
    const ga = $('#gdall'); if (ga) ga.onclick = () => { R.dest = ''; drawFlex(); };
    const fm = $('#fmore'); if (fm) fm.onclick = () => { R.show += 30; drawFlex(); };
    const fa = $('#falert'); if (fa) fa.onclick = () => { const fq = S.fq; const [n1, n2] = nightsRange(fq); alertAdd({ dfrom: addD(fq.dfrom, -fq.flex), dto: addD(fq.dfrom, +fq.flex), rmax: addD(fq.dto, +fq.flex), nmin: n1, nmax: n2, from: fq.from.join(','), zone: fq.zone.join(','), warm: fq.warm || '', src: fq.src.length === 1 ? fq.src[0] : '' }, `Wyjazd ${dateL(fq.dfrom)} – ${dateL(fq.dto)}`); };
    bindCards(L.slice(0, R.show));
  }
  return { viewDeals, viewFlex };
}
