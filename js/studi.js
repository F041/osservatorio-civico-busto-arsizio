// Pezzi in comune delle pagine di studio: i conteggi di data/studi.json (scripts/build_studi.py), i mesi coperti per
// intero e la retta di tendenza con R² e valore p.
export { SEGNI, TESTATE, TIPI, spiegazioneTipi } from './notizie.js';

export function caricaStudi() {
    return fetch('data/studi.json').then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
    }).then(d => {
        if (!Array.isArray(d.righe) || !Array.isArray(d.copertura)) throw new Error('data/studi.json non valido');
        return d;
    });
}

const fineMese = m => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 0)).toISOString().slice(0, 10);

// Mesi (AAAA-MM) dal primo all'ultimo della copertura, ognuno con «intero» se tutti i suoi giorni sono coperti
export function mesi(copertura) {
    const da = copertura[0][0].slice(0, 7);
    const a = copertura[copertura.length - 1][1].slice(0, 7);
    const out = [];
    for (let m = da; m <= a;) {
        const intero = copertura.some(([c0, c1]) => c0 <= `${m}-01` && c1 >= fineMese(m));
        const coperto = copertura.some(([c0, c1]) => c0 <= fineMese(m) && c1 >= `${m}-01`);
        out.push({ mese: m, intero, coperto });
        const y = +m.slice(0, 4);
        const mm = +m.slice(5, 7);
        m = mm === 12 ? `${y + 1}-01` : `${y}-${String(mm + 1).padStart(2, '0')}`;
    }
    return out;
}

// Retta dei minimi quadrati y = a + b·x, con R² e valore p (a due code) della pendenza: t di Student con n − 2 gradi
// di libertà
export function tendenza(xs, ys) {
    const n = xs.length;
    if (n < 3) return null;
    const mx = xs.reduce((s, v) => s + v, 0) / n;
    const my = ys.reduce((s, v) => s + v, 0) / n;
    let sxx = 0;
    let sxy = 0;
    let syy = 0;
    for (let i = 0; i < n; i++) {
        sxx += (xs[i] - mx) ** 2;
        sxy += (xs[i] - mx) * (ys[i] - my);
        syy += (ys[i] - my) ** 2;
    }
    if (!sxx) return null;
    const b = sxy / sxx;
    const a = my - b * mx;
    const ssRes = Math.max(0, syy - b * sxy);
    const r2 = syy ? 1 - ssRes / syy : 0;
    const gl = n - 2;
    const se = Math.sqrt(ssRes / gl / sxx);
    const t = se ? b / se : Infinity;
    const p = Number.isFinite(t) ? betaRegolarizzata(gl / (gl + t * t), gl / 2, 0.5) : 0;
    return { a, b, r2, p, n };
}

// Funzione beta incompleta regolarizzata I_x(a, b), con la frazione continua di Lentz (Numerical Recipes, betacf)
function betaRegolarizzata(x, a, b) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    const lnFront = lnGamma(a + b) - lnGamma(a) - lnGamma(b) + a * Math.log(x) + b * Math.log(1 - x);
    if (x > (a + 1) / (a + b + 2)) return 1 - Math.exp(lnFront) * frazione(1 - x, b, a) / b;
    return Math.exp(lnFront) * frazione(x, a, b) / a;
}

function frazione(x, a, b) {
    const PICCOLO = 1e-300;
    let c = 1;
    let d = 1 - ((a + b) * x) / (a + 1);
    if (Math.abs(d) < PICCOLO) d = PICCOLO;
    d = 1 / d;
    let h = d;
    for (let m = 1; m <= 300; m++) {
        const m2 = 2 * m;
        for (const num of [(m * (b - m) * x) / ((a + m2 - 1) * (a + m2)), (-(a + m) * (a + b + m) * x) / ((a + m2) * (a + m2 + 1))]) {
            d = 1 + num * d;
            if (Math.abs(d) < PICCOLO) d = PICCOLO;
            c = 1 + num / c;
            if (Math.abs(c) < PICCOLO) c = PICCOLO;
            d = 1 / d;
            h *= d * c;
        }
        if (Math.abs(d * c - 1) < 1e-12) break;
    }
    return h;
}

// Logaritmo della funzione gamma (approssimazione di Lanczos)
function lnGamma(z) {
    const g = 7;
    const c = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61503916999185,
        12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
    if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - lnGamma(1 - z);
    z -= 1;
    let x = c[0];
    for (let i = 1; i < g + 2; i++) x += c[i] / (z + i);
    const t = z + g + 0.5;
    return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}

const nomeMeseLungo = new Intl.DateTimeFormat('it-IT', { month: 'long', year: 'numeric', timeZone: 'UTC' });
export const nomeMese = m => nomeMeseLungo.format(new Date(`${m}-01T00:00:00Z`));
