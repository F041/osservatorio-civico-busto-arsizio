"""Analisi quotidiana delle notizie su GitHub Actions (issue #13, decisioni dell'utente del 02/12/2026): fatti di
Sicurezza dal 02/12/2026; temi della Manutenzione e incidenti stradali (fase 2) con gli stessi testi, scaricati una volta.

Il workflow analisi.yml chiama i passi in ordine, ognuno con il solo segreto che gli serve:
1. `scegli-e-scarica <cartella>` (Firestore): gli articoli raccolti negli ultimi GIORNI giorni con almeno una lettura
   (LETTURE) ancora da fare, con il testo scaricato una testata alla volta, con calma, come sul PC. TESTI ha tutti i
   testi, TESTI_LETTURA quelli di ogni lettura. I testi restano nella cartella temporanea del runner e si cancellano
   alla fine: non vanno mai nel repo né su Firestore.
2. Haiku senza strumenti (token di Claude): valutazione/prova_claude.py trova i fatti di Sicurezza;
   valutazione/prova_manutenzione.py e valutazione/prova_incidenti.py i temi e gli incidenti;
   scripts/manutenzione_notizie.py riscrivi toglie nomi, ruoli e partiti dai loro riassunti.
3. `carica <cartella>` (Firestore): scrive i fatti in `notizie_episodi` (scripts/episodi_notizie.py carica), temi e
   incidenti in `manutenzione_mesi` (scripts/manutenzione_notizie.py, solo gli articoli che non ci sono già) e segna le
   letture fatte in `notizie_analizzate`.
4. scripts/riassunti_notizie.py (Firestore e token): riassunti, sottotipi e segni dei fatti nuovi.

`notizie_analizzate` è chiusa al sito come le altre collezioni (firestore.rules nega tutto): un documento per articolo,
con il giorno della raccolta e le letture fatte, niente link né titoli. Un documento senza `letture` è del primo giro,
con la sola Sicurezza. Si cancella dopo MEMORIA_GIORNI.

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
LETTURE = ('sicurezza', 'manutenzione')  # manutenzione = temi e incidenti, con gli stessi testi
TESTI = 'testi-giorno.jsonl'
TESTI_LETTURA = {'sicurezza': 'testi-sicurezza.jsonl', 'manutenzione': 'testi-manutenzione.jsonl'}
RISPOSTE = 'risposte-giorno.jsonl'
MANUTENZIONE = 'manutenzione-giorno.jsonl'
INCIDENTI = 'incidenti-giorno.jsonl'
RIASSUNTI_MANUTENZIONE = 'riassunti-manutenzione-giorno.jsonl'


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
    # Le letture già fatte stanno in notizie_analizzate. La Sicurezza conta come fatta anche per gli articoli che hanno
    # già fatti in notizie_episodi, trovati dal PC: un'analisi nuova che non trova niente li toglierebbe (successo al
    # primo giro del 02/12/2026, 2 articoli, nessuno sulla mappa). Per la Manutenzione lo stesso rischio lo toglie
    # manutenzione_notizie.unisci, che non tocca gli articoli già salvati
    fatte = {}
    memoria, episodi = db.collection(MEMORIA), db.collection(EPISODI)
    for blocco in a_blocchi([id_articolo(a['url']) for a in recenti]):
        for d in db.get_all([memoria.document(x) for x in blocco]):
            if d.exists:
                fatte.setdefault(d.id, set()).update(d.to_dict().get('letture', ['sicurezza']))
        for d in db.get_all([episodi.document(x) for x in blocco], field_paths=['url']):
            if d.exists:
                fatte.setdefault(d.id, set()).add('sicurezza')
    scelti = []
    for a in recenti:
        mancano = [x for x in LETTURE if x not in fatte.get(id_articolo(a['url']), set())]
        if mancano:
            scelti.append({**a, 'mancano': mancano})
    conta = {x: sum(x in a['mancano'] for a in scelti) for x in LETTURE}
    print(f'{len(raccolti)} articoli letti, {len(recenti)} usciti e raccolti negli ultimi giorni, '
          f'{len(scelti)} da analizzare (' + ', '.join(f'{x} {n}' for x, n in conta.items()) + ')', flush=True)
    return scelti


def scarica_testi(articoli, cartella):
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
            riga = {'id': id_testo(a), **{k: v for k, v in a.items() if k != 'mancano'}, 'titolo': titolo, 'testo': testo}
            riga = json.dumps(riga, ensure_ascii=False) + '\n'
            with blocco:
                # TESTI ha tutto; ogni lettura ha il suo file con i soli articoli che le mancano
                for nome in (TESTI, *(TESTI_LETTURA[x] for x in a['mancano'])):
                    with open(cartella / nome, 'a', encoding='utf-8', newline='\n') as f:
                        f.write(riga)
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
    for nome in (TESTI, *TESTI_LETTURA.values()):
        (cartella / nome).unlink(missing_ok=True)
    scelti = da_analizzare(client())
    scarica_testi(scelti, cartella)


def leggi(percorso):
    if not percorso.exists():
        return []
    with open(percorso, encoding='utf-8') as f:
        return [json.loads(r) for r in f if r.strip()]


def letture_fatte(cartella):
    """{id del testo: letture fatte}. Una lettura è fatta se l'articolo ha il testo e Haiku ha risposto senza errori. Per
    la Manutenzione prova_manutenzione.py e prova_incidenti.py scrivono solo gli articoli con una via di Busto e una
    parola del tema: per gli altri non c'è niente da cercare, e la lettura conta come fatta."""
    fatte = {}
    risposte = {r['id']: r for r in leggi(cartella / RISPOSTE)}
    for a in leggi(cartella / TESTI_LETTURA['sicurezza']):
        r = risposte.get(a['id'])
        if a.get('testo') and r and not (r.get('estrazione') or {}).get('errore'):
            fatte.setdefault(a['id'], set()).add('sicurezza')
    errori = {r['id'] for nome in (MANUTENZIONE, INCIDENTI) for r in leggi(cartella / nome)
              if 'errore' in (r.get('estrazione') or {})}
    for a in leggi(cartella / TESTI_LETTURA['manutenzione']):
        if a.get('testo') and a['id'] not in errori:
            fatte.setdefault(a['id'], set()).add('manutenzione')
    return fatte


def carica(cartella):
    from episodi_notizie import carica as carica_episodi
    from manutenzione_notizie import carica as carica_manutenzione
    articoli = {a['id']: a for a in leggi(cartella / TESTI)}
    fatte = letture_fatte(cartella)
    righe = []
    for r in leggi(cartella / RISPOSTE):
        a = articoli.get(r['id'])
        if a and 'sicurezza' in fatte.get(r['id'], ()):
            righe.append({'fonte': a['fonte'], 'url': a['url'], 'pubblicato': a.get('pubblicato') or a['visto'],
                          'episodi': ((r['estrazione'] or {}).get('risposta') or {}).get('episodi', [])})
    print(f'{len(articoli)} articoli scaricati; Sicurezza: {len(righe)} analizzati, '
          f'{sum(len(r["episodi"]) for r in righe)} fatti trovati', flush=True)

    db = client()
    if righe:
        carica_episodi(db, righe)
    letti = sum('manutenzione' in x for x in fatte.values())
    if letti:
        # I file di Haiku mancano se nessun articolo nomina una via di Busto e una parola del tema
        for nome in (MANUTENZIONE, INCIDENTI, RIASSUNTI_MANUTENZIONE):
            (cartella / nome).touch()
        print(f'Manutenzione: {letti} articoli analizzati', flush=True)
        carica_manutenzione(cartella / MANUTENZIONE, cartella / INCIDENTI, cartella / RIASSUNTI_MANUTENZIONE,
                            db=db, solo_nuovi=True)

    from google.cloud.firestore_v1 import ArrayUnion
    from google.cloud.firestore_v1.base_query import FieldFilter
    memoria = db.collection(MEMORIA)
    limite = (adesso() - timedelta(days=MEMORIA_GIORNI)).isoformat(timespec='seconds')
    vecchi = [d.reference for d in memoria.where(filter=FieldFilter('visto', '<', limite)).stream()]
    # Le letture che non erano da fare (l'articolo non è nel loro file) erano già fatte: si scrivono anche quelle, così un
    # documento del primo giro, senza letture e quindi con la sola Sicurezza, non la perde
    per_lettura = {x: {a['id'] for a in leggi(cartella / TESTI_LETTURA[x])} for x in LETTURE}
    operazioni = []
    for i, x in fatte.items():
        gia = {y for y in LETTURE if i not in per_lettura[y]}
        operazioni.append(('set', memoria.document(id_articolo(articoli[i]['url'])),
                           {'visto': articoli[i]['visto'], 'letture': ArrayUnion(sorted(x | gia))}))
    operazioni += [('delete', rif, None) for rif in vecchi]
    for blocco in a_blocchi(operazioni):
        batch = db.batch()
        for tipo, rif, voce in blocco:
            batch.set(rif, voce, merge=True) if tipo == 'set' else batch.delete(rif)
        batch.commit()
    print(f'{len(fatte)} articoli segnati, {len(vecchi)} segni vecchi tolti', flush=True)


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
