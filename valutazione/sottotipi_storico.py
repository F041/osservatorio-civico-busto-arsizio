"""Sottotipi dei vandalismi negli episodi recuperati sul PC (valutazione/episodi_anteprima.py, per esempio il 2023 e il
2024), per gli studi statistici. Gli episodi di Firestore hanno il sottotipo da scripts/riassunti_notizie.py; quelli
recuperati no, e senza sottotipo l'abbandono di rifiuti non si può togliere dagli studi (decisione dell'utente del
01/12/2026: allagamenti e abbandono di rifiuti stanno nella sezione Manutenzione, anche negli studi).

Stessa domanda e stesse regole di riassunti_notizie.py, su un fatto alla volta (il primo articolo del fatto). Le risposte
vanno nel campo `sottotipi` delle righe degli episodi, con la chiave tipo|via|giorno, come in Firestore: così
build_notizie.costruisci, e quindi build_studi.py, le leggono senza altro. Haiku con l'abbonamento (`claude -p`).

Uso: uv run --no-project --python 3.12 python -I valutazione/sottotipi_storico.py EPISODI.jsonl valutazione/dati \
         valutazione/dati/sottotipi-storico-memoria.jsonl
EPISODI.jsonl si riscrive con i sottotipi. Solo in locale: ha i link. La memoria tiene le risposte già avute.
"""
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

QUI = Path(__file__).parent
sys.path.insert(0, str(QUI.parent / 'scripts'))
from build_notizie import chiave_riassunto, episodi_validi, primo_episodio  # noqa: E402
from conciliazione import aggancia_seguiti, carica_mappa, raggruppa  # noqa: E402
from riassunti_notizie import MAX_TESTO, NOMI_TIPI, chiedi, testi  # noqa: E402

TIPI = ('vandalismo',)


def leggi(percorso):
    with open(percorso, encoding='utf-8') as f:
        return [json.loads(r) for r in f if r.strip()]


def main(episodi, cartella_testi, memoria):
    righe = leggi(episodi)
    mappa = carica_mappa()
    giorni = [(r.get('pubblicato') or r.get('visto') or '')[:10] for r in righe]
    inizio = date.fromisoformat(min(g for g in giorni if g))
    fatti = []
    for gruppo in aggancia_seguiti(raggruppa(episodi_validi(righe, mappa, inizio, date.today()), mappa)):
        tipo = gruppo[0]['categoria']
        if tipo in TIPI:
            _, primo, giorno, via = primo_episodio(gruppo)
            fatti.append((primo, chiave_riassunto(tipo, via, giorno), tipo, via, giorno))

    gia = {}
    if Path(memoria).exists():
        gia = {(r['url'], r['chiave']): r['sottotipo'] for r in leggi(memoria)}
    articoli = testi(cartella_testi)
    domande = [f for f in fatti if (f[0], f[1]) not in gia and f[0] in articoli]
    senza = sum(1 for f in fatti if f[0] not in articoli)
    print(f'{len(fatti)} fatti di tipo {", ".join(TIPI)}: {len(fatti) - len(domande) - senza} già in memoria, '
          f'{senza} senza testo, {len(domande)} da chiedere a Haiku')

    cartella = tempfile.mkdtemp(prefix='sottotipi-storico-')

    def uno(fatto):
        url, chiave, tipo, via, giorno = fatto
        a = articoli[url]
        messaggio = (f"Fatto: {NOMI_TIPI.get(tipo, tipo)}, in {via}, il {giorno}\n\n"
                     f"Testata: {a.get('fonte')}\nPubblicato: {(a.get('pubblicato') or a.get('visto') or '')[:10]}\n"
                     f"Titolo: {a.get('titolo', '')}\n\nTesto:\n{a['testo'][:MAX_TESTO]}")
        return fatto, *chiedi(messaggio, {'sottotipo'}, tipo, cartella)

    errori = 0
    with open(memoria, 'a', encoding='utf-8', newline='\n') as f, ThreadPoolExecutor(2) as pool:
        for (url, chiave, *_), risposta, errore in pool.map(uno, domande):
            if errore:
                errori += 1
                print(f'ERRORE {chiave}: {errore[:100]}', flush=True)
                continue
            gia[(url, chiave)] = risposta['sottotipo']
            f.write(json.dumps({'url': url, 'chiave': chiave, 'sottotipo': risposta['sottotipo']}, ensure_ascii=False)
                    + '\n')
            f.flush()
            print(f"ok {chiave} · {risposta['sottotipo']}", flush=True)

    per_url = {}
    for url, chiave, *_ in fatti:
        if (url, chiave) in gia:
            per_url.setdefault(url, {})[chiave] = gia[(url, chiave)]
    for r in righe:
        if r.get('url') in per_url:
            r['sottotipi'] = {**(r.get('sottotipi') or {}), **per_url[r['url']]}
    with open(episodi, 'w', encoding='utf-8', newline='\n') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in righe)
    conta = {}
    for v in gia.values():
        conta[v] = conta.get(v, 0) + 1
    print(f'Scritto {episodi}: sottotipi per {sum(len(v) for v in per_url.values())} fatti {conta}')
    if errori:
        print(f'{errori} errori: rilancia lo stesso comando più tardi per finirli')
        return 1
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
