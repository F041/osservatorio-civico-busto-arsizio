// Di cosa scrivono i giornali su Busto: sicurezza o manutenzione? (studio-argomenti.html, richiesta dell'utente del
// 03/12/2026). Conta gli articoli, mese per mese: con almeno un fatto della mappa di Sicurezza (data/notizie.json) e con
// almeno un tema della Manutenzione (data/manutenzione.json). Un articolo con tutte e due conta in tutte e due.
// Solo i mesi interi coperti da tutti e due i file: le notizie hanno `da` e `a`, la Manutenzione `periodo`.
import { nomeMese, TESTATE } from './studi.js';
import { formatDate, integer } from './formato.js';

const SVG = 'http://www.w3.org/2000/svg';
const uno = new Intl.NumberFormat('it-IT', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nomeMeseBreve = new Intl.DateTimeFormat('it-IT', { month: 'short', timeZone: 'UTC' });
const SERIE = [
    { chiave: 'sicurezza', nome: 'Sicurezza', classe: 'argomenti-sicurezza' },
    { chiave: 'manutenzione', nome: 'Manutenzione', classe: 'argomenti-manutenzione' },
];

const stato = document.getElementById('stato');
const box = document.getElementById('grafico');
const cifre = document.getElementById('cifre');
const legenda = document.getElementById('legenda');
const tabella = document.getElementById('tabella');

function crea(tag, classe, testo) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
}

function svg(tag, attributi) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attributi)) el.setAttribute(k, v);
    return el;
}

function passoTondo(grezzo) {
    const ordine = 10 ** Math.floor(Math.log10(grezzo));
    return [1, 2, 2.5, 5, 10].map(m => m * ordine).find(p => p >= grezzo);
}

const leggi = url => fetch(url, { cache: 'no-cache' }).then(r => {
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return r.json();
});

// Mese (AAAA-MM) dopo `m`
const dopo = m => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 1)).toISOString().slice(0, 7);
const ultimoGiorno = m => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 0)).getUTCDate();

// Mesi interi fra due giorni (compresi)
function mesiInteri(da, a) {
    let m = da.slice(8, 10) === '01' ? da.slice(0, 7) : dopo(da.slice(0, 7));
    const ultimo = +a.slice(8, 10) === ultimoGiorno(a.slice(0, 7)) ? a.slice(0, 7) : null;
    const fine = ultimo ?? new Date(Date.UTC(+a.slice(0, 4), +a.slice(5, 7) - 2, 1)).toISOString().slice(0, 7);
    const out = [];
    for (; m <= fine; m = dopo(m)) out.push(m);
    return out;
}

function caselle(fieldset, voci) {
    const scelte = new Set();
    for (const [id, nome] of voci) {
        const label = crea('label');
        const input = crea('input');
        input.type = 'checkbox';
        input.value = id;
        input.checked = true;
        scelte.add(id);
        input.addEventListener('change', () => {
            if (input.checked) scelte.add(id); else scelte.delete(id);
            fieldset.dispatchEvent(new Event('cambia'));
        });
        label.append(input, ` ${nome}`);
        fieldset.append(label);
    }
    return scelte;
}

function cifra(valore, etichetta, nota) {
    const el = crea('div', 'population-figure');
    el.append(crea('p', 'population-figure-value', valore), crea('p', 'population-figure-label', etichetta));
    if (nota) el.append(crea('p', 'safety-muted', nota));
    return el;
}

Promise.all([leggi('data/notizie.json'), leggi('data/manutenzione.json')]).then(([notizie, manutenzione]) => {
    // Un articolo per link: mese e testata dall'articolo; per la Manutenzione anche se racconta un problema segnalato
    const articoli = { sicurezza: new Map(), manutenzione: new Map() };
    for (const f of notizie.fatti) {
        // Il mese in cui l'articolo è uscito (`uscita`, dal 03/12/2026), come per la Manutenzione; `data` è il giorno del fatto
        for (const a of f.articoli ?? []) articoli.sicurezza.set(a.url, { mese: (a.uscita ?? a.data).slice(0, 7), fonte: a.fonte });
    }
    for (const t of manutenzione.temi) {
        // Come nella Mappa della Manutenzione: problema segnalato, ma non i progetti
        const problema = t.generi.includes('segnalazione') && t.tipo !== 'progetto';
        for (const a of t.link ?? []) {
            const prima = articoli.manutenzione.get(a.url);
            articoli.manutenzione.set(a.url, { mese: a.data.slice(0, 7), fonte: a.fonte, problema: problema || !!prima?.problema });
        }
    }
    const fineManutenzione = `${manutenzione.periodo[1]}-${String(ultimoGiorno(manutenzione.periodo[1])).padStart(2, '0')}`;
    const mesi = mesiInteri(notizie.da > `${manutenzione.periodo[0]}-01` ? notizie.da : `${manutenzione.periodo[0]}-01`,
        notizie.a < fineManutenzione ? notizie.a : fineManutenzione);
    const dentro = new Set(mesi);
    document.getElementById('aggiornato').textContent =
        `Mesi interi da ${nomeMese(mesi[0])} a ${nomeMese(mesi.at(-1))}. Dati aggiornati il ${formatDate(notizie.generato)}.`;

    const testate = caselle(document.getElementById('testate'), Object.entries(TESTATE));
    const soloProblemi = () => document.querySelector('input[name="manutenzione"]:checked').value === 'problemi';

    const area = crea('div', 'studio-area');
    const suggerimento = crea('div', 'chart-tooltip');
    suggerimento.hidden = true;
    box.append(area, suggerimento);

    // Gli articoli che contano con i filtri scelti, per argomento
    function scelti() {
        const out = {};
        for (const { chiave } of SERIE) {
            out[chiave] = new Map([...articoli[chiave]].filter(([, a]) => dentro.has(a.mese) && testate.has(a.fonte)
                && (chiave !== 'manutenzione' || !soloProblemi() || a.problema)));
        }
        return out;
    }

    function disegna() {
        const s = scelti();
        const serie = mesi.map(m => ({
            mese: m,
            sicurezza: [...s.sicurezza.values()].filter(a => a.mese === m).length,
            manutenzione: [...s.manutenzione.values()].filter(a => a.mese === m).length,
        }));
        const totS = s.sicurezza.size;
        const totM = s.manutenzione.size;
        const entrambi = [...s.sicurezza.keys()].filter(u => s.manutenzione.has(u)).length;
        const nomeM = soloProblemi() ? 'problemi di manutenzione segnalati' : 'temi di manutenzione';
        document.getElementById('legenda-manutenzione').textContent = soloProblemi() ? 'Manutenzione, solo problemi segnalati' : 'Manutenzione';

        if (!testate.size) {
            stato.textContent = 'Scegli almeno una testata.';
            cifre.hidden = legenda.hidden = tabella.hidden = true;
            area.replaceChildren();
            return;
        }
        const volte = totS ? totM / totS : 0;
        stato.textContent = !totS || !totM ? 'Con queste scelte non ci sono articoli da confrontare.'
            : volte >= 1.1 ? `I giornali scrivono più di manutenzione: ${integer.format(totM)} articoli su ${nomeM}, ${uno.format(volte)} volte quelli sui fatti di sicurezza.`
                : volte <= 0.9 ? `I giornali scrivono più di sicurezza: ${integer.format(totS)} articoli su fatti di sicurezza, ${uno.format(1 / volte)} volte quelli su ${nomeM}.`
                    : `Sicurezza e manutenzione si equivalgono: ${integer.format(totS)} e ${integer.format(totM)} articoli.`;
        cifre.replaceChildren(
            cifra(integer.format(totS), 'articoli su fatti di sicurezza'),
            cifra(integer.format(totM), `articoli su ${nomeM}`),
            cifra(integer.format(entrambi), 'articoli parlano di tutte e due', 'contano in tutte e due le linee'),
        );
        cifre.hidden = legenda.hidden = tabella.hidden = false;
        grafico(serie);
        tabellaMesi(serie);
        tabellaTestate();
    }

    function grafico(serie) {
        const W = area.clientWidth || box.clientWidth;
        const H = 260;
        // A destra il nome di ogni linea, se c'è posto
        const etichette = W >= 560;
        const m = { top: 12, right: etichette ? 110 : 8, bottom: 26, left: 34 };
        const pw = W - m.left - m.right;
        const ph = H - m.top - m.bottom;
        const massimo = Math.max(1, ...serie.flatMap(p => [p.sicurezza, p.manutenzione]));
        const passo = passoTondo(massimo / 4);
        const yMax = Math.ceil(massimo / passo) * passo;
        const y = v => m.top + ph - (v / yMax) * ph;
        const x = i => m.left + (serie.length === 1 ? pw / 2 : (pw * i) / (serie.length - 1));
        const s = svg('svg', { width: W, height: H, role: 'img',
            'aria-label': `Articoli per mese su sicurezza e su manutenzione, da ${nomeMese(serie[0].mese)} a ${nomeMese(serie.at(-1).mese)}. I numeri sono nella tabella «Vedi i numeri».` });
        for (let v = 0; v <= yMax + passo / 2; v += passo) {
            const yy = Math.round(y(v)) + 0.5;
            s.append(svg('line', { x1: m.left, x2: m.left + pw, y1: yy, y2: yy, class: v ? 'studio-griglia' : 'studio-asse' }));
            const t = svg('text', { x: m.left - 6, y: yy + 4, 'text-anchor': 'end', class: 'studio-etichetta' });
            t.textContent = integer.format(v);
            s.append(t);
        }
        const passoX = serie.length > 1 ? pw / (serie.length - 1) : pw;
        const ogni = [1, 2, 3, 6, 12].find(k => k * passoX >= 40) ?? 12;
        serie.forEach((p, i) => {
            const gennaio = p.mese.endsWith('-01');
            if (gennaio || (+p.mese.slice(5, 7) - 1) % ogni === 0) {
                const t = svg('text', { x: x(i), y: H - 8, 'text-anchor': 'middle', class: 'studio-etichetta' });
                t.textContent = gennaio ? p.mese.slice(0, 4) : nomeMeseBreve.format(new Date(`${p.mese}-01T00:00:00Z`));
                if (gennaio) t.classList.add('studio-etichetta-anno');
                s.append(t);
            }
        });
        const guida = svg('line', { x1: 0, x2: 0, y1: m.top, y2: m.top + ph, class: 'argomenti-guida', visibility: 'hidden' });
        s.append(guida);
        const fine = [];
        for (const { chiave, nome, classe } of SERIE) {
            s.append(svg('polyline', { points: serie.map((p, i) => `${x(i)},${y(p[chiave])}`).join(' '), class: `argomenti-linea ${classe}` }));
            for (const [i, p] of serie.entries()) s.append(svg('circle', { cx: x(i), cy: y(p[chiave]), r: 4, class: `argomenti-punto ${classe}` }));
            fine.push({ nome, y: y(serie.at(-1)[chiave]) });
        }
        if (etichette) {
            // Nomi accanto all'ultimo punto, distanziati se si toccano
            fine.sort((a, b) => a.y - b.y);
            if (fine.length === 2 && fine[1].y - fine[0].y < 16) {
                const mezzo = (fine[0].y + fine[1].y) / 2;
                fine[0].y = mezzo - 8;
                fine[1].y = mezzo + 8;
            }
            for (const f of fine) {
                const t = svg('text', { x: m.left + pw + 10, y: f.y + 4, class: 'argomenti-nome' });
                t.textContent = f.nome;
                s.append(t);
            }
        }
        // Al passaggio del puntatore: il mese più vicino con i due numeri
        const presa = svg('rect', { x: m.left - passoX / 2, y: m.top, width: pw + passoX, height: ph, fill: 'transparent' });
        presa.addEventListener('pointermove', ev => {
            const i = Math.max(0, Math.min(serie.length - 1, Math.round((ev.offsetX - m.left) / passoX)));
            const p = serie[i];
            guida.setAttribute('x1', x(i));
            guida.setAttribute('x2', x(i));
            guida.setAttribute('visibility', 'visible');
            suggerimento.replaceChildren(crea('div', 'tt-title', nomeMese(p.mese)));
            for (const { chiave, nome, classe } of SERIE) {
                const riga = crea('div', 'tt-row');
                riga.append(crea('span', `chart-swatch ${classe}`), crea('span', '', nome), crea('span', 'tt-value', integer.format(p[chiave])));
                suggerimento.append(riga);
            }
            suggerimento.hidden = false;
            const destra = x(i) + 12;
            suggerimento.style.left = `${destra + suggerimento.offsetWidth > W ? x(i) - 12 - suggerimento.offsetWidth : destra}px`;
            suggerimento.style.top = `${m.top}px`;
        });
        presa.addEventListener('pointerleave', () => {
            suggerimento.hidden = true;
            guida.setAttribute('visibility', 'hidden');
        });
        s.append(presa);
        area.replaceChildren(s);
    }

    function intestazione(tabellaEl, titoli) {
        const tr = crea('tr');
        titoli.forEach((t, i) => {
            const th = crea('th', i ? 'num' : '', t);
            th.scope = 'col';
            tr.append(th);
        });
        tabellaEl.querySelector('thead').replaceChildren(tr);
    }

    function tabellaMesi(serie) {
        const t = tabella.querySelector('table');
        intestazione(t, ['Mese', 'Sicurezza', soloProblemi() ? 'Manutenzione, problemi' : 'Manutenzione']);
        t.querySelector('tbody').replaceChildren(...serie.map(p => {
            const riga = crea('tr');
            riga.append(crea('td', '', nomeMese(p.mese)), crea('td', 'num', integer.format(p.sicurezza)),
                crea('td', 'num', integer.format(p.manutenzione)));
            return riga;
        }));
    }

    // Per testata, sempre tutte e quattro: si vede anche quale racconta di più l'una o l'altra cosa
    function tabellaTestate() {
        const t = document.getElementById('per-testata');
        intestazione(t, ['Testata', 'Sicurezza', soloProblemi() ? 'Manutenzione, problemi' : 'Manutenzione', 'Manutenzione per ogni articolo di sicurezza']);
        const conta = (chiave, fonte) => [...articoli[chiave].values()].filter(a => dentro.has(a.mese) && a.fonte === fonte
            && (chiave !== 'manutenzione' || !soloProblemi() || a.problema)).length;
        t.querySelector('tbody').replaceChildren(...Object.entries(TESTATE).map(([id, nome]) => {
            const [sic, man] = [conta('sicurezza', id), conta('manutenzione', id)];
            const riga = crea('tr');
            riga.append(crea('td', '', nome), crea('td', 'num', integer.format(sic)), crea('td', 'num', integer.format(man)),
                crea('td', 'num', sic ? uno.format(man / sic) : '–'));
            return riga;
        }));
    }

    document.getElementById('testate').addEventListener('cambia', disegna);
    for (const r of document.querySelectorAll('input[name="manutenzione"]')) r.addEventListener('change', disegna);
    let larghezza = 0;
    new ResizeObserver(() => {
        if (box.clientWidth !== larghezza) {
            larghezza = box.clientWidth;
            disegna();
        }
    }).observe(box);
}).catch(e => {
    stato.textContent = 'Non riesco a caricare i dati. Riprova più tardi.';
    console.error(e);
});
