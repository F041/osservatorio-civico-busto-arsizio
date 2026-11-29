// Ultimi fatti (ultimi-fatti.html, richiesta dell'utente del 29/11/2026): gli stessi fatti del feed RSS
// (scripts/build_feed.py), cioè gli ultimi 30 approvati in revisione/notizie.tsv, uno sotto l'altro, nell'ordine di
// feed.xml (per data di approvazione, che solo la pubblicazione conosce). Senza feed.xml (in locale) l'ordine è per
// giorno del fatto. Ogni voce
// del feed porta qui, all'ancora #fatto-ID. I link agli articoli ci sono come nella mappa: il sito tiene i fatti 24 mesi.
import { SOTTOTIPI, TESTATE, TIPI } from './notizie.js';

const N = 30;
const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
    'novembre', 'dicembre'];
const elenco = document.getElementById('ultimi');
const stato = document.getElementById('ultimi-stato');

const giorno = iso => { const [a, m, g] = iso.slice(0, 10).split('-').map(Number); return `${g} ${MESI[m - 1]} ${a}`; };
const crea = (tag, testo, classe) => Object.assign(document.createElement(tag), testo ? { textContent: testo } : {}, classe ? { className: classe } : {});

function controllati(tsv) {
    const [testa, ...righe] = tsv.trim().split('\n');
    const campi = (testa ?? '').split('\t');
    const id = campi.indexOf('id');
    const esito = campi.indexOf('esito');
    if (id < 0) return new Set();
    return new Set(righe.map(r => r.split('\t')).filter(v => v[esito] !== 'no').map(v => v[id]));
}

function voce(f) {
    const li = crea('li', '', 'ultimo-fatto');
    li.id = `fatto-${f.id}`;
    li.tabIndex = -1;
    let tipo = TIPI[f.tipo] ?? f.tipo;
    const sotto = SOTTOTIPI[f.tipo]?.[f.sottotipo];
    if (sotto) tipo += ` (${sotto.toLowerCase()})`;
    li.append(crea('h3', tipo));
    li.append(crea('p', `${giorno(f.data)}, ${f.via}`, 'ultimo-fatto-dove'));
    if (f.riassunto) li.append(crea('p', f.riassunto));
    const fonti = crea('p', 'Raccontato da ', 'safety-muted');
    const articoli = [...f.articoli].sort((a, b) => (TESTATE[a.fonte] ?? a.fonte).localeCompare(TESTATE[b.fonte] ?? b.fonte, 'it'));
    articoli.forEach((a, i) => {
        if (i) fonti.append(i === articoli.length - 1 ? ' e ' : ', ');
        fonti.append(Object.assign(crea('a', TESTATE[a.fonte] ?? a.fonte), { href: a.url, target: '_blank', rel: 'noopener' }));
    });
    fonti.append('.');
    li.append(fonti);
    return li;
}

// Gli id del feed, nel suo ordine; null se il feed non c'è
async function ordineFeed() {
    try {
        const r = await fetch('feed.xml', { cache: 'no-cache' });
        if (!r.ok) return null;
        const xml = new DOMParser().parseFromString(await r.text(), 'application/xml');
        const id = [...xml.querySelectorAll('item > guid')].map(g => g.textContent.replace('osservatorio-busto-fatto-', ''));
        return id.length ? id : null;
    } catch { return null; }
}

Promise.all([
    fetch('data/notizie.json').then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }),
    fetch('revisione/notizie.tsv', { cache: 'no-cache' }).then(r => (r.ok ? r.text() : '')),
    ordineFeed(),
]).then(([dati, tsv, ordine]) => {
    const perId = new Map(dati.fatti.map(f => [f.id, f]));
    const ok = controllati(tsv);
    const fatti = ordine ? ordine.map(id => perId.get(id)).filter(f => f && ok.has(f.id))
        : dati.fatti.filter(f => ok.has(f.id))
            .sort((a, b) => b.data.localeCompare(a.data) || b.id.localeCompare(a.id)).slice(0, N);
    elenco.replaceChildren(...fatti.map(voce));
    stato.textContent = fatti.length ? '' : 'Non ci sono ancora fatti controllati.';
    // Arrivando da una voce del feed: si va a quel fatto
    const scelto = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (scelto) { scelto.scrollIntoView({ block: 'start' }); scelto.focus({ preventScroll: true }); }
    else if (location.hash.startsWith('#fatto-')) stato.textContent = 'Il fatto che cercavi non è più tra gli ultimi 30: lo trovi sulla mappa.';
}).catch(() => { stato.textContent = 'Non riesco a caricare i fatti. Riprova tra qualche minuto.'; });
