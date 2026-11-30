// Manutenzione · Proposte low cost (proposte.html): le vie dove un problema torna negli articoli, con gli incidenti
// raccontati nella stessa via nello stesso periodo. È la base per le proposte, che si aggiungeranno a mano.
import { TIPI, TUTTA_LA_CITTA, caricaJson, crea, fonti, integer, nomeMese } from './manutenzione-comune.js';

const stato = document.getElementById('prp-stato');
const contenitore = document.getElementById('prp-elenco');

Promise.all([caricaJson('data/manutenzione.json'), caricaJson('data/incidenti.json')]).then(([dati, inc]) => {
    const da = dati.periodo[0];
    const ripetuti = dati.temi.filter(t => t.ripetuto && t.via !== TUTTA_LA_CITTA && t.generi.includes('segnalazione'));
    const incidenti = inc.incidenti.filter(i => i.giorno.slice(0, 7) >= da);
    const vie = new Map();
    for (const t of ripetuti) {
        const v = vie.get(t.via) ?? { via: t.via, temi: [], incidenti: 0 };
        v.temi.push(t);
        vie.set(t.via, v);
    }
    for (const i of incidenti) if (vie.has(i.via)) vie.get(i.via).incidenti++;
    // Solo le vie con almeno un incidente (decisione dell'utente del 30/11/2026): le altre non dicono niente su questa pagina
    const ordinate = [...vie.values()].filter(v => v.incidenti)
        .sort((a, b) => b.incidenti - a.incidenti || b.temi.length - a.temi.length || a.via.localeCompare(b.via, 'it'));

    contenitore.append(crea('p', 'studio-sintesi',
        `Da ${nomeMese(da)} a ${nomeMese(dati.periodo[1])}: ${integer.format(vie.size)} vie e luoghi con un problema che ` +
        `gli articoli descrivono come ricorrente. Qui ${ordinate.length === 1 ? 'la sola' : `le ${integer.format(ordinate.length)}`} ` +
        `dove nello stesso periodo i giornali raccontano anche incidenti.`));

    const tabella = crea('table', 'summary-table');
    tabella.createCaption().textContent = 'Problemi che tornano, per via, con gli incidenti nella stessa via';
    const testa = tabella.createTHead().insertRow();
    for (const t of ['Via o luogo', 'Problemi che tornano', 'Incidenti']) {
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
            dettagli.append(crea('p', '', `${nomeMese(t.mese)}: ${t.riassunti[0] ?? ''}`), crea('p', 'safety-muted', fonti(t.testate, t.articoli)));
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
