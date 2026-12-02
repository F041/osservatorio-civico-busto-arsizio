// Calendario degli eventi (eventi.html, issue #12): griglia del mese sul computer, elenco per giorno sul telefono
// (lo stesso HTML, cambia il CSS). Filtro «Chi organizza» e mese nell'indirizzo (?chi=comune&mese=2026-12).
// Dati: data/calendario.json, scritto ogni mattina da scripts/raccogli_eventi.py. Gli eventi che durano LUNGO giorni
// o più (mostre, rassegne) stanno in una riga a parte sopra la griglia: nelle caselle coprirebbero tutto il mese.
// Mai il titolo dell'evento (decisione dell'utente del 02/12/2026): tipo, ora, luogo e link alla pagina dell'evento.

const LUNGO = 7;
const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
    'novembre', 'dicembre'];
const GIORNI = ['lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica'];
const GIORNI_BREVI = ['lun', 'mar', 'mer', 'gio', 'ven', 'sab', 'dom'];
const CHI = [['', 'Tutti'], ['comune', 'Comune e patrocinati'], ['associazioni', 'Associazioni']];

const crea = (tag, classe, testo) => {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
};
// Date come 'AAAA-MM-GG' e conti in giorni interi, in UTC: niente sorprese con l'ora legale
const GIORNO = 864e5;
const num = iso => Math.round(Date.parse(iso) / GIORNO);
const iso = n => new Date(n * GIORNO).toISOString().slice(0, 10);
const oggi = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Rome' });
const nomeMese = m => `${MESI[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
const nomeGiorno = d => `${Number(d.slice(8, 10))} ${MESI[Number(d.slice(5, 7)) - 1]}`;
const giornoSettimana = d => (new Date(`${d}T12:00:00Z`).getUTCDay() + 6) % 7;
const meseDopo = (m, passi) => {
    const n = Number(m.slice(0, 4)) * 12 + Number(m.slice(5, 7)) - 1 + passi;
    return `${Math.floor(n / 12)}-${String(n % 12 + 1).padStart(2, '0')}`;
};
const riga = figlio => { const li = crea('li'); li.append(figlio); return li; };
const lungo = e => num(e.al) - num(e.dal) + 1 >= LUNGO;

function voceEvento(e, fonti, { conDate = false } = {}) {
    const a = crea('a', `cal-evento cal-${e.fonte}`);
    a.href = e.link;
    a.target = '_blank';
    a.rel = 'noopener';
    const quando = conDate
        ? (e.dal === e.al ? nomeGiorno(e.dal) : `dal ${nomeGiorno(e.dal)} al ${nomeGiorno(e.al)}`)
        : e.ora;
    if (quando) a.append(crea('span', 'cal-ora', quando), ' ');
    a.append(crea('span', 'cal-cosa', e.cosa));
    const dettagli = [e.luogo, e.organizzatore].filter(Boolean).join(' · ');
    if (dettagli) a.append(crea('span', 'cal-luogo', dettagli));
    a.setAttribute('aria-label', [quando, e.cosa, dettagli, fonti[e.fonte]?.nome,
        'apre la pagina dell\'evento in un\'altra scheda'].filter(Boolean).join(', '));
    return a;
}

function avvia(dati) {
    const contenitore = document.getElementById('calendario');
    const parametri = new URLSearchParams(location.search);
    const adesso = oggi();
    const eventi = dati.eventi;
    const primo = eventi.length ? eventi[0].dal.slice(0, 7) : adesso.slice(0, 7);
    const ultimo = eventi.reduce((m, e) => (e.al > m ? e.al : m), adesso).slice(0, 7);
    let chi = CHI.some(([v]) => v === parametri.get('chi')) ? parametri.get('chi') : '';
    let mese = /^\d{4}-\d{2}$/.test(parametri.get('mese') ?? '') ? parametri.get('mese') : adesso.slice(0, 7);
    if (mese < primo) mese = primo;
    if (mese > ultimo) mese = ultimo;

    // Filtro «Chi organizza», con le stesse classi dei filtri di Sicurezza
    const filtro = crea('div', 'map-filter news-filter');
    const etichetta = crea('span', 'map-source-label', 'Chi organizza');
    etichetta.id = 'cal-chi-etichetta';
    const scelte = crea('div', 'news-filter-options');
    scelte.setAttribute('role', 'radiogroup');
    scelte.setAttribute('aria-labelledby', etichetta.id);
    for (const [valore, testo] of CHI) {
        const label = crea('label');
        const input = crea('input');
        input.type = 'radio';
        input.name = 'cal-chi';
        input.value = valore;
        input.checked = valore === chi;
        input.addEventListener('change', () => { chi = valore; disegna(); });
        const nome = crea('span');
        if (valore) nome.append(crea('span', `cal-segno cal-${valore}`));
        nome.append(crea('span', 'news-filter-text', testo));
        label.append(input, nome);
        scelte.append(label);
    }
    filtro.append(etichetta, scelte);

    const navigazione = crea('div', 'cal-nav');
    const prima = crea('button', 'cal-freccia', '‹');
    const dopo = crea('button', 'cal-freccia', '›');
    const titolo = crea('h3', 'cal-titolo');
    titolo.setAttribute('aria-live', 'polite');
    prima.type = dopo.type = 'button';
    prima.addEventListener('click', () => { mese = meseDopo(mese, -1); disegna(); });
    dopo.addEventListener('click', () => { mese = meseDopo(mese, 1); disegna(); });
    navigazione.append(prima, titolo, dopo);

    const lunghi = crea('div', 'cal-lunghi');
    const intestazione = crea('div', 'cal-settimana');
    intestazione.setAttribute('aria-hidden', 'true');
    for (const g of GIORNI_BREVI) intestazione.append(crea('span', '', g));
    const griglia = crea('ol', 'cal-mese');
    const vuoto = crea('p', 'safety-muted cal-vuoto');
    contenitore.replaceChildren(filtro, navigazione, lunghi, intestazione, griglia, vuoto);

    function disegna() {
        const scelti = eventi.filter(e => !chi || e.fonte === chi);
        const inizio = num(`${mese}-01`);
        const fine = num(`${meseDopo(mese, 1)}-01`) - 1;
        const nelMese = scelti.filter(e => num(e.dal) <= fine && num(e.al) >= inizio);
        titolo.textContent = `${nomeMese(mese)}: ${nelMese.length === 1 ? '1 evento' : `${nelMese.length} eventi`}`;
        prima.disabled = mese <= primo;
        dopo.disabled = mese >= ultimo;
        prima.setAttribute('aria-label', `Mese prima, ${nomeMese(meseDopo(mese, -1))}`);
        dopo.setAttribute('aria-label', `Mese dopo, ${nomeMese(meseDopo(mese, 1))}`);

        const lunghiMese = nelMese.filter(lungo);
        lunghi.replaceChildren();
        if (lunghiMese.length) {
            lunghi.append(crea('h4', '', 'Mostre e rassegne di più giorni'));
            const elenco = crea('ul', 'cal-elenco');
            for (const e of lunghiMese) elenco.append(riga(voceEvento(e, dati.fonti, { conDate: true })));
            lunghi.append(elenco);
        }

        griglia.replaceChildren();
        // Sul telefono i giorni passati si nascondono solo nel mese di oggi: in un mese passato resterebbe vuoto
        griglia.classList.toggle('cal-mese-corrente', mese === adesso.slice(0, 7));
        for (let i = 0; i < giornoSettimana(iso(inizio)); i++) griglia.append(crea('li', 'cal-giorno cal-fuori'));
        for (let n = inizio; n <= fine; n++) {
            const d = iso(n);
            const delGiorno = nelMese.filter(e => !lungo(e) && num(e.dal) <= n && num(e.al) >= n)
                .sort((a, b) => (a.ora ?? '99').localeCompare(b.ora ?? '99'));
            const casella = crea('li', 'cal-giorno');
            if (d < adesso) casella.classList.add('cal-passato');
            if (d === adesso) casella.classList.add('cal-oggi');
            if (!delGiorno.length) casella.classList.add('cal-libero');
            const testa = crea('h4', 'cal-data');
            testa.append(crea('span', 'cal-numero', String(n - inizio + 1)),
                crea('span', 'cal-nome', `${GIORNI[giornoSettimana(d)]} ${nomeGiorno(d)}${d === adesso ? ', oggi' : ''}`));
            casella.append(testa);
            if (delGiorno.length) {
                const elenco = crea('ul', 'cal-elenco');
                for (const e of delGiorno) elenco.append(riga(voceEvento(e, dati.fonti)));
                casella.append(elenco);
            }
            griglia.append(casella);
        }
        const restanti = nelMese.filter(e => !lungo(e) && e.al >= adesso).length;
        vuoto.textContent = !nelMese.length ? 'Nessun evento in questo mese.'
            : mese === adesso.slice(0, 7) && !restanti ? 'Nessun altro evento in questo mese.' : '';

        const p = new URLSearchParams();
        if (chi) p.set('chi', chi);
        if (mese !== adesso.slice(0, 7)) p.set('mese', mese);
        history.replaceState(null, '', `${location.pathname}${p.size ? `?${p}` : ''}${location.hash}`);
    }
    disegna();

    const aggiornato = document.getElementById('cal-aggiornato');
    if (aggiornato && dati.aggiornato) {
        aggiornato.textContent = `Il calendario si aggiorna ogni mattina: l'ultima volta il ${nomeGiorno(dati.aggiornato)} ${dati.aggiornato.slice(0, 4)}.`;
    }
}

const campo = document.getElementById('cal-indirizzo');
const statoCopia = document.getElementById('cal-copia-stato');
campo.value = new URL('data/calendario.ics', location.href).href;
campo.addEventListener('focus', () => campo.select());
document.getElementById('cal-copia').addEventListener('click', async () => {
    try {
        await navigator.clipboard.writeText(campo.value);
        statoCopia.textContent = 'Indirizzo copiato.';
    } catch {
        campo.select();
        statoCopia.textContent = 'Non riesco a copiarlo da qui: l\'indirizzo è selezionato, copialo tenendoci il dito sopra o con Ctrl e C.';
    }
});

fetch('data/calendario.json', { cache: 'no-cache' })
    .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
    .then(avvia)
    .catch(() => {
        document.getElementById('cal-stato').textContent = 'Il calendario non si è caricato. Riprova tra poco.';
    });
