// Preferenze di accessibilità (richiesta dell'utente del 29/11/2026), su tutte le pagine: grandezza del testo e
// scorciatoie da tastiera. Script classico nel <head>: la grandezza scelta vale prima che la pagina si disegni.
// Le scelte restano solo in questo browser (localStorage); senza localStorage il sito funziona con i valori di partenza.
(function () {
    const GRANDEZZE = [100, 115, 130, 150];
    const leggi = (chiave, base) => { try { return localStorage.getItem(chiave) ?? base; } catch { return base; } };
    const scrivi = (chiave, valore) => { try { localStorage.setItem(chiave, valore); } catch { /* solo per questa visita */ } };
    const radice = document.documentElement;

    let grandezza = Number(leggi('osservatorio-testo', '100'));
    if (!GRANDEZZE.includes(grandezza)) grandezza = 100;
    const applica = () => { radice.style.fontSize = grandezza === 100 ? '' : `${grandezza}%`; };
    applica();

    // Scorciatoie di un solo tasto: si possono spegnere (WCAG 2.1.4), e non valgono mentre si scrive in un campo
    const SCORCIATOIE = [
        ['?', 'Mostra questo elenco'],
        ['c', 'Vai al contenuto della pagina'],
        ['/', 'Vai alla casella di ricerca, se la pagina ne ha una'],
        ['m', 'Vai alla mappa, se la pagina ne ha una'],
        ['+', 'Testo più grande'],
        ['-', 'Testo più piccolo'],
    ];
    const BROWSER = [
        ['Tab', 'Passa al link o al campo successivo (Maiuscolo + Tab per tornare indietro)'],
        ['Invio', 'Apre il link o preme il pulsante scelto'],
        ['Ctrl e +, Ctrl e −', 'Ingrandisce o rimpicciolisce tutta la pagina (Cmd su Mac)'],
        ['Frecce', 'Spostano la mappa quando è scelta'],
    ];
    let attive = leggi('osservatorio-scorciatoie', 'si') === 'si';

    function cambia(passo) {
        const i = GRANDEZZE.indexOf(grandezza);
        grandezza = passo === 0 ? 100 : GRANDEZZE[Math.min(GRANDEZZE.length - 1, Math.max(0, i + passo))];
        applica();
        scrivi('osservatorio-testo', String(grandezza));
        aggiornaPulsanti();
    }

    let pulsanti = [];
    function aggiornaPulsanti() {
        const [meno, normale, piu] = pulsanti;
        if (!meno) return;
        meno.disabled = grandezza === GRANDEZZE[0];
        piu.disabled = grandezza === GRANDEZZE[GRANDEZZE.length - 1];
        normale.setAttribute('aria-pressed', String(grandezza === 100));
        normale.title = `Testo normale (ora ${grandezza}%)`;
    }

    function controlloTesto() {
        const gruppo = document.createElement('div');
        gruppo.className = 'text-size';
        gruppo.setAttribute('role', 'group');
        gruppo.setAttribute('aria-label', 'Grandezza del testo');
        const etichetta = Object.assign(document.createElement('span'), { className: 'text-size-label', textContent: 'Testo' });
        etichetta.setAttribute('aria-hidden', 'true');
        gruppo.append(etichetta);
        pulsanti = [[-1, 'A−', 'Testo più piccolo'], [0, 'A', 'Testo normale'], [1, 'A+', 'Testo più grande']].map(([passo, testo, nome]) => {
            const b = Object.assign(document.createElement('button'), { type: 'button', textContent: testo, title: nome });
            b.setAttribute('aria-label', nome);
            b.addEventListener('click', () => cambia(passo));
            gruppo.append(b);
            return b;
        });
        return gruppo;
    }

    let finestra = null;
    function elenco(righe) {
        const tabella = document.createElement('table');
        tabella.className = 'shortcut-table';
        const corpo = tabella.createTBody();
        for (const [tasto, cosa] of righe) {
            const tr = corpo.insertRow();
            const th = document.createElement('th');
            th.scope = 'row';
            th.append(Object.assign(document.createElement('kbd'), { textContent: tasto }));
            tr.append(th);
            tr.insertCell().textContent = cosa;
        }
        return tabella;
    }

    function apriScorciatoie() {
        if (!finestra) {
            finestra = document.createElement('dialog');
            finestra.className = 'shortcut-dialog';
            finestra.setAttribute('aria-labelledby', 'scorciatoie-titolo');
            const titolo = Object.assign(document.createElement('h2'), { id: 'scorciatoie-titolo', textContent: 'Scorciatoie da tastiera' });
            const interruttore = document.createElement('label');
            interruttore.className = 'shortcut-toggle';
            const casella = Object.assign(document.createElement('input'), { type: 'checkbox', checked: attive });
            casella.addEventListener('change', () => { attive = casella.checked; scrivi('osservatorio-scorciatoie', attive ? 'si' : 'no'); });
            interruttore.append(casella, ' Scorciatoie di un tasto attive');
            const nota = Object.assign(document.createElement('p'), { className: 'safety-muted',
                textContent: 'Se usi un lettore di schermo e i tasti si confondono, spegnile qui. La scelta resta in questo browser.' });
            const chiudi = Object.assign(document.createElement('button'), { type: 'button', className: 'cta-button', textContent: 'Chiudi' });
            chiudi.addEventListener('click', () => finestra.close());
            finestra.append(titolo, elenco(SCORCIATOIE), interruttore, nota,
                Object.assign(document.createElement('h3'), { textContent: 'Tasti che valgono su ogni sito' }), elenco(BROWSER), chiudi);
            document.body.append(finestra);
        }
        finestra.showModal();
    }

    // Caselle di spunta, scelte e pulsanti non ricevono testo: lì le scorciatoie valgono
    const NON_TESTO = ['checkbox', 'radio', 'button', 'submit', 'reset', 'color', 'file', 'range'];
    function scriveInUnCampo(el) {
        if (!el) return false;
        if (el.tagName === 'INPUT') return !NON_TESTO.includes(el.type);
        return el.isContentEditable || /^(TEXTAREA|SELECT)$/.test(el.tagName);
    }

    function vaiA(el) {
        if (!el) return;
        if (!el.hasAttribute('tabindex') && !/^(INPUT|TEXTAREA|SELECT|BUTTON|A)$/.test(el.tagName)) el.setAttribute('tabindex', '-1');
        el.focus();
        el.scrollIntoView({ block: 'center' });
    }

    document.addEventListener('keydown', ev => {
        if (!attive || ev.ctrlKey || ev.metaKey || ev.altKey || ev.defaultPrevented || scriveInUnCampo(ev.target)) return;
        if (finestra?.open) return;
        const azioni = {
            '?': apriScorciatoie,
            'c': () => vaiA(document.getElementById('contenuto')),
            '/': () => vaiA(document.querySelector('input[type="search"]') ?? document.querySelector('main input[type="text"]')),
            'm': () => vaiA(document.querySelector('.leaflet-container')),
            '+': () => cambia(1),
            '-': () => cambia(-1),
        };
        const azione = azioni[ev.key];
        if (!azione) return;
        ev.preventDefault();
        azione();
    });

    // Per la pagina Accessibilità: un pulsante con data-scorciatoie apre lo stesso elenco
    window.apriScorciatoie = apriScorciatoie;

    document.addEventListener('DOMContentLoaded', () => {
        const testata = document.querySelector('.header-content');
        if (testata) testata.append(controlloTesto());
        aggiornaPulsanti();
        for (const b of document.querySelectorAll('[data-scorciatoie]')) b.addEventListener('click', apriScorciatoie);
    });
})();
