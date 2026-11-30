"""Incidenti stradali per la scheda Incidenti della sezione Manutenzione (incidenti.html), dagli episodi estratti
dagli articoli (valutazione/prova_incidenti.py).

Uso: python -I scripts/build_incidenti.py incidenti.jsonl data/incidenti.json

`incidenti.jsonl` viene da `scripts/manutenzione_notizie.py esporta` (in pubblica.yml), con i riassunti già riscritti.

Correzioni dopo il controllo a mano del campione (29/11/2026, 21 giusti su 25):
- senza data si usa il giorno dell'articolo (3 su 25 non l'avevano);
- un incidente di più di 31 giorni prima dell'articolo è un fatto ricordato (anniversari, processi): non si conta;
- lo stesso giorno e la stessa via sono lo stesso incidente, anche se lo raccontano più testate.
Restano gli errori di luogo (un incidente di Castellanza attribuito a Busto): li toglierà la revisione.

Del singolo articolo restano solo testata e giorno, mai link o titolo. data/incidenti.json non va mai nel repo
(.gitignore): si costruisce durante la pubblicazione.
"""
import json
import sys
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


def main(entrata, uscita):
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
    for (giorno, via), voci in sorted(gruppi.items()):
        eps = [e for _, e in voci]
        incidenti.append({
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
        })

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
    print(f'Scritto {uscita}: {len(incidenti)} incidenti da {episodi} episodi; {scartati} ricordati e scartati')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
