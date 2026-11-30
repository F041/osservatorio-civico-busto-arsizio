// Sezione Manutenzione (decisione dell'utente del 30/11/2026): manutenzione.html (mappa), incidenti.html,
// promesse.html e proposte.html. Qui i pezzi in comune: etichette, mappa delle vie, tabella delle vie, dettaglio.
// Dati: data/manutenzione.json (scripts/build_manutenzione.py) e data/incidenti.json (scripts/build_incidenti.py).
// Per ora solo in locale: i riassunti possono ancora nominare persone, che sul sito non vanno mai.
import { creaMappa, punti, altreRighe } from './mappa.js';
import { TESTATE } from './notizie.js';

const L = window.L;

export const TIPI = {
    strada: 'Strade e asfalto', marciapiede: 'Marciapiedi', illuminazione: 'Illuminazione', verde: 'Verde e parchi',
    rifiuti: 'Rifiuti e degrado', segnaletica: 'Segnaletica', acqua: 'Acqua e fognature',
    accessibilita: 'Barriere architettoniche', edificio: 'Edifici pubblici', arredo: 'Panchine, giochi e fontanelle',
    traffico: 'Traffico e viabilità', progetto: 'Progetti e grandi opere', altro: 'Altro',
};
export const GENERI = { segnalazione: 'Problemi segnalati', intervento: 'Lavori fatti o in corso', annuncio: 'Lavori annunciati' };
export const MEZZI = { pedone: 'Pedoni', bici: 'Bici', monopattino: 'Monopattini', moto: 'Moto', auto: 'Auto', camion: 'Camion', autobus: 'Autobus' };
export const TUTTA_LA_CITTA = 'Tutta la città';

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
export function fonti(testate, articoli) {
    const nomi = testate.map(t => TESTATE[t] ?? t).sort((a, b) => a.localeCompare(b, 'it'));
    const elenco = nomi.length > 1 ? `${nomi.slice(0, -1).join(', ')} e ${nomi.at(-1)}` : nomi[0];
    return `Raccontato da ${elenco}${articoli > 1 ? ` (${integer.format(articoli)} articoli)` : ''}.`;
}

// Gruppo di caselle o di scelte singole, nello stile dei filtri degli studi (.studio-scelte)
export function filtro(titolo, voci, { multiplo = false, scelti = [], nome }) {
    const gruppo = crea('fieldset', 'studio-scelte');
    gruppo.append(crea('legend', '', titolo));
    for (const [valore, etichetta] of voci) {
        const label = crea('label');
        const input = crea('input');
        input.type = multiplo ? 'checkbox' : 'radio';
        input.name = nome;
        input.value = valore;
        input.checked = scelti.includes(valore);
        label.append(input, ` ${etichetta}`);
        gruppo.append(label);
    }
    const valori = () => [...gruppo.querySelectorAll('input:checked')].map(i => i.value);
    return { gruppo, valori };
}

// Scala sequenziale di una sola tinta, dal chiaro allo scuro (skill dataviz): blu, per non confondersi con i
// gialli e rossi della mappa di Sicurezza
const SCALA = ['#9cc3ee', '#5b9be0', '#2a6fc0', '#163f7a'];
const BORDO = '#4a4945';
const CLASSI = [{ da: 5, label: '5 o più' }, { da: 3, label: '3 o 4' }, { da: 2, label: '2' }, { da: 1, label: '1' }];
const colore = n => SCALA[SCALA.length - 1 - CLASSI.findIndex(c => n >= c.da)];
export const COLORE_BARRA = SCALA[2];

// Mappa delle vie: ogni voce è { n: nome della via, valore, testo del riquadro }. Le vie che non sono nella mappa
// (parchi senza un punto, «Tutta la città») restano solo nella tabella.
export function mappaVie(contenitore, mappa, { etichetta, unita, alClick }) {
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
    const segni = new Map();
    const pronta = new Promise(resolve => requestAnimationFrame(() => {
        map = creaMappa(div, mappa, { griglia: false, tenue: true });
        strato.addTo(map);
        resolve();
    }));
    const renderer = L.canvas({ padding: 0.5, tolerance: 10 });

    function aggiorna(voci) {
        strato.clearLayers();
        segni.clear();
        // Prima le vie con meno, così quelle con di più restano sopra
        for (const voce of [...voci].sort((a, b) => a.valore - b.valore)) {
            const via = mappa.vie.find(v => v.n === voce.n);
            const luogo = via ? null : mappa.luoghi.find(l => l.n === voce.n);
            let segno, limiti;
            if (via) {
                const linee = via.g.map(l => punti(g, l));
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
        }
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

// Conta per via: Map nome → numero, in ordine dal più alto
export function perVia(righe) {
    const conta = new Map();
    for (const r of righe) conta.set(r.via, (conta.get(r.via) ?? 0) + 1);
    return [...conta].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'it'));
}
