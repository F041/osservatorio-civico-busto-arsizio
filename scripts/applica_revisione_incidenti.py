"""Applica una revisione degli incidenti inviata da revisione-manutenzione.html come issue su GitHub
(.github/workflows/revisione.yml).

Uso: python scripts/applica_revisione_incidenti.py corpo_issue.txt incidenti.json revisione/incidenti.tsv

Il corpo ha tre righe: `controllati: id id …`, `sbagliati: id id …` e `numeri: id=feriti/morti …` (un numero non
detto è `-`). I controllati entrano nel file con esito `ok`, gli sbagliati con `no` (anche se c'erano già con `ok`),
quelli con i numeri corretti con esito `ok` e i numeri nelle colonne feriti_giusti e morti_giusti (`-` se l'articolo
non lo dice).
build_incidenti.py toglie i `no` e corregge i numeri. Giorno e via vengono da incidenti.json, il file pubblicato sul
sito. Stampa una riga di riepilogo per il commento sulla issue.
"""
import csv
import json
import re
import sys
from pathlib import Path

CAMPI = ['id', 'esito', 'giorno', 'via', 'feriti_giusti', 'morti_giusti']
ID = re.compile(r'^[0-9a-f]{12}$')
NUMERI = re.compile(r'^(\d{1,3}|-)/(\d{1,3}|-)$')


def ids(corpo, etichetta):
    riga = re.search(rf'^{etichetta}:(.*)$', corpo, re.M)
    return [i for i in (riga.group(1).split() if riga else []) if ID.match(i)]


def numeri(corpo):
    """{id: (feriti, morti)} dalla riga `numeri:`; '-' dove il numero non è detto."""
    riga = re.search(r'^numeri:(.*)$', corpo, re.M)
    out = {}
    for c in (riga.group(1).split() if riga else []):
        i, _, valore = c.partition('=')
        m = NUMERI.match(valore)
        if ID.match(i) and m:
            out[i] = tuple(v if v == '-' else str(int(v)) for v in m.groups())
    return out


def main(corpo, incidenti, tsv):
    testo = Path(corpo).read_text(encoding='utf-8')
    controllati, sbagliati, corretti = ids(testo, 'controllati'), set(ids(testo, 'sbagliati')), numeri(testo)
    if not controllati and not sbagliati and not corretti:
        sys.exit('Nessun id valido nella issue')
    pubblicati = {i['id']: i for i in json.load(open(incidenti, encoding='utf-8'))['incidenti']}

    righe = {}
    if Path(tsv).exists():
        with open(tsv, encoding='utf-8', newline='') as f:
            righe = {r['id']: r for r in csv.DictReader(f, delimiter='\t')}
    nuovi = 0
    for i in dict.fromkeys([*controllati, *sbagliati, *corretti]):
        if i not in righe:
            inc = pubblicati.get(i, {})
            righe[i] = {'id': i, 'esito': 'ok', 'giorno': inc.get('giorno', ''), 'via': inc.get('via', '')}
            nuovi += 1
        if i in sbagliati:
            righe[i]['esito'] = 'no'
        elif i in corretti:
            righe[i]['esito'] = 'ok'
            righe[i]['feriti_giusti'], righe[i]['morti_giusti'] = corretti[i]

    Path(tsv).parent.mkdir(exist_ok=True)
    with open(tsv, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, CAMPI, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(righe.values(), key=lambda r: (r['giorno'], r['id'])))
    t, c = len(sbagliati), len(set(corretti) - sbagliati)
    print(f"{nuovi} {'incidente controllato' if nuovi == 1 else 'incidenti controllati'}, "
          f"{t} {'tolto' if t == 1 else 'tolti'}, {c} con feriti o morti corretti")


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
