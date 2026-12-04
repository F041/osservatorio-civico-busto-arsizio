// Manutenzione · Lavori e promesse (promesse.html; fino al 01/12/2026 «Promesse e cantieri»). In alto la mappa dei
// lavori fatti, in corso o annunciati (js/vista-temi.js), che prima stavano nella Mappa; sotto i lavori annunciati con
// una scadenza, e se dopo l'annuncio i giornali raccontano lavori nella stessa via e dello stesso tipo. Solo quello che
// dicono gli articoli: niente giudizi.
import { altreRighe, caricaMappa } from './mappa.js';
import { TIPI, TUTTA_LA_CITTA, avvisoProva, caricaJson, crea, fonti, integer, nomeMese } from './manutenzione-comune.js';
import { vistaTemi } from './vista-temi.js';

const stato = document.getElementById('pro-stato');
const contenitore = document.getElementById('pro-elenco');
const statoMappa = document.getElementById('lav-stato');
const LAVORI = ['intervento', 'annuncio'];
const PRIME = 20;

Promise.all([caricaMappa(), caricaJson('data/manutenzione.json')]).then(([mappa, dati]) => {
    const temi = dati.temi;
    const lavori = temi.filter(t => t.generi.some(g => LAVORI.includes(g)));
    avvisoProva(document.getElementById('pro-prova'), lavori, 'temi');
    vistaTemi(document.getElementById('lav-mappa'), mappa, lavori, {
        generi: LAVORI, titoloScelta: 'Quali lavori', etichetta: 'Mappa delle vie con lavori pubblici',
    });
    statoMappa.remove();
    const annunci = temi.filter(t => t.generi.includes('annuncio'));
    const conScadenza = annunci.filter(t => t.scadenze.length).sort((a, b) => b.mese.localeCompare(a.mese));
    const lavoriDopo = t => temi.filter(x => x.via === t.via && x.via !== TUTTA_LA_CITTA && x.tipo === t.tipo &&
        x.generi.includes('intervento') && x.mese >= t.mese && x !== t);
    const seguiti = conScadenza.filter(t => lavoriDopo(t).length || t.generi.includes('intervento'));

    contenitore.append(crea('p', 'studio-sintesi',
        `Da ${nomeMese(dati.periodo[0])} a ${nomeMese(dati.periodo[1])}: ${integer.format(annunci.length)} lavori annunciati, ` +
        `${integer.format(conScadenza.length)} con una scadenza. Per ${integer.format(seguiti.length)} di questi i giornali ` +
        `raccontano poi lavori nella stessa via.`));
    // Le prime PRIME voci subito, le altre con un pulsante: sono centinaia e la pagina ha già la mappa
    const elenco = crea('ol', 'ultimi-fatti');
    const aggiungi = t => {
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
        voce.append(fonti(t));
        elenco.append(voce);
        return voce;
    };
    conScadenza.slice(0, PRIME).forEach(aggiungi);
    contenitore.append(elenco);
    altreRighe(contenitore, conScadenza.slice(PRIME), aggiungi, `Mostra tutti i ${integer.format(conScadenza.length)} lavori annunciati con una scadenza`);
    stato.textContent = '';
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare i dati della manutenzione. Riprova tra qualche minuto.';
    statoMappa?.remove();
});
