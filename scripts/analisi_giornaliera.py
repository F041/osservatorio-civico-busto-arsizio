"""Analisi quotidiana delle notizie di Sicurezza su GitHub Actions (issue #13, decisioni dell'utente del 02/12/2026):
prima solo la Sicurezza, la Manutenzione resta sul PC finché questa non gira bene da sola.

Il workflow analisi.yml chiama i passi in ordine, ognuno con il solo segreto che gli serve:
1. `scegli-e-scarica <cartella>` (Firestore): gli articoli raccolti negli ultimi GIORNI giorni e non ancora analizzati,
   con il testo scaricato una testata alla volta, con calma, come sul PC. I testi restano nella cartella temporanea del
   runner e si cancellano alla fine: non vanno mai nel repo né su Firestore.
2. valutazione/prova_claude.py (token di Claude): Haiku senza strumenti trova i fatti.
3. `carica <cartella>` (Firestore): scrive i fatti in `notizie_episodi` (scripts/episodi_notizie.py carica) e segna gli
   articoli fatti in `notizie_analizzate`.
4. scripts/riassunti_notizie.py (Firestore e token): riassunti, sottotipi e segni dei fatti nuovi.

`notizie_analizzate` è chiusa al sito come le altre collezioni (firestore.rules nega tutto): un documento per articolo,
con il solo giorno della raccolta, niente link né titoli. Si cancella dopo MEMORIA_GIORNI.

Il log di un repo pubblico è pubblico: si stampano solo numeri e testate, mai link, titoli o testi.
"""
import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from episodi_notizie import COLLEZIONE as EPISODI, client  # noqa: E402
from raccogli_notizie import COLLEZIONE, a_blocchi, id_articolo, scarica_entro  # noqa: E402

# Articoli raccolti negli ultimi GIORNI giorni: un giro saltato da GitHub si recupera il giorno dopo, e un articolo
# rimasto senza testo si riprova
GIORNI = 7
# Uscito da non più di USCITA_GIORNI: il recupero dello storico mette nella stessa collezione articoli vecchi, con la
# data di raccolta di oggi; quelli li analizza il PC
USCITA_GIORNI = 14
MEMORIA = 'notizie_analizzate'
MEMORIA_GIORNI = 30
# ilBustese rallenta le richieste in blocco: una alla volta e con una pausa lunga; le altre testate più svelte
PAUSE = {'ilbustese': 10}
PAUSA = 2
TESTI = 'testi-giorno.jsonl'
RISPOSTE = 'risposte-giorno.jsonl'


def adesso():
    return datetime.now(timezone.utc)


def id_testo(a):
    """Lo stesso id del recupero dello storico (valutazione/prepara_campione.py), così i file si possono unire."""
    return ('y' if a['fonte'] == 'ilbustese' else 'z') + hashlib.sha1(a['url'].encode()).hexdigest()[:10]


def da_analizzare(db):
    from google.cloud.firestore_v1.base_query import FieldFilter
    ora = adesso()
    da = (ora - timedelta(days=GIORNI)).isoformat(timespec='seconds')
    uscita = (ora - timedelta(days=USCITA_GIORNI)).date().isoformat()
    # Per data di uscita e non di raccolta: il recupero dello storico aggiunge ogni giorno migliaia di articoli vecchi
    # con la raccolta di oggi, e leggerli tutti consumerebbe la quota gratuita (50.000 letture al giorno). Gli articoli
    # senza data di uscita (la pagina del tag di VareseNews) sono poche centinaia
    articoli = db.collection(COLLEZIONE)
    raccolti = {d.id: d.to_dict() for q in (FieldFilter('pubblicato', '>=', uscita), FieldFilter('pubblicato', '==', None))
                for d in articoli.where(filter=q).stream()}
    recenti = [a for a in raccolti.values() if a['visto'] >= da and (a.get('pubblicato') or a['visto'])[:10] >= uscita]
    # Saltati anche gli articoli che hanno già fatti in notizie_episodi, trovati dal PC: un'analisi nuova che non trova
    # niente li toglierebbe (successo al primo giro del 02/12/2026, 2 articoli, nessuno sulla mappa)
    fatti = set()
    for collezione in (MEMORIA, EPISODI):
        raccolta = db.collection(collezione)
        for blocco in a_blocchi([raccolta.document(id_articolo(a['url'])) for a in recenti]):
            fatti |= {d.id for d in db.get_all(blocco, field_paths=['url']) if d.exists}
    scelti = [a for a in recenti if id_articolo(a['url']) not in fatti]
    print(f'{len(raccolti)} articoli letti, {len(recenti)} usciti e raccolti negli ultimi giorni, '
          f'{len(recenti) - len(scelti)} già analizzati, {len(scelti)} da analizzare', flush=True)
    return scelti


def scarica_testi(articoli, percorso):
    import trafilatura
    blocco = threading.Lock()
    conta = {}

    def leggi(a):
        try:
            pagina = scarica_entro(a['url']).decode('utf-8', errors='replace')
            testo = trafilatura.extract(pagina, include_comments=False, include_tables=False) or ''
            meta = trafilatura.extract_metadata(pagina)
            return testo, (meta.title if meta and meta.title else '')
        except Exception as err:
            # Solo il tipo dell'errore: il messaggio può contenere il link, che contiene il titolo
            print(f'{a["fonte"]}: errore {type(err).__name__}', flush=True)
            return '', ''

    def una_testata(gruppo):
        for a in gruppo:
            testo, titolo = leggi(a)
            riga = {'id': id_testo(a), **a, 'titolo': titolo, 'testo': testo}
            with blocco, open(percorso, 'a', encoding='utf-8', newline='\n') as f:
                f.write(json.dumps(riga, ensure_ascii=False) + '\n')
                n = conta.setdefault(a['fonte'], [0, 0])
                n[0] += 1
                n[1] += bool(testo)
            time.sleep(PAUSE.get(a['fonte'], PAUSA))

    gruppi = {}
    for a in articoli:
        gruppi.setdefault(a['fonte'], []).append(a)
    with ThreadPoolExecutor(max_workers=len(gruppi) or 1) as pool:
        list(pool.map(una_testata, gruppi.values()))
    for fonte, (letti, pieni) in sorted(conta.items()):
        print(f'{fonte}: {pieni} testi su {letti}', flush=True)


def scegli_e_scarica(cartella):
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / TESTI).unlink(missing_ok=True)
    scelti = da_analizzare(client())
    scarica_testi(scelti, cartella / TESTI)


def leggi(percorso):
    if not percorso.exists():
        return []
    with open(percorso, encoding='utf-8') as f:
        return [json.loads(r) for r in f if r.strip()]


def carica(cartella):
    from episodi_notizie import carica as carica_episodi
    articoli = {a['id']: a for a in leggi(cartella / TESTI)}
    righe, fatti = [], []
    for r in leggi(cartella / RISPOSTE):
        a = articoli.get(r['id'])
        est = r.get('estrazione')
        # Senza testo o con un errore di Haiku l'articolo non si segna: si riprova al giro dopo
        if not a or not a.get('testo') or (est or {}).get('errore'):
            continue
        episodi = ((est or {}).get('risposta') or {}).get('episodi', [])
        righe.append({'fonte': a['fonte'], 'url': a['url'], 'pubblicato': a.get('pubblicato') or a['visto'],
                      'episodi': episodi})
        fatti.append(a)
    print(f'{len(articoli)} articoli scaricati, {len(fatti)} analizzati, '
          f'{sum(len(r["episodi"]) for r in righe)} fatti trovati', flush=True)

    db = client()
    if righe:
        carica_episodi(db, righe)
    memoria = db.collection(MEMORIA)
    limite = (adesso() - timedelta(days=MEMORIA_GIORNI)).isoformat(timespec='seconds')
    from google.cloud.firestore_v1.base_query import FieldFilter
    vecchi = [d.reference for d in memoria.where(filter=FieldFilter('visto', '<', limite)).stream()]
    operazioni = [('set', memoria.document(id_articolo(a['url'])), {'visto': a['visto']}) for a in fatti]
    operazioni += [('delete', rif, None) for rif in vecchi]
    for blocco in a_blocchi(operazioni):
        batch = db.batch()
        for tipo, rif, voce in blocco:
            batch.set(rif, voce) if tipo == 'set' else batch.delete(rif)
        batch.commit()
    print(f'{len(fatti)} articoli segnati come analizzati, {len(vecchi)} segni vecchi tolti', flush=True)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ('scegli-e-scarica', 'carica'):
        sys.exit('Uso: python scripts/analisi_giornaliera.py scegli-e-scarica|carica <cartella>')
    cartella = Path(sys.argv[2])
    if sys.argv[1] == 'scegli-e-scarica':
        scegli_e_scarica(cartella)
    else:
        carica(cartella)


if __name__ == '__main__':
    main()
