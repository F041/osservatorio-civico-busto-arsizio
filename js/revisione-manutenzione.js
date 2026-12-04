// Controllo dei temi della Manutenzione (revisione-manutenzione.html, issue #14), sul modello di
// js/revisione-incidenti.js. Mostra i temi di data/manutenzione.json non ancora in revisione/manutenzione.tsv, o con
// articoli arrivati dopo il controllo. Per ognuno chi controlla sceglie Giusto, Togli o Correggi (tipo e generi: problema
// segnalato, lavori fatti, lavori annunciati); la riga sparisce e si passa alla successiva. Le decisioni restano nel
// browser finché non si inviano: il pulsante apre una issue «Controllo temi di manutenzione» già scritta, e
// .github/workflows/revisione.yml aggiorna il file e ripubblica il sito. Nella issue solo codici: mai vie, link o testi.
import { formatDate } from './formato.js';
import { TESTATE } from './notizie.js';
import { GENERI, TIPI, euro, nomeMese } from './manutenzione-comune.js';

const REPO = 'https://github.com/F041/osservatorio-civico-busto-arsizio';
// Una issue nuova si apre con un link: oltre gli 8.000 caratteri GitHub lo rifiuta. Una correzione occupa fino a circa
// 70 caratteri nel link, un tema giusto 11: il lotto si ferma prima di 7.500
const LUNGHEZZA = 7500;
// Righe mostrate alla volta: i temi sono più di mille
const PAGINA = 50;
const MEMORIA = 'revisione-manutenzione-esiti';
const GIUSTO = 'giusto';
const TOGLI = 'togli';
// Le correzioni si salvano come «c:tipo/genere+genere», come nella issue
const CORREZIONE = 'c:';
const TITOLO = 'Controllo temi di manutenzione';

const tabella = document.getElementById('fatti');
const stato = document.getElementById('stato');
const barra = document.getElementById('barra');
const conteggio = document.getElementById('conteggio');
const ultimaRiga = document.getElementById('ultima');
const annulla = document.getElementById('annulla');
const invia = document.getElementById('invia');
const altri = document.getElementById('altri');

let esiti = new Map();
try {
    esiti = new Map(Object.entries(JSON.parse(localStorage.getItem(MEMORIA) ?? '{}')));
} catch { /* memoria del browser non disponibile */ }
let temi = [];
let inviati = new Map();
let vista = 'da-decidere';
let genere = '';
let mostrati = PAGINA;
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
const correzione = valore => !!valore?.startsWith(CORREZIONE);
const nomeTipo = tipo => TIPI[tipo] ?? tipo;
const nomiGeneri = generi => generi.map(g => GENERI[g] ?? g).join(', ').toLowerCase();

function leggiCorrezione(valore) {
    const [tipo, generi = ''] = valore.slice(CORREZIONE.length).split('/');
    return { tipo, generi: generi.split('+').filter(Boolean) };
}

function descrivi(valore) {
    if (valore === GIUSTO) return 'giusto';
    if (valore === TOGLI) return 'da togliere';
    const { tipo, generi } = leggiCorrezione(valore);
    return `da correggere in «${nomeTipo(tipo)}», ${nomiGeneri(generi)}`;
}

// Già inviato e senza articoli nuovi dopo il controllo (la stessa regola di build_manutenzione.applica); `controllato`
// copre i temi uniti dopo una correzione, che hanno più articoli di quelli visti
function completo(t) {
    const riga = inviati.get(t.id);
    return t.controllato || (!!riga && Number(riga.articoli || 0) >= t.articoli);
}

const delGenere = t => !genere || t.generi.includes(genere);
const elenchi = {
    'da-decidere': () => temi.filter(t => delGenere(t) && !completo(t) && !esiti.has(t.id)),
    decisi: () => temi.filter(t => delGenere(t) && esiti.has(t.id)),
    inviati: () => temi.filter(t => delGenere(t) && completo(t) && !esiti.has(t.id)),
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

function dettagli(t) {
    const parti = [];
    if (t.scadenze.length) parti.push(`Scadenza: ${t.scadenze.join('; ')}`);
    if (t.costo_euro) parti.push(`costo: ${euro.format(t.costo_euro)}`);
    if (t.ripetuto) parti.push('problema che si ripete');
    return parti.join(' · ');
}

function riassunto(cellaTesto, t) {
    cellaTesto.className = 'review-summary';
    if (!t.riassunti.length) {
        cellaTesto.textContent = 'Riassunto non disponibile: apri l\'articolo.';
        cellaTesto.classList.add('review-missing');
    }
    t.riassunti.forEach((r, n) => cellaTesto.append(n ? crea('span', 'review-more', r) : r));
    const altro = dettagli(t);
    if (altro) cellaTesto.append(crea('span', 'review-signs', altro));
}

function decidi(t, valore) {
    const prima = esiti.get(t.id);
    if (prima === valore) return;
    const righe = [...tabella.tBodies[0].rows];
    const posto = righe.findIndex(r => r.dataset.id === t.id);
    if (valore) esiti.set(t.id, valore); else esiti.delete(t.id);
    ultima = { t, prima, valore };
    ricorda();
    disegna(posto);
}

// Il menu dei tipi e tre caselle per i generi, già scelti come adesso; senza generi non si salva (vale Togli)
function moduloCorrezione(t, gruppo, luogo) {
    const scelto = esiti.get(t.id);
    const attuale = correzione(scelto) ? leggiCorrezione(scelto) : t;
    const modulo = crea('form', 'review-numbers review-fix-form');
    const etichetta = crea('label', 'review-number', 'Tipo ');
    const menu = crea('select', 'review-select');
    menu.setAttribute('aria-label', `Tipo giusto: ${luogo}`);
    for (const [valore, nome] of Object.entries(TIPI)) {
        const voce = new Option(nome, valore, false, valore === attuale.tipo);
        menu.append(voce);
    }
    etichetta.append(menu);
    const generi = crea('fieldset', 'review-genres');
    generi.append(crea('legend', '', 'Cosa raccontano'));
    const caselle = {};
    for (const [valore, nome] of Object.entries(GENERI)) {
        const voce = crea('label', 'review-check');
        const casella = document.createElement('input');
        casella.type = 'checkbox';
        casella.checked = attuale.generi.includes(valore);
        voce.append(casella, nome);
        generi.append(voce);
        caselle[valore] = casella;
    }
    const errore = crea('p', 'review-error');
    errore.setAttribute('role', 'alert');
    const salva = crea('button', 'review-button', 'Salva la correzione');
    salva.type = 'submit';
    modulo.append(etichetta, generi, salva, errore);
    modulo.addEventListener('submit', e => {
        e.preventDefault();
        // In ordine alfabetico, come nel file della revisione e in data/manutenzione.json
        const scelti = Object.keys(GENERI).filter(g => caselle[g].checked).sort();
        if (!scelti.length) {
            errore.textContent = 'Scegli almeno una voce. Se il tema non è manutenzione, usa Togli.';
            return;
        }
        const nuovo = `${CORREZIONE}${menu.value}/${scelti.join('+')}`;
        // Tipo e generi come adesso: non c'è niente da correggere, vale come Giusto
        const uguali = menu.value === t.tipo && scelti.join('+') === [...t.generi].sort().join('+');
        decidi(t, uguali ? GIUSTO : nuovo);
    });
    gruppo.append(modulo);
    menu.focus();
}

function comandi(t, riga) {
    const scelto = esiti.get(t.id);
    const gruppo = crea('div', 'review-actions');
    const luogo = `${t.via}, ${nomeMese(t.mese)}`;
    for (const [valore, testo] of [[GIUSTO, 'Giusto'], [TOGLI, 'Togli']]) {
        const b = crea('button', `review-button review-${valore}`, testo);
        b.type = 'button';
        b.setAttribute('aria-label', `${testo}: ${luogo}`);
        b.setAttribute('aria-pressed', String(scelto === valore));
        b.addEventListener('click', () => decidi(t, valore));
        gruppo.append(b);
    }
    const correggi = crea('button', 'review-button', 'Correggi');
    correggi.type = 'button';
    correggi.setAttribute('aria-label', `Correggi tipo o genere: ${luogo}`);
    correggi.setAttribute('aria-expanded', 'false');
    correggi.addEventListener('click', () => {
        correggi.setAttribute('aria-expanded', 'true');
        correggi.hidden = true;
        moduloCorrezione(t, gruppo, luogo);
    });
    gruppo.append(correggi);
    if (scelto) {
        const rimetti = crea('button', 'link-button', 'Rimetti da decidere');
        rimetti.type = 'button';
        rimetti.addEventListener('click', () => decidi(t, null));
        gruppo.append(rimetti);
    }
    riga.classList.toggle('review-wrong', scelto === TOGLI);
    riga.classList.toggle('review-fix', correzione(scelto));
    return gruppo;
}

// Il lotto da inviare: i decisi finché il link della issue resta sotto LUNGHEZZA
function lotto(decisi) {
    let lunghezza = 600;
    const dentro = [];
    for (const t of decisi) {
        const valore = esiti.get(t.id);
        lunghezza += encodeURIComponent(correzione(valore) ? `${t.id}=${valore.slice(CORREZIONE.length)}` : t.id).length + 1;
        if (lunghezza > LUNGHEZZA) break;
        dentro.push(t);
    }
    return dentro;
}

function aggiornaBarra() {
    // Si inviano tutte le decisioni, anche dei temi che il filtro «Quali temi» nasconde
    const decisi = temi.filter(t => esiti.has(t.id));
    const daDecidere = temi.filter(t => !completo(t) && !esiti.has(t.id)).length;
    const scelti = lotto(decisi);
    const giusti = scelti.filter(t => esiti.get(t.id) === GIUSTO);
    const tolti = scelti.filter(t => esiti.get(t.id) === TOGLI);
    const corretti = scelti.filter(t => correzione(esiti.get(t.id)));
    barra.hidden = !daDecidere && !decisi.length;
    const dettaglio = crea('span', 'review-detail', decisi.length
        ? ` (${plurale(giusti.length, 'giusto', 'giusti')}, ${tolti.length} da togliere, ${corretti.length} da correggere)` : '');
    conteggio.replaceChildren(`${daDecidere} da decidere · ${decisi.length} da inviare`, dettaglio);
    invia.hidden = !decisi.length;
    invia.textContent = scelti.length < decisi.length ? `Invia i primi ${scelti.length}` : `Invia ${plurale(decisi.length, 'deciso', 'decisi')}`;
    const corpo = [
        'Controllo dei temi della Manutenzione, preparato da revisione-manutenzione.html.',
        'Premi «Create»: GitHub aggiorna revisione/manutenzione.tsv e ripubblica il sito in un paio di minuti.',
        '',
        `controllati: ${giusti.map(t => t.id).join(' ')}`,
        `sbagliati: ${tolti.map(t => t.id).join(' ')}`,
        `correzioni: ${corretti.map(t => `${t.id}=${esiti.get(t.id).slice(CORREZIONE.length)}`).join(' ')}`,
    ].join('\n');
    const parti = [giusti.length && plurale(giusti.length, 'giusto', 'giusti'), tolti.length && `${tolti.length} da togliere`,
        corretti.length && plurale(corretti.length, 'corretto', 'corretti')].filter(Boolean);
    invia.href = `${REPO}/issues/new?${new URLSearchParams({ title: `${TITOLO}: ${parti.join(', ')}`, body: corpo })}`;
    annulla.hidden = !ultima;
    ultimaRiga.textContent = ultima
        ? (ultima.valore ? `Ultima scelta: ${ultima.t.via}, ${nomeMese(ultima.t.mese)}: ${descrivi(ultima.valore)}.`
            : `${ultima.t.via}, ${nomeMese(ultima.t.mese)}: di nuovo da decidere.`)
        : '';
}

function disegna(posto) {
    const corpo = tabella.tBodies[0];
    corpo.replaceChildren();
    const elenco = elenchi[vista]();
    for (const t of elenco.slice(0, mostrati)) {
        const riga = corpo.insertRow();
        riga.dataset.id = t.id;
        cella(riga, 'Mese', nomeMese(t.mese));
        const tipo = cella(riga, 'Tipo', nomeTipo(t.tipo));
        tipo.append(crea('span', 'review-subtype', nomiGeneri(t.generi)));
        riassunto(cella(riga, 'Cosa raccontano'), t);
        cella(riga, 'Via o luogo', t.via);
        const lista = document.createElement('ul');
        for (const a of t.link ?? []) {
            const voce = document.createElement('li');
            const link = crea('a', '', `${TESTATE[a.fonte] ?? a.fonte}, ${formatDate(a.data)}`);
            link.href = a.url;
            link.target = '_blank';
            link.rel = 'noopener';
            voce.append(link);
            lista.append(voce);
        }
        cella(riga, 'Articoli').append(lista);
        const esito = cella(riga, 'Esito');
        if (esiti.has(t.id)) esito.append(crea('span', 'review-done', `Deciso: ${descrivi(esiti.get(t.id))}`));
        else if (inviati.has(t.id) && !completo(t)) esito.append(crea('span', 'review-done', 'Già controllato: ci sono articoli nuovi.'));
        esito.append(comandi(t, riga));
    }
    tabella.hidden = !elenco.length;
    const resto = elenco.length - Math.min(mostrati, elenco.length);
    altri.hidden = !resto;
    altri.textContent = `Mostra altri ${Math.min(PAGINA, resto)} (ne restano ${resto})`;
    for (const [nome, quali] of Object.entries(elenchi)) {
        document.querySelector(`[data-quanti="${nome}"]`).textContent = `(${quali().length})`;
    }
    const vuoto = { 'da-decidere': 'Nessun tema da decidere.', decisi: 'Nessuna decisione da inviare.', inviati: 'Nessun tema inviato finora.' };
    stato.textContent = elenco.length
        ? `${plurale(elenco.length, 'tema', 'temi')} in questa lista${resto ? `, qui i primi ${elenco.length - resto}` : ''}.`
        : vuoto[vista];
    aggiornaBarra();
    if (posto !== undefined && corpo.rows.length) {
        corpo.rows[Math.min(posto, corpo.rows.length - 1)].querySelector('button')?.focus({ preventScroll: false });
    }
}

annulla.addEventListener('click', () => {
    if (!ultima) return;
    const { t, prima } = ultima;
    if (prima) esiti.set(t.id, prima); else esiti.delete(t.id);
    ultima = null;
    ricorda();
    disegna();
    tabella.querySelector(`tr[data-id="${t.id}"] button`)?.focus();
});

invia.addEventListener('click', () => {
    ultima = null;
    ultimaRiga.textContent = 'Si è aperta GitHub: premi «Create». Tra un paio di minuti ricarica questa pagina: i temi inviati passano in «Già inviati».';
    annulla.hidden = true;
});

altri.addEventListener('click', () => {
    const primo = mostrati;
    mostrati += PAGINA;
    disegna();
    tabella.tBodies[0].rows[primo]?.querySelector('button')?.focus();
});

for (const scelta of document.querySelectorAll('input[name="vista"]')) {
    scelta.addEventListener('change', () => { vista = scelta.value; ultima = null; mostrati = PAGINA; disegna(); });
}
for (const scelta of document.querySelectorAll('input[name="genere"]')) {
    scelta.addEventListener('change', () => { genere = scelta.value; ultima = null; mostrati = PAGINA; disegna(); });
}

Promise.all([
    fetch('data/manutenzione.json', { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }),
    // Il file può non esserci finché non arriva la prima revisione
    fetch('revisione/manutenzione.tsv', { cache: 'no-cache' }).then(r => (r.ok ? r.text() : '')),
])
    .then(([dati, tsv]) => {
        // I mesi più recenti in alto, come nelle altre revisioni
        temi = dati.temi.slice().sort((a, b) => b.mese.localeCompare(a.mese) || a.via.localeCompare(b.via, 'it'));
        inviati = leggiTsv(tsv);
        // Decisioni già applicate dal sito: i temi tolti non ci sono più, i giusti e i corretti sono nel file. Una
        // decisione nuova su un tema già inviato resta da inviare
        for (const [id, valore] of [...esiti]) {
            const riga = inviati.get(id);
            const tema = temi.find(t => t.id === id);
            const applicata = riga && tema && Number(riga.articoli || 0) >= tema.articoli && (
                valore === GIUSTO ? riga.esito === 'ok'
                    : valore === TOGLI ? riga.esito === 'no'
                        : riga.esito === 'ok' && valore === `${CORREZIONE}${riga.tipo_giusto}/${riga.generi_giusti}`);
            if (!tema || applicata) esiti.delete(id);
        }
        ricorda();
        disegna();
    })
    .catch(err => {
        console.error('Errore nel caricamento dei temi:', err);
        stato.textContent = `Non riesco a caricare i temi (${err.message}).`;
    });
