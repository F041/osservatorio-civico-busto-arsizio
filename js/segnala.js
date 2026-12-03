// Segnala (decisione dell'utente del 29/11/2026): il modulo compone un'email per le redazioni delle testate locali, che
// l'utente manda dalla sua posta. Tutto resta nel browser: niente arriva al sito e niente si salva.
// Il vecchio modulo anonimo su Firestore è chiuso; il suo codice è nella storia di git (prima del 29/11/2026).
import { TIPI } from './notizie.js';
import { TIPI as TIPI_MANUTENZIONE } from './manutenzione-tipi.js';

// Dal 03/12/2026 (decisione dell'utente) il modulo è in due pagine: segnala.html in Sicurezza e segnala-manutenzione.html
// in Manutenzione (src/components/ModuloSegnala.astro, che scrive la sezione in data-sezione)
const MANUTENZIONE = document.getElementById('segnala-form').dataset.sezione === 'manutenzione';
// Tipi di Sicurezza (decisione dell'utente del 01/12/2026): anche gli incidenti stradali, senza gli allagamenti, che sono
// stato della città. Tipi di Manutenzione: tutti tranne i progetti, che non sono un problema da segnalare
const TIPI_SEGNALA = MANUTENZIONE
    ? Object.fromEntries(Object.entries(TIPI_MANUTENZIONE).filter(([id]) => id !== 'progetto'))
    : { ...Object.fromEntries(Object.entries(TIPI).filter(([id]) => id !== 'allagamento' && id !== 'altro')),
        incidente: 'Incidente stradale', altro: TIPI.altro };

// Indirizzi pubblicati dalle testate per i lettori (verificati il 29/11/2026: CLAUDE.md, sezione Segnala)
export const REDAZIONI = [
    { id: 'ilbustese', nome: 'ilBustese', email: 'redazione@ilbustese.it' },
    { id: 'malpensa24', nome: 'Malpensa24', email: 'redazione@malpensa24.it' },
    { id: 'prealpina', nome: 'Prealpina', email: 'lettere@prealpina.it', nota: 'la rubrica delle lettere' },
    { id: 'varesenews', nome: 'VareseNews', email: 'redazione@varesenews.it' },
];
const FASCE = { mattina: 'di mattina', pomeriggio: 'di pomeriggio', sera: 'di sera', notte: 'di notte' };
// Alcune app di posta tagliano i link mailto lunghi: la descrizione resta sotto questa misura
const MAX_DESCRIZIONE = 1200;
const INVIO = ['s-invia-app', 's-invia-gmail', 's-invia-outlook'];

const $ = id => document.getElementById(id);
const campi = ['tipo', 'via', 'vicino', 'giorno', 'fascia', 'avvisati', 'descrizione', 'nome', 'telefono'];

function oggi() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function giornoScritto(iso) {
    const [a, m, g] = iso.split('-').map(Number);
    return new Date(a, m - 1, g).toLocaleDateString('it-IT', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
}

// La pagina di Manutenzione non ha l'ora né le forze dell'ordine
const valori = () => Object.fromEntries(campi.map(c => [c, $(`s-${c}`)?.value.trim() ?? '']));
const destinatari = () => REDAZIONI.filter(r => $(`s-dest-${r.id}`).checked);

function componi() {
    const v = valori();
    const tipo = v.tipo ? TIPI_SEGNALA[v.tipo] : MANUTENZIONE ? 'Problema' : 'Fatto';
    const dove = [v.via, v.vicino].filter(Boolean).join(', ');
    const apertura = MANUTENZIONE ? 'vi segnalo un problema di manutenzione a Busto Arsizio.' : 'vi segnalo un fatto successo a Busto Arsizio.';
    const righe = ['Buongiorno,', '', apertura, '', `Cosa: ${tipo}`];
    if (dove) righe.push(`Dove: ${dove}`);
    if (v.giorno) righe.push(`${MANUTENZIONE ? "Visto il" : 'Quando'}: ${giornoScritto(v.giorno)}${v.fascia ? `, ${FASCE[v.fascia]}` : ''}`);
    if (v.avvisati) righe.push(`Forze dell'ordine: ${v.avvisati}`);
    righe.push('');
    if (v.descrizione) righe.push(v.descrizione, '');
    if (v.nome || v.telefono) righe.push(`Per verificare potete contattarmi: ${[v.nome, v.telefono].filter(Boolean).join(', ')}.`, '');
    righe.push('Grazie.', '', "(Testo preparato con la pagina Segnala dell'Osservatorio civico Busto Arsizio)");
    return {
        a: destinatari().map(r => r.email),
        oggetto: `Segnalazione da Busto Arsizio: ${tipo.toLowerCase()}${v.via ? ` in ${v.via}` : ''}`,
        corpo: righe.join('\n'),
    };
}

// Spazi come %20 e non +: alcune app di posta lascerebbero i + nel testo
const query = p => new URLSearchParams(p).toString().replace(/\+/g, '%20');

function link({ a, oggetto, corpo }) {
    const lista = a.join(',');
    return {
        's-invia-app': `mailto:${lista}?${query({ subject: oggetto, body: corpo })}`,
        's-invia-gmail': `https://mail.google.com/mail/?${query({ view: 'cm', fs: '1', to: lista, su: oggetto, body: corpo })}`,
        's-invia-outlook': `https://outlook.live.com/mail/0/deeplink/compose?${query({ to: lista, subject: oggetto, body: corpo })}`,
    };
}

function mancanti() {
    const v = valori();
    return [[!v.tipo, MANUTENZIONE ? 'il tipo di problema' : 'cosa è successo'], [!v.via, 'la via'], [!v.descrizione, 'la descrizione'],
        [!destinatari().length, 'almeno una redazione']].filter(([manca]) => manca).map(([, nome]) => nome);
}

function aggiorna() {
    const email = componi();
    $('s-anteprima-a').textContent = email.a.join(', ') || 'nessuna redazione scelta';
    $('s-anteprima-oggetto').textContent = email.oggetto;
    $('s-anteprima-corpo').textContent = email.corpo;
    $('s-conta').textContent = `${$('s-descrizione').value.length} di ${MAX_DESCRIZIONE} caratteri`;
    const manca = mancanti();
    const stato = $('s-stato');
    stato.textContent = manca.length ? `Prima di inviare manca: ${manca.join(', ')}.` : 'Il testo è pronto: scegli come inviarlo.';
    stato.classList.toggle('error', manca.length > 0);
    for (const [id, href] of Object.entries(link(email))) {
        $(id).href = href;
        $(id).setAttribute('aria-disabled', String(manca.length > 0));
    }
}

async function copia(testo, bottone) {
    const etichetta = bottone.dataset.etichetta ?? bottone.textContent;
    bottone.dataset.etichetta = etichetta;
    try {
        await navigator.clipboard.writeText(testo);
        bottone.textContent = 'Copiato';
    } catch {
        bottone.textContent = 'Non riuscito: seleziona il testo a mano';
    }
    setTimeout(() => { bottone.textContent = etichetta; }, 2500);
}

function preparaDestinatari() {
    for (const r of REDAZIONI) {
        const label = document.createElement('label');
        const input = Object.assign(document.createElement('input'), { type: 'checkbox', id: `s-dest-${r.id}`, checked: true });
        const testo = document.createElement('span');
        const dettaglio = Object.assign(document.createElement('span'), {
            className: 'choice-desc', textContent: r.nota ? `${r.email}, ${r.nota}` : r.email });
        testo.append(r.nome, dettaglio);
        label.append(input, testo);
        $('s-destinatari').append(label);
    }
}

async function preparaVie() {
    try {
        const mappa = await (await fetch('data/mappa.json')).json();
        const nomi = [...new Set(mappa.vie.map(v => v.n))].sort((a, b) => a.localeCompare(b, 'it'));
        $('s-vie').append(...nomi.map(n => new Option(n)));
    } catch {
        // Senza elenco la via si scrive a mano
    }
}

for (const [id, testo] of Object.entries(TIPI_SEGNALA)) $('s-tipo').append(new Option(testo, id));
$('s-giorno').value = $('s-giorno').max = oggi();
$('s-descrizione').maxLength = MAX_DESCRIZIONE;
preparaDestinatari();
preparaVie();
const form = $('segnala-form');
form.addEventListener('input', aggiorna);
form.addEventListener('change', aggiorna);
form.addEventListener('submit', ev => ev.preventDefault());
for (const id of INVIO) {
    $(id).addEventListener('click', ev => {
        if ($(id).getAttribute('aria-disabled') === 'true') {
            ev.preventDefault();
            $('s-stato').focus();
        }
    });
}
$('s-copia-a').addEventListener('click', ev => copia(componi().a.join(', '), ev.currentTarget));
$('s-copia-oggetto').addEventListener('click', ev => copia(componi().oggetto, ev.currentTarget));
$('s-copia-corpo').addEventListener('click', ev => copia(componi().corpo, ev.currentTarget));
aggiorna();
