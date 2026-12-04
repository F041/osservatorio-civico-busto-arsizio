"""Applica un controllo dei temi della Manutenzione inviato da revisione-manutenzione.html come issue su GitHub
(.github/workflows/revisione.yml; issue «Controllo temi di manutenzione», 04/12/2026).

Uso: python scripts/applica_revisione_manutenzione.py corpo_issue.txt manutenzione.json revisione/manutenzione.tsv

Il corpo ha tre righe: `controllati: id id …`, `sbagliati: id id …` e `correzioni: id=tipo/genere+genere …` (per
esempio `0a1b2c3d4e=strada/segnalazione+intervento`). I controllati entrano nel file con esito `ok`, gli sbagliati con
`no` (anche se c'erano già con `ok`), i corretti con esito `ok`, il tipo giusto nella colonna tipo_giusto e i generi
giusti in generi_giusti. Ogni decisione scrive nella colonna articoli quanti articoli aveva il tema: se ne arrivano altri
il tema torna da controllare (build_manutenzione.applica). Mese, tipo e via vengono da manutenzione.json, il file
pubblicato sul sito. Nel tsv mai link, titoli o riassunti. Stampa una riga di riepilogo, solo con i numeri, per il
commento sulla issue: il log del workflow è pubblico.
"""
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_manutenzione import GENERI, TIPI  # noqa: E402

CAMPI = ['id', 'esito', 'mese', 'tipo', 'via', 'articoli', 'tipo_giusto', 'generi_giusti']
ID = re.compile(r'^[0-9a-f]{10}$')


def ids(corpo, etichetta):
    riga = re.search(rf'^{etichetta}:(.*)$', corpo, re.M)
    return [i for i in (riga.group(1).split() if riga else []) if ID.match(i)]


def correzioni(corpo):
    """{id: (tipo, 'genere+genere')} dalla riga `correzioni:`; si scartano tipi e generi che non esistono."""
    riga = re.search(r'^correzioni:(.*)$', corpo, re.M)
    out = {}
    for c in (riga.group(1).split() if riga else []):
        i, _, valore = c.partition('=')
        tipo, _, generi = valore.partition('/')
        scelti = sorted({g for g in generi.split('+') if g in GENERI})
        if ID.match(i) and tipo in TIPI and scelti:
            out[i] = (tipo, '+'.join(scelti))
    return out


def main(corpo, manutenzione, tsv):
    testo = Path(corpo).read_text(encoding='utf-8')
    controllati, sbagliati, corretti = ids(testo, 'controllati'), set(ids(testo, 'sbagliati')), correzioni(testo)
    if not controllati and not sbagliati and not corretti:
        sys.exit('Nessun id valido nella issue')
    pubblicati = {t['id']: t for t in json.load(open(manutenzione, encoding='utf-8'))['temi']}

    righe = {}
    if Path(tsv).exists():
        with open(tsv, encoding='utf-8', newline='') as f:
            righe = {r['id']: r for r in csv.DictReader(f, delimiter='\t')}
    nuovi = 0
    for i in dict.fromkeys([*controllati, *sbagliati, *corretti]):
        tema = pubblicati.get(i, {})
        if i not in righe:
            righe[i] = {'id': i, 'mese': tema.get('mese', ''), 'tipo': tema.get('tipo', ''), 'via': tema.get('via', '')}
            nuovi += 1
        if tema.get('articoli'):
            righe[i]['articoli'] = str(tema['articoli'])
        if i in sbagliati:
            righe[i]['esito'] = 'no'
        else:
            # Anche un tema tolto, tornato per articoli nuovi, può diventare giusto
            righe[i]['esito'] = 'ok'
            if i in corretti:
                righe[i]['tipo_giusto'], righe[i]['generi_giusti'] = corretti[i]

    Path(tsv).parent.mkdir(exist_ok=True)
    with open(tsv, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, CAMPI, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(righe.values(), key=lambda r: (r['mese'], r['id'])))
    t, c = len(sbagliati), len(set(corretti) - sbagliati)
    print(f"{nuovi} {'tema controllato' if nuovi == 1 else 'temi controllati'}, "
          f"{t} {'tolto' if t == 1 else 'tolti'}, {c} {'corretto' if c == 1 else 'corretti'}")


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
