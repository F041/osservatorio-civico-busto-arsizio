// Manutenzione · Proposte (proposte.html; «Proposte low cost» fino al 01/12/2026): le vie dove un problema torna negli
// articoli, con gli incidenti raccontati nella stessa via nello stesso periodo. È la base per le proposte, che si
// aggiungeranno a mano. Dal 01/12/2026 (decisione dell'utente): fuori i problemi che hanno già lavori fatti o annunciati
// dello stesso tipo nella stessa via, nello stesso mese o dopo (non è una proposta se c'è già il cantiere), e solo le vie
// con almeno SOGLIA incidenti.
import { SOGLIA, TIPI, TUTTA_LA_CITTA, caricaJson, crea, fonti, integer, nomeMese } from './manutenzione-comune.js';

const stato = document.getElementById('prp-stato');
const contenitore = document.getElementById('prp-elenco');

Promise.all([caricaJson('data/manutenzione.json'), caricaJson('data/incidenti.json')]).then(([dati, inc]) => {
    const da = dati.periodo[0];
    const LAVORI = ['intervento', 'annuncio'];
    const conLavori = t => dati.temi.some(x => x.via === t.via && x.tipo === t.tipo && x.mese >= t.mese
        && x.generi.some(g => LAVORI.includes(g)));
    const problemi = dati.temi.filter(t => t.ripetuto && t.via !== TUTTA_LA_CITTA && t.generi.includes('segnalazione')
        && t.tipo !== 'progetto');
    const ripetuti = problemi.filter(t => !conLavori(t));
    const incidenti = inc.incidenti.filter(i => i.giorno.slice(0, 7) >= da);
    const vie = new Map();
    for (const t of ripetuti) {
        const v = vie.get(t.via) ?? { via: t.via, temi: [], incidenti: 0 };
        v.temi.push(t);
        vie.set(t.via, v);
    }
    for (const i of incidenti) if (vie.has(i.via)) vie.get(i.via).incidenti++;
    // Solo le vie con almeno SOGLIA incidenti (decisioni dell'utente del 30/11 e del 01/12/2026)
    const ordinate = [...vie.values()].filter(v => v.incidenti >= SOGLIA)
        .sort((a, b) => b.incidenti - a.incidenti || b.temi.length - a.temi.length || a.via.localeCompare(b.via, 'it'));

    const tutteLeVie = new Set(problemi.map(t => t.via));
    const giaLavori = [...tutteLeVie].filter(v => !vie.has(v)).length;
    contenitore.append(crea('p', 'studio-sintesi',
        `Da ${nomeMese(da)} a ${nomeMese(dati.periodo[1])}: ${integer.format(tutteLeVie.size)} vie e luoghi con un problema che ` +
        `gli articoli descrivono come ricorrente. In ${integer.format(giaLavori)} ci sono già lavori fatti o annunciati per ` +
        `tutti i problemi. Delle altre, qui ${ordinate.length === 1 ? 'la sola' : `le ${integer.format(ordinate.length)}`} ` +
        `dove nello stesso periodo i giornali raccontano almeno ${SOGLIA} incidenti stradali.`));

    const tabella = crea('table', 'summary-table');
    tabella.createCaption().textContent = 'Problemi che tornano, senza lavori, per via, con gli incidenti stradali nella stessa via';
    const testa = tabella.createTHead().insertRow();
    for (const t of ['Via o luogo', 'Problemi che tornano', 'Incidenti stradali nella via']) {
        const th = crea('th', '', t);
        th.scope = 'col';
        testa.append(th);
    }
    const corpo = tabella.createTBody();
    for (const v of ordinate) {
        const riga = corpo.insertRow();
        const th = crea('th', '', v.via);
        th.scope = 'row';
        riga.append(th);
        const cella = riga.insertCell();
        const dettagli = crea('details');
        const tipi = [...new Set(v.temi.map(t => TIPI[t.tipo] ?? t.tipo))].join(', ');
        dettagli.append(crea('summary', '', tipi));
        for (const t of v.temi.sort((a, b) => b.mese.localeCompare(a.mese))) {
            dettagli.append(crea('p', '', `${nomeMese(t.mese)}: ${t.riassunti[0] ?? ''}`), fonti(t));
        }
        cella.append(dettagli);
        const n = riga.insertCell();
        n.className = 'num';
        n.textContent = integer.format(v.incidenti);
    }
    const involucro = crea('div', 'table-responsive-wrapper');
    involucro.append(tabella);
    contenitore.append(involucro);
    stato.textContent = '';
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare i dati. Riprova tra qualche minuto.';
});
