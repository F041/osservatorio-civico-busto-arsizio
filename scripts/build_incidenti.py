"""Incidenti stradali per la scheda Incidenti stradali della sezione Sicurezza (incidenti.html), dagli episodi estratti
dagli articoli (valutazione/prova_incidenti.py).

Uso: python -I scripts/build_incidenti.py incidenti.jsonl data/incidenti.json [revisione/incidenti.tsv]

`incidenti.jsonl` viene da `scripts/manutenzione_notizie.py esporta` (in pubblica.yml), con i riassunti già riscritti.

Correzioni dopo il controllo a mano del campione (29/11/2026, 21 giusti su 25):
- senza data si usa il giorno dell'articolo (3 su 25 non l'avevano);
- un incidente di più di 31 giorni prima dell'articolo è un fatto ricordato (anniversari, processi): non si conta;
- lo stesso giorno e la stessa via sono lo stesso incidente, anche se lo raccontano più testate;
- i racconti dei giorni dopo si uniscono al primo se sono nello stesso posto, con mezzi compatibili, entro
  GIORNI_VICINI giorni; entro RICORDO_GIORNI se l'articolo dice `seguito` o se tutti e due hanno un morto. Verifica del
  09/12/2026: il motociclista morto tra via Sella e via Isonzo a fine novembre 2025 contava 7 volte: gli articoli
  dei giorni dopo, senza data o con la data spostata di un giorno, facevano ognuno un incidente nuovo. Sicurezza fa
  qualcosa di simile in conciliazione.py.
Restano gli errori di luogo (un incidente di Castellanza attribuito a Busto): li toglie la revisione.

Revisione (revisione-incidenti.html, .github/workflows/revisione.yml, scripts/applica_revisione_incidenti.py):
revisione/incidenti.tsv ha una riga per incidente controllato, con il suo id (giorno e via). Esito `no` lo toglie;
feriti_giusti e morti_giusti, se ci sono, correggono i numeri (`-` vuol dire che l'articolo non lo dice). Se una nuova estrazione cambia giorno o via,
l'incidente ha un altro id e torna da controllare.

Del singolo articolo restano testata, giorno e link (dal 01/12/2026, decisione dell'utente), mai il titolo.
data/incidenti.json non va mai nel repo (.gitignore): si costruisce durante la pubblicazione.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_manutenzione import link  # noqa: E402
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

RICORDO_GIORNI = 31
GIORNI_VICINI = 2


def leggi(percorso):
    ultimi = {}
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            if riga.strip():
                r = json.loads(riga)
                ultimi[r['id']] = r
    return ultimi.values()


def codice(giorno, via):
    """Id dell'incidente: lo stesso finché non cambiano giorno e via."""
    return hashlib.sha1(f'{giorno}|{via}'.encode()).hexdigest()[:12]


def nome(via):
    """Un nome solo per via. Lo stradario ha voci doppie come «Via Bernardino De Bustis / Via Ubertino de Bustis»: un
    articolo sceglieva quella, un altro «Via Bernardino De Bustis», e lo stesso incidente diventava due (settembre 2025
    e gennaio 2026, segnalato dall'utente il 10/12/2026)."""
    return via.split(' / ')[0] if via else via


def incrocio(e):
    """L'altra via dell'incrocio; Haiku a volte ripete la via stessa (via Verri, settembre 2026), che non è un incrocio."""
    altra = nome(e.get('incrocio'))
    return altra if altra and altra != nome(e['via']) else None


def stesso_posto(voci, prima):
    """Stesso posto: lo stesso incrocio (anche con via e incrocio scambiati) se tutti e due lo dicono, se no la stessa
    via. Su una via lunga due incroci diversi sono due incidenti (via Palestro, novembre 2026)."""
    incroci = lambda vv: {frozenset((nome(e['via']), incrocio(e))) for _, e in vv if incrocio(e)}
    vie = lambda vv: {x for _, e in vv for x in (nome(e['via']), incrocio(e)) if x}
    if incroci(voci) and incroci(prima):
        return bool(incroci(voci) & incroci(prima))
    return bool({nome(e['via']) for _, e in voci} & vie(prima) or {nome(e['via']) for _, e in prima} & vie(voci))


def riassunto(eps, feriti, morti):
    """Il riassunto dell'articolo che dice di più: con i feriti e i morti dell'incidente, poi il più lungo. Prima si
    prendeva quello del primo articolo letto: per via Mazzini (25/10/2025) era «un pedone investito», mentre gli altri
    due articoli raccontavano cinque pedoni (segnalato dall'utente il 10/12/2026). Un riassunto scartato dal controllo
    dei nomi (manutenzione_notizie.py) arriva vuoto e non si sceglie."""
    con = [e for e in eps if e.get('riassunto')]
    if not con:
        return ''
    return max(con, key=lambda e: (e.get('morti') == morti, e.get('feriti') == feriti, e.get('feriti') is not None,
                                  len(e['riassunto'])))['riassunto']


def stessi_mezzi(voci, prima):
    """Mezzi compatibili: in comune, oppure non detti da una delle due parti."""
    mezzi = lambda vv: {m for _, e in vv for m in e.get('mezzi') or []}
    return not mezzi(voci) or not mezzi(prima) or bool(mezzi(voci) & mezzi(prima))


def finestra(voci, prima):
    """Quanti giorni dopo l'ultimo racconto di `prima`, nello stesso posto, le `voci` sono ancora lo stesso incidente."""
    if not stesso_posto(voci, prima) or not stessi_mezzi(voci, prima):
        return -1
    morti = lambda vv: any(e.get('morti') for _, e in vv)
    # Un articolo che torna su un fatto già raccontato, o un secondo racconto di un incidente mortale nello stesso
    # posto (due entro un mese sono molto rari): lo stesso incidente fino a RICORDO_GIORNI
    if any(e.get('seguito') for _, e in voci) or (morti(voci) and morti(prima)):
        return RICORDO_GIORNI
    # Altrimenti solo a un giorno o due: data sbagliata di notte, articolo del giorno dopo senza data. Oltre, anche
    # nella stessa via, può essere un incidente nuovo («nuovo scontro in via Fagnano Olona», luglio 2025)
    return GIORNI_VICINI


def aggancia_seguiti(gruppi):
    """Gruppi (giorno, via) in ordine di giorno, con i racconti dei giorni dopo uniti all'incidente da cui vengono.

    Un gruppo si unisce all'incidente più vicino nello stesso posto (una via o un incrocio in comune), se il suo
    ultimo racconto è abbastanza vicino (finestra()).
    L'incidente tiene giorno, via e id del primo racconto."""
    tenuti = []
    senza_primo.clear()
    for (giorno, via), voci in sorted(gruppi.items(), key=lambda kv: (kv[0][0], any(not e.get('data') for _, e in kv[1]))):
        # La finestra parte dall'ultimo racconto: i seguiti di più giorni si agganciano uno all'altro
        adatti = [t for t in tenuti if 0 <= (date.fromisoformat(giorno) - date.fromisoformat(t[2])).days <= finestra(voci, t[1])]
        if adatti:
            scelto = max(adatti, key=lambda t: t[2])
            scelto[1].extend(voci)
            scelto[2] = giorno
            continue
        # Un seguito senza data che non trova il primo racconto parla di un incidente di cui non si sa il giorno, spesso
        # vecchio: «un pedone travolto circa un anno fa, ancora in gravi condizioni» (via Don Minzoni, ottobre 2026)
        # finiva sulla mappa con il giorno dell'articolo. Non si conta
        if all(e.get('seguito') and not e.get('data') for _, e in voci):
            senza_primo.append(((giorno, via), voci))
            continue
        tenuti.append([(giorno, via), list(voci), giorno])
    return [(chiave, voci) for chiave, voci, _ in tenuti]


# I seguiti senza data e senza il primo racconto, scartati dall'ultimo aggancia_seguiti(), per il riepilogo
senza_primo = []


def revisione(percorso):
    """Righe di revisione/incidenti.tsv per id; il file non c'è finché non arriva la prima revisione."""
    if not percorso:
        return {}
    try:
        with open(percorso, encoding='utf-8', newline='') as f:
            return {r['id']: r for r in csv.DictReader(f, delimiter='	')}
    except FileNotFoundError:
        return {}


def main(entrata, uscita, tsv=None):
    esiti = revisione(tsv)
    gruppi = defaultdict(list)
    scartati = 0
    for a in leggi(entrata):
        pubblicato = date.fromisoformat(a['pubblicato'][:10])
        for e in ((a.get('estrazione') or {}).get('risposta') or {}).get('episodi') or []:
            giorno = date.fromisoformat(e['data']) if e.get('data') else pubblicato
            if giorno > pubblicato:
                giorno = pubblicato
            # `ricordato` (dal 10/12/2026): Haiku dice che l'incidente è di più di un mese prima, anche quando non sa il
            # giorno e la data resterebbe quella dell'articolo
            if (pubblicato - giorno).days > RICORDO_GIORNI or e.get('ricordato'):
                scartati += 1
                continue
            gruppi[(giorno.isoformat(), e['via'])].append((a, e))

    incidenti = []
    tolti = corretti = 0
    for (giorno, via), voci in aggancia_seguiti(gruppi):
        eps = [e for _, e in voci]
        id_ = codice(giorno, via)
        esito = esiti.get(id_, {})
        if esito.get('esito') == 'no':
            tolti += 1
            continue
        incidenti.append({
            'id': id_,
            'controllato': esito.get('esito') == 'ok',
            'giorno': giorno,
            'via': via,
            'incrocio': next((incrocio(e) for e in eps if incrocio(e)), None),
            'fascia': next((e['fascia'] for e in eps if e.get('fascia')), None),
            'mezzi': sorted({m for e in eps for m in e.get('mezzi') or []}),
            'feriti': max((e['feriti'] for e in eps if e.get('feriti') is not None), default=None),
            'morti': max((e['morti'] for e in eps if e.get('morti') is not None), default=None),
            'gravi': any(e.get('gravi') for e in eps),
            'fuga': any(e.get('fuga') for e in eps),
            # Dal 10/12/2026: un articolo dice che un conducente era ubriaco o drogato. Gli articoli letti prima non lo
            # chiedevano: per loro vale falso
            'alcol': any(e.get('alcol') for e in eps),
            'riassunto': '',
            'testate': sorted({a['fonte'] for a, _ in voci}),
            'articoli': len({a['id'] for a, _ in voci}),
            'link': link(a for a, _ in voci),
        })
        incidenti[-1]['riassunto'] = riassunto(eps, incidenti[-1]['feriti'], incidenti[-1]['morti'])
        for campo in ('feriti', 'morti'):
            valore = (esito.get(f'{campo}_giusti') or '').strip()
            if not valore or not (valore == '-' or valore.isdigit()):
                continue
            giusto = None if valore == '-' else int(valore)
            if giusto != incidenti[-1][campo]:
                incidenti[-1][campo] = giusto
                corretti += 1

    giorni = [i['giorno'] for i in incidenti]
    out = {
        'generato': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'nota': 'Incidenti stradali raccontati dalle testate locali: uno per giorno e via.',
        'periodo': [min(giorni), max(giorni)] if giorni else [],
        'incidenti': incidenti,
    }
    with open(uscita, 'w', encoding='utf-8', newline='\n') as f:
        testa = json.dumps({k: v for k, v in out.items() if k != 'incidenti'}, ensure_ascii=False)[:-1]
        f.write(testa + ',\n "incidenti": [\n' + ',\n'.join('  ' + json.dumps(i, ensure_ascii=False) for i in incidenti)
                + '\n ]\n}\n')
    episodi = sum(len(v) for v in gruppi.values())
    print(f'Scritto {uscita}: {len(incidenti)} incidenti da {episodi} episodi; {scartati} ricordati e scartati, {len(senza_primo)} seguiti senza data e senza il primo racconto; '
          f'revisione: {sum(i["controllato"] for i in incidenti)} controllati, {tolti} tolti, {corretti} numeri corretti')


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
