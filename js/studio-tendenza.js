// La criminalità sta aumentando negli anni? (studio-tendenza.html): fatti dalle notizie per mese o per anno, con la
// retta dei minimi quadrati sui soli periodi interi, R² e valore p. Dati: data/studi.json (scripts/build_studi.py);
// linee degli eventi: data/eventi.json (js/eventi.js).
import { caricaStudi, mesi, nomeMese, SEGNI, spiegazioneTipi, tendenza, TESTATE, TIPI } from './studi.js';
import { caricaEventi, eventiGrafico } from './eventi.js';
import { formatDate, integer } from './formato.js';

// Spenti all'inizio (decisione dell'utente del 28/11/2026): non sono reati o non hanno un giorno preciso
const TIPI_SPENTI = new Set(['insicurezza', 'altro']);
// ilBustese c'è dal 2022 (2024 aggiunto l'11/12/2026, novembre e dicembre 2024 e il 2023 il 17/12/2026, il 2022 il 20/12/2026), il
// 2021 è ancora in recupero: contarlo solo da lì farebbe salire la linea per finta. Si accende quando ci sono tutti
const TESTATE_SPENTE = new Set(['ilbustese']);
const SVG = 'http://www.w3.org/2000/svg';
const GIORNO = 864e5;
const giorno = iso => Math.round(Date.parse(iso) / GIORNO);
const uno = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 });
const due = new Intl.NumberFormat('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nomeMeseBreve = new Intl.DateTimeFormat('it-IT', { month: 'short', timeZone: 'UTC' });

const stato = document.getElementById('stato');
const box = document.getElementById('grafico');
const spiegazione = document.getElementById('spiegazione-numeri');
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

// Colonna con i soli angoli in alto arrotondati
function colonna(x, yTop, w, h, r) {
    const rr = Math.min(r, h, w / 2);
    const yb = yTop + h;
    return `M${x},${yb}V${yTop + rr}A${rr},${rr} 0 0 1 ${x + rr},${yTop}H${x + w - rr}A${rr},${rr} 0 0 1 ${x + w},${yTop + rr}V${yb}Z`;
}

const valoreP = p => (p < 0.001 ? 'meno di 0,001' : new Intl.NumberFormat('it-IT', { maximumFractionDigits: p < 0.01 ? 3 : 2 }).format(p));

function caselle(fieldset, voci, spente) {
    const scelte = new Set();
    for (const [id, nome] of voci) {
        const label = crea('label');
        const input = crea('input');
        input.type = 'checkbox';
        input.value = id;
        input.checked = !spente.has(id);
        if (input.checked) scelte.add(id);
        input.addEventListener('change', () => {
            if (input.checked) scelte.add(id); else scelte.delete(id);
            fieldset.dispatchEvent(new Event('cambia'));
        });
        label.append(input, ` ${nome}`);
        fieldset.append(label);
    }
    return scelte;
}

Promise.all([caricaStudi(), caricaEventi()]).then(([dati, eventi]) => {
    const presenti = new Set(dati.righe.map(r => r.tipo));
    const tipiVoci = Object.entries(TIPI).filter(([t]) => presenti.has(t));
    const tipi = caselle(document.getElementById('tipi'), tipiVoci, TIPI_SPENTI);
    const testate = caselle(document.getElementById('testate'), Object.entries(TESTATE), TESTATE_SPENTE);
    // Segni: spenti all'inizio; accesi, contano solo i fatti con almeno uno di quelli scelti
    const segniVoci = Object.entries(SEGNI).filter(([s]) => dati.righe.some(r => (r.segni ?? []).includes(s)));
    const boxSegni = document.getElementById('segni');
    boxSegni.hidden = !segniVoci.length;
    const segni = caselle(boxSegni, segniVoci.map(([s, nome]) => [s, nome.toLowerCase()]), new Set(Object.keys(SEGNI)));
    // Mese da cui i fatti hanno i segni: prima (il 2024 recuperato dall'archivio) non ci sono
    // primo mese intero con i segni: se partono a metà mese, quello dopo
    const inizioSegni = dati.segni_da ?? dati.copertura[0][0];
    const segniDa = inizioSegni.endsWith('-01') ? inizioSegni.slice(0, 7)
        : new Date(Date.UTC(+inizioSegni.slice(0, 4), +inizioSegni.slice(5, 7), 1)).toISOString().slice(0, 7);
    if (segniVoci.length && segniDa > dati.copertura[0][0].slice(0, 7)) {
        boxSegni.append(crea('p', 'studio-nota', `I segni ci sono da ${nomeMese(segniDa)}: con un segno scelto, i mesi prima restano fuori.`));
    }
    document.getElementById('spiegazione-tipi').append(spiegazioneTipi(tipiVoci.map(([t]) => t)));
    const primo = dati.copertura[0][0];
    const ultimo = dati.copertura[dati.copertura.length - 1][1];
    document.getElementById('aggiornato').textContent =
        `Dati dal ${formatDate(primo)} al ${formatDate(ultimo)}, aggiornati il ${formatDate(dati.generato.slice(0, 10))}.`;

    const tuttiMesi = mesi(dati.copertura).filter(m => m.coperto);
    const fine = m => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 0)).toISOString().slice(0, 10);
    const eventiMese = eventiGrafico(eventi, giorno(`${tuttiMesi[0].mese}-01`), giorno(fine(tuttiMesi.at(-1).mese)), () => disegna());
    const area = crea('div', 'studio-area');
    const suggerimento = crea('div', 'chart-tooltip');
    suggerimento.hidden = true;
    box.append(eventiMese.striscia, area, suggerimento);
    spiegazione.after(eventiMese.blocco);

    const perMese = () => document.querySelector('input[name="raggruppa"]:checked').value === 'mese';

    function punti() {
        const conta = new Map();
        for (const r of dati.righe) {
            const conSegni = !segni.size || (r.segni ?? []).some(s => segni.has(s));
            if (tipi.has(r.tipo) && r.testate.some(t => testate.has(t)) && conSegni) conta.set(r.mese, (conta.get(r.mese) ?? 0) + r.fatti);
        }
        // Con un segno scelto, i mesi senza segni (prima di segni_da) non contano: lì zero vorrebbe dire «non guardato»
        const senzaSegni = m => segni.size > 0 && m.mese < segniDa;
        if (perMese()) {
            return tuttiMesi.map(m => ({ chiave: m.mese, nome: nomeMese(m.mese), valore: senzaSegni(m) ? 0 : conta.get(m.mese) ?? 0,
                intero: m.intero && !senzaSegni(m), senzaSegni: senzaSegni(m) }));
        }
        // Per anno: la media al mese dei soli mesi interi, così un anno a metà si confronta con uno intero
        const anni = [...new Set(tuttiMesi.map(m => m.mese.slice(0, 4)))];
        return anni.map(a => {
            const interi = tuttiMesi.filter(m => m.intero && !senzaSegni(m) && m.mese.startsWith(a));
            const somma = interi.reduce((s, m) => s + (conta.get(m.mese) ?? 0), 0);
            return { chiave: a, nome: interi.length < 12 ? `${a} (${interi.length} ${interi.length === 1 ? 'mese' : 'mesi'})` : a, mesi: interi.length,
                valore: interi.length ? somma / interi.length : 0, intero: interi.length === 12 };
        }).filter(p => p.mesi);
    }

    function disegna() {
        const mese = perMese();
        const serie = punti();
        const interi = serie.map((p, i) => [i, p]).filter(([, p]) => p.intero);
        const linea = tendenza(interi.map(([i]) => i), interi.map(([, p]) => p.valore));
        document.getElementById('legenda-barre').textContent = mese ? 'Fatti nel mese' : 'Fatti al mese, in media';
        legenda.hidden = tabella.hidden = false;
        grafico(serie, linea, mese);
        testi(serie, interi, linea, mese);
        tabellaNumeri(serie, mese);
    }

    function grafico(serie, linea, mese) {
        const W = area.clientWidth || box.clientWidth;
        const H = 240;
        const m = { top: 10, right: 6, bottom: 26, left: 34 };
        const pw = W - m.left - m.right;
        const ph = H - m.top - m.bottom;
        const valoriLinea = linea ? [linea.a, linea.a + linea.b * (serie.length - 1)] : [];
        const massimo = Math.max(1, ...serie.map(p => p.valore), ...valoriLinea);
        const passo = passoTondo(massimo / 4);
        const yMax = Math.ceil(massimo / passo) * passo;
        const y = v => m.top + ph - (Math.max(0, v) / yMax) * ph;
        const banda = pw / serie.length;
        const largo = Math.max(2, Math.min(28, banda - 2));
        const centro = i => m.left + banda * (i + 0.5);
        const s = svg('svg', { width: W, height: H, role: 'img',
            'aria-label': `${mese ? 'Fatti per mese' : 'Fatti al mese in media, per anno'}, dal ${serie[0].nome} al ${serie.at(-1).nome}${linea ? ', con la linea di tendenza' : ''}. I numeri sono nella tabella «Vedi i numeri».` });
        for (let v = 0; v <= yMax + passo / 2; v += passo) {
            const yy = Math.round(y(v)) + 0.5;
            s.append(svg('line', { x1: m.left, x2: W - m.right, y1: yy, y2: yy, class: v ? 'studio-griglia' : 'studio-asse' }));
            const t = svg('text', { x: m.left - 6, y: yy + 4, 'text-anchor': 'end', class: 'studio-etichetta' });
            t.textContent = uno.format(v);
            s.append(t);
        }
        // Etichette dei mesi: una ogni `ogni` mesi, gennaio con l'anno
        const ogni = mese ? [1, 2, 3, 6, 12].find(k => k * banda >= 40) ?? 12 : 1;
        serie.forEach((p, i) => {
            const h = y(0) - y(p.valore);
            if (h > 0.5) {
                s.append(svg('path', { d: colonna(centro(i) - largo / 2, y(p.valore), largo, h, 3),
                    class: p.intero ? 'studio-barra' : 'studio-barra-parziale' }));
            }
            const gennaio = mese && p.chiave.endsWith('-01');
            if (!mese || gennaio || (+p.chiave.slice(5, 7) - 1) % ogni === 0) {
                const t = svg('text', { x: centro(i), y: H - 8, 'text-anchor': 'middle', class: 'studio-etichetta' });
                t.textContent = !mese ? p.chiave : gennaio ? p.chiave.slice(0, 4) : nomeMeseBreve.format(new Date(`${p.chiave}-01T00:00:00Z`));
                if (gennaio) t.classList.add('studio-etichetta-anno');
                s.append(t);
            }
        });
        if (linea) {
            const i0 = serie.findIndex(p => p.intero);
            const i1 = serie.findLastIndex(p => p.intero);
            s.append(svg('line', { x1: centro(i0), x2: centro(i1), y1: y(linea.a + linea.b * i0), y2: y(linea.a + linea.b * i1),
                class: 'studio-tendenza' }));
        }
        // Eventi solo nella vista per mese: un giorno cade nella sua colonna, in proporzione
        let xGiorno = null;
        if (mese) {
            xGiorno = g => {
                const d = new Date(g * GIORNO);
                const i = serie.findIndex(p => p.chiave === d.toISOString().slice(0, 7));
                const giorni = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
                return m.left + banda * (i + (d.getUTCDate() - 1) / giorni);
            };
            s.insertAdjacentHTML('beforeend', eventiMese.linee(xGiorno, y(0)));
            eventiMese.etichette(xGiorno, W);
        }
        eventiMese.striscia.hidden = !mese;
        // Al passaggio del puntatore: il periodo più vicino, il suo numero e la tendenza
        const presa = svg('rect', { x: m.left, y: m.top, width: pw, height: ph, fill: 'transparent' });
        presa.addEventListener('pointermove', ev => {
            const i = Math.max(0, Math.min(serie.length - 1, Math.floor((ev.offsetX - m.left) / banda)));
            const p = serie[i];
            suggerimento.replaceChildren(crea('div', 'tt-title', p.nome),
                crea('div', 'tt-row', mese ? `${integer.format(p.valore)} ${p.valore === 1 ? 'fatto' : 'fatti'}` : `${uno.format(p.valore)} fatti al mese, in media`));
            if (linea && p.intero) suggerimento.append(crea('div', 'tt-row', `Linea di tendenza: ${uno.format(linea.a + linea.b * i)}`));
            if (p.senzaSegni) suggerimento.append(crea('div', 'tt-row', 'Senza segni: fuori dal conto'));
            else if (!p.intero) suggerimento.append(crea('div', 'tt-row', mese ? 'Mese non intero: fuori dalla tendenza' : 'Anno non intero: fuori dalla tendenza'));
            suggerimento.hidden = false;
            const sinistra = centro(i) + largo / 2 + 6;
            suggerimento.style.left = `${Math.max(0, sinistra + suggerimento.offsetWidth > W ? centro(i) - largo / 2 - 6 - suggerimento.offsetWidth : sinistra)}px`;
            suggerimento.style.top = `${eventiMese.striscia.offsetHeight + m.top}px`;
        });
        presa.addEventListener('pointerleave', () => { suggerimento.hidden = true; });
        s.append(presa);
        area.replaceChildren(s);
    }

    function testi(serie, interi, linea, mese) {
        spiegazione.replaceChildren();
        const unita = mese ? 'mesi interi' : 'anni interi';
        if (!linea) {
            stato.textContent = mese
                ? 'Servono almeno 3 mesi interi per tracciare una linea di tendenza.'
                : `Per la tendenza per anno servono almeno 3 anni interi: per ora ${interi.length === 1 ? 'ce n\'è 1' : `ce ne sono ${interi.length}`}. Guarda la vista per mese.`;
            return;
        }
        const n = interi.length;
        const media = interi.reduce((s, [, p]) => s + p.valore, 0) / n;
        const annuo = linea.b * (mese ? 12 : 1);
        const sale = annuo > 0;
        const piatta = Math.abs(annuo) < 0.05;
        const significativa = linea.p < 0.05;
        stato.textContent = significativa && !piatta
            ? `I fatti raccontati dai giornali ${sale ? 'aumentano' : 'diminuiscono'}: la linea ${sale ? 'sale' : 'scende'} ed è difficile che sia un caso.`
            : `Non si vede un ${sale ? 'aumento' : 'calo'} chiaro: la linea ${piatta ? 'è quasi piatta' : sale ? 'sale un po\'' : 'scende un po\''}, ma può essere un caso.`;
        const primoP = interi[0][1].nome;
        const ultimoP = interi.at(-1)[1].nome;
        const righe = [
            `${mese ? 'Da' : 'Dal'} ${primoP} ${mese ? 'a' : 'al'} ${ultimoP}, ${n} ${unita}: in media ${uno.format(media)} fatti al mese.`,
            piatta ? 'La linea di tendenza è quasi piatta.'
                : `La linea di tendenza ${sale ? 'sale' : 'scende'} di ${uno.format(Math.abs(annuo))} fatti al mese in un anno.`,
            `R² = ${due.format(linea.r2)}: la linea spiega ${linea.r2 < 0.1 ? 'poco' : linea.r2 < 0.5 ? 'una parte' : 'buona parte'} di quanto cambiano i fatti da un ${mese ? 'mese' : 'anno'} all'altro (0 vuol dire niente, 1 tutto).`,
            `p = ${valoreP(linea.p)}: ${significativa
                ? `sotto 0,05, quindi è difficile che una linea così ${sale ? 'salga' : 'scenda'} solo per caso.`
                : `sopra 0,05, quindi una linea così può venire anche per caso: con questi dati non si può dire che i fatti ${sale ? 'aumentino' : 'diminuiscano'}.`}`,
        ];
        spiegazione.append(...righe.map(t => crea('p', '', t)));
    }

    function tabellaNumeri(serie, mese) {
        const [testa, corpo] = [tabella.querySelector('thead'), tabella.querySelector('tbody')];
        const tr = crea('tr');
        for (const t of [mese ? 'Mese' : 'Anno', mese ? 'Fatti' : 'Fatti al mese, in media', 'Nella tendenza']) {
            const th = crea('th', '', t);
            th.scope = 'col';
            tr.append(th);
        }
        testa.replaceChildren(tr);
        corpo.replaceChildren(...serie.map(p => {
            const riga = crea('tr');
            riga.append(crea('td', '', p.nome), crea('td', 'num', p.senzaSegni ? '–' : mese ? integer.format(p.valore) : uno.format(p.valore)),
                crea('td', '', p.intero ? 'Sì' : p.senzaSegni ? 'No, senza segni' : `No, ${mese ? 'mese' : 'anno'} non intero`));
            return riga;
        }));
    }

    for (const id of ['tipi', 'testate', 'segni']) document.getElementById(id).addEventListener('cambia', disegna);
    for (const r of document.querySelectorAll('input[name="raggruppa"]')) r.addEventListener('change', disegna);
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
