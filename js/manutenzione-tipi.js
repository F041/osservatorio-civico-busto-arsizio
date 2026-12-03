// Etichette dei tipi della Manutenzione, in un file a parte perché servono anche a js/segnala.js, che non carica la
// mappa (js/manutenzione-comune.js le riesporta per le altre pagine della sezione)
export const TIPI = {
    strada: 'Strade e asfalto', marciapiede: 'Marciapiedi', illuminazione: 'Illuminazione', verde: 'Verde e parchi',
    rifiuti: 'Rifiuti abbandonati e degrado', segnaletica: 'Segnaletica', acqua: 'Acqua, fognature e allagamenti',
    accessibilita: 'Barriere architettoniche', edificio: 'Edifici pubblici',
    edificio_privato: 'Edifici privati', arredo: 'Panchine, giochi e fontanelle',
    traffico: 'Traffico e viabilità', progetto: 'Progetti e grandi opere', altro: 'Altro',
};
// Nomi brevi per i pulsanti del filtro, come TIPI_BREVI di Sicurezza; il nome intero resta nel suggerimento
export const TIPI_BREVI = {
    rifiuti: 'Rifiuti e degrado', acqua: 'Acqua e allagamenti', accessibilita: 'Barriere', arredo: 'Panchine e giochi',
};
