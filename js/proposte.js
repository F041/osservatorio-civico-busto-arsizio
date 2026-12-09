// Popolazione · Proposte (proposte.html). Fino al 05/12/2026 era una scheda di Manutenzione con la lista «Problemi che
// tornano»; dal 05/12/2026 (decisioni dell'utente, issue #34) sta in Popolazione e mostra le proposte per quartiere,
// pensate prima di tutto per i comitati. Dati in data/proposte.json (schema in data/schemi/proposte.schema.json): solo
// le proposte accettate a mano. Le regole dei «problemi che tornano» ora servono a chi scrive le proposte, non qui.
// Sotto ogni proposta i suoi perché: ogni voce ha l'id di un fatto (data/notizie.json), di un tema
// (data/manutenzione.json), di un incidente (data/incidenti.json) o di un evento (data/calendario.json), e la pagina
// prende da quei file i link, come fanno Manutenzione e Sicurezza. Se l'id non c'è più (i fatti restano 24 mesi) resta
// il testo della voce. Il quartiere scelto e il tipo stanno nell'indirizzo (#zona=Sant'Anna&tipo=strada), così un
// comitato può mandare il link.
// Secondo giro (decisioni dell'utente del 05/12/2026): due scale. In alto i progetti di quartiere (più vie e più fatti
// insieme), per esteso; sotto i piccoli interventi, in un elenco compatto che si apre. Una proposta può citare un'idea
// già provata altrove (campo idea, catalogo data/idee-altrove.json con il link alla fonte). Sotto «Da sapere» una riga
// dice quali fatti non usiamo e quanti sono per motivo: i numeri vengono da data/proposte.json (campo esclusi).
// Terzo giro: un progetto elenca i suoi interventi («Cosa comprende»); «Cosa cambia per altri» mostra gli effetti
// (campo effetti), ognuno con il dato da cui viene: linee degli autobus (OpenStreetMap), Piano dei servizi, articoli.
import { caricaJson, crea, fonti, integer, nomeGiorno, nomeMese } from './manutenzione-comune.js';
import { formatDate } from './formato.js';

// Segnalazioni dei comitati (decisione dell'utente del 05/12/2026): una issue pubblica su GitHub, già compilata. Il
// titolo non comincia mai con «Revisione …», che è dei giri di revisione
const REPO = 'https://github.com/F041/osservatorio-civico-busto-arsizio';
const AVVISO = 'La segnalazione è pubblica: non scrivere nomi, telefoni, email o indirizzi di casa.';
const segnala = (titolo, corpo) => `${REPO}/issues/new?${new URLSearchParams({ title: titolo, body: `${corpo}

${AVVISO}
` })}`;
function linkSegnala(testo, titolo, corpo) {
    const a = crea('a', 'prp-segnala', testo);
    a.href = segnala(titolo, corpo);
    a.target = '_blank';
    a.rel = 'noopener';
    return a;
}

const TIPI = {
    strada: 'Interventi in strada',
    biblioteca: 'Biblioteca delle cose',
    servizi: 'Servizi e spazi',
    regole: 'Regole',
};
const SPIEGAZIONE_TIPI = {
    strada: 'Piccoli lavori in strada che costano poco',
    biblioteca: 'Oggetti da prestare con la Biblioteca delle cose',
    servizi: 'Servizi e spazi per chi abita nel quartiere',
    regole: 'Regole e limiti: velocità, ZTL, orari',
};
const GENERI = {
    fatto: 'Sicurezza',
    tema: 'Manutenzione',
    incidente: 'Incidente stradale',
    evento: 'Evento',
    servizio: 'Piano dei servizi',
    residenti: 'Residenti',
    profilo: 'Profilo del quartiere',
};
// Fasce di scripts/proposte.py (FASCE), IVA esclusa: lo dice «Da sapere»
const MAX_LINK = 3;  // articoli mostrati per ogni riga del «Perché»
const COSTI ={ basso: 'fino a 5.000 €', medio: 'da 5.000 a 50.000 €', alto: 'oltre 50.000 €' };
const FONTI_EFFETTI = { 'osm-bus': 'linee degli autobus da OpenStreetMap', pgt: 'Piano dei servizi del PGT', articoli: 'articoli' };
// Fatti che non portano mai a una proposta (scripts/proposte.py, ESCLUSI_*): perché, in parole semplici
const ESCLUSI = {
    conoscenti: 'violenza tra persone che si conoscono (gelosia, famiglia, ex partner)',
    politica: 'scritte e danni a sfondo politico',
    indagine: 'spaccio, truffe, furti e rapine in serie, che seguono le indagini',
    alcol_isolato: 'aggressioni legate all\'alcol quando sono le sole nella loro via',
};

const stato = document.getElementById('prp-stato');
const elenco = document.getElementById('prp-elenco');
const sceltaZona = document.getElementById('prp-zona');
const filtri = document.getElementById('prp-filtri');
const contenitoreTipi = document.getElementById('prp-tipi');
const sintesi = document.getElementById('prp-sintesi');
const idea = document.getElementById('prp-idea');
const costruzione = document.getElementById('prp-costruzione');
const testaStampa = document.getElementById('prp-stampa-testa');
const linkStampa = document.getElementById('prp-stampa-link');
const stampa = document.getElementById('prp-stampa');
const rigaEsclusi = document.getElementById('prp-esclusi');

// I nomi dei quartieri hanno l'apostrofo tipografico (Sant’Anna); nell'indirizzo va bene anche quello dritto
const normale = z => z.replace(/'/g, '’');
const proposte = n => `${integer.format(n)} ${n === 1 ? 'proposta' : 'proposte'}`;

// --- I file del sito con i link, letti una volta sola e solo se servono ---------------------------------------------
const FILE = {
    fatto: ['data/notizie.json', d => d.fatti, f => ({ link: f.articoli })],
    tema: ['data/manutenzione.json', d => d.temi, t => t],
    incidente: ['data/incidenti.json', d => d.incidenti, i => i],
    evento: ['data/calendario.json', d => d.eventi, e => e],
};
const cache = new Map();
function indice(genere) {
    if (!FILE[genere]) return Promise.resolve(new Map());
    if (!cache.has(genere)) {
        const [url, voci, forma] = FILE[genere];
        // Un file che manca (per esempio in locale, dove notizie.json non c'è) lascia solo il testo delle voci
        cache.set(genere, caricaJson(url)
            .then(d => new Map(voci(d).map(v => [v.id, forma(v)])))
            .catch(err => { console.warn(err); return new Map(); }));
    }
    return cache.get(genere);
}

// --- Indirizzo ------------------------------------------------------------------------------------------------------
function leggiIndirizzo() {
    const valori = {};
    for (const pezzo of location.hash.slice(1).split('&')) {
        const [k, v = ''] = pezzo.split('=');
        if (!k) continue;
        try { valori[k] = decodeURIComponent(v.replace(/\+/g, ' ')); } catch { /* indirizzo rovinato: si ignora */ }
    }
    return { zona: valori.zona ? normale(valori.zona) : '', tipo: valori.tipo ?? '' };
}
function scriviIndirizzo(zona, tipo) {
    const pezzi = [];
    // L'apostrofo dritto resta leggibile nel link (#zona=Sant'Anna)
    if (zona) pezzi.push(`zona=${encodeURIComponent(zona.replace(/’/g, "'"))}`);
    if (tipo) pezzi.push(`tipo=${tipo}`);
    history.replaceState(null, '', pezzi.length ? `#${pezzi.join('&')}` : location.pathname + location.search);
}

// --- Schede ---------------------------------------------------------------------------------------------------------
function rigaPerche(voce, trovata) {
    const li = crea('li');
    const testo = crea('p');
    testo.append(crea('span', 'prp-genere', `${GENERI[voce.genere] ?? voce.genere}:`), ` ${voce.testo}`);
    li.append(testo);
    if (!trovata) return li;
    if (voce.genere === 'evento') {
        if (!trovata.link) return li;
        const p = crea('p', 'safety-muted');
        let sito = '';
        try { sito = new URL(trovata.link).hostname.replace(/^www\./, ''); } catch { /* link strano: senza il nome del sito */ }
        const a = crea('a', '', `Pagina dell'evento${sito ? ` su ${sito}` : ''}, ${formatDate(trovata.dal)}`);
        a.href = trovata.link;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        p.append(a);
        li.append(p);
    } else if (trovata.link?.length) {
        // Un fatto può avere decine di articoli (uno ne ha 23): qui bastano i primi, il resto è nella sua sezione
        const riga = fonti({ ...trovata, link: trovata.link.slice(0, MAX_LINK) });
        const altri = trovata.link.length - MAX_LINK;
        if (altri > 0) riga.append(` e ${altri === 1 ? 'un altro' : `altri ${integer.format(altri)}`}`);
        li.append(riga);
    }
    return li;
}

function rigaIdea(p, idee) {
    const i = p.idea ? idee.get(p.idea) : null;
    if (!i) return null;
    const riga = crea('p', 'prp-altrove');
    riga.append(crea('strong', '', 'Idea già provata altrove: '));
    const a = crea('a', '', `${i.titolo}, ${i.comune}${i.anno ? ` (${i.anno})` : ''}`);
    a.href = i.link;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    riga.append(a, crea('span', 'safety-muted', ` (fonte: ${i.fonte})`));
    return riga;
}

// Riga di misura sopra il perché (campo misura, scripts/proposte.py): i fatti nelle vie della proposta, per contarli di
// nuovo dopo un intervento. Non è una stima di quanti se ne eviterebbero.
function testoMisura(m) {
    const n = (x, uno, tanti) => `${x} ${x === 1 ? uno : tanti}`;
    return `Nelle vie della proposta: ${n(m.ultimo_anno, 'fatto', 'fatti')} nell'ultimo anno, ${m.totale} da ${nomeMese(m.dal)}, `
        + `quando partono i dati per via (Sicurezza, Manutenzione e incidenti stradali), contati al ${nomeGiorno(m.al)}.`;
}

// Un progetto di quartiere è una scheda intera; un piccolo intervento è una riga che si apre (details)
async function scheda(p, conZona, idee) {
    const progetto = p.scala === 'progetto';
    const art = crea(progetto ? 'article' : 'details', progetto ? 'prp-scheda prp-progetto' : 'prp-scheda prp-piccola');
    art.id = p.id;
    const dove = [conZona ? p.zona : '', p.vie.join(', ')].filter(Boolean).join(' · ');
    if (progetto) {
        art.append(crea('p', 'prp-tipo', TIPI[p.tipo] ?? p.tipo));
        art.append(crea('h3', '', p.titolo));
        if (dove) art.append(crea('p', 'prp-dove', dove));
    } else {
        const testa = crea('summary');
        testa.append(crea('span', 'prp-tipo', TIPI[p.tipo] ?? p.tipo), ' ', crea('span', 'prp-titolo', p.titolo));
        if (dove) testa.append(' ', crea('span', 'prp-dove', dove));
        art.append(testa);
        if (location.hash === `#${p.id}`) art.open = true;
    }
    art.append(crea('p', '', p.testo));
    if (progetto && p.interventi?.length) {
        art.append(crea('p', 'prp-perche-titolo', 'Cosa comprende'));
        const lista = crea('ul', 'prp-perche');
        for (const x of p.interventi) lista.append(crea('li', '', x.cosa));
        art.append(lista);
    }
    const idea = rigaIdea(p, idee);
    if (idea) art.append(idea);
    if (p.effetti?.length) {
        art.append(crea('p', 'prp-perche-titolo', 'Cosa cambia per altri'));
        const lista = crea('ul', 'prp-perche');
        for (const x of p.effetti) {
            const li = crea('li', '', x.testo);
            li.append(crea('span', 'safety-muted', ` (dato: ${FONTI_EFFETTI[x.fonte] ?? x.fonte})`));
            lista.append(li);
        }
        art.append(lista);
    }
    if (p.costo && COSTI[p.costo]) {
        const costo = crea('p', 'prp-costo');
        costo.append(crea('strong', '', 'Costo: '), COSTI[p.costo]);
        if (p.costo_fonte) costo.append(crea('span', 'safety-muted', ` (fonte: ${p.costo_fonte})`));
        art.append(costo);
    }
    if (p.perche.length) {
        art.append(crea('p', 'prp-perche-titolo', 'Perché'));
        if (p.misura) art.append(crea('p', 'safety-muted prp-misura', testoMisura(p.misura)));
        const lista = crea('ul', 'prp-perche');
        const trovate = await Promise.all(p.perche.map(v => (v.id ? indice(v.genere).then(m => m.get(v.id)) : null)));
        p.perche.forEach((v, n) => lista.append(rigaPerche(v, trovate[n])));
        art.append(lista);
    }
    const piede = crea('p', 'safety-muted prp-piede', `Pubblicata il ${nomeGiorno(p.accettata)}. `);
    piede.append(linkSegnala('Segnala un errore', `Proposta ${p.id}: ${p.titolo}`,
        `Proposta «${p.titolo}» (${p.zona}), ${location.origin}${location.pathname}#${p.id}

Cosa non va:`));
    art.append(piede);
    return art;
}

function scriviEsclusi(esclusi) {
    const motivi = Object.keys(ESCLUSI);
    const numeri = esclusi && motivi.some(m => Number.isInteger(esclusi[m]));
    const pezzi = motivi.map(m => (numeri ? `${ESCLUSI[m]}: ${integer.format(esclusi[m] ?? 0)}` : ESCLUSI[m]));
    const totale = numeri ? motivi.reduce((n, m) => n + (esclusi[m] ?? 0), 0) : 0;
    rigaEsclusi.textContent = 'Alcuni fatti della Sicurezza non diventano mai una proposta, perché un intervento nel ' +
        'quartiere non li cambia o perché proporre qualcosa vorrebbe dire prendere posizione: ' + pezzi.join('; ') +
        (numeri ? `. In tutto ${integer.format(totale)} fatti, contati all'ultimo aggiornamento.` : '.');
}

// --- Pagina ---------------------------------------------------------------------------------------------------------
// Il catalogo delle idee: se manca, le proposte restano senza la riga dell'idea
const catalogo = caricaJson('data/idee-altrove.json')
    .then(d => new Map(d.idee.map(i => [i.id, i])))
    .catch(err => { console.warn(err); return new Map(); });

Promise.all([caricaJson('data/proposte.json'), catalogo]).then(([dati, idee]) => {
    scriviEsclusi(dati.esclusi);
    const tutte = dati.proposte;
    if (tutte.length) costruzione.hidden = true;
    const zone = (dati.zone?.length ? dati.zone : [...new Set(tutte.map(p => p.zona))])
        .slice().sort((a, b) => a.localeCompare(b, 'it'));
    const ordineTipi = Object.keys(TIPI);
    const ordinate = tutte.slice().sort((a, b) => (a.scala === 'progetto' ? 0 : 1) - (b.scala === 'progetto' ? 0 : 1)
        || a.zona.localeCompare(b.zona, 'it')
        || ordineTipi.indexOf(a.tipo) - ordineTipi.indexOf(b.tipo)
        || b.accettata.localeCompare(a.accettata) || a.titolo.localeCompare(b.titolo, 'it'));
    const quante = z => tutte.filter(p => p.zona === z).length;

    sceltaZona.querySelector('option').textContent = `Tutti i quartieri (${integer.format(tutte.length)})`;
    for (const z of zone) {
        const o = crea('option', '', `${z} (${integer.format(quante(z))})`);
        o.value = z;
        sceltaZona.append(o);
    }

    function filtroTipi(tipi, nellaZona, scelto) {
        contenitoreTipi.replaceChildren();
        // Il filtro serve solo se ci sono almeno due tipi da separare
        contenitoreTipi.hidden = tipi.length < 2;
        if (tipi.length < 2) return;
        const gruppo = crea('fieldset', 'studio-scelte');
        gruppo.append(crea('legend', '', 'Tipo'));
        for (const t of ['', ...tipi]) {
            const label = crea('label');
            const input = crea('input');
            input.type = 'radio';
            input.name = 'prp-tipo';
            input.value = t;
            input.checked = t === scelto;
            const n = t ? nellaZona.filter(p => p.tipo === t).length : nellaZona.length;
            label.append(input, ` ${t ? TIPI[t] : 'Tutti'} (${integer.format(n)})`);
            if (t) label.title = SPIEGAZIONE_TIPI[t];
            gruppo.append(label);
        }
        gruppo.addEventListener('change', e => {
            scriviIndirizzo(sceltaZona.value, e.target.value);
            disegna();
        });
        contenitoreTipi.append(gruppo);
    }

    let giro = 0;
    async function disegna() {
        const mio = ++giro;
        let { zona, tipo } = leggiIndirizzo();
        if (!zone.includes(zona)) zona = '';
        sceltaZona.value = zona;
        const nellaZona = ordinate.filter(p => !zona || p.zona === zona);
        const tipiPresenti = ordineTipi.filter(t => nellaZona.some(p => p.tipo === t));
        if (!tipiPresenti.includes(tipo)) tipo = '';
        filtroTipi(tipiPresenti, nellaZona, tipo);
        const viste = nellaZona.filter(p => !tipo || p.tipo === tipo);
        // Stampare un quartiere senza proposte non serve
        stampa.hidden = !viste.length;

        testaStampa.textContent = `Proposte per ${zona || 'tutti i quartieri di Busto Arsizio'}` +
            `${tipo ? `: ${TIPI[tipo].toLowerCase()}` : ''}`;
        if (!tutte.length) {
            sintesi.textContent = 'Non c\'è ancora nessuna proposta accettata. Le proposte compaiono qui solo dopo il controllo a mano.';
        } else if (!nellaZona.length) {
            const altre = new Set(tutte.map(p => p.zona)).size;
            sintesi.textContent = `Per ${zona} non c'è ancora nessuna proposta. Ce ne sono ${integer.format(tutte.length)} in ` +
                `${altre === 1 ? 'un altro quartiere' : `altri ${integer.format(altre)} quartieri`}: scegli «Tutti i quartieri».`;
        } else {
            const quartieri = new Set(viste.map(p => p.zona)).size;
            const nProgetti = viste.filter(p => p.scala === 'progetto').length;
            const scale = nProgetti ? ` (${integer.format(nProgetti)} ${nProgetti === 1 ? 'progetto di quartiere' : 'progetti di quartiere'}, ` +
                `${integer.format(viste.length - nProgetti)} ${viste.length - nProgetti === 1 ? 'piccolo intervento' : 'piccoli interventi'})` : '';
            sintesi.textContent = `${zona ? `${zona}: ` : ''}${proposte(viste.length)}${scale}` +
                (tipo ? ` del tipo «${TIPI[tipo]}»` : '') +
                (zona ? '' : ` in ${integer.format(quartieri)} ${quartieri === 1 ? 'quartiere' : 'quartieri'} su ${integer.format(zone.length)}`) + '.';
        }
        // Sul foglio stampato: da dove viene e l'indirizzo per ritrovare la stessa scelta
        linkStampa.textContent = `Osservatorio civico Busto Arsizio, ${location.href}, stampato il ${formatDate(new Date().toISOString())}`;
        document.title = `Proposte${zona ? ` per ${zona}` : ''} - Osservatorio civico Busto Arsizio`;
        const dove = zona || 'Busto Arsizio';
        idea.replaceChildren(linkSegnala(`Proponi un'idea per ${dove}`, `Idea per ${dove}`,
            `Quartiere: ${dove}
Via o luogo:
L'idea:
Perché serve:`));
        const progetti = viste.filter(p => p.scala === 'progetto');
        const piccoli = viste.filter(p => p.scala !== 'progetto');
        const [schedeProgetti, righePiccoli] = await Promise.all([
            Promise.all(progetti.map(p => scheda(p, !zona, idee))),
            Promise.all(piccoli.map(p => scheda(p, !zona, idee))),
        ]);
        if (mio !== giro) return;
        const blocchi = [];
        if (progetti.length) {
            blocchi.push(crea('h3', 'prp-scala', 'Progetti di quartiere'),
                crea('p', 'safety-muted prp-scala-nota', 'Idee che tengono insieme più vie e più fatti.'), ...schedeProgetti);
        }
        if (piccoli.length) {
            if (progetti.length) blocchi.push(crea('h3', 'prp-scala', 'Piccoli interventi'));
            const lista = crea('div', 'prp-piccole');
            lista.append(...righePiccoli);
            blocchi.push(lista);
        }
        elenco.replaceChildren(...blocchi);
    }

    sceltaZona.addEventListener('change', () => {
        scriviIndirizzo(sceltaZona.value, '');
        disegna();
    });
    window.addEventListener('hashchange', disegna);
    stampa.addEventListener('click', () => window.print());
    // Sul foglio stampato i piccoli interventi si leggono per intero
    window.addEventListener('beforeprint', () => {
        for (const d of elenco.querySelectorAll('details:not([open])')) {
            d.open = true;
            d.dataset.chiudi = '1';
        }
    });
    window.addEventListener('afterprint', () => {
        for (const d of elenco.querySelectorAll('details[data-chiudi]')) {
            d.open = false;
            delete d.dataset.chiudi;
        }
    });
    filtri.hidden = false;
    stato.remove();
    disegna();
}).catch(err => {
    console.error(err);
    stato.textContent = 'Non riesco a caricare le proposte. Riprova tra qualche minuto.';
});
