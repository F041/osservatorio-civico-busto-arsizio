// Manutenzione · Mappa (manutenzione.html): i temi di manutenzione raccontati dai giornali, per via.
// Un tema è una via, un tipo e un mese (scripts/build_manutenzione.py). Sotto la mappa il navigatore del periodo di
// Sicurezza (js/notizie.js); accanto alle vie le icone dei tipi; sulla mappa solo le vie con almeno SOGLIA temi.
import { caricaMappa } from './mappa.js';
import { navigatore } from './notizie.js';
import { formatDate } from './formato.js';
import { ICONE_TIPI } from './icone-manutenzione.js';
import {
    TIPI, GENERI, TUTTA_LA_CITTA, SOGLIA, caricaJson, crea, filtro, fonti, giorno, integer, iso, mappaVie,
    nomeMese, perVia, tabellaVie,
} from './manutenzione-comune.js';

const stato = document.getElementById('man-stato');
const contenitore = document.getElementById('man-mappa');
const quantiTemi = n => `${integer.format(n)} ${n === 1 ? 'tema' : 'temi'}`;

Promise.all([caricaMappa(), caricaJson('data/manutenzione.json')]).then(([mappa, dati]) => {
    // Il giorno di un tema, per il navigatore: il primo giorno raccontato, o metà del mese se l'articolo non lo dice
    const temi = dati.temi.map(t => ({ ...t, data: t.giorni[0] ?? `${t.mese}-15` }));
    const giorni = temi.map(t => t.data).sort();
    const tipi = Object.entries(TIPI).filter(([t]) => temi.some(x => x.tipo === t));
    const fTipi = filtro('Tipi', tipi, { multiplo: true, scelti: tipi.map(([t]) => t), nome: 'tipo', icone: ICONE_TIPI });
    const fGeneri = filtro('Cosa raccontano', [['', 'Tutto'], ...Object.entries(GENERI)], { scelti: [''], nome: 'genere' });
    const elenco = crea('div');
    const dettaglio = crea('section', 'news-detail');
    dettaglio.setAttribute('aria-live', 'polite');
    const citta = crea('details');

    let scelti = temi;
    let nelPeriodo = temi;
    const mostraVia = (nome, daTabella) => {
        const suoi = nelPeriodo.filter(t => t.via === nome).sort((a, b) => b.data.localeCompare(a.data));
        dettaglio.replaceChildren(crea('h3', '', nome), ...suoi.map(voceTema));
        if (daTabella) mappa_.mostra(nome);
        dettaglio.scrollIntoView({ block: 'nearest' });
    };
    contenitore.append(fTipi.gruppo, fGeneri.gruppo);
    const mappa_ = mappaVie(contenitore, mappa, {
        etichetta: 'Mappa delle vie con temi di manutenzione', unita: 'temi', alClick: mostraVia, insieme: ICONE_TIPI, nomi: TIPI,
    });
    const nav = navigatore({ da: giorni[0], a: giorni.at(-1), eventi: [] }, (da, a) => disegna(da, a), {
        fatti: temi,
        didascalia: 'Temi per settimana in tutta Busto. Trascina le maniglie o la parte evidenziata per cambiare periodo.',
    });
    contenitore.append(nav.blocco, elenco, dettaglio, citta);

    function disegna(da, a) {
        nelPeriodo = scelti.filter(t => giorno(t.data) >= da && giorno(t.data) <= a);
        const inVia = nelPeriodo.filter(t => t.via !== TUTTA_LA_CITTA);
        const tutte = perVia(inVia, t => [t.tipo]);
        const conta = tutte.filter(([, n]) => n >= SOGLIA)
            .map(([n, valore, icone]) => ({ n, valore, icone, testo: `${n}: ${quantiTemi(valore)}` }));
        mappa_.aggiorna(conta);
        nav.riassunto.textContent = `Dal ${formatDate(iso(da))} al ${formatDate(iso(a))}: ${quantiTemi(inVia.length)} in ` +
            `${integer.format(tutte.length)} ${tutte.length === 1 ? 'via o luogo' : 'vie e luoghi'}. Sulla mappa e nella tabella ` +
            `${conta.length === 1 ? 'la via' : `le ${integer.format(conta.length)} vie`} con almeno ${SOGLIA} temi.`;
        tabellaVie(elenco, conta, { didascalia: 'Vie e luoghi con più temi nel periodo', alClick: mostraVia, sullaMappa: mappa_.sullaMappa });
        dettaglio.replaceChildren(crea('p', 'safety-muted', conta.length
            ? 'Tocca una via sulla mappa o nella tabella per vedere i suoi temi.'
            : `Nessuna via ha almeno ${SOGLIA} temi in questo periodo: allarga il periodo sotto la mappa o scegli altri tipi.`));
        const perCitta = nelPeriodo.filter(t => t.via === TUTTA_LA_CITTA).sort((x, y) => y.data.localeCompare(x.data));
        citta.hidden = !perCitta.length;
        citta.replaceChildren(crea('summary', '', `Temi che riguardano tutta la città nel periodo (${integer.format(perCitta.length)})`),
            ...perCitta.map(voceTema));
    }
    function filtra() {
        const tipiScelti = new Set(fTipi.valori());
        const [genere] = fGeneri.valori();
        scelti = temi.filter(t => tipiScelti.has(t.tipo) && (!genere || t.generi.includes(genere)));
        nav.serie(scelti);
        disegna(...nav.periodo());
    }
    fTipi.gruppo.addEventListener('change', filtra);
    fGeneri.gruppo.addEventListener('change', filtra);
    filtra();
    stato.remove();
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
