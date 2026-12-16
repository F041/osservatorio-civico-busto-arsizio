"""Elenco degli articoli di un anno intero, fino al 2024, per le statistiche (pagina studi.html): solo in locale,
niente Firestore, perché la raccolta cancella gli articoli oltre CONSERVAZIONE_GIORNI.

Uso, dalla cartella del repo:
  uv run --no-project --python 3.12 python -I valutazione/storico_anno.py 2023 veloci
  ... storico_anno.py 2023 ilbustese

veloci: Malpensa24, VareseNews e Prealpina, una testata alla volta; una testata già letta non si rilegge (file .fatto).
  Le pagine per testata partono da oggi e vanno indietro: più l'anno è lontano, più pagine servono.
ilbustese: l'archivio un giorno alla volta, dal più recente, lento (circa 30 secondi a richiesta). Mai mentre un altro
  script scarica da ilBustese. I giorni già letti stanno in ilbustese-archivio-<anno>.jsonl e non si rileggono.
L'elenco finisce in valutazione/dati/articoli-<anno>.jsonl (esclusa da git), con gli stessi campi degli altri anni;
poi `prepara_campione.py articoli-<anno>.jsonl storico<anno>` per i testi e prova_claude.py per l'analisi
(valutazione/riprendi_anno.sh e riprendi_ilbustese_anno.sh fanno tutto).

Un articolo già presente in un altro elenco (articoli-*.jsonl) non si aggiunge: per il 2024 i giorni dal 27/11 in poi
sono quasi tutti nel recupero «2026» (storico_2026.py) e restano lì. Prima c'era storico_2024.py, con la fine fissata al
26/11/2024 mentre il recupero «2026» di ilBustese cominciava il 04/12: i giorni in mezzo non li leggeva nessuno (il buco
di novembre 2024 negli studi). Per questo un anno si legge sempre intero.
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

QUI = Path(__file__).parent
DATI = QUI / 'dati'
sys.path.insert(0, str(QUI.parent / 'scripts'))
import storico_notizie as s  # noqa: E402


def periodo(anno):
    return date(anno, 1, 1), date(anno + 1, 1, 1)


def aggiungi(articoli, anno):
    """Aggiunge all'elenco dell'anno gli articoli del periodo non ancora presenti in nessun elenco."""
    dal, fino = periodo(anno)
    elenco = DATI / f'articoli-{anno}.jsonl'
    noti = set()
    for p in DATI.glob('articoli-*.jsonl'):
        noti |= {json.loads(r)['url'] for r in open(p, encoding='utf-8') if r.strip()}
    nuovi = {}
    for a in articoli:
        if a.get('url') and a['url'] not in noti and dal.isoformat() <= (a.get('pubblicato') or '')[:10] < fino.isoformat():
            nuovi[a['url']] = {'fonte': a['fonte'], 'url': a['url'], 'titolo': a.get('titolo', ''),
                               'pubblicato': a['pubblicato'], 'visto': a['pubblicato']}
    with open(elenco, 'a', encoding='utf-8', newline='\n') as f:
        f.writelines(json.dumps(a, ensure_ascii=False) + '\n' for a in nuovi.values())
    return len(nuovi)


def veloci(anno):
    DATI.mkdir(exist_ok=True)
    dal, _ = periodo(anno)
    # Circa 1000 pagine bastavano per arrivare a gennaio 2024: un anno indietro in più, altre 1000 e un margine
    pagine = 2000 + 1500 * (2024 - anno)
    s.MAX_PAGINE_MALPENSA24 = pagine
    s.MAX_PAGINE_TAG = pagine
    # Le date già note evitano di riaprire migliaia di pagine di Prealpina
    for p in DATI.glob('articoli-*.jsonl'):
        s.DATE_NOTE.update({a['url']: a['pubblicato'] for a in map(json.loads, open(p, encoding='utf-8'))
                            if a.get('pubblicato')})
    for nome in ('malpensa24', 'varesenews', 'prealpina'):
        fatto = DATI / f'articoli-{anno}-{nome}.fatto'
        if fatto.exists():
            print(f'{nome}: già letto', flush=True)
            continue
        inizio = time.time()
        try:
            elenco = s.FONTI[nome](f'{dal.isoformat()}T00:00:00+00:00')
        except Exception as err:
            print(f'::warning::{nome}: {err}', flush=True)
            continue
        quanti = aggiungi(elenco, anno)
        prima = min(((a.get('pubblicato') or '9')[:10] for a in elenco), default='-')
        print(f'{nome}: {quanti} articoli del {anno} in {(time.time() - inizio) / 60:.0f} minuti; il più vecchio letto: '
              f'{prima}', flush=True)
        # Se l'elenco non arriva al primo gennaio le pagine non sono bastate: non si segna come fatto
        if prima > dal.isoformat():
            print(f'::warning::{nome}: elenco fermo al {prima}, servono più pagine', flush=True)
        else:
            fatto.touch()


def ilbustese(anno):
    DATI.mkdir(exist_ok=True)
    dal, fino = periodo(anno)
    cache = DATI / f'ilbustese-archivio-{anno}.jsonl'
    letti = set()
    if cache.exists():
        letti = {json.loads(r)['giorno'] for r in open(cache, encoding='utf-8') if r.strip()}
    giorni = []
    giorno = fino - timedelta(days=1)
    while giorno >= dal:
        if giorno.isoformat() not in letti:
            giorni.append(giorno)
        giorno -= timedelta(days=1)
    print(f'ilbustese {anno}: {len(letti)} giorni già letti, {len(giorni)} da leggere', flush=True)
    for i, giorno in enumerate(giorni, 1):
        inizio = time.time()
        try:
            articoli = s.ilbustese_archivio(giorno.isoformat(), (giorno + timedelta(days=1)).isoformat())
        except Exception as err:
            print(f'::warning::ilbustese {giorno:%d/%m/%Y}: {err}', flush=True)
            continue
        aggiungi(articoli, anno)
        with open(cache, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps({'giorno': giorno.isoformat(), 'articoli': articoli}, ensure_ascii=False) + '\n')
        print(f'ilbustese {giorno:%d/%m/%Y}: {len(articoli)} articoli in {time.time() - inizio:.0f}s '
              f'({i}/{len(giorni)})', flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or int(sys.argv[1]) > 2024 or sys.argv[2] not in ('veloci', 'ilbustese'):
        sys.exit(__doc__)
    (veloci if sys.argv[2] == 'veloci' else ilbustese)(int(sys.argv[1]))
