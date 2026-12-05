// Mappa di Busto Arsizio disegnata da data/mappa.json (scripts/build_mappa.py), senza tessere da server esterni:
// nessuno riceve la zona che chi segnala sta guardando. Leaflet è caricato come script classico (vendor/leaflet).
const L = window.L;
// Chi chiede meno movimento al sistema: la mappa cambia vista senza animazioni
export const menoMovimento = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

let datiMappa;
export function caricaMappa() {
    datiMappa ??= fetch('data/mappa.json').then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
    });
    return datiMappa;
}

// Le coordinate sono interi relativi all'origine della griglia: [lat, lon, lat, lon, ...]
export function punti(g, flat) {
    const out = [];
    for (let i = 0; i < flat.length; i += 2) out.push([g.lat0 + flat[i] / g.scala, g.lon0 + flat[i + 1] / g.scala]);
    return out;
}

const idCella = (row, col) => `r${String(row).padStart(2, '0')}c${String(col).padStart(2, '0')}`;
const rigaColonna = id => [Number(id.slice(1, 3)), Number(id.slice(4, 6))];

export function confiniCella(g, id) {
    const [row, col] = rigaColonna(id);
    return [[g.lat0 + row * g.dlat, g.lon0 + col * g.dlon], [g.lat0 + (row + 1) * g.dlat, g.lon0 + (col + 1) * g.dlon]];
}

export function centroCella(g, id) {
    const [row, col] = rigaColonna(id);
    return [g.lat0 + (row + 0.5) * g.dlat, g.lon0 + (col + 0.5) * g.dlon];
}

export function cellaDi(g, latlng) {
    const row = Math.floor((latlng.lat - g.lat0) / g.dlat);
    const col = Math.floor((latlng.lng - g.lon0) / g.dlon);
    return row >= 0 && row < g.righe && col >= 0 && col < g.colonne ? idCella(row, col) : null;
}

// Un quadrato a parole: le vie più lunghe al suo interno, o quelle dei quadrati vicini se non ne ha
export function descriviCella(data, id, escludi) {
    const nomi = (data.celle[id] || []).filter(n => n !== escludi).slice(0, 2);
    if (nomi.length) return nomi.join(' e ');
    const [row, col] = rigaColonna(id);
    const vicine = new Set();
    for (const [dr, dc] of [[0, 1], [0, -1], [1, 0], [-1, 0], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        for (const n of data.celle[idCella(row + dr, col + dc)] || []) if (n !== escludi) vicine.add(n);
    }
    const lista = [...vicine].slice(0, 2);
    return lista.length ? `vicino a ${lista.join(' e ')}` : 'zona senza vie';
}

const STILE_VIE = [
    { color: '#a9a8a3', weight: 4 },
    { color: '#bebdb8', weight: 3 },
    { color: '#d2d1cc', weight: 2 },
    { color: '#d2d1cc', weight: 1.5, dashArray: '3 4' },
];
// Fondo più chiaro, per la panoramica: in primo piano ci sono i quadrati colorati
const STILE_VIE_TENUE = [
    { color: '#cfcec9', weight: 3 },
    { color: '#dbdad5', weight: 2 },
    { color: '#e5e4df', weight: 1.2 },
    { color: '#e5e4df', weight: 1, dashArray: '3 4' },
];

function etichetta(latlng, testo, classe, pane = 'markerPane') {
    const span = document.createElement('span');
    span.textContent = testo;
    return L.marker(latlng, {
        icon: L.divIcon({ className: `map-label ${classe}`, html: span, iconSize: null }),
        interactive: false, keyboard: false, pane,
    });
}

// Quartieri (data/quartieri.json). Confini e nomi dei 9 quartieri dal PGT del Comune (scripts/confini_quartieri.py,
// decisione dell'utente del 04/12/2026); i nomi che il PGT non ha (Frati, San Giuseppe, Redentore, le cascine) da
// OpenStreetMap, come località minori. Stanno sopra il fondo ma sotto le linee e i quadrati, così non coprono i dati; i
// nomi spariscono da vicino, dove servono quelli delle vie. Con `zone` (pagina Popolazione, decisione dell'utente del
// 05/12/2026) i nomi sono quelli dati, tutti da subito: i quartieri del PGT al loro punto, le altre zone al punto di
// OpenStreetMap; «Centro» al punto OSM di San Giovanni, che è il centro storico
const ALIAS_ZONE = { Centro: 'San Giovanni' };
function aggiungiQuartieri(map, g, zone) {
    const pane = map.createPane('quartieri');
    pane.style.zIndex = 350;
    pane.style.pointerEvents = 'none';
    fetch('data/quartieri.json')
        .then(response => (response.ok ? response.json() : null))
        .then(dati => {
            if (!dati) return;
            const confini = dati.confini || [];
            if (confini.length) {
                const renderer = L.canvas({ padding: 0.5, pane: 'quartieri' });
                for (const c of confini) {
                    L.polygon(punti(g, c.g), { renderer, color: '#8c7a5b', weight: 1.5, dashArray: '6 4', fill: false,
                        interactive: false }).addTo(map);
                }
                map.attributionControl.addAttribution(`Quartieri: <a href="${dati.link_confini}" target="_blank" rel="noopener">PGT del Comune</a>`);
            }
            const nomiPgt = new Set(confini.map(c => c.n));
            const etichette = (elenco, classe) => L.layerGroup(elenco.map(q => etichetta(punti(g, q.p)[0], q.n, classe, 'quartieri')));
            if (zone) {
                const punto = nome => (ALIAS_ZONE[nome] ? dati.quartieri.find(q => q.n === ALIAS_ZONE[nome])
                    : confini.find(c => c.n === nome) ?? dati.quartieri.find(q => q.n === nome))?.p;
                const nomi = etichette(zone.map(n => n.replace(/\u2019/g, "'")).filter(punto)
                    .map(n => ({ n, p: punto(n) })), 'map-label-quartiere');
                const aggiornaZone = () => { if (map.getZoom() < 15.5) nomi.addTo(map); else nomi.remove(); };
                map.on('zoomend', aggiornaZone);
                aggiornaZone();
                return;
            }
            // Senza confini (file vecchio) i quartieri sono i punti suburb di OpenStreetMap, come prima
            const quartieri = etichette(confini.length ? confini : dati.quartieri.filter(q => q.tipo === 'suburb'), 'map-label-quartiere');
            // Le località minori solo da più vicino: da lontano si sovrappongono ai quartieri
            const localita = etichette(dati.quartieri.filter(q => (confini.length ? !nomiPgt.has(q.n) : q.tipo !== 'suburb')),
                'map-label-localita');
            const aggiorna = () => {
                const zoom = map.getZoom();
                if (zoom < 15.5) quartieri.addTo(map); else quartieri.remove();
                if (zoom >= 14 && zoom < 15.5) localita.addTo(map); else localita.remove();
            };
            map.on('zoomend', aggiorna);
            aggiorna();
        })
        .catch(() => {});
}

// Punto a metà del tratto più lungo di una via, dove metterne il nome
function metaVia(g, via) {
    const linea = via.g.reduce((a, b) => (b.length > a.length ? b : a));
    const i = Math.floor(linea.length / 4) * 2;
    return [g.lat0 + linea[i] / g.scala, g.lon0 + linea[i + 1] / g.scala];
}

// Tabelle sotto le mappe: le prime righe subito, le altre con un pulsante. Così ogni zona o via della mappa si
// raggiunge anche da tastiera e con il lettore di schermo (WCAG 1.1.1, 2.1.1)
export function altreRighe(contenitore, resto, aggiungiRiga, testo) {
    if (!resto.length) return;
    const pulsante = document.createElement('button');
    pulsante.type = 'button';
    pulsante.className = 'link-button';
    pulsante.textContent = testo;
    pulsante.addEventListener('click', () => {
        const righe = resto.map(aggiungiRiga);
        pulsante.remove();
        righe[0]?.querySelector('button, a')?.focus();
    });
    contenitore.append(pulsante);
}

// solo_confini (decisione dell'utente del 05/12/2026, pagina Popolazione): niente vie, ferrovie, griglia e nomi dei
// luoghi, come la mappa dei quartieri di BustoRinasce: restano il confine del Comune e i quartieri
export function creaMappa(element, data, { griglia = true, tenue = false, zone = null, solo_confini = false } = {}) {
    const g = data.griglia;
    const confine = punti(g, data.confine);
    const limiti = L.latLngBounds(confine);
    const fermo = menoMovimento();
    const map = L.map(element, {
        renderer: L.canvas({ padding: 0.5 }), minZoom: 12, maxZoom: 18, zoomSnap: 0.5,
        maxBounds: limiti.pad(0.3), scrollWheelZoom: false, zoomControl: false,
        zoomAnimation: !fermo, fadeAnimation: !fermo, markerZoomAnimation: !fermo,
    });
    // Pulsanti dello zoom in italiano, come il resto della pagina (WCAG 3.1.2)
    L.control.zoom({ zoomInTitle: 'Ingrandisci', zoomOutTitle: 'Riduci' }).addTo(map);
    // Esc chiude il riquadro aperto passando sopra una zona o una via (WCAG 1.4.13)
    document.addEventListener('keydown', ev => {
        if (ev.key === 'Escape') map.eachLayer(layer => { if (layer.isTooltipOpen?.()) layer.closeTooltip(); });
    });
    // Il fondo (confine, vie, ferrovie, griglia) ha un pane suo, sotto i nomi dei quartieri; i dati restano sopra
    map.createPane('fondo').style.zIndex = 300;
    const renderer = L.canvas({ padding: 0.5, pane: 'fondo' });
    map.attributionControl.setPrefix(false)
        .addAttribution('Dati <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap</a>');
    map.fitBounds(limiti);

    L.polygon(confine, { renderer, color: '#8a8984', weight: 1.5, fillColor: '#fcfcfb', fillOpacity: 1, interactive: false }).addTo(map);
    if (solo_confini) {
        aggiungiQuartieri(map, g, zone);
        return map;
    }
    const stili = tenue ? STILE_VIE_TENUE : STILE_VIE;
    for (let rango = stili.length - 1; rango >= 0; rango--) {
        for (const via of data.vie) {
            if (via.r === rango) L.polyline(via.g.map(l => punti(g, l)), { renderer, ...stili[rango], interactive: false }).addTo(map);
        }
    }
    for (const linea of data.ferrovie) {
        L.polyline(punti(g, linea), { renderer, color: tenue ? '#a9a8a3' : '#6b6a66', weight: 1.5, dashArray: '8 5', interactive: false }).addTo(map);
    }
    if (griglia) {
        for (const id of Object.keys(data.celle)) {
            L.rectangle(confiniCella(g, id), { renderer, color: '#2a78d6', opacity: 0.2, weight: 1, fill: false, interactive: false }).addTo(map);
        }
    }

    // Nomi: luoghi noti da subito, vie principali da vicino, tutte le vie solo molto da vicino
    const nomiLuoghi = L.layerGroup(data.luoghi.map(l => etichetta(punti(g, l.p)[0], l.n, 'map-label-place')));
    const nomiPrincipali = L.layerGroup(data.vie.filter(v => v.r <= 1).map(v => etichetta(metaVia(g, v), v.n, 'map-label-street')));
    const nomiAltri = L.layerGroup(data.vie.filter(v => v.r > 1).map(v => etichetta(metaVia(g, v), v.n, 'map-label-street')));
    const aggiornaNomi = () => {
        const zoom = map.getZoom();
        for (const [layer, daZoom] of [[nomiLuoghi, 14], [nomiPrincipali, 15.5], [nomiAltri, 17]]) {
            if (zoom >= daZoom) layer.addTo(map); else layer.remove();
        }
    };
    map.on('zoomend', aggiornaNomi);
    aggiornaNomi();
    aggiungiQuartieri(map, g, zone);
    return map;
}
