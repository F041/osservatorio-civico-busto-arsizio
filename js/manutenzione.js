// Manutenzione · Mappa (manutenzione.html): i temi di manutenzione raccontati dai giornali, per via.
// Un tema è una via, un tipo e un mese (scripts/build_manutenzione.py).
import { caricaMappa } from './mappa.js';
import {
    TIPI, GENERI, TUTTA_LA_CITTA, caricaJson, crea, filtro, fonti, integer, mappaVie, nomeMese, perVia, tabellaVie,
} from './manutenzione-comune.js';

const stato = document.getElementById('man-stato');
const contenitore = document.getElementById('man-mappa');

Promise.all([caricaMappa(), caricaJson('data/manutenzione.json')]).then(([mappa, dati]) => {
    const temi = dati.temi;
    const tipi = Object.entries(TIPI).filter(([t]) => temi.some(x => x.tipo === t));
    const fTipi = filtro('Tipi', tipi, { multiplo: true, scelti: tipi.map(([t]) => t), nome: 'tipo' });
    const fGeneri = filtro('Cosa raccontano', [['', 'Tutto'], ...Object.entries(GENERI)], { scelti: [''], nome: 'genere' });
    const sintesi = crea('p', 'studio-sintesi');
    const elenco = crea('div');
    const dettaglio = crea('section', 'news-detail');
    dettaglio.setAttribute('aria-live', 'polite');
    const citta = crea('details');

    let scelti = temi;
    const mostraVia = (nome, daTabella) => {
        const suoi = scelti.filter(t => t.via === nome).sort((a, b) => b.mese.localeCompare(a.mese));
        dettaglio.replaceChildren(crea('h3', '', nome), ...suoi.map(voceTema));
        if (daTabella) mappa_.mostra(nome);
        dettaglio.scrollIntoView({ block: 'nearest' });
    };
    const mappa_ = mappaVie(contenitore, mappa, { etichetta: 'Mappa delle vie con temi di manutenzione', unita: 'temi', alClick: mostraVia });
    contenitore.prepend(fTipi.gruppo, fGeneri.gruppo, sintesi);
    contenitore.append(elenco, dettaglio, citta);

    function disegna() {
        const tipiScelti = new Set(fTipi.valori());
        const [genere] = fGeneri.valori();
        scelti = temi.filter(t => tipiScelti.has(t.tipo) && (!genere || t.generi.includes(genere)));
        const inVia = scelti.filter(t => t.via !== TUTTA_LA_CITTA);
        const conta = perVia(inVia).map(([n, valore]) => ({ n, valore, testo: `${n}: ${integer.format(valore)} ${valore === 1 ? 'tema' : 'temi'}` }));
        mappa_.aggiorna(conta);
        sintesi.textContent = `Da ${nomeMese(dati.periodo[0])} a ${nomeMese(dati.periodo[1])}: ${integer.format(inVia.length)} ` +
            `temi in ${integer.format(conta.length)} vie e luoghi.`;
        tabellaVie(elenco, conta, { didascalia: 'Vie e luoghi con più temi', alClick: mostraVia, sullaMappa: mappa_.sullaMappa });
        dettaglio.replaceChildren(crea('p', 'safety-muted', 'Tocca una via sulla mappa o nella tabella per vedere i suoi temi.'));
        const perCitta = scelti.filter(t => t.via === TUTTA_LA_CITTA).sort((a, b) => b.mese.localeCompare(a.mese));
        citta.hidden = !perCitta.length;
        citta.replaceChildren(crea('summary', '', `Temi che riguardano tutta la città (${integer.format(perCitta.length)})`),
            ...perCitta.map(voceTema));
    }
    fTipi.gruppo.addEventListener('change', disegna);
    fGeneri.gruppo.addEventListener('change', disegna);
    disegna();
    stato.textContent = '';
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare i dati della manutenzione. Riprova tra qualche minuto.';
});

function voceTema(t) {
    const voce = crea('article', 'news-detail-item');
    voce.append(crea('h4', '', `${TIPI[t.tipo] ?? t.tipo}, ${nomeMese(t.mese)}`));
    voce.append(crea('p', 'safety-muted', t.generi.map(g => GENERI[g]).join(' · ')));
    for (const r of t.riassunti) voce.append(crea('p', '', r));
    voce.append(crea('p', 'safety-muted', fonti(t.testate, t.articoli)));
    return voce;
}
