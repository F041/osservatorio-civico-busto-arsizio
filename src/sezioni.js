// Menu del sito, in un posto solo. Le pagine sono tutte nella radice del sito e i link restano relativi
// (index.html, css/style.css...): funzionano uguali su GitHub Pages, in anteprima e aprendo i file di dist/.

// Menu in alto: una voce per sezione
export const SEZIONI = [
    { id: 'sicurezza', href: 'index.html', nome: 'Sicurezza' },
    { id: 'pagamenti', href: 'pagamenti.html', nome: 'Pagamenti' },
    { id: 'popolazione', href: 'popolazione.html', nome: 'Popolazione' },
    { id: 'studi', href: 'studi.html', nome: 'Statistiche e studi' },
];

// Schede sotto la testata, solo per le sezioni che ne hanno
export const SCHEDE = {
    sicurezza: {
        etichetta: 'Sicurezza',
        voci: [
            { href: 'index.html', nome: 'Panoramica' },
            { href: 'ultimi-fatti.html', nome: 'Ultimi fatti' },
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
};
