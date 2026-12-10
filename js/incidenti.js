// Sicurezza · Incidenti stradali (incidenti.html; in Manutenzione fino al 01/12/2026): gli incidenti stradali raccontati dai giornali, per via.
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

// Niente più «In prova» (decisione dell'utente del 05/12/2026, issue #15): la nota sul controllo è in «Da sapere»

Promise.all([caricaMappa(), caricaJson('data/incidenti.json')]).then(([mappa, dati]) => {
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
    // Solo gli incidenti con alcol o droghe (dal 10/12/2026, come il segno «alcol» in Sicurezza): compare solo se
    // qualche incidente ce l'ha
    const fAlcol = crea('fieldset', 'news-signs-filter');
    fAlcol.hidden = !tutti.some(i => i.alcol);
    fAlcol.append(crea('legend', 'map-source-label', 'Solo gli incidenti con'));
    const conAlcol = crea('input');
    conAlcol.type = 'checkbox';
    const etichettaAlcol = crea('label');
    etichettaAlcol.append(conAlcol, crea('span', '', 'alcol o droghe'));
    fAlcol.append(etichettaAlcol);
    contenitore.append(fMezzo.gruppo, fAlcol);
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
        // Con «alcol o droghe» gli incidenti sono pochi e quasi mai due nella stessa via: la mappa resterebbe vuota,
        // quindi si elencano tutti quelli del periodo, dal più recente
        if (conAlcol.checked) {
            const suoi = [...nelPeriodo].sort((x, y) => y.giorno.localeCompare(x.giorno));
            dettaglio.replaceChildren(crea('h3', '', 'Incidenti con alcol o droghe nel periodo'), ...(suoi.length
                ? suoi.map(i => { const v = voceIncidente(i); v.prepend(crea('p', 'safety-muted', i.via)); return v; })
                : [crea('p', 'safety-muted', 'Nessuno in questo periodo: allarga il periodo sotto la mappa.')]));
            return;
        }
        dettaglio.replaceChildren(crea('p', 'safety-muted', conta.length
            ? 'Tocca una via sulla mappa o nella tabella per vedere i suoi incidenti.'
            : `Nessuna via ha almeno ${SOGLIA} incidenti in questo periodo: allarga il periodo sotto la mappa.`));
    }
    function filtra() {
        const [mezzo] = fMezzo.valori();
        scelti = tutti.filter(i => (!mezzo || i.mezzi.includes(mezzo)) && (!conAlcol.checked || i.alcol));
        nav.serie(scelti);
        disegna(...nav.periodo());
    }
    fMezzo.gruppo.addEventListener('change', filtra);
    conAlcol.addEventListener('change', filtra);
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
        i.gravi ? 'feriti gravi' : '', i.fuga ? 'un veicolo è fuggito' : '', i.alcol ? 'alcol o droghe' : ''].filter(Boolean).join(', ');
    voce.append(crea('p', 'safety-muted', [chi && `Coinvolti: ${chi}`, esito].filter(Boolean).join('. ')));
    if (i.riassunto) voce.append(crea('p', '', i.riassunto));
    voce.append(fonti(i));
    return voce;
}
