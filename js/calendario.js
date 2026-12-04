// Calendario degli eventi (eventi.html, issue #12): da DIETRO giorni fa a AVANTI giorni da oggi (decisione dell'utente
// del 02/12/2026). Sul computer settimane a caselle; sul telefono l'elenco dei giorni con eventi (lo stesso HTML, cambia
// il CSS). Le settimane già finite si aprono con il pulsante dei giorni passati. Filtri «Chi organizza», «Tema» e
// «Ingresso» (issue #27) nell'indirizzo (?chi=comune&tema=musica&ingresso=gratuito); l'indirizzo .ics da copiare segue
// solo «Chi organizza».
// Dati: data/calendario.json, scritto ogni mattina da scripts/raccogli_eventi.py, con tutto lo storico (serve alle
// statistiche): qui se ne mostra solo la finestra.
// Gli eventi di LUNGO giorni o più (mostre, rassegne) sono barre in cima alla settimana, come in Google Calendar (sul
// telefono una riga «In corso in questa settimana»); quelli più corti stanno nelle caselle dei loro giorni.
// Nella casella ora, titolo e luogo; toccando un evento si apre la finestra di dettaglio con descrizione, link alla
// pagina dell'evento e «Aggiungi al calendario», che scarica un .ics con solo quell'evento, fatto qui nel browser come
// lo scrive lo script (stesso UID, così il calendario non lo doppia se si è anche abbonati). Proposta del subagente
// UI/UX e richieste dell'utente del 02/12/2026.

const DIETRO = 10;
const AVANTI = 30;
const LUNGO = 7;
const CORSIE_MAX = 3;   // barre per settimana prima di «Altri N in corso»
const PER_GIORNO = 4;   // eventi per casella sul computer prima di «Altri N»
const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
    'novembre', 'dicembre'];
const GIORNI = ['lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica'];
const GIORNI_BREVI = ['lun', 'mar', 'mer', 'gio', 'ven', 'sab', 'dom'];
const CHI = [['', 'Tutti'], ['comune', 'Comune e patrocinati'], ['associazioni', 'Associazioni']];
// Filtri «Tema» e «Ingresso» (issue #27): i temi e i loro nomi arrivano dal file (dati.temi); nell'indirizzo ?tema=musica
// e ?ingresso=gratuito. «Non indicato» non ha un pulsante: quegli eventi si vedono solo con «Tutti»
const INGRESSI = [['', 'Tutti', null], ['gratuito', 'Gratuito', 'gratuito'], ['offerta', 'Offerta libera', 'offerta libera'],
    ['pagamento', 'A pagamento', 'a pagamento']];
const TESTO_INGRESSO = {
    gratuito: 'Gratuito', 'offerta libera': 'A offerta libera', 'a pagamento': 'A pagamento',
    'non indicato': 'Non indicato: controlla sulla pagina dell\'evento',
};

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
const conAnno = d => `${nomeGiorno(d)} ${d.slice(0, 4)}`;
// «dall'8», «dall'11», «dal 3»: davanti a una vocale l'articolo si apostrofa
const dal = testo => (/^(8|11)/.test(testo) ? `dall'${testo}` : `dal ${testo}`);
const giornoSettimana = d => (new Date(`${d}T12:00:00Z`).getUTCDay() + 6) % 7;
const riga = figlio => { const li = crea('li'); li.append(figlio); return li; };
const lungo = e => num(e.al) - num(e.dal) + 1 >= LUNGO;
const contaEventi = n => (n === 1 ? '1 evento' : `${n} eventi`);
const titoloDi = e => e.titolo || e.cosa;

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
    righe.push(rigaIcs('SUMMARY', e.titolo || [e.cosa, e.luogo].filter(Boolean).join(' · ')));
    if (e.luogo) righe.push(rigaIcs('LOCATION', `${e.luogo}, Busto Arsizio`));
    righe.push(rigaIcs('DESCRIPTION', `${e.descrizione ? `${e.descrizione}\n\n` : ''}Programma e orari sulla pagina dell'evento: ${e.link}`),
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
const ICONA_AGGIUNGI = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false" fill="none" '
    + 'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" '
    + 'height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18M12 13v6M9 16h6"/></svg>';

// --- Finestra di dettaglio: una sola, riempita con l'evento toccato
// Serve anche agli appuntamenti di «Ogni settimana» (e.fisso), con una finestra sua: idTitolo diverso
function creaDettaglio(fonti, idTitolo = 'cal-dett-titolo', nomiTemi = {}) {
    const finestra = crea('dialog', 'shortcut-dialog cal-dettaglio');
    finestra.setAttribute('aria-labelledby', idTitolo);
    const modulo = crea('form');
    modulo.method = 'dialog';
    const chiudi = crea('button', 'cal-chiudi', '×');
    chiudi.setAttribute('aria-label', 'Chiudi');
    modulo.append(chiudi);
    const tipo = crea('p', 'cal-dett-tipo');
    const titolo = crea('h2');
    titolo.id = idTitolo;
    titolo.tabIndex = -1;
    const dati = crea('dl', 'cal-dett-dati');
    const descrizione = crea('p', 'cal-dett-descr');
    const apri = crea('a', 'cta-button');
    apri.target = '_blank';
    apri.rel = 'noopener';
    const apriTesto = crea('span');
    apri.append(apriTesto, crea('span', 'visually-hidden', ' (si apre in un\'altra scheda)'));
    const aggiungi = crea('button', 'cal-aggiungi');
    aggiungi.type = 'button';
    aggiungi.innerHTML = ICONA_AGGIUNGI;
    aggiungi.append('Aggiungi al calendario');
    const azioni = crea('div', 'cal-dett-azioni');
    azioni.append(apri, aggiungi);
    const stato = crea('p', 'safety-muted cal-dett-stato');
    stato.setAttribute('role', 'status');
    finestra.append(modulo, tipo, titolo, dati, descrizione, azioni, stato);

    let evento = null;
    let daChi = null;
    aggiungi.addEventListener('click', () => {
        scaricaEvento(evento);
        stato.textContent = 'File scaricato: aprilo per aggiungere l\'evento al calendario.';
    });
    // Un clic fuori dalla finestra (sullo sfondo) la chiude; Esc la chiude da sé
    finestra.addEventListener('click', ev => {
        const r = finestra.getBoundingClientRect();
        if (ev.target === finestra && (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom)) {
            finestra.close();
        }
    });
    finestra.addEventListener('close', () => daChi?.focus());

    function apriEvento(e, da) {
        const adesso = oggi();
        evento = e;
        daChi = da;
        const segno = crea('span', `cal-segno cal-${e.fonte}`);
        segno.setAttribute('aria-hidden', 'true');
        tipo.replaceChildren(segno, e.fisso ? 'Ogni settimana' : [e.cosa, fonti[e.fonte]?.nome].filter(Boolean).join(' · '));
        titolo.textContent = titoloDi(e);
        const quando = e.fisso ? e.quando : e.dal === e.al
            ? `${GIORNI[giornoSettimana(e.dal)]} ${conAnno(e.dal)}${e.ora ? `, alle ${e.ora}` : ''}`
            : `${dal(conAnno(e.dal))} al ${conAnno(e.al)}${e.al < adesso ? ', finito' : e.dal <= adesso ? ', in corso' : ''}`;
        dati.replaceChildren();
        const temi = (e.temi ?? []).map(t => nomiTemi[t] ?? t).join(', ');
        const tema = temi && (e.temi_da === 'titolo' ? `${temi} (dal titolo)` : temi);
        const ingresso = e.ingresso && `${TESTO_INGRESSO[e.ingresso] ?? e.ingresso}${e.solo_soci ? ', solo per i soci' : ''}`;
        for (const [nome, valore] of [['Quando', quando], ['Dove', e.luogo], ['Organizza', e.organizzatore],
            ['Tema', tema], ['Ingresso', ingresso]]) {
            if (valore) dati.append(crea('dt', '', nome), crea('dd', '', valore));
        }
        descrizione.textContent = e.descrizione ?? '';
        descrizione.hidden = !e.descrizione;
        apri.href = e.link;
        apriTesto.textContent = e.fisso ? 'Apri la pagina della fonte' : 'Apri la pagina dell\'evento';
        aggiungi.hidden = e.fisso || e.al < adesso;  // per un evento finito non serve
        stato.textContent = '';
        finestra.showModal();
        titolo.focus();
    }
    return { finestra, apriEvento };
}

function voceEvento(e, fonti, apri) {
    const b = crea('button', `cal-evento cal-${e.fonte}`);
    b.type = 'button';
    b.setAttribute('aria-haspopup', 'dialog');
    const titolo = crea('span', 'cal-titolo-ev');
    if (e.ora) titolo.append(crea('span', 'cal-ora', e.ora), ' ');
    titolo.append(titoloDi(e));
    b.append(titolo);
    if (e.luogo) b.append(crea('span', 'cal-luogo', e.luogo));
    b.append(crea('span', 'visually-hidden', `, ${fonti[e.fonte]?.nome ?? ''}`));
    b.addEventListener('click', () => apri(e, b));
    return b;
}

function barraEvento(e, fonti, apri, primaDellaSettimana, dopoLaSettimana) {
    const b = crea('button', `cal-barra cal-${e.fonte}`);
    b.type = 'button';
    b.setAttribute('aria-haspopup', 'dialog');
    const freccia = testo => { const s = crea('span', 'cal-freccia', testo); s.setAttribute('aria-hidden', 'true'); return s; };
    if (primaDellaSettimana) b.append(freccia('‹'));
    b.append(crea('span', 'cal-barra-titolo', titoloDi(e)),
        crea('span', 'cal-barra-date', `${dal(nomeGiorno(e.dal))} al ${nomeGiorno(e.al)}`));
    if (dopoLaSettimana) b.append(freccia('›'));
    b.append(crea('span', 'visually-hidden', `, ${fonti[e.fonte]?.nome ?? ''}`));
    b.addEventListener('click', () => apri(e, b));
    return b;
}

function pulsanteAltri(n, inPiu, dove, classe) {
    const b = crea('button', 'cal-altri', inPiu);
    b.type = 'button';
    b.setAttribute('aria-expanded', 'false');
    b.addEventListener('click', () => {
        const aperto = dove.classList.toggle(classe);
        b.setAttribute('aria-expanded', String(aperto));
        b.textContent = aperto ? 'Mostra meno' : inPiu;
    });
    return b;
}

function avvia(dati) {
    const contenitore = document.getElementById('calendario');
    const adesso = oggi();
    const nOggi = num(adesso);
    const inizio = nOggi - DIETRO;
    const fine = nOggi + AVANTI;
    const nellaFinestra = dati.eventi.filter(e => num(e.dal) <= fine && num(e.al) >= inizio);
    // Eventi del portale che sono anche sul sito di un'associazione (campo doppione): in «Tutti» si mostra solo quello
    // dell'associazione, che ha l'organizzatore giusto; nei filtri ognuno resta nella sua fonte
    const doppi = new Set(dati.eventi.map(e => e.doppione).filter(Boolean));
    const nomiTemi = dati.temi ?? {};
    // Solo i temi con almeno un evento in queste settimane, nell'ordine del file
    const temiPresenti = Object.keys(nomiTemi).filter(t => nellaFinestra.some(e => e.temi?.includes(t)));
    const TEMI = [['', 'Tutti'], ...temiPresenti.map(t => [t, nomiTemi[t]])];
    const parametri = new URLSearchParams(location.search);
    const valido = (voci, v) => (voci.some(([x]) => x === v) ? v : '');
    const scelta = {
        chi: valido(CHI, parametri.get('chi') ?? ''),
        tema: valido(TEMI, parametri.get('tema') ?? ''),
        ingresso: valido(INGRESSI, parametri.get('ingresso') ?? ''),
    };
    const ingressoDi = v => INGRESSI.find(([x]) => x === v)[2];

    // Filtri «Chi organizza», «Tema» e «Ingresso», uno sotto l'altro, con le stesse classi dei filtri di Sicurezza; si
    // combinano tra loro
    function gruppoFiltro(chiave, nomeGruppo, voci, segni) {
        const filtro = crea('div', 'map-filter news-filter');
        const etichetta = crea('span', 'map-source-label', nomeGruppo);
        etichetta.id = `cal-${chiave}-etichetta`;
        const scelte = crea('div', 'news-filter-options');
        scelte.setAttribute('role', 'radiogroup');
        scelte.setAttribute('aria-labelledby', etichetta.id);
        for (const [valore, testo] of voci) {
            const label = crea('label');
            const input = crea('input');
            input.type = 'radio';
            input.name = `cal-${chiave}`;
            input.value = valore;
            input.checked = valore === scelta[chiave];
            input.addEventListener('change', () => { scelta[chiave] = valore; disegna(); });
            const nome = crea('span');
            if (segni && valore) nome.append(crea('span', `cal-segno cal-${valore}`));
            nome.append(crea('span', 'news-filter-text', testo));
            label.append(input, nome);
            scelte.append(label);
        }
        filtro.append(etichetta, scelte);
        return filtro;
    }
    const filtri = crea('div', 'cal-filtri');
    filtri.append(gruppoFiltro('chi', 'Chi organizza', CHI, true), gruppoFiltro('tema', 'Tema', TEMI),
        gruppoFiltro('ingresso', 'Ingresso', INGRESSI));
    // Togli i filtri: rimette «Tutti» ovunque
    function togliFiltri() {
        for (const chiave of Object.keys(scelta)) {
            scelta[chiave] = '';
            filtri.querySelector(`input[name="cal-${chiave}"][value=""]`).checked = true;
        }
        disegna();
        filtri.querySelector('input[name="cal-chi"]').focus();
    }

    const titolo = crea('h3', 'cal-titolo');
    titolo.setAttribute('aria-live', 'polite');
    // I giorni passati sono chiusi: sul computer le settimane finite, sul telefono anche i giorni prima di oggi
    const passati = crea('button', 'cal-passati');
    passati.type = 'button';
    passati.setAttribute('aria-expanded', 'false');
    passati.addEventListener('click', () => {
        const aperti = griglia.classList.toggle('cal-passati-aperti');
        passati.setAttribute('aria-expanded', String(aperti));
        disegnaPulsante();
    });
    const intestazione = crea('div', 'cal-settimana');
    intestazione.setAttribute('aria-hidden', 'true');
    for (const g of GIORNI_BREVI) intestazione.append(crea('span', '', g));
    const griglia = crea('ol', 'cal-mese');
    const vuoto = crea('div', 'cal-vuoto');
    const vuotoTesto = crea('p', 'safety-muted');
    const togli = crea('button', 'cal-altri cal-togli', 'Togli i filtri');
    togli.type = 'button';
    togli.addEventListener('click', togliFiltri);
    vuoto.append(vuotoTesto, togli);
    const { finestra, apriEvento } = creaDettaglio(dati.fonti, 'cal-dett-titolo', nomiTemi);
    contenitore.replaceChildren(filtri, titolo, vuoto, passati, intestazione, griglia, finestra);

    let nPassati = 0;
    function disegnaPulsante() {
        const aperti = griglia.classList.contains('cal-passati-aperti');
        passati.textContent = aperti ? 'Nascondi i giorni passati'
            : `Mostra anche gli ultimi ${DIETRO} giorni (${contaEventi(nPassati)})`;
        passati.hidden = !nPassati;
    }

    function disegna() {
        const { chi, tema, ingresso } = scelta;
        const scelti = nellaFinestra.filter(e => (chi ? e.fonte === chi : !doppi.has(e.id)) && (!tema || e.temi?.includes(tema))
            && (!ingresso || e.ingresso === ingressoDi(ingresso)));
        const brevi = scelti.filter(e => !lungo(e));
        // Ordine fisso: ogni evento lungo tende a restare sulla stessa corsia da una settimana all'altra
        const lunghi = scelti.filter(lungo)
            .sort((a, b) => a.dal.localeCompare(b.dal) || b.al.localeCompare(a.al) || a.id.localeCompare(b.id));
        titolo.textContent = `Dal ${nomeGiorno(iso(inizio))} al ${nomeGiorno(iso(fine))}: ${contaEventi(scelti.length)}`;

        griglia.replaceChildren();
        nPassati = scelti.filter(e => num(e.al) < nOggi).length;
        // Settimane intere da lunedì a domenica; i giorni fuori dalla finestra restano caselle vuote
        const primoLunedi = inizio - giornoSettimana(iso(inizio));
        for (let lun = primoLunedi; lun <= fine; lun += 7) {
            const dom = lun + 6;
            const da = Math.max(lun, inizio);
            const a = Math.min(dom, fine);
            const settimana = crea('li', 'cal-sett');
            const testa = crea('h4', 'cal-sett-titolo', `Settimana ${dal(nomeGiorno(iso(da)))} al ${nomeGiorno(iso(a))}`);
            testa.id = `cal-sett-${iso(lun)}`;
            settimana.setAttribute('aria-labelledby', testa.id);
            settimana.append(testa);
            if (dom < nOggi) settimana.classList.add('cal-sett-passata');

            // Barre degli eventi lunghi: colonne dal primo all'ultimo giorno nella settimana, prima corsia libera
            const corsieFine = [];
            const barre = [];
            for (const e of lunghi.filter(x => num(x.dal) <= a && num(x.al) >= da)) {
                const c0 = Math.max(num(e.dal), da) - lun + 1;
                const c1 = Math.min(num(e.al), a) - lun + 2;
                let k = corsieFine.findIndex(f => f <= c0);
                if (k < 0) { k = corsieFine.length; corsieFine.push(0); }
                corsieFine[k] = c1;
                barre.push({ e, c0, c1, k });
            }
            const nCorsie = corsieFine.length;
            const visibili = nCorsie > CORSIE_MAX ? CORSIE_MAX - 1 : nCorsie;
            settimana.style.setProperty('--corsie', String(Math.min(nCorsie, CORSIE_MAX)));
            if (barre.length) {
                const etichettaCorsie = crea('p', 'cal-corsie-etichetta', 'In corso in questa settimana');
                etichettaCorsie.id = `cal-corsie-${iso(lun)}`;
                const corsie = crea('ul', 'cal-corsie');
                corsie.setAttribute('aria-labelledby', etichettaCorsie.id);
                for (const { e, c0, c1, k } of barre) {
                    const li = crea('li', k >= visibili ? 'cal-corsia-in-piu' : '');
                    li.style.gridColumn = `${c0} / ${c1}`;
                    li.style.gridRow = String(k + 1);
                    li.append(barraEvento(e, dati.fonti, apriEvento, num(e.dal) < da, num(e.al) > a));
                    corsie.append(li);
                }
                if (nCorsie > CORSIE_MAX) {
                    const nascoste = barre.filter(x => x.k >= visibili).length;
                    const li = crea('li', 'cal-altre-corsie');
                    li.style.gridColumn = '1 / 8';
                    li.style.gridRow = String(visibili + 1);
                    const b = pulsanteAltri(nascoste, `Altri ${nascoste} in corso`, settimana, 'cal-sett-tutte');
                    b.addEventListener('click', () => {
                        const tutte = settimana.classList.contains('cal-sett-tutte');
                        settimana.style.setProperty('--corsie', String(tutte ? nCorsie + 1 : CORSIE_MAX));
                        li.style.gridRow = String((tutte ? nCorsie : visibili) + 1);
                    });
                    li.append(b);
                    corsie.append(li);
                }
                settimana.append(etichettaCorsie, corsie);
            }

            const giorni = crea('ol', 'cal-giorni');
            let nella = barre.length;
            for (let n = lun; n <= dom; n++) {
                if (n < inizio || n > fine) {
                    giorni.append(crea('li', 'cal-giorno cal-fuori'));
                    continue;
                }
                const d = iso(n);
                const delGiorno = brevi.filter(e => num(e.dal) <= n && num(e.al) >= n)
                    .sort((x, y) => (x.ora ?? '99').localeCompare(y.ora ?? '99'));
                nella += delGiorno.length;
                const casella = crea('li', 'cal-giorno');
                if (n < nOggi) casella.classList.add('cal-passato');
                if (n === nOggi) casella.classList.add('cal-oggi');
                if (!delGiorno.length) casella.classList.add('cal-libero');
                const data = crea('h5', 'cal-data');
                // Sul computer il numero del giorno, e il mese al primo giorno del mese e al primo della finestra
                const numero = n === inizio || d.endsWith('-01') ? nomeGiorno(d) : String(Number(d.slice(8, 10)));
                data.append(crea('span', 'cal-numero', numero),
                    crea('span', 'cal-nome', `${GIORNI[giornoSettimana(d)]} ${nomeGiorno(d)}${n === nOggi ? ', oggi' : ''}`));
                casella.append(data);
                if (n === nOggi && !delGiorno.length) casella.append(crea('p', 'safety-muted cal-nessuno', 'Nessun evento oggi.'));
                if (delGiorno.length) {
                    const elenco = crea('ul', 'cal-elenco');
                    delGiorno.forEach((e, i) => {
                        const li = riga(voceEvento(e, dati.fonti, apriEvento));
                        if (i >= PER_GIORNO && delGiorno.length > PER_GIORNO + 1) li.className = 'cal-in-piu';
                        elenco.append(li);
                    });
                    casella.append(elenco);
                    if (delGiorno.length > PER_GIORNO + 1) {  // «Altri 1» non serve: si mostra e basta
                        const altri = delGiorno.length - PER_GIORNO;
                        casella.append(pulsanteAltri(altri, `Altri ${altri}`, casella, 'cal-aperta'));
                    }
                }
                giorni.append(casella);
            }
            if (!nella && !(lun <= nOggi && nOggi <= dom)) settimana.classList.add('cal-sett-vuota');
            settimana.append(giorni);
            griglia.append(settimana);
        }
        disegnaPulsante();
        const prossimi = scelti.filter(e => e.al >= adesso).length;
        const conFiltri = Boolean(chi || tema || ingresso);
        vuotoTesto.textContent = !scelti.length ? `Nessun evento in queste settimane${conFiltri ? ' con questi filtri' : ''}.`
            : !prossimi ? `Nessun evento nei prossimi ${AVANTI} giorni${conFiltri ? ' con questi filtri' : ''}.` : '';
        vuoto.hidden = !vuotoTesto.textContent;
        togli.hidden = !conFiltri;

        // L'indirizzo .ics segue solo «Chi organizza»: un file per tema o per ingresso sarebbero troppi file
        campo.value = new URL(chi ? `data/calendario-${chi}.ics` : 'data/calendario.ics', location.href).href;
        statoCopia.textContent = '';
        const altri = tema || ingresso ? ' Tema e ingresso non cambiano questo indirizzo: arrivano tutti gli eventi.' : '';
        quale.textContent = (chi ? `Solo «${CHI.find(([v]) => v === chi)[1]}», come il filtro scelto sopra.`
            : 'Tutti gli eventi. Per averne solo una parte, scegli prima «Chi organizza» sopra.') + altri;

        const p = new URLSearchParams();
        for (const [chiave, valore] of Object.entries(scelta)) if (valore) p.set(chiave, valore);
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

// «Ogni settimana» (src/pages/eventi.astro): le caselle sono già nella pagina, qui solo la finestra di dettaglio, che
// funziona anche se il calendario non si carica. I dati arrivano dalla build in #settimanali-dati
const datiFissi = document.getElementById('settimanali-dati');
if (datiFissi) {
    const fissi = JSON.parse(datiFissi.textContent);
    const { finestra, apriEvento } = creaDettaglio({}, 'sett-dett-titolo');
    datiFissi.after(finestra);
    for (const b of document.querySelectorAll('[data-settimanale]')) {
        const a = fissi.find(x => x.id === b.dataset.settimanale);
        if (a) {
            b.addEventListener('click', () => apriEvento({ fisso: true, fonte: 'fisso', titolo: a.titolo, quando: a.quando,
                luogo: a.luogo, descrizione: a.nota, link: a.fonte }, b));
        }
    }
}

fetch('data/calendario.json', { cache: 'no-cache' })
    .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
    .then(avvia)
    .catch(() => {
        document.getElementById('cal-stato').textContent = 'Il calendario non si è caricato. Riprova tra poco.';
    });
