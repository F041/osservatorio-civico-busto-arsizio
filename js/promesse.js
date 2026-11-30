// Manutenzione · Promesse e cantieri (promesse.html): i lavori annunciati con una scadenza, e se dopo l'annuncio i
// giornali raccontano lavori nella stessa via e dello stesso tipo. Solo quello che dicono gli articoli: niente giudizi.
import { TIPI, TUTTA_LA_CITTA, caricaJson, crea, fonti, integer, nomeMese } from './manutenzione-comune.js';

const stato = document.getElementById('pro-stato');
const contenitore = document.getElementById('pro-elenco');

caricaJson('data/manutenzione.json').then(dati => {
    const temi = dati.temi;
    const annunci = temi.filter(t => t.generi.includes('annuncio'));
    const conScadenza = annunci.filter(t => t.scadenze.length).sort((a, b) => b.mese.localeCompare(a.mese));
    const lavoriDopo = t => temi.filter(x => x.via === t.via && x.via !== TUTTA_LA_CITTA && x.tipo === t.tipo &&
        x.generi.includes('intervento') && x.mese >= t.mese && x !== t);
    const seguiti = conScadenza.filter(t => lavoriDopo(t).length || t.generi.includes('intervento'));

    contenitore.append(crea('p', 'studio-sintesi',
        `Da ${nomeMese(dati.periodo[0])} a ${nomeMese(dati.periodo[1])}: ${integer.format(annunci.length)} lavori annunciati, ` +
        `${integer.format(conScadenza.length)} con una scadenza. Per ${integer.format(seguiti.length)} di questi i giornali ` +
        `raccontano poi lavori nella stessa via.`));
    const elenco = crea('ol', 'ultimi-fatti');
    for (const t of conScadenza) {
        const voce = crea('li', 'ultimo-fatto');
        voce.append(crea('h3', '', `${t.via}: ${(TIPI[t.tipo] ?? t.tipo).toLowerCase()}`));
        voce.append(crea('p', 'ultimo-fatto-dove', `Annunciato a ${nomeMese(t.mese)}. Scadenza indicata: ${t.scadenze.join('; ')}.`));
        for (const r of t.riassunti) voce.append(crea('p', '', r));
        const dopo = lavoriDopo(t);
        const seguito = t.generi.includes('intervento') ? 'Nello stesso mese i giornali raccontano anche i lavori.'
            : dopo.length ? `Dopo l'annuncio i giornali raccontano lavori qui: ${dopo.map(x => nomeMese(x.mese)).join(', ')}.`
            : t.mese === dati.periodo[1] ? 'Annunciato nell\'ultimo mese raccolto.'
            : 'Dopo l\'annuncio nessun articolo racconta lavori qui.';
        voce.append(crea('p', '', seguito));
        voce.append(crea('p', 'safety-muted', fonti(t.testate, t.articoli)));
        elenco.append(voce);
    }
    contenitore.append(elenco);
    stato.textContent = '';
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare i dati della manutenzione. Riprova tra qualche minuto.';
});
