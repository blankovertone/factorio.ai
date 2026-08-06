"""Zelfstandige HTML-viewer voor een episode-trace.

Geen dependencies, geen internet, geen matplotlib: één bestand dat je in
een browser opent. De trace-JSON wordt in de pagina gebakken, zodat je hem
kunt kopieren of mailen zonder dat er iets losraakt.

Weergave is bewust een schaakbord: genummerde rijen en kolommen, per cel
dezelfde 3-tekencode als `explain.render_grid()`. Wat je in de terminal
leest en wat je in de browser ziet is hetzelfde -- anders praat je langs
elkaar heen bij het nakijken.
"""

import json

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
    width: 2.6rem; height: 2.6rem; text-align: center; border: 1px solid var(--lijn);
    background: var(--cel); font-size: .85rem; white-space: pre; letter-spacing: .04em;
  }
  td.erts { background: var(--erts); }
  td.gevuld { font-weight: 600; }
  td.nieuw { outline: 2px solid var(--accent); outline-offset: -2px; }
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
</style>
</head>
<body>
<h1>__TITEL__</h1>
<p class="sub" id="sub"></p>

<div class="balk">
  <button id="vorige">&larr; vorige</button>
  <input type="range" id="schuif" min="0" value="0" step="1">
  <button id="volgende">volgende &rarr;</button>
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
    <div class="paneel">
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

const ENT   = ['.', 'D', 'b', 'i', 'F', 'A', 'C'];
const DIRC  = ['^', '>', 'v', '<'];
const ITEMC = ['.', 'o', 'p', 'g'];
const RICHTBAAR = new Set([1, 2, 3, 4, 5]);   // drill, belt, inserter, furnace, assembler
const MACHINE   = new Set([1, 4, 5]);          // drill, furnace, assembler

function celCode(s, y, x) {
  const e = s.ent[y][x];
  if (e === 0) return T.erts[y][x] ? ' : ' : ' . ';
  const d = RICHTBAAR.has(e) ? DIRC[s.dir[y][x]] : ' ';
  let inhoud = '.';
  if (e === 2) inhoud = ITEMC[s.item[y][x]];
  else if (MACHINE.has(e)) {
    const uit = s.buf_out[y][x];
    inhoud = uit > 9 ? '+' : (uit > 0 ? String(uit) : '.');
  }
  return ENT[e] + d + inhoud;
}

function tekenBord(i) {
  const s = T.stappen[i], vorig = i > 0 ? T.stappen[i - 1] : null;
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
      const titel = `rij ${y}, kolom ${x}`;
      h += `<td class="${cls.join(' ')}" title="${titel}">${celCode(s, y, x)}</td>`;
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

const schuif = document.getElementById('schuif');
schuif.max = T.stappen.length - 1;
schuif.addEventListener('input', e => toon(+e.target.value));
document.getElementById('vorige').onclick = () => toon(Math.max(0, +schuif.value - 1));
document.getElementById('volgende').onclick =
  () => toon(Math.min(T.stappen.length - 1, +schuif.value + 1));
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowLeft') toon(Math.max(0, +schuif.value - 1));
  if (e.key === 'ArrowRight') toon(Math.min(T.stappen.length - 1, +schuif.value + 1));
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


def to_html(trace, titel=None):
    """Trace-dict -> één zelfstandige HTML-pagina als string."""
    titel = titel or f"{trace['taak']} — {trace['agent']}"
    payload = json.dumps(trace, ensure_ascii=False).replace("</", "<\\/")
    return (_TEMPLATE
            .replace("__TITEL__", titel)
            .replace("__TRACE__", payload))
