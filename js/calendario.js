// Calendario degli eventi (eventi.html, issue #12): da DIETRO giorni fa a AVANTI giorni da oggi (decisione dell'utente
// del 02/12/2026), a settimane sul computer, come elenco dei giorni con eventi sul telefono (lo stesso HTML, cambia il
// CSS). Filtro «Chi organizza» nell'indirizzo (?chi=comune), e l'indirizzo .ics da copiare segue il filtro.
// Dati: data/calendario.json, scritto ogni mattina da scripts/raccogli_eventi.py, con tutto lo storico (serve alle
// statistiche): qui se ne mostra solo la finestra. Gli eventi che durano LUNGO giorni o più (mostre, rassegne) stanno
// in una riga a parte sopra la griglia: nelle caselle coprirebbero tutte le settimane.
// Mai il titolo dell'evento (decisione dell'utente del 02/12/2026): tipo, ora, luogo e link alla pagina dell'evento.
// Ogni evento ha il pulsante «Aggiungi al calendario» (richiesta dell'utente del 02/12/2026): scarica un .ics con solo
// quell'evento, fatto qui nel browser, scritto come lo scrive scripts/raccogli_eventi.py (stesso UID, così il calendario
// non lo doppia se si è anche abbonati).

const DIETRO = 10;
const AVANTI = 30;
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
const nomeGiorno = d => `${Number(d.slice(8, 10))} ${MESI[Number(d.slice(5, 7)) - 1]}`;
const giornoSettimana = d => (new Date(`${d}T12:00:00Z`).getUTCDay() + 6) % 7;
const riga = figlio => { const li = crea('li'); li.append(figlio); return li; };
const lungo = e => num(e.al) - num(e.dal) + 1 >= LUNGO;
const contaEventi = n => (n === 1 ? '1 evento' : `${n} eventi`);

// --- Un evento solo come file .ics (RFC 5545), come scrivi_ics in scripts/raccogli_eventi.py
const FUSO_ROMA = ['BEGIN:VTIMEZONE', 'TZID:Europe/Rome',
    'BEGIN:DAYLIGHT', 'TZOFFSETFROM:+0100', 'TZOFFSETTO:+0200', 'TZNAME:CEST', 'DTSTART:19700329T020000',
    'RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU', 'END:DAYLIGHT',
    'BEGIN:STANDARD', 'TZOFFSETFROM:+0200', 'TZOFFSETTO:+0100', 'TZNAME:CET', 'DTSTART:19701025T030000',
    'RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU', 'END:STANDARD', 'END:VTIMEZONE'];
const byte = new TextEncoder();
function rigaIcs(chiave, valore) {
    // Caratteri speciali protetti e righe piegate a 75 byte, mai a metà di un carattere
    const testo = `${chiave}:${valore.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\n/g, '\\n')}`;
    const righe = [];
    let corrente = '';
    for (const c of testo) {
        const limite = righe.length ? 74 : 75;
        if (byte.encode(corrente + c).length > limite) { righe.push(corrente); corrente = ''; }
        corrente += c;
    }
    righe.push(corrente);
    return righe.join('\r\n ');
}
const dataIcs = n => iso(n).replaceAll('-', '');
function fileEvento(e) {
    const timbro = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
    const righe = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Osservatorio civico Busto Arsizio//Calendario//IT',
        'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', ...FUSO_ROMA,
        'BEGIN:VEVENT', `UID:${e.id}@osservatorio-civico-busto-arsizio`, `DTSTAMP:${timbro}`];
    if (e.ora) righe.push(`DTSTART;TZID=Europe/Rome:${dataIcs(num(e.dal))}T${e.ora.replace(':', '')}00`);
    else righe.push(`DTSTART;VALUE=DATE:${dataIcs(num(e.dal))}`, `DTEND;VALUE=DATE:${dataIcs(num(e.al) + 1)}`);
    righe.push(rigaIcs('SUMMARY', [e.cosa, e.luogo].filter(Boolean).join(' · ')));
    if (e.luogo) righe.push(rigaIcs('LOCATION', `${e.luogo}, Busto Arsizio`));
    righe.push(rigaIcs('DESCRIPTION', `Titolo, programma e orari sulla pagina dell'evento: ${e.link}`),
        rigaIcs('URL', e.link), 'END:VEVENT', 'END:VCALENDAR');
    return `${righe.join('\r\n')}\r\n`;
}
function scaricaEvento(e) {
    const indirizzo = URL.createObjectURL(new Blob([fileEvento(e)], { type: 'text/calendar;charset=utf-8' }));
    const a = crea('a');
    a.href = indirizzo;
    a.download = `evento-busto-arsizio-${e.dal}.ics`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(indirizzo), 10000);
}
const ICONA_AGGIUNGI = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false" fill="none" '
    + 'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" '
    + 'height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18M12 13v6M9 16h6"/></svg>';
function pulsanteAggiungi(e) {
    const b = crea('button', 'cal-aggiungi');
    b.type = 'button';
    b.innerHTML = ICONA_AGGIUNGI;
    b.append(crea('span', 'cal-aggiungi-testo', 'Aggiungi'));
    b.title = 'Aggiungi al calendario';
    b.setAttribute('aria-label', `Aggiungi al calendario: ${e.cosa}, ${nomeGiorno(e.dal)}${e.ora ? ` alle ${e.ora}` : ''}`);
    b.addEventListener('click', () => scaricaEvento(e));
    return b;
}

function voce(e, fonti, opzioni) {
    const div = crea('div', 'cal-voce');
    div.append(voceEvento(e, fonti, opzioni));
    if (e.al >= oggi()) div.append(pulsanteAggiungi(e));  // per un evento finito non serve
    return div;
}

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
    const adesso = oggi();
    const inizio = num(adesso) - DIETRO;
    const fine = num(adesso) + AVANTI;
    const nellaFinestra = dati.eventi.filter(e => num(e.dal) <= fine && num(e.al) >= inizio);
    let chi = new URLSearchParams(location.search).get('chi') ?? '';
    if (!CHI.some(([v]) => v === chi)) chi = '';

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

    const titolo = crea('h3', 'cal-titolo');
    titolo.setAttribute('aria-live', 'polite');
    // Sul telefono i giorni passati sono chiusi: l'elenco parte da oggi
    const passati = crea('button', 'cal-passati');
    passati.type = 'button';
    passati.setAttribute('aria-expanded', 'false');
    passati.addEventListener('click', () => {
        const aperti = griglia.classList.toggle('cal-passati-aperti');
        passati.setAttribute('aria-expanded', String(aperti));
        disegnaPulsante();
    });
    const lunghi = crea('div', 'cal-lunghi');
    const intestazione = crea('div', 'cal-settimana');
    intestazione.setAttribute('aria-hidden', 'true');
    for (const g of GIORNI_BREVI) intestazione.append(crea('span', '', g));
    const griglia = crea('ol', 'cal-mese');
    const vuoto = crea('p', 'safety-muted cal-vuoto');
    contenitore.replaceChildren(filtro, titolo, lunghi, passati, intestazione, griglia, vuoto);

    let nPassati = 0;
    function disegnaPulsante() {
        const aperti = griglia.classList.contains('cal-passati-aperti');
        passati.textContent = aperti ? 'Nascondi i giorni passati'
            : `Mostra anche gli ultimi ${DIETRO} giorni (${contaEventi(nPassati)})`;
        passati.hidden = !nPassati;
    }

    function disegna() {
        const scelti = nellaFinestra.filter(e => !chi || e.fonte === chi);
        const brevi = scelti.filter(e => !lungo(e));
        titolo.textContent = `Dal ${nomeGiorno(iso(inizio))} al ${nomeGiorno(iso(fine))}: ${contaEventi(scelti.length)}`;

        const lunghiScelti = scelti.filter(lungo);
        lunghi.replaceChildren();
        if (lunghiScelti.length) {
            lunghi.append(crea('h4', '', 'Mostre e rassegne di più giorni'));
            const elenco = crea('ul', 'cal-elenco');
            for (const e of lunghiScelti) elenco.append(riga(voce(e, dati.fonti, { conDate: true })));
            lunghi.append(elenco);
        }

        griglia.replaceChildren();
        // Settimane intere da lunedì a domenica; i giorni fuori dalla finestra restano caselle vuote
        const primoLunedi = inizio - giornoSettimana(iso(inizio));
        const ultimaDomenica = fine + 6 - giornoSettimana(iso(fine));
        nPassati = 0;
        for (let n = primoLunedi; n <= ultimaDomenica; n++) {
            if (n < inizio || n > fine) {
                griglia.append(crea('li', 'cal-giorno cal-fuori'));
                continue;
            }
            const d = iso(n);
            const delGiorno = brevi.filter(e => num(e.dal) <= n && num(e.al) >= n)
                .sort((a, b) => (a.ora ?? '99').localeCompare(b.ora ?? '99'));
            const casella = crea('li', 'cal-giorno');
            if (d < adesso) {
                casella.classList.add('cal-passato');
                nPassati += delGiorno.length;
            }
            if (d === adesso) casella.classList.add('cal-oggi');
            if (!delGiorno.length) casella.classList.add('cal-libero');
            const testa = crea('h4', 'cal-data');
            // Sul computer il numero del giorno, e il mese al primo giorno del mese e al primo della finestra
            const numero = n === inizio || d.endsWith('-01') ? nomeGiorno(d) : String(Number(d.slice(8, 10)));
            testa.append(crea('span', 'cal-numero', numero),
                crea('span', 'cal-nome', `${GIORNI[giornoSettimana(d)]} ${nomeGiorno(d)}${d === adesso ? ', oggi' : ''}`));
            casella.append(testa);
            if (delGiorno.length) {
                const elenco = crea('ul', 'cal-elenco');
                for (const e of delGiorno) elenco.append(riga(voce(e, dati.fonti)));
                casella.append(elenco);
            }
            griglia.append(casella);
        }
        disegnaPulsante();
        const prossimi = brevi.filter(e => e.al >= adesso).length;
        vuoto.textContent = !scelti.length ? 'Nessun evento in queste settimane.'
            : !prossimi ? `Nessun evento nei prossimi ${AVANTI} giorni.` : '';

        campo.value = new URL(chi ? `data/calendario-${chi}.ics` : 'data/calendario.ics', location.href).href;
        statoCopia.textContent = '';
        quale.textContent = chi ? `Solo «${CHI.find(([v]) => v === chi)[1]}», come il filtro scelto sopra.`
            : 'Tutti gli eventi. Per averne solo una parte, scegli prima «Chi organizza» sopra.';

        const p = new URLSearchParams();
        if (chi) p.set('chi', chi);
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
const quale = document.getElementById('cal-quale');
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
