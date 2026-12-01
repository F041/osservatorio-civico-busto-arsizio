// Manutenzione · Incidenti (incidenti.html): gli incidenti stradali raccontati dai giornali, per via.
// Un incidente è un giorno e una via (scripts/build_incidenti.py). Sotto la mappa il navigatore del periodo di
// Sicurezza (js/notizie.js), che prende il posto del filtro per anno; accanto alle vie le icone dei mezzi coinvolti;
// sulla mappa solo le vie con almeno SOGLIA incidenti.
import { caricaMappa } from './mappa.js';
import { navigatore } from './notizie.js';
import { formatDate } from './formato.js';
import { ICONE_MEZZI } from './icone-manutenzione.js';
import {
    MEZZI, SOGLIA, caricaJson, crea, filtro, fonti, giorno, integer, iso, mappaVie, nomeGiorno, perVia, tabellaVie,
} from './manutenzione-comune.js';

const stato = document.getElementById('inc-stato');
const contenitore = document.getElementById('inc-mappa');
const FASCE = { notte: 'di notte', mattina: 'di mattina', pomeriggio: 'di pomeriggio', sera: 'di sera' };
const quantiIncidenti = n => `${integer.format(n)} ${n === 1 ? 'incidente' : 'incidenti'}`;

// «In prova» finché c'è un incidente non controllato a mano (revisione-manutenzione.html); poi sparisce
function avvisoProva(incidenti) {
    const avviso = document.getElementById('inc-prova');
    const controllati = incidenti.filter(i => i.controllato).length;
    if (!avviso || !incidenti.length) return;
    if (controllati === incidenti.length) avviso.hidden = true;
    else if (controllati) avviso.textContent = `In prova: ${integer.format(controllati)} incidenti su ${integer.format(incidenti.length)} sono controllati a mano.`;
}

Promise.all([caricaMappa(), caricaJson('data/incidenti.json')]).then(([mappa, dati]) => {
    avvisoProva(dati.incidenti);
    const tutti = dati.incidenti.map(i => ({ ...i, data: i.giorno }));
    const giorni = tutti.map(i => i.data).sort();
    const mezzi = Object.entries(MEZZI).filter(([m]) => tutti.some(i => i.mezzi.includes(m)));
    const fMezzo = filtro('Coinvolti', [['', 'Tutti'], ...mezzi], { scelti: [''], nome: 'mezzo', icone: ICONE_MEZZI });
    const elenco = crea('div');
    const dettaglio = crea('section', 'news-detail');
    dettaglio.setAttribute('aria-live', 'polite');

    let scelti = tutti;
    let nelPeriodo = tutti;
    const mostraVia = (nome, daTabella) => {
        const suoi = nelPeriodo.filter(i => i.via === nome).sort((a, b) => b.giorno.localeCompare(a.giorno));
        dettaglio.replaceChildren(crea('h3', '', nome), ...suoi.map(voceIncidente));
        if (daTabella) mappa_.mostra(nome);
        dettaglio.scrollIntoView({ block: 'nearest' });
    };
    contenitore.append(fMezzo.gruppo);
    const mappa_ = mappaVie(contenitore, mappa, {
        etichetta: 'Mappa delle vie con incidenti', unita: 'incidenti', alClick: mostraVia, insieme: ICONE_MEZZI, nomi: MEZZI,
    });
    const nav = navigatore({ da: giorni[0], a: giorni.at(-1), eventi: [] }, (da, a) => disegna(da, a), {
        fatti: tutti,
        didascalia: 'Incidenti per settimana in tutta Busto. Trascina le maniglie o la parte evidenziata per cambiare periodo.',
    });
    contenitore.append(nav.blocco, elenco, dettaglio);

    function disegna(da, a) {
        nelPeriodo = scelti.filter(i => giorno(i.data) >= da && giorno(i.data) <= a);
        const tutte = perVia(nelPeriodo, i => i.mezzi);
        const conta = tutte.filter(([, n]) => n >= SOGLIA)
            .map(([n, valore, icone]) => ({ n, valore, icone, testo: `${n}: ${quantiIncidenti(valore)}` }));
        mappa_.aggiorna(conta);
        const morti = nelPeriodo.reduce((s, i) => s + (i.morti ?? 0), 0);
        const conFeriti = nelPeriodo.filter(i => i.feriti).length;
        nav.riassunto.textContent = `Dal ${formatDate(iso(da))} al ${formatDate(iso(a))}: ${quantiIncidenti(nelPeriodo.length)} in ` +
            `${integer.format(tutte.length)} ${tutte.length === 1 ? 'via o luogo' : 'vie e luoghi'}, ${integer.format(conFeriti)} con feriti` +
            (morti ? `, ${integer.format(morti)} ${morti === 1 ? 'morto' : 'morti'}` : '') + '. Sulla mappa e nella tabella ' +
            `${conta.length === 1 ? 'la via' : `le ${integer.format(conta.length)} vie`} con almeno ${SOGLIA} incidenti.`;
        tabellaVie(elenco, conta, { didascalia: 'Vie e luoghi con più incidenti nel periodo', alClick: mostraVia, sullaMappa: mappa_.sullaMappa });
        dettaglio.replaceChildren(crea('p', 'safety-muted', conta.length
            ? 'Tocca una via sulla mappa o nella tabella per vedere i suoi incidenti.'
            : `Nessuna via ha almeno ${SOGLIA} incidenti in questo periodo: allarga il periodo sotto la mappa.`));
    }
    function filtra() {
        const [mezzo] = fMezzo.valori();
        scelti = tutti.filter(i => !mezzo || i.mezzi.includes(mezzo));
        nav.serie(scelti);
        disegna(...nav.periodo());
    }
    fMezzo.gruppo.addEventListener('change', filtra);
    filtra();
    stato.remove();
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare i dati degli incidenti. Riprova tra qualche minuto.';
});

function voceIncidente(i) {
    const voce = crea('article', 'news-detail-item');
    const quando = [nomeGiorno(i.giorno), FASCE[i.fascia]].filter(Boolean).join(', ');
    voce.append(crea('h4', '', i.incrocio ? `${quando}, incrocio con ${i.incrocio}` : quando));
    const chi = i.mezzi.map(m => MEZZI[m]?.toLowerCase() ?? m).join(', ');
    const esito = [i.morti ? `${i.morti} ${i.morti === 1 ? 'morto' : 'morti'}` : '', i.feriti ? `${i.feriti} ${i.feriti === 1 ? 'ferito' : 'feriti'}` : '',
        i.gravi ? 'feriti gravi' : '', i.fuga ? 'un veicolo è fuggito' : ''].filter(Boolean).join(', ');
    voce.append(crea('p', 'safety-muted', [chi && `Coinvolti: ${chi}`, esito].filter(Boolean).join('. ')));
    if (i.riassunto) voce.append(crea('p', '', i.riassunto));
    voce.append(crea('p', 'safety-muted', fonti(i.testate, i.articoli)));
    return voce;
}
