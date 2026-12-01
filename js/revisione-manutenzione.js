// Revisione degli incidenti della sezione Manutenzione (revisione-manutenzione.html), sul modello di js/revisione.js.
// Mostra gli incidenti di data/incidenti.json che non sono ancora in revisione/incidenti.tsv. Per ognuno chi controlla
// sceglie Giusto, Togli o Correggi i numeri (feriti e morti); la riga sparisce e si passa alla successiva. I link agli
// articoli non ci sono (i dati della Manutenzione non li hanno, perché contengono i titoli): «Cerca su» apre una
// ricerca sul sito della testata con via e giorno. Le decisioni restano nel browser finché non si inviano: il pulsante
// apre una issue su GitHub già scritta, e .github/workflows/revisione.yml aggiorna il file e ripubblica il sito.
import { formatDate } from './formato.js';
import { TESTATE } from './notizie.js';
import { MEZZI } from './manutenzione-comune.js';

const REPO = 'https://github.com/F041/osservatorio-civico-busto-arsizio';
// Una issue nuova si apre con un link: oltre gli 8.000 caratteri GitHub lo rifiuta. Un incidente occupa al massimo
// circa 25 caratteri: 200 stanno largamente
const MASSIMO = 200;
const MEMORIA = 'revisione-incidenti-esiti';
const GIUSTO = 'giusto';
const TOGLI = 'togli';
// I numeri corretti si salvano come «n:feriti/morti», con «-» per un numero che l'articolo non dice
const NUMERI = 'n:';
const SITI = { ilbustese: 'ilbustese.it', malpensa24: 'malpensa24.it', prealpina: 'prealpina.it', varesenews: 'varesenews.it' };

const tabella = document.getElementById('fatti');
const stato = document.getElementById('stato');
const barra = document.getElementById('barra');
const conteggio = document.getElementById('conteggio');
const ultimaRiga = document.getElementById('ultima');
const annulla = document.getElementById('annulla');
const invia = document.getElementById('invia');

let esiti = new Map();
try {
    esiti = new Map(Object.entries(JSON.parse(localStorage.getItem(MEMORIA) ?? '{}')));
} catch { /* memoria del browser non disponibile */ }
let incidenti = [];
let inviati = new Map();
let vista = 'da-decidere';
let ultima = null;

function ricorda() {
    try {
        localStorage.setItem(MEMORIA, JSON.stringify(Object.fromEntries(esiti)));
    } catch { /* niente */ }
}

function leggiTsv(testo) {
    const [testa, ...righe] = testo.trim().split('\n');
    const campi = (testa ?? '').split('\t');
    if (!campi.includes('id')) return new Map();
    return new Map(righe.map(r => {
        const valori = r.split('\t');
        const riga = Object.fromEntries(campi.map((c, i) => [c, (valori[i] ?? '').trim()]));
        return [riga.id, riga];
    }));
}

const plurale = (n, uno, tanti) => `${n} ${n === 1 ? uno : tanti}`;
const sonoNumeri = valore => !!valore?.startsWith(NUMERI);
const numeroDetto = n => (n === null || n === undefined ? 'non detto' : String(n));

function leggiNumeri(valore) {
    const [feriti, morti] = valore.slice(NUMERI.length).split('/');
    return { feriti: feriti === '-' ? null : Number(feriti), morti: morti === '-' ? null : Number(morti) };
}

function descrivi(valore) {
    if (valore === GIUSTO) return 'giusto';
    if (valore === TOGLI) return 'da togliere';
    const { feriti, morti } = leggiNumeri(valore);
    return `numeri da correggere: feriti ${numeroDetto(feriti)}, morti ${numeroDetto(morti)}`;
}

const elenchi = {
    'da-decidere': () => incidenti.filter(i => !inviati.has(i.id) && !esiti.has(i.id)),
    decisi: () => incidenti.filter(i => esiti.has(i.id)),
    inviati: () => incidenti.filter(i => inviati.has(i.id) && !esiti.has(i.id)),
};

function crea(tag, classe, testo) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
}

function cella(riga, etichetta, testo) {
    const c = riga.insertCell();
    c.dataset.label = etichetta;
    if (testo !== undefined) c.textContent = testo;
    return c;
}

function giornoIso(giorno, spostamento) {
    const d = new Date(`${giorno}T12:00:00Z`);
    d.setUTCDate(d.getUTCDate() + spostamento);
    return d.toISOString().slice(0, 10);
}

// Ricerca sul sito della testata: via e giorno, con gli articoli usciti fra il giorno prima e una settimana dopo
function cerca(i, fonte) {
    const q = `site:${SITI[fonte]} incidente ${i.via} Busto Arsizio after:${giornoIso(i.giorno, -1)} before:${giornoIso(i.giorno, 7)}`;
    return `https://www.google.com/search?${new URLSearchParams({ q })}`;
}

function dettagli(i) {
    const parti = [];
    if (i.mezzi.length) parti.push(`Coinvolti: ${i.mezzi.map(m => MEZZI[m] ?? m).join(', ').toLowerCase()}`);
    parti.push(`feriti: ${numeroDetto(i.feriti)}`, `morti: ${numeroDetto(i.morti)}`);
    if (i.gravi) parti.push('feriti gravi');
    if (i.fuga) parti.push('qualcuno è fuggito');
    return parti.join(' · ');
}

function riassunto(cellaTesto, i) {
    cellaTesto.className = 'review-summary';
    if (!i.riassunto) {
        cellaTesto.textContent = 'Riassunto non disponibile: cerca l\'articolo.';
        cellaTesto.classList.add('review-missing');
    } else {
        cellaTesto.textContent = i.riassunto;
    }
    cellaTesto.append(crea('span', 'review-signs', dettagli(i)));
}

function decidi(i, valore) {
    const prima = esiti.get(i.id);
    if (prima === valore) return;
    const righe = [...tabella.tBodies[0].rows];
    const posto = righe.findIndex(r => r.dataset.id === i.id);
    if (valore) esiti.set(i.id, valore); else esiti.delete(i.id);
    ultima = { i, prima, valore };
    ricorda();
    disegna(posto);
}

// Due caselle per feriti e morti, già piene con i numeri di adesso; vuote vuol dire «l'articolo non lo dice»
function moduloNumeri(i, gruppo, luogo) {
    const scelto = esiti.get(i.id);
    const attuali = sonoNumeri(scelto) ? leggiNumeri(scelto) : i;
    const modulo = crea('form', 'review-numbers');
    const campi = {};
    for (const [nome, testo] of [['feriti', 'Feriti'], ['morti', 'Morti']]) {
        const etichetta = crea('label', 'review-number', `${testo} `);
        const casella = document.createElement('input');
        casella.type = 'number';
        casella.min = '0';
        casella.max = '999';
        casella.inputMode = 'numeric';
        casella.value = attuali[nome] ?? '';
        casella.setAttribute('aria-label', `${testo}: ${luogo}`);
        etichetta.append(casella);
        modulo.append(etichetta);
        campi[nome] = casella;
    }
    const salva = crea('button', 'review-button', 'Salva i numeri');
    salva.type = 'submit';
    modulo.append(salva);
    modulo.addEventListener('submit', e => {
        e.preventDefault();
        const valore = n => (campi[n].value === '' ? '-' : String(Math.max(0, Math.round(Number(campi[n].value)))));
        const nuovo = `${NUMERI}${valore('feriti')}/${valore('morti')}`;
        // Gli stessi numeri di adesso: non c'è niente da correggere, vale come Giusto
        const uguali = nuovo === `${NUMERI}${i.feriti ?? '-'}/${i.morti ?? '-'}`;
        decidi(i, uguali ? GIUSTO : nuovo);
    });
    gruppo.append(modulo);
    campi.feriti.focus();
}

function comandi(i, riga) {
    const scelto = esiti.get(i.id);
    const gruppo = crea('div', 'review-actions');
    const luogo = `${formatDate(i.giorno)}, ${i.via}`;
    for (const [valore, testo] of [[GIUSTO, 'Giusto'], [TOGLI, 'Togli']]) {
        const b = crea('button', `review-button review-${valore}`, testo);
        b.type = 'button';
        b.setAttribute('aria-label', `${testo}: ${luogo}`);
        b.setAttribute('aria-pressed', String(scelto === valore));
        b.addEventListener('click', () => decidi(i, valore));
        gruppo.append(b);
    }
    const correggi = crea('button', 'review-button', 'Correggi i numeri');
    correggi.type = 'button';
    correggi.setAttribute('aria-label', `Correggi feriti e morti: ${luogo}`);
    correggi.setAttribute('aria-expanded', 'false');
    correggi.addEventListener('click', () => {
        correggi.setAttribute('aria-expanded', 'true');
        correggi.hidden = true;
        moduloNumeri(i, gruppo, luogo);
    });
    gruppo.append(correggi);
    if (scelto) {
        const rimetti = crea('button', 'link-button', 'Rimetti da decidere');
        rimetti.type = 'button';
        rimetti.addEventListener('click', () => decidi(i, null));
        gruppo.append(rimetti);
    }
    riga.classList.toggle('review-wrong', scelto === TOGLI);
    riga.classList.toggle('review-fix', sonoNumeri(scelto));
    return gruppo;
}

function aggiornaBarra() {
    const decisi = elenchi.decisi();
    const daDecidere = elenchi['da-decidere']().length;
    const lotto = decisi.slice(0, MASSIMO);
    const giusti = lotto.filter(i => esiti.get(i.id) === GIUSTO);
    const tolti = lotto.filter(i => esiti.get(i.id) === TOGLI);
    const corretti = lotto.filter(i => sonoNumeri(esiti.get(i.id)));
    barra.hidden = !daDecidere && !decisi.length;
    const dettaglio = crea('span', 'review-detail', decisi.length
        ? ` (${plurale(giusti.length, 'giusto', 'giusti')}, ${tolti.length} da togliere, ${corretti.length} con i numeri da correggere)` : '');
    conteggio.replaceChildren(`${daDecidere} da decidere · ${decisi.length} da inviare`, dettaglio);
    invia.hidden = !decisi.length;
    invia.textContent = decisi.length > MASSIMO ? `Invia i primi ${MASSIMO}` : `Invia ${plurale(decisi.length, 'deciso', 'decisi')}`;
    const corpo = [
        'Revisione degli incidenti, preparata da revisione-manutenzione.html.',
        'Premi «Create»: GitHub aggiorna revisione/incidenti.tsv e ripubblica il sito in un paio di minuti.',
        '',
        `controllati: ${giusti.map(i => i.id).join(' ')}`,
        `sbagliati: ${tolti.map(i => i.id).join(' ')}`,
        `numeri: ${corretti.map(i => `${i.id}=${esiti.get(i.id).slice(NUMERI.length)}`).join(' ')}`,
    ].join('\n');
    const parti = [giusti.length && plurale(giusti.length, 'giusto', 'giusti'), tolti.length && `${tolti.length} da togliere`,
        corretti.length && `${corretti.length} con i numeri corretti`].filter(Boolean);
    invia.href = `${REPO}/issues/new?${new URLSearchParams({ title: `Revisione incidenti: ${parti.join(', ')}`, body: corpo })}`;
    annulla.hidden = !ultima;
    ultimaRiga.textContent = ultima
        ? (ultima.valore ? `Ultima scelta: ${ultima.i.via}, ${formatDate(ultima.i.giorno)}: ${descrivi(ultima.valore)}.`
            : `${ultima.i.via}, ${formatDate(ultima.i.giorno)}: di nuovo da decidere.`)
        : '';
}

function disegna(posto) {
    const corpo = tabella.tBodies[0];
    corpo.replaceChildren();
    const elenco = elenchi[vista]();
    for (const i of elenco) {
        const riga = corpo.insertRow();
        riga.dataset.id = i.id;
        cella(riga, 'Giorno', formatDate(i.giorno));
        riassunto(cella(riga, 'Cosa è successo'), i);
        const via = cella(riga, 'Via o luogo', i.via);
        if (i.incrocio) via.append(crea('span', 'review-subtype', `incrocio con ${i.incrocio}`));
        const lista = document.createElement('ul');
        for (const fonte of i.testate) {
            const voce = document.createElement('li');
            const link = crea('a', '', `Cerca su ${TESTATE[fonte] ?? fonte}`);
            link.href = cerca(i, fonte);
            link.target = '_blank';
            link.rel = 'noopener';
            voce.append(link);
            lista.append(voce);
        }
        const articoli = cella(riga, 'Articoli');
        articoli.append(lista);
        if (i.articoli > 1) articoli.append(crea('span', 'review-subtype', plurale(i.articoli, 'articolo', 'articoli')));
        const esito = cella(riga, 'Esito');
        if (esiti.has(i.id)) esito.append(crea('span', 'review-done', `Deciso: ${descrivi(esiti.get(i.id))}`));
        esito.append(comandi(i, riga));
    }
    tabella.hidden = !elenco.length;
    for (const [nome, quali] of Object.entries(elenchi)) {
        document.querySelector(`[data-quanti="${nome}"]`).textContent = `(${quali().length})`;
    }
    const vuoto = { 'da-decidere': 'Nessun incidente da decidere.', decisi: 'Nessuna decisione da inviare.', inviati: 'Nessun incidente inviato finora.' };
    stato.textContent = elenco.length ? `${plurale(elenco.length, 'incidente', 'incidenti')} in questa lista.` : vuoto[vista];
    aggiornaBarra();
    if (posto !== undefined && elenco.length) {
        const righe = corpo.rows;
        righe[Math.min(posto, righe.length - 1)].querySelector('button')?.focus({ preventScroll: false });
    }
}

annulla.addEventListener('click', () => {
    if (!ultima) return;
    const { i, prima } = ultima;
    if (prima) esiti.set(i.id, prima); else esiti.delete(i.id);
    ultima = null;
    ricorda();
    disegna();
    tabella.querySelector(`tr[data-id="${i.id}"] button`)?.focus();
});

invia.addEventListener('click', () => {
    ultima = null;
    ultimaRiga.textContent = 'Si è aperta GitHub: premi «Create». Tra un paio di minuti ricarica questa pagina: gli incidenti inviati passano in «Già inviati».';
    annulla.hidden = true;
});

for (const scelta of document.querySelectorAll('input[name="vista"]')) {
    scelta.addEventListener('change', () => { vista = scelta.value; ultima = null; disegna(); });
}

Promise.all([
    fetch('data/incidenti.json').then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }),
    // Il file non c'è finché non arriva la prima revisione
    fetch('revisione/incidenti.tsv', { cache: 'no-cache' }).then(r => (r.ok ? r.text() : '')),
])
    .then(([dati, tsv]) => {
        // I più recenti in alto, come nella revisione delle notizie
        incidenti = dati.incidenti.slice().reverse();
        inviati = leggiTsv(tsv);
        // Decisioni già applicate dal sito: gli incidenti tolti non ci sono più, i giusti e i numeri corretti sono nel
        // file. Una decisione nuova su un incidente già inviato resta da inviare
        for (const [id, valore] of [...esiti]) {
            const riga = inviati.get(id);
            const applicata = riga && (valore === GIUSTO ? riga.esito === 'ok'
                : sonoNumeri(valore) && valore === `${NUMERI}${riga.feriti_giusti || '-'}/${riga.morti_giusti || '-'}`);
            if (!incidenti.some(i => i.id === id) || applicata) esiti.delete(id);
        }
        ricorda();
        disegna();
    })
    .catch(err => {
        console.error('Errore nel caricamento degli incidenti:', err);
        stato.textContent = `Non riesco a caricare gli incidenti (${err.message}).`;
    });
