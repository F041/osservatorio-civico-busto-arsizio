// Fotovoltaico (fotovoltaico.html, decisioni dell'utente del 02/12/2026): i tetti degli edifici pubblici di Busto con la
// potenza installabile stimata e l'energia di un anno. In alto i totali, poi i filtri (Proprietario, Funzione,
// Impianto, nell'indirizzo come ?prop=comune&funz=scuola&imp=presente), la mappa e la scheda dell'edificio scelto;
// sotto la tabella, ordinata per potenza, che è anche l'alternativa alla mappa per tastiera e lettori di schermo.
// Dati: data/fotovoltaico.json (schema in data/schemi/fotovoltaico.schema.json).
// Regole: «Impianto presente» solo quando lo dice una fonte automatica (fonte_impianto), altrimenti «Non sappiamo»;
// mai scrivere che un tetto è libero. Nessuna richiesta a server esterni: la base è data/mappa.json (js/mappa.js) e la
// foto del tetto si apre sul Geoportale della Lombardia in un'altra scheda.
import { caricaMappa, creaMappa, menoMovimento } from './mappa.js';

const L = window.L;
const KWH_FAMIGLIA = 2700;
const PRIME_RIGHE = 25;
// Da questo zoom in su si vedono le sagome dei tetti; più lontano un punto per edificio, se no sparirebbero
const ZOOM_SAGOME = 16;
// Scala ordinale di una sola tinta, arancione, dal chiaro allo scuro: verificata con validate_palette.js della skill
// dataviz (--mode light --ordinal, fondo #fcfcfb: tutti i controlli superati, il più chiaro a 2,05:1)
const SCALA = ['#f0a072', '#eb6834', '#c04a1a', '#82300c'];
const BORDO = '#4a4945';
const SCELTO = '#1f1f1d';
const IMPIANTO = [['', 'Tutti'], ['presente', 'Presente'], ['non-noto', 'Non sappiamo']];
const AFFIDABILITA = { alta: 'Alta', media: 'Media', bassa: 'Bassa' };
const TETTI = { piano: 'Piano', falde: 'A falde', 'non noto': 'Non sappiamo' };
const FONTI_PROPRIETA = { 'elenco-comune': 'elenco degli immobili del Comune', osm: 'OpenStreetMap' };
// Chi dice che l'impianto c'è: fonte_impianto vale osm, cened o osm+cened
const FONTI_IMPIANTO = {
    osm: 'OpenStreetMap segna dei pannelli su questo tetto',
    cened: 'un certificato energetico della Regione (CENED) dichiara un impianto fotovoltaico a questo indirizzo',
};
const CALCOLI = { piano: 'contato come piano', falde: 'contato come a falde', prudente: 'calcolo prudente' };
// Pannello solare bianco su un tondo scuro: il segno di «impianto presente», sulla mappa e nella legenda
const ICONA_IMPIANTO = '<svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" focusable="false">' +
    '<circle cx="10" cy="10" r="9.5" fill="#1f1f1d"/>' +
    '<path d="M5.5 6.5h9l1.8 7h-12.6z" fill="none" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/>' +
    '<path d="M10 6.5v7M4.9 10h10.2" stroke="#fff" stroke-width="1.1"/></svg>';

// Il punto delle migliaia anche sotto 10.000 (2.700, non 2700): da solo l'italiano non lo mette
const numero = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 0, useGrouping: 'always' });
const decimale = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1, useGrouping: 'always' });
const due = new Intl.NumberFormat('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
// Percentuale senza articolo davanti (l'8%, il 12%): sotto il 10% con una cifra decimale, sopra intera
const quotaPercento = q => `${(q < 0.1 ? decimale : numero).format(q * 100)}%`;
const kwp = v => `${(v >= 100 ? numero : decimale).format(v)} kWp`;
const mwh = kwh => `${(kwh >= 100000 ? numero : decimale).format(kwh / 1000)} MWh`;
const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
    'novembre', 'dicembre'];
const giorno = iso => `${Number(iso.slice(8, 10))} ${MESI[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
const percento = v => `${numero.format(v * 100)}%`;
const slug = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
const impianto = e => (e.impianto === 'presente' && e.fonte_impianto ? 'presente' : 'non-noto');

const crea = (tag, classe, testo) => {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (testo !== undefined) el.textContent = testo;
    return el;
};
const linkEsterno = (href, testo, etichetta) => {
    const a = crea('a', '', testo);
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener';
    if (etichetta) a.setAttribute('aria-label', etichetta);
    return a;
};

// Classi di potenza dai quartili, arrotondati a numeri facili da leggere (10, 20, 25, 50, 100...): con i dati veri
// le soglie si adattano da sole. Al massimo quattro classi, quante sono le tinte della scala
function soglie(valori) {
    const ordinati = [...valori].sort((a, b) => a - b);
    const tondo = x => {
        if (x <= 0) return 0;
        const p = 10 ** Math.floor(Math.log10(x));
        return [1, 2, 2.5, 5, 10].map(m => m * p).reduce((a, b) => (Math.abs(b - x) < Math.abs(a - x) ? b : a));
    };
    const fuori = [];
    for (const q of [0.25, 0.5, 0.75]) {
        const s = tondo(ordinati[Math.floor(q * (ordinati.length - 1))] ?? 0);
        if (s > 0 && s > (fuori.at(-1) ?? 0) && s < (ordinati.at(-1) ?? 0)) fuori.push(s);
    }
    return fuori;
}

// Link alla foto aerea del Geoportale della Lombardia (visualizzatore della Regione, foto del 2021), centrato sul tetto:
// il parametro `parameters` con `initialExtent` in gradi (srs 4326) è quello che legge il visualizzatore, provato il
// 02/12/2026. Il riquadro è la sagoma con molto margine (il visualizzatore stringe un po' la vista), mai più stretto
// di circa 120 x 110 metri
function urlTetto(e) {
    const punti = e.sagoma?.length ? e.sagoma : [e.centro];
    const lat = punti.map(p => p[0]);
    const lon = punti.map(p => p[1]);
    const [cLat, cLon] = [(Math.min(...lat) + Math.max(...lat)) / 2, (Math.min(...lon) + Math.max(...lon)) / 2];
    const mLat = Math.max((Math.max(...lat) - Math.min(...lat)) * 0.8 + 0.0002, 0.0005);
    const mLon = Math.max((Math.max(...lon) - Math.min(...lon)) * 0.8 + 0.0003, 0.0008);
    const r = x => Math.round(x * 1e6) / 1e6;
    const parametri = { initialExtent: { xmin: r(cLon - mLon), xmax: r(cLon + mLon), ymin: r(cLat - mLat), ymax: r(cLat + mLat), srs: 4326 } };
    return `https://www.cartografia.servizirl.it/viewer40/map/2D?config=config_HP_orto2021.json&parameters=${encodeURIComponent(JSON.stringify(parametri))}`;
}

// Gruppo di pulsanti come il filtro «Chi organizza» degli Eventi (stesse classi dei filtri di Sicurezza)
function gruppoFiltro(nome, titolo, voci, scelto, cambia) {
    const gruppo = crea('div', 'map-filter news-filter');
    const etichetta = crea('span', 'map-source-label', titolo);
    etichetta.id = `fv-${nome}-etichetta`;
    const scelte = crea('div', 'news-filter-options');
    scelte.setAttribute('role', 'radiogroup');
    scelte.setAttribute('aria-labelledby', etichetta.id);
    for (const [valore, testo] of voci) {
        const label = crea('label');
        const input = crea('input');
        input.type = 'radio';
        input.name = `fv-${nome}`;
        input.value = valore;
        input.checked = valore === scelto;
        input.addEventListener('change', () => cambia(valore));
        const span = crea('span');
        if (valore === 'presente') span.insertAdjacentHTML('afterbegin', ICONA_IMPIANTO);
        span.append(crea('span', 'news-filter-text', testo));
        label.append(input, span);
        scelte.append(label);
    }
    gruppo.append(etichetta, scelte);
    const imposta = v => { for (const i of scelte.querySelectorAll('input')) i.checked = i.value === v; };
    return { gruppo, imposta };
}

function descriviImpianto(e) {
    const chi = String(e.fonte_impianto).split('+').map(f => FONTI_IMPIANTO[f] ?? f).join(', e ');
    const dal = /^\d{4}-\d{2}-\d{2}$/.test(e.impianto_dal ?? '') ? giorno(e.impianto_dal) : e.impianto_dal;
    // impianto_dal è la data del certificato più vecchio che lo dichiara: l'impianto c'è almeno da quel giorno
    const altro = [e.impianto_kw ? `potenza dichiarata ${decimale.format(e.impianto_kw)} kW` : '',
        dal ? `c'è almeno dal ${dal}, data del certificato` : ''].filter(Boolean).join('; ');
    return `Presente: ${chi}${altro ? ` (${altro})` : ''}.`;
}

function cifra(valore, etichetta) {
    const box = crea('div', 'population-figure');
    box.append(crea('p', 'population-figure-value', valore), crea('p', 'population-figure-label', etichetta));
    return box;
}

// famiglieBusto: data/popolazione.json, campo famiglie (ISTAT), oppure null se il file non si legge
function avvia(mappa, dati, famiglieBusto) {
    const edifici = dati.edifici.filter(e => Array.isArray(e.centro) && e.centro.length === 2)
        .map(e => ({ ...e, imp: impianto(e) }));
    const contenitore = document.getElementById('fv-mappa');
    const parametri = new URLSearchParams(location.search);

    const proprietari = [...new Set(edifici.map(e => e.proprietario))];
    const ordineProp = ['Comune', 'ALER', 'ASST', 'Provincia', 'Agesp'];
    proprietari.sort((a, b) => ((ordineProp.indexOf(a) + 1 || 99) - (ordineProp.indexOf(b) + 1 || 99)) || a.localeCompare(b, 'it'));
    const funzioni = [...new Set(edifici.map(e => e.funzione))]
        .sort((a, b) => (a === 'Altro') - (b === 'Altro') || a.localeCompare(b, 'it'));
    const vociProp = [['', 'Tutti'], ...proprietari.map(p => [slug(p), p])];
    const vociFunz = [['', 'Tutte'], ...funzioni.map(f => [slug(f), f])];
    const valido = (voci, v) => (voci.some(([k]) => k === v) ? v : '');
    const stato = {
        prop: valido(vociProp, parametri.get('prop') ?? ''),
        funz: valido(vociFunz, parametri.get('funz') ?? ''),
        imp: valido(IMPIANTO, parametri.get('imp') ?? ''),
    };
    let scelto = null;

    // Totali, che seguono i filtri
    const titoloCifre = crea('p', 'fv-cifre-titolo');
    titoloCifre.setAttribute('aria-live', 'polite');
    const cifre = crea('div', 'population-figures fv-cifre');
    const notaCifre = crea('p', 'safety-muted fv-cifre-nota');

    const filtri = crea('div', 'fv-filtri');
    const fProp = gruppoFiltro('prop', 'Proprietario', vociProp, stato.prop, v => { stato.prop = v; disegna(); });
    const fFunz = gruppoFiltro('funz', 'Funzione', vociFunz, stato.funz, v => { stato.funz = v; disegna(); });
    const fImp = gruppoFiltro('imp', 'Impianto', IMPIANTO, stato.imp, v => { stato.imp = v; disegna(); });
    filtri.append(fProp.gruppo, fFunz.gruppo, fImp.gruppo);

    // Legenda: classi di potenza (colore e numero scritto) e il segno dell'impianto (forma, non colore)
    const limiti = soglie(edifici.map(e => e.potenza_kwp));
    const tinte = SCALA.slice(SCALA.length - limiti.length - 1);
    const classe = v => limiti.filter(s => v >= s).length;
    const legenda = crea('ul', 'chart-legend fv-legenda');
    legenda.append(crea('li', 'safety-muted', 'Potenza installabile:'));
    const fmt = s => numero.format(s);
    tinte.forEach((tinta, i) => {
        const voce = crea('li');
        const campione = crea('span', 'chart-swatch fv-campione');
        campione.style.background = tinta;
        const testo = !limiti.length ? 'tutti i tetti'
            : i === 0 ? `meno di ${fmt(limiti[0])} kWp`
            : i === limiti.length ? `${fmt(limiti[i - 1])} kWp o più`
            : `da ${fmt(limiti[i - 1])} a ${fmt(limiti[i])} kWp`;
        voce.append(campione, testo);
        legenda.append(voce);
    });
    const voceImpianto = crea('li', 'fv-legenda-impianto');
    voceImpianto.insertAdjacentHTML('afterbegin', ICONA_IMPIANTO);
    voceImpianto.append('Impianto presente (OpenStreetMap o certificato energetico)');
    legenda.append(voceImpianto);
    const notaMappa = crea('p', 'safety-muted fv-nota-mappa',
        'Da lontano ogni edificio è un punto; ingrandendo compaiono le sagome dei tetti. Tocca un edificio per la sua scheda.');

    const div = crea('div', 'overview-map fv-mappa');
    div.setAttribute('role', 'region');
    div.setAttribute('aria-label', 'Mappa dei tetti degli edifici pubblici; gli stessi dati sono nella tabella sotto');
    const scheda = crea('section', 'news-detail fv-scheda');
    scheda.setAttribute('aria-live', 'polite');
    const vuoto = crea('div', 'fv-vuoto');
    vuoto.hidden = true;
    contenitore.replaceChildren(titoloCifre, cifre, notaCifre, filtri, vuoto, legenda, div, notaMappa, scheda);

    const map = creaMappa(div, mappa, { griglia: false, tenue: true });
    map.attributionControl.addAttribution('Stime: PVGIS');
    const renderer = L.canvas({ padding: 0.5, tolerance: 8 });
    const sagome = L.layerGroup().addTo(map);
    const puntini = L.layerGroup().addTo(map);
    const segni = L.layerGroup().addTo(map);
    const evidenza = L.layerGroup().addTo(map);
    const aggiornaZoom = () => {
        if (map.getZoom() >= ZOOM_SAGOME) puntini.remove(); else puntini.addTo(map);
        evidenzia();
    };
    map.on('zoomend', aggiornaZoom);

    const tabella = document.getElementById('fv-tabella');
    const ordine = { k: 'potenza_kwp', dir: -1 };
    let tutte = false;

    function filtrati() {
        return edifici.filter(e => (!stato.prop || slug(e.proprietario) === stato.prop)
            && (!stato.funz || slug(e.funzione) === stato.funz)
            && (!stato.imp || e.imp === stato.imp));
    }

    function disegna() {
        const scelti = filtrati();
        if (scelto && !scelti.includes(scelto)) scelto = null;
        totali(scelti);
        disegnaMappa(scelti);
        disegnaTabella(scelti);
        disegnaScheda();
        vuoto.hidden = scelti.length > 0;
        const p = new URLSearchParams();
        for (const k of ['prop', 'funz', 'imp']) if (stato[k]) p.set(k, stato[k]);
        history.replaceState(null, '', `${location.pathname}${p.size ? `?${p}` : ''}${location.hash}`);
    }

    function totali(scelti) {
        const nomi = [
            stato.prop && proprietari.find(p => slug(p) === stato.prop),
            stato.funz && funzioni.find(f => slug(f) === stato.funz),
            stato.imp && (stato.imp === 'presente' ? 'impianto presente' : 'impianto: non sappiamo'),
        ].filter(Boolean);
        titoloCifre.textContent = nomi.length ? `Con i filtri scelti (${nomi.join(', ')}):` : 'Tutti gli edifici pubblici della mappa:';
        const potenza = scelti.reduce((s, e) => s + e.potenza_kwp, 0);
        const energia = scelti.reduce((s, e) => s + e.produzione_kwh_anno, 0);
        const famiglie = Math.round(energia / KWH_FAMIGLIA / 10) * 10;
        // Quota delle famiglie di Busto (richiesta dell'utente del 03/12/2026), sul numero non arrotondato
        const quota = famiglieBusto?.valore && famiglie ? energia / KWH_FAMIGLIA / famiglieBusto.valore : 0;
        cifre.replaceChildren(
            cifra(numero.format(scelti.length), scelti.length === 1 ? 'edificio' : 'edifici'),
            cifra(kwp(potenza), 'di pannelli che ci starebbero'),
            cifra(mwh(energia), 'di energia in un anno'),
            cifra(famiglie ? `circa ${numero.format(famiglie)}` : energia ? 'meno di 10' : '0',
                quota ? `famiglie consumano altrettanto in un anno (${quotaPercento(quota)} di quelle di Busto)` : 'famiglie consumano altrettanto in un anno'),
        );
        const conImpianto = scelti.filter(e => e.imp === 'presente').length;
        notaCifre.textContent = `Una famiglia consuma circa ${numero.format(KWH_FAMIGLIA)} kWh in un anno` +
            (famiglieBusto?.valore ? `; a Busto le famiglie sono ${numero.format(famiglieBusto.valore)} (ISTAT, 31 dicembre ${famiglieBusto.anno}). ` : '. ') +
            (conImpianto
                ? `${conImpianto === 1 ? '1 di questi edifici ha' : `${numero.format(conImpianto)} di questi edifici hanno`} già un impianto, secondo OpenStreetMap o un certificato energetico.`
                : 'Per nessuno di questi edifici OpenStreetMap o un certificato energetico segnano un impianto.');
    }

    function disegnaMappa(scelti) {
        sagome.clearLayers();
        puntini.clearLayers();
        segni.clearLayers();
        // Prima i tetti più piccoli, così i più grandi restano sopra
        for (const e of [...scelti].sort((a, b) => a.potenza_kwp - b.potenza_kwp)) {
            const tinta = tinte[classe(e.potenza_kwp)];
            const testo = `${e.nome}: ${kwp(e.potenza_kwp)}`;
            const apri = () => seleziona(e, false);
            if (e.sagoma?.length > 2) {
                const poligono = L.polygon(e.sagoma, { renderer, color: BORDO, weight: 1, fillColor: tinta, fillOpacity: 1 });
                poligono.bindTooltip(testo, { sticky: true });
                poligono.on('click', apri);
                sagome.addLayer(poligono);
            }
            const punto = L.circleMarker(e.centro, { renderer, radius: 7, color: BORDO, weight: 1.5, fillColor: tinta, fillOpacity: 1 });
            punto.bindTooltip(testo, { sticky: true });
            punto.on('click', apri);
            puntini.addLayer(punto);
            if (e.imp === 'presente') {
                const segno = L.marker(e.centro, {
                    icon: L.divIcon({ className: 'fv-segno', html: ICONA_IMPIANTO, iconSize: [20, 20], iconAnchor: [-2, 22] }),
                    keyboard: false, title: `${e.nome}: impianto presente`,
                });
                segno.on('click', apri);
                segni.addLayer(segno);
            }
        }
        aggiornaZoom();
    }

    function evidenzia() {
        evidenza.clearLayers();
        if (!scelto) return;
        const conSagoma = scelto.sagoma?.length > 2;
        if (conSagoma) {
            evidenza.addLayer(L.polygon(scelto.sagoma, { renderer, color: SCELTO, weight: 4, fill: false, interactive: false }));
        }
        // Da lontano la sagoma è troppo piccola: un anello attorno al punto
        if (!conSagoma || map.getZoom() < ZOOM_SAGOME) {
            evidenza.addLayer(L.circleMarker(scelto.centro, { renderer, radius: 13, color: SCELTO, weight: 3, fill: false, interactive: false }));
        }
    }

    function seleziona(e, daTabella) {
        scelto = e;
        evidenzia();
        disegnaScheda();
        for (const riga of tabella.querySelectorAll('tbody tr')) riga.classList.toggle('fv-riga-scelta', riga.dataset.id === e.id);
        if (daTabella) {
            const confini = e.sagoma?.length > 2 ? L.latLngBounds(e.sagoma) : L.latLngBounds([e.centro, e.centro]);
            // 16,5: si vedono la sagoma e le vie principali; da 17 compaiono i nomi di tutte le vie e coprono il tetto
            map.fitBounds(confini, { maxZoom: 16.5, padding: [60, 60], animate: !menoMovimento() });
            legenda.scrollIntoView({ block: 'start', behavior: menoMovimento() ? 'auto' : 'smooth' });
            scheda.querySelector('h3')?.focus({ preventScroll: true });
        } else {
            scheda.scrollIntoView({ block: 'nearest', behavior: menoMovimento() ? 'auto' : 'smooth' });
        }
    }

    function disegnaScheda() {
        evidenzia();
        if (!scelto) {
            scheda.replaceChildren(crea('p', 'safety-muted', 'Tocca un edificio sulla mappa o un nome nella tabella per la sua scheda.'));
            return;
        }
        const e = scelto;
        const titolo = crea('h3', '', e.nome);
        titolo.tabIndex = -1;
        const righe = [
            ['Indirizzo', e.indirizzo || 'Non lo sappiamo'],
            ['Proprietario', `${e.proprietario} (secondo ${FONTI_PROPRIETA[e.fonte_proprieta] ?? e.fonte_proprieta})`],
            ['Funzione', e.funzione],
            ['Tetto', `${TETTI[e.tetto] ?? e.tetto}${e.tetto === 'non noto' && CALCOLI[e.calcolo] ? ` (${CALCOLI[e.calcolo]})` : ''}`],
            ['Superficie del tetto', `${numero.format(e.superficie_m2)} m²`],
            ['Superficie utile', `${numero.format(e.superficie_utile_m2)} m²`],
            ['Potenza installabile', kwp(e.potenza_kwp)],
            ['Energia in un anno', `${numero.format(e.produzione_kwh_anno)} kWh, quanto consumano circa ${numero.format(Math.max(1, Math.round(e.produzione_kwh_anno / KWH_FAMIGLIA)))} famiglie`],
            ['Impianto', e.imp === 'presente' ? descriviImpianto(e) : 'Non sappiamo'],
            ['Affidabilità della stima', `${AFFIDABILITA[e.affidabilita] ?? e.affidabilita}${e.motivi?.length ? `: ${e.motivi.join('; ')}` : ''}`],
        ];
        const elenco = crea('dl', 'fv-dati');
        for (const [k, v] of righe) elenco.append(crea('dt', '', k), crea('dd', '', v));
        const tetto = linkEsterno(urlTetto(e), 'Guarda il tetto dall\'alto',
            `Guarda il tetto di ${e.nome} dall'alto: foto aerea del Geoportale della Lombardia, si apre in un'altra scheda`);
        tetto.className = 'cta-button fv-tetto';
        scheda.replaceChildren(titolo, elenco, tetto);
    }

    const COLONNE = [
        { k: 'nome', t: 'Edificio', ord: (a, b) => a.nome.localeCompare(b.nome, 'it', { numeric: true }), dir: 1 },
        { k: 'proprietario', t: 'Proprietario', ord: (a, b) => a.proprietario.localeCompare(b.proprietario, 'it'), dir: 1 },
        { k: 'funzione', t: 'Funzione', ord: (a, b) => a.funzione.localeCompare(b.funzione, 'it'), dir: 1 },
        { k: 'superficie_utile_m2', t: 'Superficie utile (m²)', num: true },
        { k: 'potenza_kwp', t: 'Potenza (kWp)', num: true },
        { k: 'produzione_kwh_anno', t: 'Energia in un anno (kWh)', num: true },
        { k: 'imp', t: 'Impianto', ord: (a, b) => (a.imp === 'presente' ? 0 : 1) - (b.imp === 'presente' ? 0 : 1), dir: 1 },
        { k: 'affidabilita', t: 'Affidabilità', ord: (a, b) => ['alta', 'media', 'bassa'].indexOf(a.affidabilita) - ['alta', 'media', 'bassa'].indexOf(b.affidabilita), dir: 1 },
    ];
    const confronta = (c, dir) => (a, b) => dir * (c.num ? a[c.k] - b[c.k] : c.ord(a, b)) || b.potenza_kwp - a.potenza_kwp;

    function ordina(k) {
        const c = COLONNE.find(x => x.k === k);
        ordine.dir = ordine.k === k ? -ordine.dir : (c.num ? -1 : c.dir);
        ordine.k = k;
        disegnaTabella(filtrati());
    }

    // Sul telefono la tabella diventa una scheda per riga e le intestazioni non si vedono: si ordina da qui
    const perOrdinare = crea('div', 'fv-ordina');
    const etichettaOrdina = crea('label', '', 'Ordina per ');
    const select = crea('select');
    select.id = 'fv-ordina';
    etichettaOrdina.htmlFor = select.id;
    for (const [valore, testo] of [['potenza_kwp', 'potenza, dalla più alta'], ['produzione_kwh_anno', 'energia, dalla più alta'],
        ['superficie_utile_m2', 'superficie utile, dalla più grande'], ['nome', 'nome, dalla A alla Z'],
        ['affidabilita', 'affidabilità, dalla più alta']]) {
        const o = crea('option', '', testo);
        o.value = valore;
        select.append(o);
    }
    select.addEventListener('change', () => {
        const c = COLONNE.find(x => x.k === select.value);
        ordine.k = c.k;
        ordine.dir = c.num ? -1 : c.dir;
        disegnaTabella(filtrati());
    });
    perOrdinare.append(etichettaOrdina, select);

    function disegnaTabella(scelti) {
        const c = COLONNE.find(x => x.k === ordine.k);
        const righe = [...scelti].sort(confronta(c, ordine.dir));
        if (COLONNE.some(x => x.k === ordine.k && [...select.options].some(o => o.value === x.k))) select.value = ordine.k;
        const t = crea('table', 'fv-table');
        t.createCaption().textContent = `Edifici pubblici e stima per il loro tetto: ${numero.format(scelti.length)} ${scelti.length === 1 ? 'edificio' : 'edifici'}`;
        const testa = t.createTHead().insertRow();
        for (const col of COLONNE) {
            const th = crea('th', `sortable-header${col.num ? ' num' : ''}`);
            th.scope = 'col';
            if (col.k === ordine.k) {
                th.classList.add(ordine.dir > 0 ? 'sort-asc' : 'sort-desc');
                th.setAttribute('aria-sort', ordine.dir > 0 ? 'ascending' : 'descending');
            }
            const b = crea('button', 'sort-button', col.t);
            b.type = 'button';
            b.append(crea('span', 'sort-arrow'));
            b.addEventListener('click', () => ordina(col.k));
            th.append(b);
            testa.append(th);
        }
        const corpo = t.createTBody();
        const visibili = tutte ? righe : righe.slice(0, PRIME_RIGHE);
        for (const e of visibili) {
            const tr = corpo.insertRow();
            tr.dataset.id = e.id;
            if (e === scelto) tr.classList.add('fv-riga-scelta');
            const th = crea('th');
            th.scope = 'row';
            const nome = crea('button', 'link-button fv-nome', e.nome);
            nome.type = 'button';
            nome.addEventListener('click', () => seleziona(e, true));
            th.append(nome);
            if (e.indirizzo) th.append(crea('span', 'fv-indirizzo', e.indirizzo));
            tr.append(th);
            const celle = [
                ['Proprietario', e.proprietario], ['Funzione', e.funzione],
                ['Superficie utile', `${numero.format(e.superficie_utile_m2)}`, 'm²'],
                ['Potenza', (e.potenza_kwp >= 100 ? numero : decimale).format(e.potenza_kwp), 'kWp'],
                ['Energia in un anno', numero.format(e.produzione_kwh_anno), 'kWh'],
            ];
            for (const [etichetta, valore, unita] of celle) {
                const td = tr.insertCell();
                td.dataset.etichetta = etichetta;
                if (unita) {
                    td.className = 'num';
                    const v = crea('span', '', valore);
                    v.append(crea('span', 'fv-unita', ` ${unita}`));
                    td.append(v);
                } else td.textContent = valore;
            }
            const tdImp = tr.insertCell();
            tdImp.dataset.etichetta = 'Impianto';
            if (e.imp === 'presente') {
                const s = crea('span', 'fv-impianto');
                s.insertAdjacentHTML('afterbegin', ICONA_IMPIANTO);
                s.append('Presente');
                tdImp.append(s);
            } else tdImp.textContent = 'Non sappiamo';
            const tdAff = tr.insertCell();
            tdAff.dataset.etichetta = 'Affidabilità';
            tdAff.textContent = AFFIDABILITA[e.affidabilita] ?? e.affidabilita;
            // Tutta la riga apre l'edificio, non solo il nome (che resta il pulsante per la tastiera)
            tr.addEventListener('click', ev => { if (!ev.target.closest('button, a')) seleziona(e, true); });
        }
        const blocco = [];
        if (scelti.length) {
            const contenitoreTabella = crea('div', 'table-responsive-wrapper fv-wrapper');
            contenitoreTabella.append(t);
            blocco.push(perOrdinare, contenitoreTabella);
        } else {
            blocco.push(crea('p', 'safety-muted', 'Nessun edificio con questi filtri: cambiali sopra la mappa.'));
        }
        if (!tutte && righe.length > PRIME_RIGHE) {
            const altri = crea('button', 'link-button fv-altri', `Mostra tutti i ${numero.format(righe.length)} edifici`);
            altri.type = 'button';
            altri.addEventListener('click', () => {
                tutte = true;
                disegnaTabella(filtrati());
                tabella.querySelectorAll('tbody tr')[PRIME_RIGHE]?.querySelector('button')?.focus();
            });
            blocco.push(altri);
        }
        tabella.replaceChildren(...blocco);
    }

    // Nessun edificio con i filtri: si dice e si offre la via d'uscita
    const togli = crea('button', 'cta-button', 'Togli i filtri');
    togli.type = 'button';
    togli.addEventListener('click', () => {
        stato.prop = stato.funz = stato.imp = '';
        fProp.imposta('');
        fFunz.imposta('');
        fImp.imposta('');
        disegna();
    });
    vuoto.append(crea('p', '', 'Nessun edificio con questi filtri.'), togli);

    disegna();
    document.getElementById('fv-elenco').hidden = false;
}

// «Come lo calcoliamo»: fonti, ipotesi e immobili non trovati, dal file
function metodo(dati) {
    const { fonti = {}, ipotesi: ip = {}, non_abbinati: na } = dati;
    const im = fonti.immobili;
    if (im) {
        const li = document.getElementById('fv-fonte-immobili');
        li.replaceChildren(im.url ? linkEsterno(im.url, im.nome || 'Elenco degli immobili del Comune') : (im.nome || 'Elenco degli immobili del Comune'),
            `${im.data ? ` al ${giorno(im.data)}` : ''} (licenza CC-BY 4.0): dice quali edifici sono del Comune.`);
    }
    if (fonti.osm?.letto) document.getElementById('fv-fonte-osm').append(` Letto il ${giorno(fonti.osm.letto)}.`);
    if (fonti.pvgis?.versione) document.getElementById('fv-fonte-pvgis').append(` Versione: ${fonti.pvgis.versione}.`);
    const ce = fonti.cened;
    if (ce) {
        const li = document.getElementById('fv-fonte-cened');
        li.replaceChildren(ce.url ? linkEsterno(ce.url, ce.nome || 'Certificati energetici CENED') : (ce.nome || 'Certificati energetici CENED'),
            `${ce.licenza ? ` (licenza ${ce.licenza})` : ''}: i certificati che dichiarano un impianto fotovoltaico` +
            `${ce.certificati_dal ? `, fatti dal ${giorno(ce.certificati_dal)} in poi` : ''}.${ce.letto ? ` Letti il ${giorno(ce.letto)}.` : ''}`);
        li.hidden = false;
    }

    const voci = [];
    if (ip.margine_m != null && ip.coeff_piano != null && ip.coeff_falde != null) {
        voci.push(`Del tetto togliamo una fascia di ${decimale.format(ip.margine_m)} m lungo il bordo. Di quello che resta ` +
            `contiamo il ${percento(ip.coeff_piano)} sui tetti piani e il ${percento(ip.coeff_falde)} su quelli a falde: è la superficie utile.`);
    }
    if (ip.coeff_prudente != null) {
        voci.push(`Quando non sappiamo la forma del tetto, scuole, impianti sportivi e capannoni li contiamo come tetti piani. ` +
            `Per gli altri edifici usiamo un calcolo prudente: il ${percento(ip.coeff_prudente)} della superficie, la potenza ` +
            `al metro quadrato dei tetti piani e la resa dei tetti a falde.`);
    }
    if (ip.min_utile_m2) voci.push(`I tetti con meno di ${numero.format(ip.min_utile_m2)} m² utili non ci sono.`);
    if (ip.kwp_m2_piano != null && ip.kwp_m2_falde != null) {
        voci.push(`Su ogni metro quadrato utile contiamo ${due.format(ip.kwp_m2_piano)} kWp di pannelli sui tetti piani ` +
            `e ${due.format(ip.kwp_m2_falde)} kWp su quelli a falde.`);
    }
    const pv = fonti.pvgis;
    if (pv?.resa_piano_kwh_kwp && pv?.resa_falde_kwh_kwp) {
        voci.push(`Ogni kWp dà in un anno ${numero.format(pv.resa_piano_kwh_kwp)} kWh sui tetti piani e ` +
            `${numero.format(pv.resa_falde_kwh_kwp)} kWh su quelli a falde: sono le rese che PVGIS calcola per Busto Arsizio` +
            (pv.inclinazione_piano_gradi != null && pv.inclinazione_falde_gradi != null
                ? `, con i pannelli inclinati di ${numero.format(pv.inclinazione_piano_gradi)}° sui tetti piani e di ` +
                  `${numero.format(pv.inclinazione_falde_gradi)}° su quelli a falde.` : '.'));
    }
    if (voci.length) {
        const ul = document.getElementById('fv-ipotesi');
        ul.replaceChildren(...voci.map(v => crea('li', '', v)),
            crea('li', '', `Per le famiglie contiamo ${numero.format(KWH_FAMIGLIA)} kWh all'anno per famiglia.`),
            crea('li', '', 'kWp vuol dire chilowatt di picco: la potenza dei pannelli in pieno sole. 1 MWh sono 1.000 kWh.'));
    }

    const box = document.getElementById('fv-non-abbinati');
    if (na && na.numero != null) {
        box.append(crea('h3', '', 'Immobili del Comune che non abbiamo trovato'));
        box.append(crea('p', '', na.numero
            ? `${numero.format(na.numero)} ${na.numero === 1 ? 'immobile dell\'elenco del Comune non l\'abbiamo trovato' : 'immobili dell\'elenco del Comune non li abbiamo trovati'} fra le sagome di OpenStreetMap: in questa pagina mancano.`
            : 'Tutti gli immobili dell\'elenco del Comune li abbiamo trovati fra le sagome di OpenStreetMap.'));
        if (na.elenco?.length) {
            const dettagli = crea('details', 'fv-non-abbinati');
            dettagli.append(crea('summary', '', `Quali sono (${numero.format(na.elenco.length)})`));
            const ul = crea('ul', 'facts');
            for (const x of na.elenco) {
                ul.append(crea('li', '', `${[x.nome, x.indirizzo].filter(Boolean).join(', ')}${x.motivo ? `: ${x.motivo}` : ''}`));
            }
            dettagli.append(ul);
            box.append(dettagli);
        }
    }
    if (dati.generato) {
        document.getElementById('fv-aggiornato').textContent =
            `Stime calcolate il ${giorno(dati.generato)}. Per ora ci sono solo gli edifici pubblici.`;
    }
}

const leggi = url => fetch(url, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`); return r.json(); });

Promise.all([caricaMappa(), leggi('data/fotovoltaico.json'),
    leggi('data/popolazione.json').then(p => p.famiglie ?? null).catch(() => null)])
    .then(([mappa, dati, famiglieBusto]) => {
        metodo(dati);
        avvia(mappa, dati, famiglieBusto);
    })
    .catch(err => {
        console.error(err);
        document.getElementById('fv-stato').textContent = 'Non riesco a caricare i dati dei tetti. Riprova tra qualche minuto.';
    });
