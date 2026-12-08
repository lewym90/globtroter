// Kalendarz lotów (osobna zakładka „Loty”): skąd (lotnisko, kilka, cała Polska) → dokąd (lotnisko, miasto, region, kraj),
// cena na każdy dzień osobno dla wylotu i powrotu, tabela wylot × powrót ±3 dni i sprawdzenie konkretnych lotów.
export function initFares(X) {
  const { S, app, $, $$, esc, url, zl, toast, api, load, save, I, dateL, pageTop, tabbar, bindNav, setBackdrop, heroNow, data, MONTHS } = X;
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const addD = (s, n) => { const d = new Date(s + 'T12:00'); d.setDate(d.getDate() + n); return iso(d); };
  const diff = (a, b) => Math.round((new Date(b + 'T12:00') - new Date(a + 'T12:00')) / 864e5);
  const DOW = ['pn', 'wt', 'śr', 'cz', 'pt', 'so', 'nd'];
  const monL = (ym) => `${MONTHS[+ym.slice(5) - 1][0].toUpperCase()}${MONTHS[+ym.slice(5) - 1].slice(1)} ${ym.slice(0, 4)}`;
  const norm = (t) => String(t || '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/ł/g, 'l');
  const city = (c) => ({ WMI: 'Warszawa-Modlin', RDO: 'Radom' })[c] || PLC.find((p) => p[0] === c)?.[1] || S.fp?.airports.find((a) => a[0] === c)?.[1] || c;
  const osL = (n) => (n === 1 ? 'osobę' : n < 5 ? 'osoby' : 'osób');
  // Polskie lotniska jako miasta (Warszawa = Chopin, Modlin, Radom)
  const PLC = [['WAW', 'Warszawa'], ['KRK', 'Kraków'], ['KTW', 'Katowice'], ['GDN', 'Gdańsk'], ['WRO', 'Wrocław'], ['POZ', 'Poznań'], ['RZE', 'Rzeszów'], ['LUZ', 'Lublin'], ['BZG', 'Bydgoszcz'], ['LCJ', 'Łódź'], ['SZZ', 'Szczecin'], ['SZY', 'Olsztyn-Mazury'], ['IEG', 'Zielona Góra']];
  const months = () => { const out = []; const d0 = new Date(); for (let i = 0; i < 11; i++) { const d = new Date(d0.getFullYear(), d0.getMonth() + i, 1); out.push(iso(d).slice(0, 7)); } return out; };
  const FQ0 = () => ({ from: [], to: null, ym: months()[0], direct: false, adults: 2 });

  async function viewFares() {
    setBackdrop({ photo: heroNow()?.src, dim: true, strong: true });
    const q = S.lq || (S.lq = load('lq', null) || FQ0());
    if (!months().includes(q.ym)) q.ym = months()[0];
    app.innerHTML = `<section class="tabpage">${pageTop('Loty', 'Kalendarz cen: zobacz, który dzień wylotu i powrotu jest najtańszy.')}
      <div class="wcard tform" id="lform"><p class="hint"><span class="tspin"></span> Wczytuję lotniska…</p></div><div id="lres"></div></section>${tabbar('fly')}`;
    bindNav(); app.scrollTop = 0;
    try { await data(); if (!S.fp) S.fp = await api('/api/fares/places'); } catch (e) { $('#lform').innerHTML = `<p>${esc(e.message)}</p>`; return; }
    drawForm();
    if (S.lres && S.lres.key === lkey(q)) drawRes();
  }
  const lkey = (q) => JSON.stringify([q.from, q.to, q.ym, q.direct]);
  function suggest(t) {
    const n = norm(t).trim(); if (n.length < 2) return [];
    const P = S.fp; const out = [];
    const hit = (s) => norm(s).includes(n);
    for (const [c, nm, k] of P.countries) if (hit(nm)) out.push({ type: 'cc', id: c, label: nm, sub: `cały kraj, ${k} lotnisk` });
    for (const [id, nm, L] of P.regions) if (hit(nm)) out.push({ type: 'region', id, label: nm, sub: L.join(', ') });
    for (const [id, nm, L] of P.dests) if (hit(nm) && L.length) out.push({ type: 'dest', id, label: nm, sub: L.join(', ') });
    for (const [c, ct, nm, cc] of P.airports) if (cc !== 'PL' && (hit(ct) || hit(nm) || norm(c) === n)) out.push({ type: 'air', id: c, label: `${ct || nm} (${c})`, sub: nm });
    return out.slice(0, 12);
  }
  function drawForm() {
    const q = S.lq;
    const chip = (v, l, on) => `<button class="chip" data-lf="${v}" aria-pressed="${on}">${esc(l)}</button>`;
    $('#lform').innerHTML = `
      <label>Skąd</label><div class="chips">${chip('PL', 'Cała Polska', !q.from.length)}${PLC.filter(([c]) => S.fp.pl.some((p) => p[0] === c)).map(([c, n]) => chip(c, n, q.from.includes(c))).join('')}</div>
      <label for="lto">Dokąd</label>
      ${q.to ? `<div class="lto"><span><b>${esc(q.to.label)}</b><small>${esc(q.to.sub || '')}</small></span><button class="sm tbuy" id="ltox">Zmień</button></div>` : `<input type="search" id="lto" placeholder="Kraj, region, miasto albo lotnisko, np. Hiszpania, Kanary, Teneryfa" autocomplete="off"><div id="lsug" class="lsug"></div>`}
      <div class="two"><label>Miesiąc wylotu<select id="lym">${months().map((m) => `<option value="${m}" ${m === q.ym ? 'selected' : ''}>${monL(m)}</option>`).join('')}</select></label>
        <label>Osoby<select id="lad">${[1, 2, 3, 4, 5, 6].map((n) => `<option value="${n}" ${n === q.adults ? 'selected' : ''}>${n} ${n === 1 ? 'dorosły' : 'dorosłych'}</option>`).join('')}</select></label></div>
      <label class="switch"><input type="checkbox" id="ldir" ${q.direct ? 'checked' : ''}> Tylko loty bez przesiadek</label>
      <button class="btn" id="lgo">${I.search} Pokaż kalendarz cen</button>
      <p class="hint">Ceny w kalendarzu to najniższe ceny za 1 osobę w jedną stronę (Google Flights: wszystkie linie, oraz Ryanair). Po wybraniu dat sprawdzę konkretne loty i cenę dla wszystkich.</p>`;
    $$('[data-lf]').forEach((b) => { b.onclick = () => { const v = b.dataset.lf; q.from = v === 'PL' ? [] : q.from.includes(v) ? q.from.filter((x) => x !== v) : [...q.from, v]; save('lq', q); drawForm(); }; });
    $('#lym').onchange = () => { q.ym = $('#lym').value; save('lq', q); };
    $('#lad').onchange = () => { q.adults = +$('#lad').value; save('lq', q); };
    $('#ldir').onchange = () => { q.direct = $('#ldir').checked; save('lq', q); };
    const x = $('#ltox'); if (x) x.onclick = () => { q.to = null; save('lq', q); drawForm(); $('#lto')?.focus(); };
    const inp = $('#lto');
    if (inp) inp.oninput = () => {
      const L = suggest(inp.value);
      $('#lsug').innerHTML = L.map((s, i) => `<button data-sg="${i}"><b>${esc(s.label)}</b><small>${esc(s.sub)}</small></button>`).join('') || (inp.value.trim().length >= 2 ? '<p class="hint">Nie znam takiego miejsca. Wpisz kraj, wyspę, miasto albo kod lotniska.</p>' : '');
      $$('[data-sg]').forEach((b) => { b.onclick = () => { q.to = L[+b.dataset.sg]; save('lq', q); drawForm(); }; });
    };
    $('#lgo').onclick = () => { if (!q.to) return toast('Wpisz, dokąd lecisz.'); go(); };
  }
  async function go() {
    const q = S.lq; const my = Symbol();
    S.lres = { key: lkey(q), tok: my, state: 'running', out: {}, back: {}, done: 0, total: 0, label: 'Start', dep: null, ret: null };
    drawRes();
    try {
      const { id } = await api('/api/fares', { from: q.from, to: { type: q.to.type, id: q.to.id }, ym: q.ym, direct: q.direct });
      for (let i = 0; i < 300; i++) {
        if (S.lres?.tok !== my) return;
        const j = await api('/api/fares/job?id=' + id);
        if (S.lres?.tok !== my) return;
        Object.assign(S.lres, { state: j.state, out: j.out, back: j.back, done: j.done, total: j.total, label: j.label, name: j.name, err: j.error, empty: j.empty, gdown: j.gdown, ym: j.ym, from: j.from });
        if ($('#lres')) drawRes();
        if (j.state === 'done') return;
        await new Promise((r) => setTimeout(r, 2500));
      }
    } catch (e) { if (S.lres?.tok === my) { S.lres.state = 'done'; S.lres.err = e.message; drawRes(); } }
  }
  const minOf = (L) => (L && L.length ? L.reduce((a, b) => (b[2] < a[2] ? b : a)) : null);
  // Najtańsza para wylot + powrót na te same lotniska (tam: o→d, powrót: d→o)
  function combo(R, dep, ret) {
    let best = null;
    for (const a of R.out[dep] || []) for (const b of R.back[ret] || []) {
      if (b[0] !== a[1] || b[1] !== a[0]) continue;
      const t = a[2] + b[2]; if (!best || t < best.t) best = { t, o: a[0], d: a[1], p1: a[2], p2: b[2], s1: a[3], s2: b[3] };
    }
    return best;
  }
  function calHtml(days, M, from, to, sel, kind, pick) {
    const P = Object.values(M).map((L) => minOf(L)?.[2]).filter(Boolean).sort((a, b) => a - b);
    const q1 = P[Math.floor(P.length / 3)] || 0, q2 = P[Math.floor((P.length * 2) / 3)] || 0;
    const start = new Date(from + 'T12:00'); const lead = (start.getDay() + 6) % 7;
    let h = `<div class="lcal">${DOW.map((d) => `<b>${d}</b>`).join('')}${'<i></i>'.repeat(lead)}`;
    for (let s = from; s <= to; s = addD(s, 1)) {
      const m = minOf(M[s]); const p = m?.[2]; const cls = !p ? 'none' : p <= q1 ? 'lo' : p <= q2 ? 'mid' : 'hi';
      const first = s.slice(8) === '01' || s === from;
      const dis = pick && !pick(s);
      h += `<button class="${cls}${sel === s ? ' sel' : ''}" data-${kind}="${s}" ${!p || dis ? 'disabled' : ''}><span>${+s.slice(8)}${first ? `<em>${MONTHS[+s.slice(5, 7) - 1].slice(0, 3)}</em>` : ''}</span>${p ? `<strong>${p}</strong><small>${esc(m[0])}→${esc(m[1])}</small>` : '<small>–</small>'}</button>`;
    }
    return h + '</div>';
  }
  function drawRes() {
    const R = S.lres; const el = $('#lres'); if (!el || !R) return; const q = S.lq;
    const busy = R.state === 'running';
    const ym = R.ym || q.ym; const y = +ym.slice(0, 4), m = +ym.slice(5, 7);
    const today = iso(new Date()); const a = [`${ym}-01`, addD(today, 1)].sort()[1]; const e = iso(new Date(y, m, 0, 12));
    const eb = addD(e, 21);
    const nOut = Object.keys(R.out).length;
    let html = `<div class="wcard">${busy ? `<p class="hint"><span class="tspin"></span> ${esc(R.label || 'Liczę')}${R.total ? `: ${R.done} z ${R.total}` : ''}. Ceny pojawiają się na bieżąco.</p>` : ''}
      ${R.err ? `<p>${esc(R.err)}</p>` : ''}${R.empty ? '<p>Nie znalazłem lotów na tej trasie w tym miesiącu. Spróbuj innego miesiąca, lotniska albo wyłącz „tylko bez przesiadek”.</p>' : ''}
      ${R.gdown ? '<p class="hint">Google Flights chwilowo nie odpowiadał: część cen może brakować (Ryanair jest).</p>' : ''}
      <h3>Wylot: ${esc(R.name || q.to?.label || '')}</h3><p class="hint">${R.dep ? `Wybrany: ${dateL(R.dep)}. ` : 'Dotknij dnia wylotu. '}Kolor: zielony najtańsze, czerwony najdroższe dni.</p>
      ${nOut || !busy ? calHtml(null, R.out, a, e, R.dep, 'ld') : ''}</div>`;
    if (R.dep) {
      html += `<div class="wcard"><h3>Powrót</h3><p class="hint">${R.ret ? `Wybrany: ${dateL(R.ret)}, ${diff(R.dep, R.ret)} nocy.` : 'Dotknij dnia powrotu.'} Ceny powrotu do lotniska, z którego lecisz.</p>
        ${calHtml(null, R.back, addD(R.dep, 1), eb, R.ret, 'lr', (s) => !!combo(R, R.dep, s))}</div>`;
    }
    if (R.dep && R.ret) {
      const c = combo(R, R.dep, R.ret);
      const D = [-3, -2, -1, 0, 1, 2, 3];
      const cells = []; let lo = Infinity;
      for (const i of D) { const row = []; for (const j of D) { const d1 = addD(R.dep, i), d2 = addD(R.ret, j); const x = d2 > d1 ? combo(R, d1, d2) : null; row.push([d1, d2, x]); if (x && x.t < lo) lo = x.t; } cells.push(row); }
      html += `<div class="wcard"><h3>Twoje daty</h3>${c ? `<div class="kv"><span>Wylot ${dateL(R.dep)}<br><small>${esc(city(c.o))} → ${esc(city(c.d))}, ${c.s1 === 'FR' ? 'Ryanair' : 'Google Flights'}</small></span><b>${zl(c.p1)}</b></div>
        <div class="kv"><span>Powrót ${dateL(R.ret)}<br><small>${esc(city(c.d))} → ${esc(city(c.o))}, ${c.s2 === 'FR' ? 'Ryanair' : 'Google Flights'}</small></span><b>${zl(c.p2)}</b></div>
        <div class="kv"><span><b>Razem za osobę</b><br><small>${q.adults > 1 ? `za ${q.adults} ${osL(q.adults)} około ${zl(c.t * q.adults)}` : ''}</small></span><b>${zl(c.t)}</b></div>
        <button class="btn small" id="lchk">Sprawdź konkretne loty i kup</button><div id="lchkres"></div>` : '<p>Na te daty nie ma lotu tam i z powrotem przez te same lotniska. Wybierz inny dzień powrotu.</p>'}</div>
        <div class="wcard"><h3>Porównaj daty (±3 dni)</h3><p class="hint">Cena za osobę tam i z powrotem. Wiersze: wylot, kolumny: powrót. Najtańsza na zielono, dotknij, żeby wybrać.</p>
        <div class="lmx"><table><tr><th></th>${D.map((j) => `<th>${dateL(addD(R.ret, j)).replace(/ .*/, '')}<small>${DOW[(new Date(addD(R.ret, j) + 'T12:00').getDay() + 6) % 7]}</small></th>`).join('')}</tr>
        ${cells.map((row, i) => `<tr><th>${dateL(addD(R.dep, D[i])).replace(/ .*/, '')}<small>${DOW[(new Date(addD(R.dep, D[i]) + 'T12:00').getDay() + 6) % 7]}</small></th>${row.map(([d1, d2, x]) => `<td>${x ? `<button data-mx="${d1}|${d2}" class="${x.t === lo ? 'lo' : ''}${d1 === R.dep && d2 === R.ret ? ' sel' : ''}">${x.t}</button>` : '–'}</td>`).join('')}</tr>`).join('')}</table></div>
        <p class="hint">Daty wylotu ${dateL(addD(R.dep, -3))} – ${dateL(addD(R.dep, 3))}, powrotu ${dateL(addD(R.ret, -3))} – ${dateL(addD(R.ret, 3))}. Dni spoza wybranego miesiąca mogą nie mieć cen.</p></div>`;
    }
    el.innerHTML = html;
    $$('[data-ld]').forEach((b) => { b.onclick = () => { R.dep = b.dataset.ld; if (R.ret && (R.ret <= R.dep || !combo(R, R.dep, R.ret))) R.ret = null; R.chk = null; drawRes(); }; });
    $$('[data-lr]').forEach((b) => { b.onclick = () => { R.ret = b.dataset.lr; R.chk = null; drawRes(); $('#lchk')?.scrollIntoView({ block: 'center', behavior: 'smooth' }); }; });
    $$('[data-mx]').forEach((b) => { b.onclick = () => { const [d1, d2] = b.dataset.mx.split('|'); R.dep = d1; R.ret = d2; R.chk = null; drawRes(); }; });
    const ck = $('#lchk'); if (ck) ck.onclick = () => check();
    if (R.chk) drawCheck();
  }
  async function check() {
    const R = S.lres; const c = combo(R, R.dep, R.ret); if (!c) return;
    R.chk = { state: 'run' }; drawCheck();
    try { R.chk = { state: 'ok', ...(await api('/api/fares/check', { o: c.o, d: c.d, dep: R.dep, ret: R.ret, adults: S.lq.adults, direct: S.lq.direct })) }; }
    catch (e) { R.chk = { state: 'err', err: e.message }; }
    drawCheck();
  }
  const legL = (f) => { const L = f.legs; const a = L[0], z = L[L.length - 1]; return `${a.dep.slice(11, 16)} ${esc(a.from)} → ${z.arr.slice(11, 16)} ${esc(z.to)}${z.arr.slice(0, 10) !== a.dep.slice(0, 10) ? ' (+1)' : ''}, ${esc([...new Set(L.map((l) => l.airlineName))].join(', '))}, ${L.length > 1 ? `${L.length - 1} ${L.length === 2 ? 'przesiadka' : 'przesiadki'}` : 'bez przesiadek'}`; };
  function drawCheck() {
    const R = S.lres; const el = $('#lchkres'); if (!el || !R.chk) return; const k = R.chk;
    if (k.state === 'run') { el.innerHTML = '<p class="hint"><span class="tspin"></span> Sprawdzam konkretne loty. To trwa do kilkunastu sekund.</p>'; return; }
    if (k.state === 'err') { el.innerHTML = `<p class="hint">${esc(k.err)}</p>`; return; }
    const c = combo(R, R.dep, R.ret);
    el.innerHTML = `${k.flights.length ? k.flights.map((f, i) => `<div class="lfl${i ? '' : ' best'}"><div><small>Tam ${dateL(R.dep)}</small><p>${legL(f.out)}</p><small>Powrót ${dateL(R.ret)}</small><p>${legL(f.back)}</p></div><b>${zl(f.total)}<small>za ${k.adults} ${osL(k.adults)}${f.separate ? ', dwa bilety' : ''}</small></b></div>`).join('')
      : '<p>Teraz nie widzę lotów na te daty (mogły się wyprzedać). Wybierz inny dzień.</p>'}
      <p class="hint">Źródło: ${esc(k.source)}${k.age > 600 ? `, ceny sprzed ${Math.round(k.age / 60)} min` : ''}. Cena z bagażem podręcznym; walizka zwykle za dopłatą.</p>
      <div class="linkset">${k.links.map((l) => `<a class="btn line small" href="${url(l.url)}" target="_blank" rel="noopener">${esc(l.site)}</a>`).join('')}</div>
      ${c ? `<a class="btn line small" href="${url(`https://www.booking.com/searchresults.pl.html?ss=${encodeURIComponent(city(c.d))}&checkin=${R.dep}&checkout=${R.ret}&group_adults=${k.adults}&no_rooms=1&selected_currency=PLN`)}" target="_blank" rel="noopener">${I.bed} Hotele w: ${esc(city(c.d))}</a>` : ''}`;
  }
  return { viewFares };
}
