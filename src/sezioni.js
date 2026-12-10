// Menu del sito, in un posto solo. Le pagine sono tutte nella radice del sito e i link restano relativi
// (index.html, css/style.css...): funzionano uguali su GitHub Pages, in anteprima e aprendo i file di dist/.

// Menu in alto: una voce per sezione
export const SEZIONI = [
    // Ordine deciso dall'utente il 01/12/2026. Fotovoltaico ed Eventi per ora sono pagine con l'avviso «Lavori in corso»
    { id: 'sicurezza', href: 'index.html', nome: 'Sicurezza' },
    { id: 'manutenzione', href: 'manutenzione.html', nome: 'Manutenzione' },
    { id: 'eventi', href: 'eventi.html', nome: 'Eventi' },
    { id: 'pagamenti', href: 'pagamenti.html', nome: 'Pagamenti' },
    { id: 'fotovoltaico', href: 'fotovoltaico.html', nome: 'Fotovoltaico' },
    { id: 'popolazione', href: 'popolazione.html', nome: 'Popolazione' },
    { id: 'studi', href: 'studi.html', nome: 'Statistiche e studi' },
];

// Schede sotto la testata, solo per le sezioni che ne hanno
export const SCHEDE = {
    sicurezza: {
        etichetta: 'Sicurezza',
        voci: [
            // Dal 10/12/2026 (richiesta dell'utente): «Panoramica» non diceva che qui ci sono la mappa e i numeri dei fatti
            { href: 'index.html', nome: 'Mappa dei fatti' },
            { href: 'ultimi-fatti.html', nome: 'Ultimi fatti' },
            // Dal 01/12/2026 (decisione dell'utente): un incidente è un pericolo per le persone, quindi sta in Sicurezza
            { href: 'incidenti.html', nome: 'Incidenti stradali' },
            { href: 'segnala.html', nome: 'Segnala' },
            { href: 'a-chi-rivolgersi.html', nome: 'A chi rivolgersi' },
            { href: 'privacy.html', nome: 'Come funziona e privacy' },
        ],
    },
    pagamenti: {
        etichetta: 'Pagamenti',
        voci: [
            { href: 'pagamenti.html', nome: 'Cerca pagamenti' },
            { href: 'cruscotto.html', nome: 'Cruscotto' },
            { href: 'dati.html', nome: 'Scarica dati' },
        ],
    },
    // Decisione dell'utente del 30/11/2026: sezione a sé. Dal 01/12/2026 gli incidenti stanno in Sicurezza e i lavori
    // fatti e annunciati nella scheda Lavori e promesse (la Mappa ha solo i problemi segnalati)
    manutenzione: {
        etichetta: 'Manutenzione',
        voci: [
            { href: 'manutenzione.html', nome: 'Mappa' },
            { href: 'promesse.html', nome: 'Lavori e promesse' },
            // Dal 03/12/2026 (decisione dell'utente): lo stesso modulo di Sicurezza, con i tipi della manutenzione.
            // Proposte è passata a Popolazione il 05/12/2026 (issue #34)
            { href: 'segnala-manutenzione.html', nome: 'Segnala' },
        ],
    },
    // Dal 01/12/2026 (decisione dell'utente): la pagina di prima è la Panoramica; i comitati per ora sono «Lavori in corso».
    // Dal 05/12/2026 (decisione dell'utente, issue #34) anche Proposte, che prima stava in Manutenzione: si sceglie il
    // quartiere, e i primi lettori sono i comitati
    popolazione: {
        etichetta: 'Popolazione',
        voci: [
            { href: 'popolazione.html', nome: 'Panoramica' },
            { href: 'comitati.html', nome: 'Comitati di quartiere' },
            { href: 'proposte.html', nome: 'Proposte' },
        ],
    },
};
