// Quali quartieri hanno più fatti e incidenti per abitante? (studio-quartieri.html, issue #21). Conta i fatti di
// data/notizie.json o gli incidenti di data/incidenti.json in ognuno dei 9 quartieri del PGT (regole in
// js/tassi-quartieri.js) e li divide per i residenti ISTAT (data/quartieri-residenti.json). Accanto al tasso, l'intervallo
// esatto di Poisson al 95%; sotto SOGLIA fatti il tasso non si calcola. Un quartiere è «sopra» o «sotto» la media di
// Busto solo se tutto il suo intervallo sta da quella parte.
import { TIPI, SPIEGAZIONI } from './notizie.js';
import { integer, formatDate } from './formato.js';
import { creaAssegnatore, intervalloPoisson, QUOTA_A_CAVALLO } from './tassi-quartieri.js';
import { creaMappa } from './mappa.js';

const SOGLIA = 4;  // decisione dell'utente del 05/12/2026 (prima 10)
const PER = 1000;
const A_PARTE = new Set(['allagamento']);  // come sulla mappa: non conta in «Tutti i tipi»
const SVG = 'http://www.w3.org/2000/svg';
const uno = new Intl.NumberFormat('it-IT', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const MISURE = {
    fatti: { uno: 'fatto', tanti: 'fatti', colonna: 'Fatti', classe: 'tassi-fatti' },
    incidenti: { uno: 'incidente', tanti: 'incidenti', colonna: 'Incidenti', classe: 'tassi-incidenti' },
};

const stato = document.getElementById('stato');
const box = document.getElementById('grafico');
const tabella = document.getElementById('tabella');
const sceltaTipo = document.getElementById('scelta-tipo');
const selectTipo = document.getElementById('tipo');
const comeLeggere = document.getElementById('come-leggere');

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

const elenco = nomi => nomi.length < 2 ? nomi.join('') : `${nomi.slice(0, -1).join(', ')} e ${nomi.at(-1)}`;
const quanti = (n, misura) => `${integer.format(n)} ${n === 1 ? MISURE[misura].uno : MISURE[misura].tanti}`;

Promise.all(['data/notizie.json', 'data/incidenti.json', 'data/mappa.json', 'data/quartieri.json',
    'data/quartieri-residenti.json'].map(leggi)).then(([notizie, incidenti, mappa, quartieri, residenti]) => {
    const assegna = creaAssegnatore(mappa, quartieri.confini);
    // Solo confini e nomi, senza colori per quartiere: una mappa colorata darebbe ai tassi una precisione che non hanno
    creaMappa(document.getElementById('mappa-quartieri'), mappa, { griglia: false, tenue: true });
    const abitanti = new Map(residenti.quartieri.map(q => [q.n, q.residenti]));
    const totaleResidenti = residenti.quartieri.reduce((s, q) => s + q.residenti, 0);

    // Ogni fatto e ogni incidente con il suo quartiere (null se la via non è sulla mappa) e se la via è «a cavallo»
    const voci = {
        fatti: notizie.fatti.map(f => {
            const e = assegna.via(f.via);
            return { tipo: f.tipo, q: e?.q ?? null, cavallo: !!e && e.quota < QUOTA_A_CAVALLO };
        }),
        incidenti: incidenti.incidenti.map(i => {
            const e = (i.incrocio && assegna.incrocio(i.via, i.incrocio)) || assegna.via(i.via);
            return { tipo: '', q: e?.q ?? null, cavallo: !!e && e.quota < QUOTA_A_CAVALLO };
        }),
    };
    const periodo = {
        fatti: [notizie.da, notizie.a],
        incidenti: incidenti.periodo,
    };

    const presenti = new Set(notizie.fatti.map(f => f.tipo));
    for (const [id, nome] of Object.entries(TIPI)) {
        if (!presenti.has(id) || A_PARTE.has(id)) continue;
        const opzione = crea('option', '', nome);
        opzione.value = id;
        selectTipo.append(opzione);
    }
    const notaTipo = crea('span', 'studio-nota tassi-nota-tipo');
    sceltaTipo.after(notaTipo);
    const regolaVie = crea('span', '');
    document.getElementById('regola-vie').append(' ', regolaVie);
    document.getElementById('aggiornato').textContent = `Dati aggiornati il ${formatDate(notizie.generato)}.`;

    const area = crea('div', 'studio-area');
    const suggerimento = crea('div', 'chart-tooltip');
    suggerimento.hidden = true;
    box.append(area, suggerimento);

    const misura = () => document.querySelector('input[name="misura"]:checked').value;

    function calcola() {
        const m = misura();
        const tipo = m === 'fatti' ? selectTipo.value : '';
        const scelte = voci[m].filter(v => (tipo ? v.tipo === tipo : !A_PARTE.has(v.tipo)));
        const assegnate = scelte.filter(v => v.q);
        const citta = (assegnate.length / totaleResidenti) * PER;
        const righe = residenti.quartieri.map(({ n }) => {
            const k = assegnate.filter(v => v.q === n).length;
            const p = abitanti.get(n);
            const riga = { n, k, p, tasso: (k / p) * PER };
            if (k >= SOGLIA) {
                const [lo, hi] = intervalloPoisson(k);
                Object.assign(riga, { lo: (lo / p) * PER, hi: (hi / p) * PER });
                riga.confronto = riga.lo > citta ? 'sopra' : riga.hi < citta ? 'sotto' : 'uguale';
            }
            return riga;
        });
        righe.sort((a, b) => (b.lo !== undefined) - (a.lo !== undefined) || b.tasso - a.tasso || a.n.localeCompare(b.n));
        const [lo, hi] = intervalloPoisson(assegnate.length);
        return {
            m, tipo, righe, citta,
            totale: { k: assegnate.length, lo: (lo / totaleResidenti) * PER, hi: (hi / totaleResidenti) * PER },
            fuori: scelte.length - assegnate.length,
            cavallo: assegnate.filter(v => v.cavallo).length,
        };
    }

    function disegna() {
        const r = calcola();
        sceltaTipo.hidden = r.m !== 'fatti';
        notaTipo.textContent = r.tipo ? SPIEGAZIONI[r.tipo] ?? '' : '';
        notaTipo.hidden = !r.tipo;
        const [da, a] = periodo[r.m];
        const nomi = MISURE[r.m];
        const quando = `dal ${formatDate(da)} al ${formatDate(a)}`;
        regolaVie.textContent = r.totale.k
            ? `Con le scelte di sopra, ${quanti(r.cavallo, r.m)} su ${integer.format(r.totale.k)} ${r.cavallo === 1 ? 'è' : 'sono'} in vie con meno di due terzi del tracciato in un quartiere solo: per quelli il quartiere potrebbe essere un altro.`
            : '';
        const confrontabili = r.righe.filter(x => x.lo !== undefined);
        comeLeggere.hidden = !confrontabili.length;
        if (!confrontabili.length) {
            stato.textContent = `${quanti(r.totale.k, r.m)} in tutta Busto ${quando}: troppo pochi per confrontare i quartieri. Per un tasso servono almeno ${SOGLIA} ${MISURE[r.m].tanti} in un quartiere.`;
        } else {
            const sopra = r.righe.filter(x => x.confronto === 'sopra').map(x => x.n);
            const sotto = r.righe.filter(x => x.confronto === 'sotto').map(x => x.n);
            const media = `A Busto, ${quando}, ${uno.format(r.citta)} ${nomi.tanti} ogni 1.000 residenti.`;
            stato.textContent = !sopra.length && !sotto.length
                ? `${media} Nessun quartiere si stacca dalla media più del margine di incertezza.`
                : `${media}${sopra.length ? ` Sopra la media, oltre il margine di incertezza: ${elenco(sopra)}.` : ''}${sotto.length ? ` Sotto la media: ${elenco(sotto)}.` : ''}`;
        }
        // Senza nessun quartiere sopra la soglia il grafico sarebbe solo righe vuote: restano frase e tabella
        suggerimento.hidden = true;
        if (confrontabili.length) grafico(r); else area.replaceChildren();
        tabellaNumeri(r);
    }

    function grafico(r) {
        const W = area.clientWidth || box.clientWidth;
        const stretto = W < 560;
        const RIGA = 36;
        const m = { top: 26, right: 16, bottom: 28, left: stretto ? 108 : 140 };
        const pw = Math.max(60, W - m.left - m.right);
        const H = m.top + RIGA * r.righe.length + m.bottom;
        const massimo = Math.max(r.citta, ...r.righe.filter(x => x.hi !== undefined).map(x => x.hi), 0.1);
        const passo = passoTondo(massimo / (stretto ? 3 : 5));
        const xMax = Math.ceil(massimo / passo) * passo;
        const x = v => m.left + (v / xMax) * pw;
        const nomi = MISURE[r.m];
        const s = svg('svg', { width: W, height: H, role: 'group',
            'aria-label': `${nomi.colonna} ogni 1.000 residenti per quartiere, con il margine di incertezza. I numeri sono anche nella tabella sotto.` });
        // Griglia verticale e valori dell'asse
        for (let v = 0; v <= xMax + passo / 2; v += passo) {
            const xx = Math.round(x(v)) + 0.5;
            s.append(svg('line', { x1: xx, x2: xx, y1: m.top, y2: H - m.bottom, class: v ? 'studio-griglia' : 'studio-asse' }));
            const t = svg('text', { x: xx, y: H - 8, 'text-anchor': 'middle', class: 'studio-etichetta' });
            t.textContent = uno.format(v).replace(/,0$/, '');
            s.append(t);
        }
        // Media di Busto: riga grigia con il suo valore in alto
        const xm = Math.round(x(r.citta)) + 0.5;
        s.append(svg('line', { x1: xm, x2: xm, y1: m.top - 6, y2: H - m.bottom, class: 'tassi-media' }));
        const tm = svg('text', { x: xm, y: m.top - 10, 'text-anchor': xm > m.left + pw - 60 ? 'end' : 'middle', class: 'tassi-media-testo' });
        tm.textContent = `Busto ${uno.format(r.citta)}`;
        s.append(tm);

        r.righe.forEach((q, i) => {
            const yc = m.top + RIGA * i + RIGA / 2;
            const g = svg('g', { class: 'tassi-riga', tabindex: 0, role: 'img' });
            g.append(svg('rect', { x: 0, y: yc - RIGA / 2, width: m.left + pw + m.right, height: RIGA, class: 'tassi-presa' }));
            const nome = svg('text', { x: m.left - 10, y: yc + 4, 'text-anchor': 'end', class: 'tassi-nome' });
            nome.textContent = q.n;
            g.append(nome);
            let descrizione;
            if (q.lo !== undefined) {
                g.append(svg('line', { x1: x(q.lo), x2: x(q.hi), y1: yc, y2: yc, class: `tassi-intervallo ${nomi.classe}` }));
                g.append(svg('circle', { cx: x(q.tasso), cy: yc, r: 5, class: `tassi-punto ${nomi.classe}` }));
                descrizione = `${q.n}: ${uno.format(q.tasso)} ${nomi.tanti} ogni 1.000 residenti, margine da ${uno.format(q.lo)} a ${uno.format(q.hi)}; ${quanti(q.k, r.m)} su ${integer.format(q.p)} residenti.`;
            } else {
                const t = svg('text', { x: m.left + 4, y: yc + 4, class: 'tassi-pochi' });
                t.textContent = `${quanti(q.k, r.m)}: troppo pochi per un tasso`;
                g.append(t);
                descrizione = `${q.n}: ${quanti(q.k, r.m)}, troppo pochi per un tasso.`;
            }
            g.setAttribute('aria-label', descrizione);
            const mostra = () => {
                suggerimento.replaceChildren(crea('div', 'tt-title', q.n));
                const righe = q.lo !== undefined
                    ? [[uno.format(q.tasso), 'ogni 1.000 residenti'], [`${uno.format(q.lo)} – ${uno.format(q.hi)}`, 'margine al 95%'],
                        [integer.format(q.k), nomi.tanti], [integer.format(q.p), 'residenti']]
                    : [[integer.format(q.k), nomi.tanti], [integer.format(q.p), 'residenti'], ['–', `meno di ${SOGLIA}: nessun tasso`]];
                for (const [valore, etichetta] of righe) {
                    const riga = crea('div', 'tt-row');
                    riga.append(crea('span', 'tt-value', valore), crea('span', '', etichetta));
                    suggerimento.append(riga);
                }
                suggerimento.hidden = false;
                const sinistra = Math.min(Math.max(0, (q.lo !== undefined ? x(q.hi) : m.left) + 12), W - suggerimento.offsetWidth);
                suggerimento.style.left = `${sinistra}px`;
                suggerimento.style.top = `${Math.min(yc + RIGA / 2, H - suggerimento.offsetHeight)}px`;
            };
            const nascondi = () => { suggerimento.hidden = true; };
            g.addEventListener('pointerenter', mostra);
            g.addEventListener('pointerleave', nascondi);
            g.addEventListener('focus', mostra);
            g.addEventListener('blur', nascondi);
            s.append(g);
        });
        area.replaceChildren(s);
    }

    function tabellaNumeri(r) {
        const nomi = MISURE[r.m];
        const tr = crea('tr');
        ['Quartiere', 'Residenti', nomi.colonna, 'Ogni 1.000 residenti (margine al 95%)', 'Rispetto a Busto'].forEach((t, i) => {
            const th = crea('th', i && i < 4 ? 'num' : '', t);
            th.scope = 'col';
            tr.append(th);
        });
        tabella.querySelector('thead').replaceChildren(tr);
        const CONFRONTO = { sopra: 'Sopra la media', sotto: 'Sotto la media', uguale: 'Nella media' };
        const riga = (nome, p, k, tasso, margine, confronto) => {
            const el = crea('tr');
            const th = crea('th', '', nome);
            th.scope = 'row';
            // Il margine sotto il tasso, più piccolo: sul telefono la tabella resta di cinque colonne
            const cella = crea('td', 'num', tasso);
            if (margine) cella.append(crea('span', 'tassi-margine', margine));
            el.append(th, crea('td', 'num', integer.format(p)), crea('td', 'num', integer.format(k)), cella, crea('td', '', confronto));
            return el;
        };
        tabella.querySelector('tbody').replaceChildren(...[...r.righe].sort((a, b) => a.n.localeCompare(b.n)).map(q => q.lo !== undefined
            ? riga(q.n, q.p, q.k, uno.format(q.tasso), `da ${uno.format(q.lo)} a ${uno.format(q.hi)}`, CONFRONTO[q.confronto])
            : riga(q.n, q.p, q.k, '–', '', 'Troppo pochi')));
        const piede = riga('Busto, tutti i quartieri', totaleResidenti, r.totale.k, uno.format(r.citta),
            `da ${uno.format(r.totale.lo)} a ${uno.format(r.totale.hi)}`, '');
        const righePiede = [piede];
        if (r.fuori) {
            const nota = crea('tr');
            const td = crea('td', 'safety-muted', `${quanti(r.fuori, r.m)} in vie o luoghi che non sono sulla mappa: non contano in nessun quartiere.`);
            td.colSpan = 5;
            nota.append(td);
            righePiede.push(nota);
        }
        tabella.querySelector('tfoot').replaceChildren(...righePiede);
    }

    for (const r of document.querySelectorAll('input[name="misura"]')) r.addEventListener('change', disegna);
    selectTipo.addEventListener('change', disegna);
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
