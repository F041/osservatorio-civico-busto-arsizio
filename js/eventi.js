// Eventi da segnare sui grafici del tempo (data/eventi.json): l'inizio di una giunta, un bando, la centrale operativa.
// Due gruppi che si accendono e si spengono: Storia (linea continua) e Interventi (linea tratteggiata). Sul grafico le
// linee e un'etichetta per chi usa il mouse; sotto, l'elenco con gli stessi link, che vale anche da tastiera e per chi
// usa un lettore di schermo, e mostra anche gli eventi che cadono prima del periodo del grafico.
import { formatDate } from './formato.js';

export const GRUPPI_EVENTI = { storia: 'Storia: giunte comunali', interventi: 'Interventi del Comune' };
const GIORNO = 864e5;
const giorno = iso => Math.round(Date.parse(iso) / GIORNO);
// Pagine del sito o fonti pubbliche ufficiali (il bando su inPA, il sito del Comune): il file è nel repo, ma un link
// sbagliato non deve diventare un javascript: o portare altrove
const LINK_VALIDO = /^[a-z0-9-]+\.html(#[a-z0-9-]+)?$/;
const LINK_ESTERNO = /^https:\/\/(www\.inpa\.gov\.it|www\.comune\.bustoarsizio\.va\.it)\/[^\s"<>]*$/;
const esterno = link => LINK_ESTERNO.test(link);

// Un link agli eventi: le fonti esterne si aprono in un'altra scheda
function collega(el, link) {
    el.href = link;
    if (esterno(link)) {
        el.target = '_blank';
        el.rel = 'noopener noreferrer';
        el.title = 'Apre la fonte ufficiale in una nuova scheda';
    }
}

export function caricaEventi() {
    return fetch('data/eventi.json')
        .then(r => (r.ok ? r.json() : { eventi: [] }))
        .then(j => (Array.isArray(j.eventi) ? j.eventi : []).filter(e => typeof e.data === 'string'
            && /^\d{4}-\d{2}-\d{2}$/.test(e.data) && typeof e.testo === 'string' && e.gruppo in GRUPPI_EVENTI)
            .map(e => ({ ...e, link: LINK_VALIDO.test(e.link ?? '') || esterno(e.link ?? '') ? e.link : null }))
            .sort((a, b) => a.data.localeCompare(b.data)))
        .catch(() => []);
}

function crea(tag, classe, testo) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
}

// Un segno come quello del grafico, davanti al nome del gruppo e di ogni evento
function segno(gruppo) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 8 16');
    svg.setAttribute('width', '8');
    svg.setAttribute('height', '16');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = `<line x1="4" x2="4" y1="0" y2="16" class="news-event-line news-event-${gruppo}"/>`;
    return svg;
}

// Linee, etichette, interruttori dei gruppi ed elenco per un grafico che va dal giorno d0 al giorno d1.
// `ridisegna` si chiama quando cambia un gruppo; `linee(x, H)` e `etichette(x, W)` si chiamano a ogni disegno.
export function eventiGrafico(eventi, d0, d1, ridisegna) {
    const accesi = new Set(Object.keys(GRUPPI_EVENTI));
    const usati = Object.keys(GRUPPI_EVENTI).filter(g => eventi.some(e => e.gruppo === g && giorno(e.data) <= d1));
    const nelGrafico = e => accesi.has(e.gruppo) && giorno(e.data) >= d0 && giorno(e.data) <= d1;

    const striscia = crea('div', 'news-events-strip');
    // Le etichette ripetono l'elenco qui sotto: per i lettori di schermo basta l'elenco
    striscia.setAttribute('aria-hidden', 'true');

    const blocco = crea('div', 'news-events-block');
    const interruttori = crea('fieldset', 'news-events-filter');
    interruttori.append(crea('legend', '', 'Linee sul grafico'));
    for (const g of usati) {
        const label = crea('label');
        const input = crea('input');
        input.type = 'checkbox';
        input.checked = true;
        input.addEventListener('change', () => {
            if (input.checked) accesi.add(g); else accesi.delete(g);
            aggiornaElenco();
            ridisegna();
        });
        label.append(input, segno(g), crea('span', '', GRUPPI_EVENTI[g]));
        interruttori.append(label);
    }
    const elenco = crea('ul', 'news-events');
    const voci = eventi.filter(e => giorno(e.data) <= d1).map(e => {
        const li = crea('li');
        li.dataset.gruppo = e.gruppo;
        const nome = e.link ? crea('a', '', e.testo) : crea('span', '', e.testo);
        if (e.link) collega(nome, e.link);
        li.append(segno(e.gruppo), crea('span', 'news-event-date', formatDate(e.data)), nome);
        if (e.link && esterno(e.link)) li.append(crea('span', 'safety-muted', '(fonte ufficiale)'));
        if (giorno(e.data) < d0) li.append(crea('span', 'safety-muted', '(prima del grafico)'));
        elenco.append(li);
        return li;
    });
    function aggiornaElenco() {
        for (const li of voci) li.hidden = !accesi.has(li.dataset.gruppo);
    }
    if (usati.length) blocco.append(interruttori, elenco);

    return {
        striscia,
        blocco,
        linee(x, H) {
            return eventi.filter(nelGrafico).map(e => {
                const xe = x(giorno(e.data)).toFixed(1);
                return `<line x1="${xe}" x2="${xe}" y1="0" y2="${H}" class="news-event-line news-event-${e.gruppo}"/>`;
            }).join('');
        },
        // Etichette sopra il grafico: a destra della linea nella prima metà, a sinistra nella seconda; una seconda riga se
        // due si toccherebbero
        etichette(x, W) {
            striscia.replaceChildren();
            const fineRiga = [-Infinity, -Infinity];
            let righe = 0;
            for (const e of eventi.filter(nelGrafico)) {
                const xe = x(giorno(e.data));
                const largo = e.testo.length * 6.6 + 8;
                const [da, a] = xe > W / 2 ? [xe - largo, xe] : [xe, xe + largo];
                const riga = da > fineRiga[0] ? 0 : 1;
                fineRiga[riga] = a;
                righe = Math.max(righe, riga + 1);
                const el = e.link ? crea('a', 'news-event-label', e.testo) : crea('span', 'news-event-label', e.testo);
                if (e.link) {
                    collega(el, e.link);
                    el.tabIndex = -1;
                }
                // Nella seconda metà il testo finisce sulla linea; la larghezza stimata serve solo per le righe
                el.style.left = `${xe.toFixed(1)}px`;
                if (xe > W / 2) el.classList.add('news-event-label-end');
                el.style.top = `${riga * 16}px`;
                striscia.append(el);
            }
            striscia.style.height = `${righe * 16}px`;
        },
    };
}
