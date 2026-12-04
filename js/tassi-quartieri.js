// Pezzi senza pagina dello studio sui quartieri (studio-quartieri.html, issue #21): in quale dei 9 quartieri del PGT
// cade una via, un luogo o un incrocio, e l'intervallo di confidenza esatto di un conteggio di Poisson.
// Niente DOM: si prova anche con Node.
//
// Regola per le vie (dichiarata nella pagina): una via conta per il quartiere dove sta la parte più lunga del suo
// tracciato. Un luogo (stazione, parco, ospedale) per il quartiere che contiene il suo punto. Un incidente con
// l'incrocio per il quartiere del punto dove le due vie si incontrano, se si incontrano davvero (a meno di DISTANZA_INCROCIO).

const M_LAT = 1.11132;  // metri per unità delle coordinate di data/mappa.json (1e-5 gradi) in latitudine
const PASSO = 10;  // metri: i tratti delle vie si dividono in pezzi di questa lunghezza
export const DISTANZA_INCROCIO = 40;  // metri
export const QUOTA_A_CAVALLO = 2 / 3;  // sotto questa quota della lunghezza in un quartiere, la via è «a cavallo»

// Coordinate di data/mappa.json ([lat, lon, lat, lon, ...] interi) in metri, con l'origine della griglia
function metrico(griglia) {
    const mLon = M_LAT * Math.cos(((griglia.lat0 + 0.02) * Math.PI) / 180);
    return flat => {
        const out = [];
        for (let i = 0; i < flat.length; i += 2) out.push([flat[i + 1] * mLon, flat[i] * M_LAT]);
        return out;
    };
}

function dentro([x, y], anello) {
    let si = false;
    for (let i = 0, j = anello.length - 1; i < anello.length; j = i++) {
        const [xi, yi] = anello[i];
        const [xj, yj] = anello[j];
        if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) si = !si;
    }
    return si;
}

function distanzaSegmento([px, py], [ax, ay], [bx, by]) {
    const dx = bx - ax;
    const dy = by - ay;
    const l2 = dx * dx + dy * dy;
    const t = l2 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / l2)) : 0;
    const qx = ax + t * dx;
    const qy = ay + t * dy;
    return [Math.hypot(px - qx, py - qy), [qx, qy]];
}

// `mappa`: data/mappa.json; `confini`: il campo `confini` di data/quartieri.json.
// Restituisce { via(nome), luogo(nome), incrocio(a, b), punto(xy) }: ognuna dà { q, quota } o null
export function creaAssegnatore(mappa, confini) {
    const m = metrico(mappa.griglia);
    const quartieri = confini.map(c => ({ n: c.n, anello: m(c.g) }));
    const linee = new Map();
    for (const v of mappa.vie) linee.set(v.n, v.g.map(m));
    const luoghi = new Map(mappa.luoghi.map(l => [l.n, m(l.p)[0]]));

    const quartiereDi = p => quartieri.find(q => dentro(p, q.anello))?.n ?? null;
    const cache = new Map();

    function via(nome) {
        if (cache.has(nome)) return cache.get(nome);
        let esito = null;
        if (linee.has(nome)) {
            const metri = {};
            for (const linea of linee.get(nome)) {
                for (let i = 1; i < linea.length; i++) {
                    const [a, b] = [linea[i - 1], linea[i]];
                    const lungo = Math.hypot(b[0] - a[0], b[1] - a[1]);
                    const pezzi = Math.max(1, Math.ceil(lungo / PASSO));
                    for (let k = 0; k < pezzi; k++) {
                        const t = (k + 0.5) / pezzi;
                        const q = quartiereDi([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]);
                        if (q) metri[q] = (metri[q] ?? 0) + lungo / pezzi;
                    }
                }
            }
            const totale = Object.values(metri).reduce((s, v) => s + v, 0);
            if (totale) {
                const [q, l] = Object.entries(metri).sort((x, y) => y[1] - x[1])[0];
                esito = { q, quota: l / totale };
            }
        } else if (luoghi.has(nome)) {
            const q = quartiereDi(luoghi.get(nome));
            if (q) esito = { q, quota: 1 };
        } else if (nome.includes(' / ')) {
            // Una via scritta con due nomi («Via A / Via B»): il primo che sta sulla mappa
            esito = nome.split(' / ').map(via).find(Boolean) ?? null;
        }
        cache.set(nome, esito);
        return esito;
    }

    // Il punto più vicino fra le due vie; se distano meno di DISTANZA_INCROCIO, il quartiere di quel punto
    function incrocio(a, b) {
        if (!linee.has(a) || !linee.has(b)) return null;
        let migliore = [Infinity, null];
        for (const [uno, due] of [[a, b], [b, a]]) {
            for (const linea of linee.get(uno)) {
                for (const p of linea) {
                    for (const altra of linee.get(due)) {
                        for (let i = 1; i < altra.length; i++) {
                            const [d, q] = distanzaSegmento(p, altra[i - 1], altra[i]);
                            if (d < migliore[0]) migliore = [d, [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]];
                        }
                    }
                }
            }
        }
        if (migliore[0] > DISTANZA_INCROCIO) return null;
        const q = quartiereDi(migliore[1]);
        return q ? { q, quota: 1 } : null;
    }

    return { via, incrocio };
}

// Funzione gamma incompleta regolarizzata P(a, x) (Numerical Recipes, gser e gcf)
function lnGamma(z) {
    const c = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61503916999185,
        12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
    if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - lnGamma(1 - z);
    z -= 1;
    let x = c[0];
    for (let i = 1; i < 9; i++) x += c[i] / (z + i);
    const t = z + 7.5;
    return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}

function gammaP(a, x) {
    if (x <= 0) return 0;
    const lnFront = -x + a * Math.log(x) - lnGamma(a);
    if (x < a + 1) {
        let somma = 1 / a;
        let termine = somma;
        for (let n = 1; n < 500; n++) {
            termine *= x / (a + n);
            somma += termine;
            if (Math.abs(termine) < Math.abs(somma) * 1e-14) break;
        }
        return somma * Math.exp(lnFront);
    }
    const PICCOLO = 1e-300;
    let b = x + 1 - a;
    let c = 1 / PICCOLO;
    let d = 1 / b;
    let h = d;
    for (let i = 1; i < 500; i++) {
        const an = -i * (i - a);
        b += 2;
        d = an * d + b;
        if (Math.abs(d) < PICCOLO) d = PICCOLO;
        c = b + an / c;
        if (Math.abs(c) < PICCOLO) c = PICCOLO;
        d = 1 / d;
        const delta = d * c;
        h *= delta;
        if (Math.abs(delta - 1) < 1e-14) break;
    }
    return 1 - Math.exp(lnFront) * h;
}

// x tale che P(a, x) = p, per bisezione
function gammaInversa(p, a) {
    let lo = 0;
    let hi = Math.max(10, a * 4 + 20);
    for (let i = 0; i < 200; i++) {
        const mezzo = (lo + hi) / 2;
        if (gammaP(a, mezzo) < p) lo = mezzo; else hi = mezzo;
    }
    return (lo + hi) / 2;
}

// Intervallo esatto (Garwood) per la media di una Poisson con k eventi osservati, al livello `livello`
export function intervalloPoisson(k, livello = 0.95) {
    const alfa = 1 - livello;
    return [k ? gammaInversa(alfa / 2, k) : 0, gammaInversa(1 - alfa / 2, k + 1)];
}
