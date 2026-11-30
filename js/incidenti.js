// Manutenzione · Incidenti (incidenti.html): gli incidenti stradali raccontati dai giornali, per via.
// Un incidente è un giorno e una via (scripts/build_incidenti.py).
import { caricaMappa } from './mappa.js';
import { MEZZI, caricaJson, crea, filtro, fonti, integer, mappaVie, nomeGiorno, perVia, tabellaVie } from './manutenzione-comune.js';

const stato = document.getElementById('inc-stato');
const contenitore = document.getElementById('inc-mappa');
const FASCE = { notte: 'di notte', mattina: 'di mattina', pomeriggio: 'di pomeriggio', sera: 'di sera' };

Promise.all([caricaMappa(), caricaJson('data/incidenti.json')]).then(([mappa, dati]) => {
    const tutti = dati.incidenti;
    const anni = [...new Set(tutti.map(i => i.giorno.slice(0, 4)))].sort().reverse();
    const mezzi = Object.entries(MEZZI).filter(([m]) => tutti.some(i => i.mezzi.includes(m)));
    const fAnno = filtro('Anno', [['', 'Tutti'], ...anni.map(a => [a, a])], { scelti: [''], nome: 'anno' });
    const fMezzo = filtro('Coinvolti', [['', 'Tutti'], ...mezzi], { scelti: [''], nome: 'mezzo' });
    const sintesi = crea('p', 'studio-sintesi');
    const elenco = crea('div');
    const dettaglio = crea('section', 'news-detail');
    dettaglio.setAttribute('aria-live', 'polite');

    let scelti = tutti;
    const mostraVia = (nome, daTabella) => {
        const suoi = scelti.filter(i => i.via === nome).sort((a, b) => b.giorno.localeCompare(a.giorno));
        dettaglio.replaceChildren(crea('h3', '', nome), ...suoi.map(voceIncidente));
        if (daTabella) mappa_.mostra(nome);
        dettaglio.scrollIntoView({ block: 'nearest' });
    };
    const mappa_ = mappaVie(contenitore, mappa, { etichetta: 'Mappa delle vie con incidenti', unita: 'incidenti', alClick: mostraVia });
    contenitore.prepend(fAnno.gruppo, fMezzo.gruppo, sintesi);
    contenitore.append(elenco, dettaglio);

    function disegna() {
        const [anno] = fAnno.valori();
        const [mezzo] = fMezzo.valori();
        scelti = tutti.filter(i => (!anno || i.giorno.startsWith(anno)) && (!mezzo || i.mezzi.includes(mezzo)));
        const conta = perVia(scelti).map(([n, valore]) => ({ n, valore, testo: `${n}: ${integer.format(valore)} ${valore === 1 ? 'incidente' : 'incidenti'}` }));
        mappa_.aggiorna(conta);
        const morti = scelti.reduce((s, i) => s + (i.morti ?? 0), 0);
        const conFeriti = scelti.filter(i => i.feriti).length;
        sintesi.textContent = `${integer.format(scelti.length)} incidenti in ${integer.format(conta.length)} vie e luoghi; ` +
            `${integer.format(conFeriti)} con feriti` + (morti ? `, ${integer.format(morti)} ${morti === 1 ? 'morto' : 'morti'}.` : '.');
        tabellaVie(elenco, conta, { didascalia: 'Vie e luoghi con più incidenti', alClick: mostraVia, sullaMappa: mappa_.sullaMappa });
        dettaglio.replaceChildren(crea('p', 'safety-muted', 'Tocca una via sulla mappa o nella tabella per vedere i suoi incidenti.'));
    }
    fAnno.gruppo.addEventListener('change', disegna);
    fMezzo.gruppo.addEventListener('change', disegna);
    disegna();
    stato.textContent = '';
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
