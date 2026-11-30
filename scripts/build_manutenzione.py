"""Temi della manutenzione per la sezione Manutenzione (manutenzione.html, promesse.html, proposte.html), dagli episodi
estratti dagli articoli con valutazione/prova_manutenzione.py.

Uso: python -I scripts/build_manutenzione.py valutazione/dati/manutenzione-haiku-v3.jsonl data/manutenzione.json

Un tema è una via, un tipo e un mese: gli articoli che raccontano la stessa cosa nello stesso mese diventano una riga.
Del singolo articolo restano solo testata e giorno, mai link o titolo (i titoli nominano persone).

ATTENZIONE: i riassunti di Haiku a volte nominano persone, ruoli o partiti, che sul sito non vanno mai (CLAUDE.md).
Finché un passaggio non li riscrive, data/manutenzione.json resta solo in locale (.gitignore).
"""
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone


def leggi(percorso):
    """L'ultima risposta per articolo: il file si allunga a ogni giro e un articolo può ripetersi."""
    ultimi = {}
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            if riga.strip():
                r = json.loads(riga)
                ultimi[r['id']] = r
    return ultimi.values()


def main(entrata, uscita):
    gruppi = defaultdict(list)
    for a in leggi(entrata):
        risposta = (a.get('estrazione') or {}).get('risposta') or {}
        for e in risposta.get('episodi') or []:
            giorno = e.get('data') or a['pubblicato'][:10]
            # Una data molto prima dell'articolo è un fatto ricordato, non nuovo: conta il giorno dell'articolo
            if giorno > a['pubblicato'][:10] or giorno[:7] < '2025-11':
                giorno = a['pubblicato'][:10]
            gruppi[(e['via'], e['tipo'], giorno[:7])].append((a, e, giorno))

    temi = []
    for (via, tipo, mese), voci in sorted(gruppi.items()):
        riassunti = []
        for _, e, _ in sorted(voci, key=lambda v: v[2]):
            if e['riassunto'] and e['riassunto'] not in riassunti:
                riassunti.append(e['riassunto'])
        temi.append({
            'id': hashlib.sha1(f'{via}|{tipo}|{mese}'.encode()).hexdigest()[:10],
            'via': via,
            'tipo': tipo,
            'mese': mese,
            'giorni': sorted({g for _, _, g in voci}),
            'generi': sorted({e['genere'] for _, e, _ in voci}),
            'competenze': sorted({e['competenza'] for _, e, _ in voci}),
            'da_chi': sorted({e['da_chi'] for _, e, _ in voci}),
            'ripetuto': any(e.get('ripetuto') for _, e, _ in voci),
            'scadenze': sorted({e['scadenza'] for _, e, _ in voci if e.get('scadenza')}),
            'costo_euro': max((e['costo_euro'] for _, e, _ in voci if e.get('costo_euro')), default=None),
            'riassunti': riassunti[:3],
            'testate': sorted({a['fonte'] for a, _, _ in voci}),
            'articoli': len({a['id'] for a, _, _ in voci}),
        })

    mesi = [t['mese'] for t in temi]
    out = {
        'generato': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'nota': 'Temi di manutenzione raccontati dalle testate locali: una riga per via, tipo e mese.',
        'periodo': [min(mesi), max(mesi)] if mesi else [],
        'temi': temi,
    }
    with open(uscita, 'w', encoding='utf-8', newline='\n') as f:
        testa = json.dumps({k: v for k, v in out.items() if k != 'temi'}, ensure_ascii=False)[:-1]
        f.write(testa + ',\n "temi": [\n' + ',\n'.join('  ' + json.dumps(t, ensure_ascii=False) for t in temi) + '\n ]\n}\n')
    episodi = sum(len(v) for v in gruppi.values())
    print(f'Scritto {uscita}: {len(temi)} temi da {episodi} episodi, {len({t["via"] for t in temi})} vie')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
