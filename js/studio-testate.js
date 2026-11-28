// Quale testata raccoglie più fatti? (studio-testate.html): per testata, i fatti che racconta (parte scura: solo lei)
// con i filtri per tipo e anno. Dati: data/studi.json (scripts/build_studi.py).
import { caricaStudi, mesi, spiegazioneTipi, TESTATE, TIPI } from './studi.js';
import { formatDate, integer } from './formato.js';

const tipoSel = document.getElementById('tipo');
const annoSel = document.getElementById('anno');
const stato = document.getElementById('stato');
const tabella = document.getElementById('testate');
const legenda = document.getElementById('legenda');
const insieme = document.getElementById('insieme');
const percento = new Intl.NumberFormat('it-IT', { style: 'percent', maximumFractionDigits: 0 });
const quanti = n => `${integer.format(n)} ${n === 1 ? 'fatto' : 'fatti'}`;

function crea(tag, classe, testo) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
}

caricaStudi().then(dati => {
    const tipi = Object.keys(TIPI).filter(t => dati.righe.some(r => r.tipo === t));
    tipoSel.append(new Option('Tutti i tipi', ''), ...tipi.map(t => new Option(TIPI[t], t)));
    // Anni con almeno un giorno coperto; quelli non interi dicono da quando o fino a quando
    const primo = dati.copertura[0][0];
    const ultimo = dati.copertura[dati.copertura.length - 1][1];
    const anni = [...new Set(mesi(dati.copertura).filter(m => m.coperto).map(m => m.mese.slice(0, 4)))];
    annoSel.append(new Option('Tutti gli anni', ''), ...anni.map(a => {
        let testo = a;
        if (primo > `${a}-01-01`) testo += ` (dal ${formatDate(primo)})`;
        else if (ultimo < `${a}-12-31`) testo += ` (fino al ${formatDate(ultimo)})`;
        return new Option(testo, a);
    }));
    document.getElementById('spiegazione-tipi').append(spiegazioneTipi(tipi));
    document.getElementById('aggiornato').textContent =
        `Dati dal ${formatDate(primo)} al ${formatDate(ultimo)}, aggiornati il ${formatDate(dati.generato.slice(0, 10))}.`;

    function disegna() {
        const tipo = tipoSel.value;
        const anno = annoSel.value;
        const righe = dati.righe.filter(r => (!tipo || r.tipo === tipo) && (!anno || r.mese.startsWith(anno)));
        const conta = filtro => righe.filter(filtro).reduce((s, r) => s + r.fatti, 0);
        const totale = conta(() => true);
        const per = Object.keys(TESTATE).map(t => ({
            testata: t,
            tutti: conta(r => r.testate.includes(t)),
            solo: conta(r => r.testate.length === 1 && r.testate[0] === t),
        })).sort((a, b) => b.tutti - a.tutti || TESTATE[a.testata].localeCompare(TESTATE[b.testata]));
        const quando = anno ? `Nel ${anno}` : 'In tutto il periodo';
        const cosa = tipo ? ` (${TIPI[tipo].toLowerCase()})` : '';
        tabella.hidden = legenda.hidden = !totale;
        if (!totale) {
            stato.textContent = `${quando}${cosa}: nessun fatto.`;
            insieme.textContent = '';
            return;
        }
        const primaT = per[0];
        const pari = per.filter(p => p.tutti === primaT.tutti).map(p => TESTATE[p.testata]);
        stato.textContent = pari.length > 1
            ? `${quando}${cosa}: ${quanti(totale)}. Ne raccontano di più, a pari merito, ${pari.join(' e ')}: ${integer.format(primaT.tutti)} ciascuna.`
            : `${quando}${cosa}: ${quanti(totale)}. Ne racconta di più ${TESTATE[primaT.testata]}: ${integer.format(primaT.tutti)}, il ${percento.format(primaT.tutti / totale)}.`;
        const massimo = Math.max(1, primaT.tutti);
        const corpo = tabella.tBodies[0];
        corpo.replaceChildren(...per.map(p => {
            const tr = crea('tr');
            const th = crea('th', '', TESTATE[p.testata]);
            th.scope = 'row';
            const cella = crea('td', 'bar-cell');
            const pila = crea('div', 'bar-stack');
            pila.setAttribute('aria-hidden', 'true');
            const solo = crea('div', 'bar-solo');
            solo.style.width = `${(p.solo / massimo) * 100}%`;
            const altre = crea('div', 'bar-altre');
            altre.style.width = `${((p.tutti - p.solo) / massimo) * 100}%`;
            pila.append(...[solo, altre].filter(b => parseFloat(b.style.width) > 0));
            cella.append(pila);
            const num = crea('td', 'num');
            num.append(integer.format(p.tutti), crea('span', 'bar-solo-num', ` di cui ${integer.format(p.solo)} solo qui`));
            tr.append(th, cella, num);
            return tr;
        }));
        const condivisi = conta(r => r.testate.length > 1);
        insieme.textContent = `${quanti(condivisi)} su ${integer.format(totale)} (${percento.format(condivisi / totale)}) raccontati da più di una testata.`;
    }
    tipoSel.addEventListener('change', disegna);
    annoSel.addEventListener('change', disegna);
    disegna();
}).catch(e => {
    stato.textContent = 'Non riesco a caricare i dati. Riprova più tardi.';
    console.error(e);
});
