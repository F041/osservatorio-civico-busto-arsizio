// Manutenzione · Mappa (manutenzione.html): i problemi segnalati dai giornali, per via. Dal 01/12/2026 i lavori fatti e
// annunciati stanno in Lavori e promesse (promesse.html), per non avere troppi filtri qui (decisione dell'utente).
// Mappa, navigatore, tabella e dettaglio sono in js/vista-temi.js.
import { caricaMappa } from './mappa.js';
import { caricaJson } from './manutenzione-comune.js';
import { vistaTemi } from './vista-temi.js';

const stato = document.getElementById('man-stato');
const contenitore = document.getElementById('man-mappa');

Promise.all([caricaMappa(), caricaJson('data/manutenzione.json')]).then(([mappa, dati]) => {
    vistaTemi(contenitore, mappa, dati.temi.filter(t => t.generi.includes('segnalazione')), {
        conTipi: true, generi: ['segnalazione'], etichetta: 'Mappa delle vie con problemi di manutenzione',
    });
    stato.remove();
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare i dati della manutenzione. Riprova tra qualche minuto.';
});
