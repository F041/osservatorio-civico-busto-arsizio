"""Incidenti stradali per la scheda Incidenti stradali della sezione Sicurezza (incidenti.html), dagli episodi estratti
dagli articoli (valutazione/prova_incidenti.py).

Uso: python -I scripts/build_incidenti.py incidenti.jsonl data/incidenti.json [revisione/incidenti.tsv]

`incidenti.jsonl` viene da `scripts/manutenzione_notizie.py esporta` (in pubblica.yml), con i riassunti già riscritti.

Correzioni dopo il controllo a mano del campione (29/11/2026, 21 giusti su 25):
- senza data si usa il giorno dell'articolo (3 su 25 non l'avevano);
- un incidente di più di 31 giorni prima dell'articolo è un fatto ricordato (anniversari, processi): non si conta;
- lo stesso giorno e la stessa via sono lo stesso incidente, anche se lo raccontano più testate.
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
            if (pubblicato - giorno).days > RICORDO_GIORNI:
                scartati += 1
                continue
            gruppi[(giorno.isoformat(), e['via'])].append((a, e))

    incidenti = []
    tolti = corretti = 0
    for (giorno, via), voci in sorted(gruppi.items()):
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
            'incrocio': next((e['incrocio'] for e in eps if e.get('incrocio')), None),
            'fascia': next((e['fascia'] for e in eps if e.get('fascia')), None),
            'mezzi': sorted({m for e in eps for m in e.get('mezzi') or []}),
            'feriti': max((e['feriti'] for e in eps if e.get('feriti') is not None), default=None),
            'morti': max((e['morti'] for e in eps if e.get('morti') is not None), default=None),
            'gravi': any(e.get('gravi') for e in eps),
            'fuga': any(e.get('fuga') for e in eps),
            # Un riassunto scartato dal controllo dei nomi (manutenzione_notizie.py) arriva vuoto: si prende il prossimo
            'riassunto': next((e['riassunto'] for e in eps if e.get('riassunto')), ''),
            'testate': sorted({a['fonte'] for a, _ in voci}),
            'articoli': len({a['id'] for a, _ in voci}),
            'link': link(a for a, _ in voci),
        })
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
    print(f'Scritto {uscita}: {len(incidenti)} incidenti da {episodi} episodi; {scartati} ricordati e scartati; '
          f'revisione: {sum(i["controllato"] for i in incidenti)} controllati, {tolti} tolti, {corretti} numeri corretti')


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
