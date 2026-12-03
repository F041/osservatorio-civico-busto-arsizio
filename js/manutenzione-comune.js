// Sezione Manutenzione (decisione dell'utente del 30/11/2026): manutenzione.html (mappa dei problemi), promesse.html
// (lavori e promesse) e proposte.html; li usa anche incidenti.html, che dal 01/12/2026 sta in Sicurezza. Qui i pezzi in
// comune: etichette, mappa delle vie, tabella delle vie, dettaglio.
// Dati: data/manutenzione.json (scripts/build_manutenzione.py) e data/incidenti.json (scripts/build_incidenti.py).
// I due file si costruiscono durante la pubblicazione, con i riassunti già riscritti senza nomi, ruoli o partiti
// (scripts/manutenzione_notizie.py).
import { creaMappa, punti, altreRighe } from './mappa.js';
import { TESTATE, icona, metaLinea, diradaIcone } from './notizie.js';
import { formatDate } from './formato.js';

export { icona };

const L = window.L;

export const TIPI = {
    strada: 'Strade e asfalto', marciapiede: 'Marciapiedi', illuminazione: 'Illuminazione', verde: 'Verde e parchi',
    rifiuti: 'Rifiuti abbandonati e degrado', segnaletica: 'Segnaletica', acqua: 'Acqua, fognature e allagamenti',
    accessibilita: 'Barriere architettoniche', edificio: 'Edifici pubblici',
    edificio_privato: 'Edifici privati', arredo: 'Panchine, giochi e fontanelle',
    traffico: 'Traffico e viabilità', progetto: 'Progetti e grandi opere', altro: 'Altro',
};
// Nomi brevi per i pulsanti del filtro, come TIPI_BREVI di Sicurezza; il nome intero resta nel suggerimento
export const TIPI_BREVI = {
    rifiuti: 'Rifiuti e degrado', acqua: 'Acqua e allagamenti', accessibilita: 'Barriere', arredo: 'Panchine e giochi',
};
export const GENERI = { segnalazione: 'Problemi segnalati', intervento: 'Lavori fatti o in corso', annuncio: 'Lavori annunciati' };
export const MEZZI = { pedone: 'Pedoni', bici: 'Bici', monopattino: 'Monopattini', moto: 'Moto', auto: 'Auto', camion: 'Camion', autobus: 'Autobus' };
export const TUTTA_LA_CITTA = 'Tutta la città';
// Sulla mappa e nella tabella solo le vie con almeno 2 temi o incidenti nel periodo, come per le notizie di Sicurezza
// (decisione dell'utente del 30/11/2026): una via con un caso solo non dice ancora niente
export const SOGLIA = 2;
const GIORNO = 864e5;
export const giorno = iso => Math.round(Date.parse(iso) / GIORNO);
export const iso = g => new Date(g * GIORNO).toISOString().slice(0, 10);

const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
    'novembre', 'dicembre'];
export const nomeMese = m => `${MESI[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
export const nomeGiorno = iso => `${Number(iso.slice(8, 10))} ${MESI[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
export const integer = new Intl.NumberFormat('it-IT');
export const euro = new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 });

export function crea(tag, classe, testo) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
}

export async function caricaJson(url) {
    const r = await fetch(url, { cache: 'no-cache' });
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return r.json();
}

// «Raccontato da Malpensa24 e Prealpina (3 articoli).»
// Gli articoli di un tema o di un incidente, con i link (dal 01/12/2026, come nella mappa di Sicurezza); senza link
// (dati costruiti prima) solo le testate
export function fonti(voce) {
    const p = crea('p', 'safety-muted');
    if (!voce.link?.length) {
        const nomi = voce.testate.map(t => TESTATE[t] ?? t).sort((a, b) => a.localeCompare(b, 'it'));
        const elenco = nomi.length > 1 ? `${nomi.slice(0, -1).join(', ')} e ${nomi.at(-1)}` : nomi[0];
        p.textContent = `Raccontato da ${elenco}${voce.articoli > 1 ? ` (${integer.format(voce.articoli)} articoli)` : ''}.`;
        return p;
    }
    p.append('Articoli: ');
    voce.link.forEach((x, n) => {
        if (n) p.append(' · ');
        const a = crea('a', '', `${TESTATE[x.fonte] ?? x.fonte}, ${formatDate(x.data)}`);
        a.href = x.url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        p.append(a);
    });
    return p;
}

// Gruppo di caselle o di scelte singole, nello stile dei filtri degli studi (.studio-scelte).
// `icone`: le icone della mappa (js/icone-manutenzione.js), davanti al nome di ogni voce
export function filtro(titolo, voci, { multiplo = false, scelti = [], nome, icone = null }) {
    const gruppo = crea('fieldset', 'studio-scelte');
    gruppo.append(crea('legend', '', titolo));
    for (const [valore, etichetta] of voci) {
        const label = crea('label');
        const input = crea('input');
        input.type = multiplo ? 'checkbox' : 'radio';
        input.name = nome;
        input.value = valore;
        input.checked = scelti.includes(valore);
        if (icone && valore) {
            const testo = crea('span', 'news-type');
            testo.append(icona(valore, icone), etichetta);
            label.append(input, testo);
        } else {
            label.append(input, ` ${etichetta}`);
        }
        gruppo.append(label);
    }
    const valori = () => [...gruppo.querySelectorAll('input:checked')].map(i => i.value);
    return { gruppo, valori };
}

// Filtro dei tipi come quello di Sicurezza (js/notizie.js), con le stesse classi: «Tutti» o un tipo alla volta, pulsanti
// con l'icona (decisione dell'utente del 01/12/2026, al posto delle caselle da spuntare una per una).
// valori() dà i tipi scelti: tutti con «Tutti», altrimenti quello solo
export function filtroTipi(voci, icone, nome) {
    const gruppo = crea('div', 'map-filter news-filter');
    const etichetta = crea('span', 'map-source-label', 'Mostra');
    etichetta.id = `${nome}-etichetta`;
    const scelte = crea('div', 'news-filter-options');
    scelte.setAttribute('role', 'radiogroup');
    scelte.setAttribute('aria-labelledby', etichetta.id);
    for (const [valore, testo] of [['', 'Tutti'], ...voci]) {
        const label = crea('label');
        const input = crea('input');
        input.type = 'radio';
        input.name = nome;
        input.value = valore;
        input.checked = !valore;
        const nomeTipo = crea('span');
        if (valore) nomeTipo.append(icona(valore, icone));
        nomeTipo.append(crea('span', 'news-filter-text', TIPI_BREVI[valore] ?? testo));
        label.title = valore ? testo : 'Tutti i tipi';
        label.append(input, nomeTipo);
        scelte.append(label);
    }
    gruppo.append(etichetta, scelte);
    const valori = () => {
        const v = gruppo.querySelector('input:checked')?.value;
        return v ? [v] : voci.map(([t]) => t);
    };
    return { gruppo, valori };
}

// Scala sequenziale di una sola tinta, dal chiaro allo scuro (skill dataviz): blu, per non confondersi con i
// gialli e rossi della mappa di Sicurezza. Tre classi: con la soglia (SOGLIA) le vie con un tema solo non compaiono
const SCALA = ['#7ab0ec', '#2a6fc0', '#163f7a'];
const BORDO = '#4a4945';
const CLASSI = [{ da: 5, label: '5 o più' }, { da: 3, label: '3 o 4' }, { da: 2, label: '2' }];
const colore = n => SCALA[SCALA.length - 1 - CLASSI.findIndex(c => n >= c.da)];
export const COLORE_BARRA = SCALA[1];

// Mappa delle vie: ogni voce è { n: nome della via, valore, testo del riquadro, icone: [[chiave, quanti]] }. Accanto
// a ogni via le icone dei suoi tipi (o mezzi), dalla più frequente, come in Sicurezza; da lontano quelle che si
// accavallano si nascondono. Le vie che non sono nella mappa (parchi senza un punto, «Tutta la città») restano solo
// nella tabella.
export function mappaVie(contenitore, mappa, { etichetta, unita, alClick, insieme, nomi }) {
    const legenda = crea('ul', 'chart-legend');
    legenda.append(crea('li', 'safety-muted', `${unita[0].toUpperCase()}${unita.slice(1)} per via:`), ...[...CLASSI].reverse().map(c => {
        const voce = crea('li');
        const campione = crea('span', 'chart-swatch chart-swatch-line');
        campione.style.background = colore(c.da);
        campione.style.boxShadow = `0 0 0 1px ${BORDO}`;
        voce.append(campione, c.label);
        return voce;
    }));
    const div = crea('div', 'overview-map');
    div.setAttribute('role', 'region');
    div.setAttribute('aria-label', `${etichetta}; gli stessi dati sono nella tabella sotto`);
    contenitore.append(legenda, div);

    const g = mappa.griglia;
    let map = null;
    const strato = L.layerGroup();
    const stratoIcone = L.layerGroup();
    let icone = [];
    const segni = new Map();
    const dirada = () => { if (map) diradaIcone(map, stratoIcone, icone); };
    const pronta = new Promise(resolve => requestAnimationFrame(() => {
        map = creaMappa(div, mappa, { griglia: false, tenue: true });
        strato.addTo(map);
        stratoIcone.addTo(map);
        map.on('zoomend', dirada);
        dirada();
        resolve();
    }));
    const renderer = L.canvas({ padding: 0.5, tolerance: 10 });

    function aggiorna(voci) {
        strato.clearLayers();
        stratoIcone.clearLayers();
        icone = [];
        segni.clear();
        // Prima le vie con meno, così quelle con di più restano sopra
        for (const voce of [...voci].sort((a, b) => a.valore - b.valore)) {
            const via = mappa.vie.find(v => v.n === voce.n);
            const luogo = via ? null : mappa.luoghi.find(l => l.n === voce.n);
            let segno, limiti, linee;
            if (via) {
                linee = via.g.map(l => punti(g, l));
                strato.addLayer(L.polyline(linee, { renderer, color: BORDO, weight: 8, lineCap: 'round', interactive: false }));
                segno = L.polyline(linee, { renderer, color: colore(voce.valore), weight: 5, lineCap: 'round' });
                limiti = segno.getBounds();
            } else if (luogo) {
                const p = punti(g, luogo.p)[0];
                segno = L.circleMarker(p, { renderer, radius: 9, color: BORDO, weight: 1.5, fillColor: colore(voce.valore), fillOpacity: 1 });
                limiti = L.latLngBounds([p, p]);
            } else continue;
            segno.bindTooltip(voce.testo, { sticky: true });
            segno.on('click', () => alClick(voce.n, false));
            strato.addLayer(segno);
            segni.set(voce.n, limiti);
            if (!voce.icone?.length) continue;
            const gruppo = crea('span', 'news-pins');
            for (const [k] of voce.icone) {
                const pin = crea('span', 'news-pin');
                pin.append(icona(k, insieme));
                gruppo.append(pin);
            }
            const marker = L.marker(via ? metaLinea(linee) : punti(g, luogo.p)[0], {
                icon: L.divIcon({ className: `news-pins-icon${via ? '' : ' news-pins-luogo'}`, html: gruppo, iconSize: null }),
                keyboard: false, pane: 'markerPane',
            });
            marker.bindTooltip(`${voce.n}: ${voce.icone.map(([k, n]) => `${(nomi[k] ?? k).toLowerCase()} ${n}`).join(', ')}`, { direction: 'top' });
            marker.on('click', () => alClick(voce.n, false));
            icone.push({ marker, quante: voce.icone.length, luogo: !via, valore: voce.valore });
        }
        // Le icone delle vie con di più si mettono per prime: sono quelle che restano quando la mappa è lontana
        icone.sort((a, b) => b.valore - a.valore);
        dirada();
    }
    async function mostra(nome) {
        await pronta;
        const limiti = segni.get(nome);
        if (limiti) map.fitBounds(limiti, { padding: [60, 60], maxZoom: 16 });
    }
    const sullaMappa = nome => mappa.vie.some(v => v.n === nome) || mappa.luoghi.some(l => l.n === nome);
    return { aggiorna, mostra, sullaMappa };
}

// Tabella delle vie con barre: le prime 10 subito, le altre con un pulsante. Ogni via è un pulsante che apre il
// dettaglio, così tutto si raggiunge anche da tastiera (come in js/notizie.js)
export function tabellaVie(contenitore, voci, { didascalia, alClick, sullaMappa }) {
    contenitore.replaceChildren();
    if (!voci.length) return;
    const tabella = crea('table', 'bar-table zone-table');
    tabella.createCaption().textContent = didascalia;
    const massimo = voci[0].valore;
    const aggiungiRiga = voce => {
        const riga = tabella.insertRow();
        const th = crea('th');
        th.scope = 'row';
        const bottone = crea('button', 'link-button', voce.n);
        bottone.type = 'button';
        bottone.addEventListener('click', () => alClick(voce.n, true));
        th.append(bottone);
        if (!sullaMappa(voce.n)) th.append(crea('span', 'safety-muted', ' (non sulla mappa)'));
        riga.append(th);
        const cella = riga.insertCell();
        cella.className = 'bar-cell';
        const barra = crea('div', 'bar');
        barra.style.width = `${(voce.valore / massimo) * 100}%`;
        barra.style.background = COLORE_BARRA;
        cella.append(barra);
        const numero = riga.insertCell();
        numero.className = 'num';
        numero.textContent = integer.format(voce.valore);
        return riga;
    };
    voci.slice(0, 10).forEach(aggiungiRiga);
    contenitore.append(tabella);
    altreRighe(contenitore, voci.slice(10), aggiungiRiga, `Mostra tutte le ${integer.format(voci.length)} vie e luoghi`);
}

// Conta per via: [nome, numero, [[chiave, quanti]]], in ordine dal più alto. `chiavi(riga)` dà le chiavi delle icone
// di una riga (il tipo di un tema, i mezzi di un incidente)
export function perVia(righe, chiavi = () => []) {
    const conta = new Map();
    for (const r of righe) {
        const v = conta.get(r.via) ?? { n: 0, k: new Map() };
        v.n += 1;
        for (const k of chiavi(r)) v.k.set(k, (v.k.get(k) ?? 0) + 1);
        conta.set(r.via, v);
    }
    return [...conta].map(([via, v]) => [via, v.n, [...v.k].sort((a, b) => b[1] - a[1])])
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'it'));
}
