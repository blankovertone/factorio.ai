"""Zelfstandige HTML-viewer voor een episode-trace.

Geen dependencies en geen internet: één bestand dat je in een browser opent.
De trace-JSON wordt in de pagina gebakken, zodat hij niet los kan raken.

Twee weergaven, met `s` om te wisselen:

* **sprites** -- de item-iconen van de wiki uit `data/sprites/`. Die staan
  buiten git (auteursrechtelijk, zie `scripts/fetch_sprites.py`), dus ze
  worden per **relatief pad** geladen en niet in de pagina gebakken.
  Ontbreken ze, dan schakelt de pagina zelf terug naar letters.
* **letters** -- dezelfde 3-tekencode als `explain.render_grid()`. Wat je in
  de terminal leest en wat je in de browser ziet is dan identiek, en dat is
  het punt: anders praat je langs elkaar heen bij het nakijken.

Richting in spritemodus: de **belt** draait mee met zijn richting, want de
pijlen zitten in het plaatje zelf. **Drill en inserter** krijgen daarnaast
een expliciete pijl aan de rand van de cel -- hun iconen zijn
inventaris-renders zonder betrouwbare oriëntatie, en op 48 pixels is een
gedraaid icoon niet af te lezen. De pijl is de bron van waarheid.
"""

import json

SPRITE_PAD = "../../data/sprites"

_TEMPLATE = """<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>factosim — __TITEL__</title>
<style>
  :root {
    --bg: #ffffff; --fg: #1a1a1a; --zacht: #666; --lijn: #d8d8d8;
    --cel: #fafafa; --erts: #f0e2c0; --paneel: #f5f5f5; --accent: #2f6feb;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #16181c; --fg: #e8e8e8; --zacht: #9aa0a6; --lijn: #3a3f45;
      --cel: #1f2226; --erts: #4a3f24; --paneel: #1c1f23; --accent: #6ea8fe;
    }
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 1.5rem; background: var(--bg); color: var(--fg);
    font: 15px/1.5 -apple-system, "Segoe UI", system-ui, sans-serif;
  }
  h1 { font-size: 1.25rem; margin: 0 0 .25rem; }
  .sub { color: var(--zacht); margin: 0 0 1.25rem; font-size: .9rem; }
  .wrap { display: flex; flex-wrap: wrap; gap: 1.5rem; align-items: flex-start; }
  .kolom { min-width: 0; }
  .bord { overflow-x: auto; }
  table { border-collapse: collapse; font-family: ui-monospace, Consolas, monospace; }
  th { color: var(--zacht); font-weight: 500; font-size: .75rem; padding: 2px 4px; }
  td {
    width: 3rem; height: 3rem; text-align: center; border: 1px solid var(--lijn);
    background: var(--cel); font-size: .85rem; white-space: pre; letter-spacing: .04em;
    position: relative; padding: 0; vertical-align: middle;
  }
  td.erts { background: var(--erts); }
  /* ertstextuur alleen als achtergrond; entiteiten liggen erbovenop */
  body.sprites td.erts::before {
    content: ''; position: absolute; inset: 0; opacity: .55;
    background: url('__SPRITEPAD__/erts_tegel.png') center/cover no-repeat;
  }
  /* onder een entiteit dimmen, anders vecht de ondergrond met het gebouw */
  body.sprites td.erts.gevuld::before { opacity: .22; }
  td.gevuld { font-weight: 600; }
  td.nieuw { outline: 2px solid var(--accent); outline-offset: -2px; z-index: 3; }

  .sp { position: absolute; inset: 2px; width: calc(100% - 4px);
        height: calc(100% - 4px); object-fit: contain; image-rendering: auto; }
  /* stuk van een multi-tile sprite: geen marge, anders zie je naden */
  .sp.deel { inset: 0; width: 100%; height: 100%;
             background-repeat: no-repeat; }
  .it { position: absolute; left: 50%; top: 50%; width: 52%; height: 52%;
        transform: translate(-50%, -50%); object-fit: contain;
        filter: drop-shadow(0 0 2px rgba(0,0,0,.8)); }
  .buf { position: absolute; right: 1px; bottom: 0; font-size: .7rem;
         font-weight: 700; color: #fff; background: rgba(0,0,0,.65);
         border-radius: 3px; padding: 0 3px; line-height: 1.3; }
  .pijl { position: absolute; font-size: .8rem; font-weight: 700; line-height: 1;
          color: #fff; background: var(--accent); border-radius: 3px;
          padding: 0 2px; }
  .pijl.p0 { top: 0; left: 50%; transform: translateX(-50%); }
  .pijl.p1 { right: 0; top: 50%; transform: translateY(-50%); }
  .pijl.p2 { bottom: 0; left: 50%; transform: translateX(-50%); }
  .pijl.p3 { left: 0; top: 50%; transform: translateY(-50%); }

  .paneel {
    background: var(--paneel); border: 1px solid var(--lijn); border-radius: 8px;
    padding: .9rem 1.1rem; max-width: 30rem;
  }
  .paneel h2 { font-size: .8rem; text-transform: uppercase; letter-spacing: .06em;
               color: var(--zacht); margin: 0 0 .5rem; font-weight: 600; }
  .paneel + .paneel { margin-top: 1rem; }
  .paneel ul { margin: 0; padding-left: 1.1rem; }
  .paneel li { margin: .15rem 0; }
  .balk { display: flex; align-items: center; gap: .75rem; margin: 0 0 1rem; flex-wrap: wrap; }
  input[type=range] { flex: 1 1 14rem; accent-color: var(--accent); }
  button {
    font: inherit; padding: .3rem .8rem; border-radius: 6px; cursor: pointer;
    border: 1px solid var(--lijn); background: var(--cel); color: var(--fg);
  }
  button:hover { border-color: var(--accent); }
  .actie { font-size: 1rem; margin: 0 0 .35rem; }
  .actie code { background: var(--paneel); padding: .1rem .35rem; border-radius: 4px; }
  .meta { color: var(--zacht); font-size: .85rem; margin: 0 0 1rem; }
  .fout { color: #d64545; font-weight: 600; }
  .legenda { font-family: ui-monospace, Consolas, monospace; font-size: .8rem;
             white-space: pre-wrap; margin: 0; color: var(--zacht); }
  .groot { font-size: 1.6rem; font-weight: 600; }
  .waarschuwing { background: #f0e2c0; color: #4a3a10; border-radius: 6px;
                  padding: .5rem .8rem; margin: 0 0 1rem; font-size: .85rem; }
  .sleutel { display: flex; align-items: center; gap: .5rem; margin: .25rem 0; }
  .sleutel img { width: 1.6rem; height: 1.6rem; object-fit: contain; }
  body.letters .alleen-sprites { display: none; }
  body.sprites .alleen-letters { display: none; }
</style>
</head>
<body class="sprites">
<h1>__TITEL__</h1>
<p class="sub" id="sub"></p>
<p class="waarschuwing" id="waarschuwing" style="display:none"></p>

<div class="balk">
  <button id="vorige">&larr; vorige</button>
  <input type="range" id="schuif" min="0" value="0" step="1">
  <button id="volgende">volgende &rarr;</button>
  <button id="modus">letters (s)</button>
  <span id="stapnr" class="meta" style="margin:0"></span>
</div>

<p class="actie" id="actie"></p>
<p class="meta" id="meta"></p>

<div class="wrap">
  <div class="kolom bord"><div id="grid"></div></div>
  <div class="kolom">
    <div class="paneel">
      <h2>Afgeleverd in de kist</h2>
      <p class="groot" id="kist" style="margin:.2rem 0"></p>
      <p class="meta" style="margin:0" id="ertstekst"></p>
    </div>
    <div class="paneel alleen-sprites">
      <h2>Hoe je een cel leest</h2>
      <div id="sleutels"></div>
      <p class="meta" style="margin:.6rem 0 0">
        <strong>Belt</strong> en <strong>drill</strong> draaien mee met hun
        richting: de belt heeft zijn pijlen in het plaatje, de drill zijn
        uitvoerbak (die zit op het icoon boven in het midden, dus noord).
        <strong>Drill</strong> en <strong>inserter</strong> krijgen daarnaast
        een blauwe pijl aan de rand — die wijst naar de tegel waar hij op
        uitvoert. Een cijfer rechtsonder is de uitvoerbuffer van een machine.
      </p>
    </div>
    <div class="paneel alleen-letters">
      <h2>Hoe je een cel leest</h2>
      <p class="legenda">[entiteit][richting][inhoud]

 .   lege tegel
 :   lege tegel met erts eronder
 D   drill        b   belt
 i   inserter     F   furnace
 A   assembler    C   chest

 ^ noord   &gt; oost   v zuid   &lt; west

 inhoud op een belt: o erts, p plaat,
 g tandwiel, . leeg
 inhoud in een machine: aantal items
 in de uitvoerbuffer</p>
    </div>
    <div class="paneel">
      <h2>Spelregels van deze run</h2>
      <ul id="regels"></ul>
    </div>
    <div class="paneel">
      <h2>Beurt en beloning</h2>
      <ul id="opzet"></ul>
    </div>
  </div>
</div>

<script id="trace" type="application/json">__TRACE__</script>
<script>
const T = JSON.parse(document.getElementById('trace').textContent);
const PAD = '__SPRITEPAD__';

const ENT   = ['.', 'D', 'b', 'i', 'F', 'A', 'C'];
const NAAM  = ['leeg', 'drill', 'belt', 'inserter', 'furnace', 'assembler', 'chest'];
const DIRC  = ['\\u2191', '\\u2192', '\\u2193', '\\u2190'];
const ITEMC = ['.', 'o', 'p', 'g'];
const RICHTBAAR = new Set([1, 2, 3]);          // drill, belt, inserter
const MACHINE   = new Set([1, 4, 5]);          // drill, furnace, assembler
const SPRITE    = {1:'drill', 2:'belt', 3:'inserter', 4:'furnace', 5:'assembler', 6:'chest'};
const ITEMSP    = {1:'erts', 2:'plaat', 3:'tandwiel'};

// Types die meedraaien met hun richting, met de richting die op het plaatje
// zelf staat afgebeeld. Belt: de pijlen wijzen naar rechts, dus oost. Drill:
// de uitvoerbak zit boven in het midden, dus noord -- en dat is precies de
// tegel waar hij op duwt (SPELREGELS N10).
const NATIEF = {1: 0, 2: 1};                   // drill -> noord, belt -> oost
// Types die een expliciete pijl krijgen. De inserter blijft rechtop: zijn
// icoon is een inventaris-render zonder afleesbare oriëntatie.
const BADGE  = new Set([1, 3]);

function celLetters(s, y, x) {
  const e = s.ent[y][x];
  if (e === 0) return T.erts[y][x] ? ' : ' : ' . ';
  const d = RICHTBAAR.has(e) ? ENT_DIR(s.dir[y][x]) : ' ';
  let inhoud = '.';
  if (e === 2) inhoud = ITEMC[s.item[y][x]];
  else if (MACHINE.has(e)) {
    const uit = s.buf_out[y][x];
    inhoud = uit > 9 ? '+' : (uit > 0 ? String(uit) : '.');
  }
  return ENT[e] + d + inhoud;
}
function ENT_DIR(d) { return ['^', '>', 'v', '<'][d]; }

function celSprites(s, y, x) {
  const e = s.ent[y][x];
  if (e === 0) return '';
  const d = s.dir[y][x];
  const [gh, gw] = T.groottes[e] || [1, 1];

  // Positie van deze cel BINNEN de footprint. Een 3x3-drill is één machine,
  // geen negen -- dus we snijden de sprite in stukken en elke cel toont zijn
  // eigen stuk. Zonder dit staan er negen drills op het bord.
  const a = s.anker[y][x];
  const ay = Math.floor(a / T.breedte), ax = a % T.breedte;
  const dy = y - ay, dx = x - ax;

  let h;
  if (gh === 1 && gw === 1) {
    const rot = (e in NATIEF)
      ? ` style="transform:rotate(${((d - NATIEF[e]) * 90 + 360) % 360}deg)"` : '';
    h = `<img class="sp" src="${PAD}/${SPRITE[e]}.png" alt="${NAAM[e]}"${rot}>`;
  } else {
    // Een multi-tile sprite roteren doe je in twee stappen: elke cel pakt
    // een ANDER stuk van het plaatje, en draait dat stuk daarna zelf. Alleen
    // samen levert dat één gedraaide machine op in plaats van negen losse.
    //
    // Werkt op vierkante footprints -- drill 3x3, furnace 2x2, assembler
    // 3x3, dus alle drie. Bij een niet-vierkante zou de footprint zelf van
    // vorm veranderen; dan slaan we het roteren over.
    const k = (e in NATIEF && gh === gw)
      ? (((d - NATIEF[e]) % 4) + 4) % 4 : 0;

    // k kwartslagen met de klok mee: dest(r,c) komt uit src(n-1-c, r)
    let sy = dy, sx = dx;
    for (let i = 0; i < k; i++) { const t = gh - 1 - sx; sx = sy; sy = t; }

    const px = gw > 1 ? (sx / (gw - 1)) * 100 : 0;
    const py = gh > 1 ? (sy / (gh - 1)) * 100 : 0;
    h = `<span class="sp deel" style="background-image:url('${PAD}/${SPRITE[e]}.png');`
      + `background-size:${gw * 100}% ${gh * 100}%;`
      + `background-position:${px}% ${py}%;`
      + `transform:rotate(${k * 90}deg)"></span>`;
  }

  if (e === 2) {
    const it = s.item[y][x];
    if (it > 0) h += `<img class="it" src="${PAD}/${ITEMSP[it]}.png" alt="">`;
  } else if (MACHINE.has(e)) {
    const uit = s.buf_out[ay][ax];
    if (uit > 0 && dy === 0 && dx === 0) h += `<span class="buf">${uit}</span>`;
  }

  // De pijl komt op de tegel die grenst aan de uitvoertegel: het midden van
  // de zijde waar de machine naartoe werkt (S22). Bij 1x1 is dat de cel zelf.
  if (BADGE.has(e)) {
    const my = (d === 0) ? 0 : (d === 2) ? gh - 1 : Math.floor(gh / 2);
    const mx = (d === 3) ? 0 : (d === 1) ? gw - 1 : Math.floor(gw / 2);
    if (dy === my && dx === mx) h += `<span class="pijl p${d}">${DIRC[d]}</span>`;
  }
  return h;
}

let modus = 'sprites';

function tekenBord(i) {
  const s = T.stappen[i], vorig = i > 0 ? T.stappen[i - 1] : null;
  const cel = modus === 'sprites' ? celSprites : celLetters;
  let h = '<table><thead><tr><th></th>';
  for (let x = 0; x < T.breedte; x++) h += `<th>${x}</th>`;
  h += '</tr></thead><tbody>';
  for (let y = 0; y < T.hoogte; y++) {
    h += `<tr><th>${y}</th>`;
    for (let x = 0; x < T.breedte; x++) {
      const cls = [];
      if (T.erts[y][x]) cls.push('erts');
      if (s.ent[y][x] !== 0) cls.push('gevuld');
      if (vorig && vorig.ent[y][x] === 0 && s.ent[y][x] !== 0) cls.push('nieuw');
      const e = s.ent[y][x];
      const titel = e === 0 ? `(${y},${x})`
        : `${NAAM[e]} op (${y},${x})` +
          (RICHTBAAR.has(e) ? ` richting ${['noord','oost','zuid','west'][s.dir[y][x]]}` : '');
      h += `<td class="${cls.join(' ')}" title="${titel}">${cel(s, y, x)}</td>`;
    }
    h += '</tr>';
  }
  return h + '</tbody></table>';
}

function toon(i) {
  const s = T.stappen[i];
  document.getElementById('grid').innerHTML = tekenBord(i);
  document.getElementById('stapnr').textContent =
    `stap ${s.stap} van ${T.build_steps}   ·   tick ${s.tick}`;
  document.getElementById('actie').innerHTML =
    s.stap === 0 ? '<em>startpositie — dit heeft de taak voorgebouwd</em>'
                 : `<code>actie ${s.actie}</code> &rarr; ${s.label}` +
                   (s.illegaal ? ' <span class="fout">geweigerd</span>' : '');
  document.getElementById('meta').textContent =
    s.stap === 0 ? '' : `beloning deze stap: ${s.reward >= 0 ? '+' : ''}${s.reward.toFixed(2)}`;
  const kist = Object.entries(s.kist);
  document.getElementById('kist').textContent =
    kist.length ? kist.map(([k, v]) => `${v} ${k}`).join(', ') : 'nog niets';
  document.getElementById('schuif').value = i;
}

function zetModus(m) {
  modus = m;
  document.body.className = m;
  document.getElementById('modus').textContent =
    m === 'sprites' ? 'letters (s)' : 'sprites (s)';
  toon(+document.getElementById('schuif').value);
}

// Sprites ontbreken? Dan zelf terugvallen op letters, met uitleg.
const proef = new Image();
proef.onerror = () => {
  const w = document.getElementById('waarschuwing');
  w.style.display = '';
  w.innerHTML = 'Sprites niet gevonden in <code>' + PAD + '</code> — ' +
    'draai <code>python scripts/fetch_sprites.py</code>. ' +
    'Tot dan toont deze pagina lettercodes.';
  document.getElementById('modus').disabled = true;
  zetModus('letters');
};
proef.src = PAD + '/belt.png';

document.getElementById('sleutels').innerHTML =
  [[1,'drill'],[2,'belt'],[3,'inserter'],[4,'furnace'],[5,'assembler'],[6,'chest'],
   [null,'erts'],[null,'plaat'],[null,'tandwiel']]
  .map(([e, naam]) => `<div class="sleutel"><img src="${PAD}/${naam}.png" alt="">` +
       `<span>${naam}${e === null ? ' <em>(item)</em>' : ''}</span></div>`).join('');

const schuif = document.getElementById('schuif');
schuif.max = T.stappen.length - 1;
schuif.addEventListener('input', e => toon(+e.target.value));
document.getElementById('vorige').onclick = () => toon(Math.max(0, +schuif.value - 1));
document.getElementById('volgende').onclick =
  () => toon(Math.min(T.stappen.length - 1, +schuif.value + 1));
document.getElementById('modus').onclick =
  () => zetModus(modus === 'sprites' ? 'letters' : 'sprites');
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowLeft') toon(Math.max(0, +schuif.value - 1));
  if (e.key === 'ArrowRight') toon(Math.min(T.stappen.length - 1, +schuif.value + 1));
  if (e.key === 's' || e.key === 'S')
    zetModus(modus === 'sprites' ? 'letters' : 'sprites');
});

document.getElementById('sub').textContent =
  `taak ${T.taak} · agent ${T.agent} · bord ${T.hoogte}x${T.breedte} · ` +
  `doel-item ${T.doel_item} · totale beloning ${T.totaal_reward.toFixed(2)}`;
document.getElementById('ertstekst').textContent = T.erts_tekst;
document.getElementById('regels').innerHTML =
  T.regels.map(r => `<li>${r}</li>`).join('');
document.getElementById('opzet').innerHTML = [
  `${T.build_steps} bouwbeurten, daarna stopt de episode`,
  `elke beurt: 1 actie, daarna ${T.ticks_per_step} ticks simuleren`,
  `na de laatste beurt nog ${T.settle_ticks} ticks nadraaien`,
  `${T.n_acties} mogelijke acties per beurt (incl. niets doen)`,
  `+1 per ${T.doel_item} in de kist, +${T.first_item_bonus} bonus de eerste keer`,
  `-${T.illegal_penalty} voor een geweigerde plaatsing`,
  '60 ticks = 1 seconde speeltijd',
].map(r => `<li>${r}</li>`).join('');

toon(T.stappen.length - 1);   // begin bij het eindresultaat
</script>
</body>
</html>
"""


def to_html(trace, titel=None, sprite_pad=SPRITE_PAD):
    """Trace-dict -> één zelfstandige HTML-pagina als string.

    `sprite_pad` is relatief ten opzichte van waar de HTML komt te staan.
    De default klopt voor `experiments/traces/<naam>.html`; schrijf je een
    map dieper, geef dan een pad met een extra `../` mee.
    """
    titel = titel or f"{trace['taak']} — {trace['agent']}"
    payload = json.dumps(trace, ensure_ascii=False).replace("</", "<\\/")
    return (_TEMPLATE
            .replace("__TITEL__", titel)
            .replace("__SPRITEPAD__", sprite_pad)
            .replace("__TRACE__", payload))
