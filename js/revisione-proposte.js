// Revisione delle proposte per quartiere (revisione-proposte.html, issue #34). Le proposte di Haiku non ancora decise
// non sono mai sul sito: stanno nella collezione Firestore chiusa `proposte_candidate`, e sul PC
// `scripts/proposte.py esporta` le scrive in un file. Questa pagina legge quel file dal computer di chi controlla (niente
// parte verso internet) e i dati pubblici del sito, per mostrare sotto ogni proposta i fatti con i link agli articoli.
// Per ogni proposta: Accetta, Correggi (scala, tipo, titolo, testo, vie, idea, costo, righe del perché da togliere) o
// Scarta. Le scartate restano in Firestore, mai cancellate. Le
// decisioni restano in questo browser finché non si scaricano come file; `scripts/proposte.py applica` le mette in
// revisione/proposte.tsv e riscrive data/proposte.json con le sole accettate.
import { caricaJson, crea, fonti, nomeGiorno, nomeMese } from './manutenzione-comune.js';

// Riga di misura sopra il perché (campo misura, scripts/proposte.py): i fatti nelle vie della proposta, per contarli di
// nuovo dopo un intervento. Non è una stima di quanti se ne eviterebbero.
function testoMisura(m) {
    const n = (x, uno, tanti) => `${x} ${x === 1 ? uno : tanti}`;
    return `Nelle vie della proposta: ${n(m.ultimo_anno, 'fatto', 'fatti')} nell'ultimo anno, ${m.totale} da ${nomeMese(m.dal)}, `
        + `quando partono i dati per via (Sicurezza, Manutenzione e incidenti stradali), contati al ${nomeGiorno(m.al)}.`;
}

const MEMORIA = 'revisione-proposte-esiti';
const TIPI = { strada: 'Interventi in strada', biblioteca: 'Biblioteca delle cose', servizi: 'Servizi e spazi', regole: 'Regole e vincoli' };
// Fasce di scripts/proposte.py (FASCE), IVA esclusa
const COSTI = { basso: 'Costo fino a 5.000 €', medio: 'Costo da 5.000 a 50.000 €', alto: 'Costo oltre 50.000 €' };
const GENERI = { fatto: 'Fatto', tema: 'Problema segnalato', incidente: 'Incidente', evento: 'Evento', servizio: 'Servizio', residenti: 'Residenti', profilo: 'Profilo del quartiere' };
const SCALE = { progetto: 'Progetto di quartiere', piccolo: 'Piccolo intervento' };
const COLONNE = ['id', 'esito', 'deciso', 'tipo', 'titolo', 'testo', 'vie', 'costo', 'perche_tolti', 'scala', 'idea',
    'effetti_tolti'];
const FONTI_EFFETTI = { 'osm-bus': 'linee degli autobus, OpenStreetMap', pgt: 'Piano dei servizi del PGT', articoli: 'articoli' };
const MAX_TITOLO = 80;
const MAX_TESTO = 400;
const MAX_TESTO_PROGETTO = 600;

const file = document.getElementById('file');
const stato = document.getElementById('stato');
const filtri = document.getElementById('filtri');
const sceltaZona = document.getElementById('zona');
const elenco = document.getElementById('elenco');
const barra = document.getElementById('barra');
const conteggio = document.getElementById('conteggio');
const scarica = document.getElementById('scarica');

let candidate = [];
let vista = 'da-decidere';
let zona = '';
let esiti = new Map();
try {
    esiti = new Map(Object.entries(JSON.parse(localStorage.getItem(MEMORIA) ?? '{}')));
} catch { /* memoria del browser non disponibile */ }

function ricorda() {
    try {
        localStorage.setItem(MEMORIA, JSON.stringify(Object.fromEntries(esiti)));
    } catch { /* niente */ }
}

// I dati pubblici del sito, per i link degli articoli: un file che manca non ferma la pagina
const pubblici = Promise.all([
    caricaJson('data/notizie.json').then(d => new Map(d.fatti.map(f => [f.id, f]))).catch(() => new Map()),
    caricaJson('data/manutenzione.json').then(d => new Map(d.temi.map(t => [t.id, t]))).catch(() => new Map()),
    caricaJson('data/incidenti.json').then(d => new Map(d.incidenti.map(i => [i.id, i]))).catch(() => new Map()),
    caricaJson('data/calendario.json').then(d => new Map(d.eventi.map(e => [e.id, e]))).catch(() => new Map()),
    caricaJson('data/idee-altrove.json').then(d => new Map(d.idee.map(i => [i.id, i]))).catch(() => new Map()),
]).then(([fatto, tema, incidente, evento, idee]) => ({ fatto, tema, incidente, evento, idee }));

function articoli(genere, id, dati) {
    const voce = dati[genere]?.get(id);
    if (!voce) return crea('p', 'safety-muted', 'Non è più nei dati del sito.');
    if (genere === 'fatto') {
        return fonti({ link: voce.articoli.map(a => ({ fonte: a.fonte, data: a.data, url: a.url })), testate: [] });
    }
    if (genere === 'evento') {
        const p = crea('p', 'safety-muted');
        const a = crea('a', '', `Pagina dell'evento, ${nomeGiorno(voce.dal)}`);
        a.href = voce.link;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        p.append(a);
        return p;
    }
    return fonti(voce);
}

function quando(voce, genere) {
    if (genere === 'tema') return nomeMese(voce.mese);
    return nomeGiorno(genere === 'fatto' ? voce.data : genere === 'incidente' ? voce.giorno : voce.dal);
}

function decisa(p) {
    return esiti.has(p.id);
}

function aggiornaBarra() {
    const n = candidate.filter(decisa).length;
    barra.hidden = !candidate.length;
    conteggio.textContent = `${n} di ${candidate.length} proposte decise.`;
    scarica.hidden = !n;
}

function etichettaEsito(e) {
    if (e.esito === 'ok') return 'Accettata';
    if (e.esito === 'no') return 'Scartata';
    return 'Accettata con correzioni';
}

function campo(etichetta, controllo) {
    const l = crea('label', 'proposta-campo');
    l.append(crea('span', '', etichetta), controllo);
    return l;
}

// Il modulo per correggere: parte dai valori della proposta (o dalla correzione già salvata)
function modulo(p, articolo, dati) {
    const prima = esiti.get(p.id)?.esito === 'corretta' ? esiti.get(p.id) : {};
    const form = crea('form', 'proposta-modulo');
    const scalaP = p.scala || 'piccolo';
    const scala = crea('select', 'review-select');
    for (const [k, v] of Object.entries(SCALE)) scala.append(new Option(v, k, false, (prima.scala || scalaP) === k));
    const ideaP = p.idea || '';
    const idea = crea('select', 'review-select');
    idea.append(new Option('Nessuna', '-', false, (prima.idea || ideaP || '-') === '-'));
    for (const [k, v] of dati.idee) idea.append(new Option(`${v.titolo} (${v.comune})`, k, false, (prima.idea || ideaP) === k));
    const tipo = crea('select', 'review-select');
    for (const [k, v] of Object.entries(TIPI)) tipo.append(new Option(v, k, false, (prima.tipo || p.tipo) === k));
    const titolo = crea('input');
    titolo.maxLength = MAX_TITOLO;
    titolo.value = prima.titolo || p.titolo;
    const testo = crea('textarea');
    const massimo = () => (scala.value === 'progetto' ? MAX_TESTO_PROGETTO : MAX_TESTO);
    testo.maxLength = massimo();
    scala.addEventListener('change', () => { testo.maxLength = massimo(); });
    testo.rows = 4;
    testo.value = prima.testo || p.testo;
    const vie = crea('input');
    vie.value = prima.vie ? (prima.vie === '-' ? '' : prima.vie) : p.vie.join('; ');
    const costo = crea('select', 'review-select');
    for (const [k, v] of [['basso', 'Fino a 5.000 €'], ['medio', 'Da 5.000 a 50.000 €'], ['alto', 'Oltre 50.000 €'], ['null', 'Nessun costo']]) {
        costo.append(new Option(v, k, false, (prima.costo || String(p.costo)) === k));
    }
    form.append(campo('Scala', scala), campo('Tipo', tipo), campo(`Titolo (fino a ${MAX_TITOLO} caratteri)`, titolo),
        campo(`Testo (fino a ${MAX_TESTO} caratteri, ${MAX_TESTO_PROGETTO} per un progetto)`, testo),
        campo('Vie, separate da punto e virgola', vie), campo('Idea già provata altrove', idea), campo('Costo', costo));
    const tolti = new Set((prima.perche_tolti ?? '').split(' ').filter(Boolean));
    const scelte = crea('fieldset', 'review-genres');
    scelte.append(crea('legend', '', 'Righe del perché da togliere'));
    p.perche.forEach((r, n) => {
        const l = crea('label', 'review-check');
        const c = crea('input');
        c.type = 'checkbox';
        c.value = String(n);
        c.checked = tolti.has(String(n));
        l.append(c, `${n + 1}. ${r.testo}`);
        scelte.append(l);
    });
    const errore = crea('p', 'review-error');
    errore.setAttribute('role', 'alert');
    const salva = crea('button', 'review-button review-giusto', 'Salva la correzione');
    salva.type = 'submit';
    const chiudi = crea('button', 'link-button', 'Annulla');
    chiudi.type = 'button';
    chiudi.addEventListener('click', () => form.remove());
    const effetti = p.effetti ?? [];
    const toltiEffetti = new Set((prima.effetti_tolti ?? '').split(' ').filter(Boolean));
    const sceltaEffetti = crea('fieldset', 'review-genres');
    sceltaEffetti.append(crea('legend', '', 'Effetti su altro da togliere'));
    effetti.forEach((x, n) => {
        const l = crea('label', 'review-check');
        const c = crea('input');
        c.type = 'checkbox';
        c.value = String(n);
        c.checked = toltiEffetti.has(String(n));
        l.append(c, `${n + 1}. ${x.testo}`);
        sceltaEffetti.append(l);
    });
    if (!effetti.length) sceltaEffetti.hidden = true;
    form.append(scelte, sceltaEffetti, errore, salva, chiudi);
    form.addEventListener('submit', ev => {
        ev.preventDefault();
        const via = vie.value.split(';').map(v => v.trim()).filter(Boolean);
        const togli = [...scelte.querySelectorAll('input:checked')].map(c => c.value);
        if (!titolo.value.trim() || !testo.value.trim()) {
            errore.textContent = 'Titolo e testo non possono essere vuoti.';
            return;
        }
        if (togli.length === p.perche.length) {
            errore.textContent = 'Lascia almeno una riga del perché, o scarta la proposta.';
            return;
        }
        const diversa = (a, b) => (a.trim() !== b ? a.trim() : '');
        if (testo.value.trim().length > massimo()) {
            errore.textContent = `Il testo di un piccolo intervento sta in ${MAX_TESTO} caratteri.`;
            return;
        }
        const correzione = {
            esito: 'corretta',
            scala: scala.value !== scalaP ? scala.value : '',
            idea: idea.value !== (ideaP || '-') ? idea.value : '',
            tipo: tipo.value !== p.tipo ? tipo.value : '',
            titolo: diversa(titolo.value, p.titolo),
            testo: diversa(testo.value, p.testo),
            vie: via.join('; ') !== p.vie.join('; ') ? (via.join('; ') || '-') : '',
            costo: costo.value !== String(p.costo) ? costo.value : '',
            perche_tolti: togli.join(' '),
            effetti_tolti: [...sceltaEffetti.querySelectorAll('input:checked')].map(c => c.value).join(' '),
        };
        const niente = ['scala', 'idea', 'tipo', 'titolo', 'testo', 'vie', 'costo', 'perche_tolti', 'effetti_tolti']
            .every(k => !correzione[k]);
        decidi(p, niente ? { esito: 'ok' } : correzione, articolo);
    });
    return form;
}

function decidi(p, esito, articolo) {
    esiti.set(p.id, { ...esito, deciso: new Date().toISOString().slice(0, 10) });
    ricorda();
    aggiornaBarra();
    if (vista === 'da-decidere') {
        const prossimo = articolo.nextElementSibling?.querySelector('h3');
        articolo.remove();
        stato.textContent = `${etichettaEsito(esito)}: ${p.titolo}`;
        prossimo?.focus();
    } else {
        disegna();
    }
}

function scheda(p, dati) {
    const art = crea('article', 'proposta-scheda');
    const e = esiti.get(p.id);
    if (e) art.append(crea('p', 'review-done', etichettaEsito(e)));
    art.append(crea('p', 'proposta-meta', `${p.zona} · ${SCALE[p.scala || 'piccolo']} · ${TIPI[p.tipo] ?? p.tipo}`));
    const h = crea('h3', '', p.titolo);
    h.tabIndex = -1;
    art.append(h, crea('p', '', p.testo));
    if (p.vie.length) art.append(crea('p', 'safety-muted', `Vie: ${p.vie.join(', ')}`));
    if (p.idea) {
        const idea = dati.idee.get(p.idea);
        const riga = crea('p', 'safety-muted', 'Idea già provata altrove: ');
        if (idea) {
            const a = crea('a', '', `${idea.titolo}, ${idea.comune}${idea.anno ? ` (${idea.anno})` : ''}`);
            a.href = idea.link;
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            riga.append(a);
        } else {
            riga.append(`${p.idea} (non è più nel catalogo)`);
        }
        art.append(riga);
    }
    art.append(crea('p', 'safety-muted', p.costo ? `${COSTI[p.costo]}, IVA esclusa. ${p.costo_fonte}` : 'Costo: nessuna voce del prezzario.'));
    art.append(crea('h4', '', 'Perché'));
    if (p.misura) art.append(crea('p', 'safety-muted', testoMisura(p.misura)));
    const ol = crea('ol', 'proposta-perche');
    for (const r of p.perche) {
        const li = crea('li');
        const voce = r.id ? dati[r.genere]?.get(r.id) : null;
        li.append(crea('strong', '', `${GENERI[r.genere] ?? r.genere}${voce ? `, ${quando(voce, r.genere)}` : ''}: `), r.testo);
        if (r.id) li.append(articoli(r.genere, r.id, dati));
        ol.append(li);
    }
    art.append(ol);
    if (p.interventi?.length) {
        art.append(crea('h4', '', 'Interventi'));
        const ul = crea('ul');
        for (const x of p.interventi) ul.append(crea('li', '', `${x.genere}: ${x.cosa}`));
        art.append(ul);
    }
    if (p.effetti?.length) {
        art.append(crea('h4', '', 'Cosa cambia per altri'));
        const ul = crea('ul');
        for (const x of p.effetti) ul.append(crea('li', '', `${x.testo} (dato: ${FONTI_EFFETTI[x.fonte] ?? x.fonte}, ${x.rif})`));
        art.append(ul);
    }
    const azioni = crea('div', 'review-actions');
    const accetta = crea('button', 'review-button review-giusto', 'Accetta');
    const correggi = crea('button', 'review-button', 'Correggi');
    const scarta = crea('button', 'review-button review-togli', 'Scarta');
    for (const b of [accetta, correggi, scarta]) b.type = 'button';
    accetta.setAttribute('aria-pressed', String(e?.esito === 'ok'));
    scarta.setAttribute('aria-pressed', String(e?.esito === 'no'));
    accetta.addEventListener('click', () => decidi(p, { esito: 'ok' }, art));
    scarta.addEventListener('click', () => decidi(p, { esito: 'no' }, art));
    correggi.addEventListener('click', () => {
        art.querySelector('.proposta-modulo')?.remove();
        const f = modulo(p, art, dati);
        azioni.after(f);
        f.querySelector('select')?.focus();
    });
    azioni.append(accetta, correggi, scarta);
    if (e) {
        const annulla = crea('button', 'link-button', 'Togli la decisione');
        annulla.type = 'button';
        annulla.addEventListener('click', () => {
            esiti.delete(p.id);
            ricorda();
            aggiornaBarra();
            disegna();
        });
        azioni.append(annulla);
    }
    art.append(azioni);
    return art;
}

async function disegna() {
    const dati = await pubblici;
    const scelte = candidate.filter(p => (!zona || p.zona === zona)
        && (vista === 'da-decidere' ? !decisa(p) : decisa(p)));
    elenco.replaceChildren(...scelte.map(p => scheda(p, dati)));
    if (!scelte.length) {
        elenco.append(crea('p', '', vista === 'da-decidere' ? 'Nessuna proposta da decidere qui.' : 'Nessuna proposta decisa qui.'));
    }
    for (const [v, n] of [['da-decidere', candidate.filter(p => !decisa(p)).length],
        ['decise', candidate.filter(decisa).length]]) {
        document.querySelector(`[data-quanti="${v}"]`).textContent = `(${n})`;
    }
    aggiornaBarra();
}

function tsv() {
    const pulisci = v => String(v ?? '').replace(/[\t\r\n]+/g, ' ').trim();
    const righe = candidate.filter(decisa).map(p => {
        const e = { id: p.id, ...esiti.get(p.id) };
        return COLONNE.map(c => pulisci(e[c])).join('\t');
    });
    return [COLONNE.join('\t'), ...righe].join('\n') + '\n';
}

scarica.addEventListener('click', () => {
    const url = URL.createObjectURL(new Blob([tsv()], { type: 'text/tab-separated-values' }));
    const a = crea('a');
    a.href = url;
    a.download = `decisioni-proposte-${new Date().toISOString().slice(0, 10)}.tsv`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    stato.textContent = 'File scaricato. Ora lancia il comando qui sotto con il file scaricato.';
});

file.addEventListener('change', async () => {
    const scelto = file.files?.[0];
    if (!scelto) return;
    try {
        const dati = JSON.parse(await scelto.text());
        if (!Array.isArray(dati.candidate)) throw new Error('manca candidate');
        candidate = dati.candidate.filter(p => /^pr-[0-9a-f]{8}$/.test(p.id) && Array.isArray(p.perche));
    } catch (e) {
        console.error(e);
        stato.textContent = 'Questo file non è quello di scripts/proposte.py esporta.';
        return;
    }
    // Le decisioni di file vecchi non servono più
    for (const id of [...esiti.keys()]) if (!candidate.some(p => p.id === id)) esiti.delete(id);
    ricorda();
    const zone = [...new Set(candidate.map(p => p.zona))].sort((a, b) => a.localeCompare(b, 'it'));
    sceltaZona.replaceChildren(new Option('Tutti', ''), ...zone.map(z => new Option(z, z)));
    zona = '';
    filtri.hidden = false;
    stato.textContent = `${candidate.length} proposte nel file.`;
    disegna();
});

sceltaZona.addEventListener('change', () => {
    zona = sceltaZona.value;
    disegna();
});
for (const r of document.querySelectorAll('input[name="vista"]')) {
    r.addEventListener('change', () => {
        vista = r.value;
        disegna();
    });
}
