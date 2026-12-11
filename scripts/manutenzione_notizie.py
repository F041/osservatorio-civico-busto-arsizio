"""Temi di manutenzione e incidenti stradali estratti dagli articoli, per la sezione Manutenzione, nella collezione
Firestore `manutenzione_mesi` (chiusa al sito come le altre: firestore.rules nega tutto). L'estrazione gira sul PC con
Haiku e l'abbonamento (valutazione/prova_manutenzione.py e valutazione/prova_incidenti.py, sugli stessi testi delle
notizie); la pubblicazione del sito (.github/workflows/pubblica.yml) legge da qui e costruisce data/manutenzione.json e
data/incidenti.json, che non vanno mai nel repo.

Uso, sul PC (gcloud):
  uv run --no-project --python 3.12 python -I scripts/manutenzione_notizie.py riscrivi MANUTENZIONE.jsonl INCIDENTI.jsonl MEMORIA.jsonl
  uv run --no-project --python 3.12 --with google-cloud-firestore==2.34.1 python -I scripts/manutenzione_notizie.py \
      carica MANUTENZIONE.jsonl INCIDENTI.jsonl MEMORIA.jsonl
Sulle Actions:
  GOOGLE_APPLICATION_CREDENTIALS=chiave.json python scripts/manutenzione_notizie.py esporta MANUTENZIONE.jsonl INCIDENTI.jsonl

riscrivi: i riassunti di Haiku a volte nominano persone, ruoli o partiti, che sul sito non vanno mai (CLAUDE.md). Haiku li
  riscrive tutti, a gruppi, con regole strette; poi un controllo fisso (CONTROLLO) scarta quelli che nominano ancora
  ruoli, partiti o età. MEMORIA.jsonl, fuori dal repo, tiene originale e riscritto: un riassunto si riscrive una volta.
carica: un documento per mese di uscita degli articoli, con i soli articoli che hanno almeno un episodio: id, testata,
  giorno, link e gli episodi con il riassunto riscritto. Mai titoli o testi. Il link c'è dal 01/12/2026 (decisione
  dell'utente: serve alla revisione e a chi legge, come nella mappa di Sicurezza). Un riassunto non ancora riscritto, o
  scartato dal controllo, non si carica. Si scrivono solo i mesi cambiati; i mesi oltre CONSERVAZIONE_GIORNI si tolgono.
  Dal 02/12/2026 scrivono anche le Actions (scripts/analisi_giornaliera.py, articoli nuovi di ogni giorno): carica
  unisce, non sostituisce (unisci).
esporta: le righe nel formato dei file di Haiku, che scripts/build_manutenzione.py e scripts/build_incidenti.py leggono.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import quota  # noqa: E402  (quote finite spiegate nei log delle Actions)
from raccogli_notizie import CONSERVAZIONE_GIORNI, a_blocchi  # noqa: E402

COLLEZIONE = 'manutenzione_mesi'
GRUPPO = 25
PARALLELI = 2

PROMPT = """Riscrivi dei riassunti di fatti di Busto Arsizio (manutenzione della città, lavori pubblici, incidenti
stradali). Vanno in una pagina pubblica che riporta solo fatti, senza dire chi ha ragione.

- Tieni il fatto, il luogo (vie, piazze, parchi, edifici, fermate) e i numeri (euro, date, feriti), senza aggiungere niente.
- Mai nomi o cognomi di persone, nemmeno di politici, tecnici o sacerdoti. Le vie e i luoghi che portano un nome di
persona restano come sono (via Quintino Sella, viale Don Minzoni, piazza Vittorio Emanuele II).
- Mai partiti, liste, maggioranza, opposizione, centrodestra o centrosinistra.
- Mai ruoli di persone: al posto di sindaco, assessore, giunta, dirigente o ufficio scrivi "il Comune"; al posto di
consigliere o consigliera scrivi "in consiglio comunale"; al posto di autrici e autori di post o lettere scrivi
"una residente", "dei residenti" o "un lettore".
- Mai età, nazionalità, professioni, parentele, targhe o numeri civici: "un uomo", "una ragazza", "un ciclista".
- Niente giudizi e niente citazioni.
- Stessa lunghezza o più breve, italiano semplice.

Rispondi con un elemento per ogni riassunto, con lo stesso numero."""

SCHEMA = {
    'type': 'object',
    'properties': {'riassunti': {'type': 'array', 'items': {
        'type': 'object',
        'properties': {'n': {'type': 'integer'}, 'testo': {'type': 'string'}},
        'required': ['n', 'testo'],
    }}},
    'required': ['riassunti'],
}

# Controllo fisso dopo Haiku: ruoli, partiti ed età. Le vie con un titolo (viale Don Minzoni) o con il nome di un
# partito (via Fratelli d'Italia, via Lega Lombarda) si tolgono prima. Provato l'11/12/2026 su tutte le vie di
# data/zone-vie.json: nessuna fa più scattare il controllo.
VIE = re.compile(r"\b(via|viale|piazza|piazzetta|piazzale|largo|corso|vicolo|parco|scuola|istituto|oratorio)\s+(don|"
                 r"monsignor|mons\.|san|santa|sant'|beato|beata|papa|cardinale|fratelli d.italia|lega lombarda)\b",
                 re.I)
CONTROLLO = re.compile(
    r"\b(sindac[oa]|vicesindac|assessor|consiglier[ea]|giunta|presidente|segretari[oa]|deputat|senator|parlamentar|"
    r"onorevole|candidat|lega|fratelli d.italia|forza italia|pd|partito democratico|movimento 5 stelle|m5s|"
    r"italia viva|avs|centrodestra|centrosinistra|maggioranza|opposizione|minoranza|lista civica|don|monsignor|"
    r"\d{1,3}enne|di \d{1,3} anni)\b", re.I)


def chiave(testo):
    return hashlib.sha1(testo.encode('utf-8')).hexdigest()[:16]


def problema(testo):
    """Il motivo per cui un riassunto non può andare sul sito, o None."""
    m = CONTROLLO.search(VIE.sub(' ', testo))
    return m.group(0) if m else None


def leggi(percorso):
    """L'ultima risposta per articolo: i file di Haiku si allungano a ogni giro e un articolo può ripetersi."""
    ultimi = {}
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            if riga.strip():
                r = json.loads(riga)
                ultimi[r['id']] = r
    return list(ultimi.values())


def episodi(articolo):
    return ((articolo.get('estrazione') or {}).get('risposta') or {}).get('episodi') or []


def leggi_memoria(percorso):
    memoria = {}
    if Path(percorso).exists():
        with open(percorso, encoding='utf-8') as f:
            for riga in f:
                if riga.strip():
                    r = json.loads(riga)
                    memoria[r['chiave']] = r
    return memoria


def chiedi_haiku(testi):
    messaggio = '\n'.join(f'{n}. {t}' for n, t in enumerate(testi, 1))
    comando = [shutil.which('claude') or 'claude', '-p', '--model', 'haiku', '--system-prompt', PROMPT,
               '--json-schema', json.dumps(SCHEMA), '--output-format', 'json', '--tools', '',
               '--no-session-persistence', '--setting-sources', '', '--strict-mcp-config']
    # Da una cartella vuota, così Claude Code non legge le istruzioni del repo
    with tempfile.TemporaryDirectory() as vuota:
        uscita = subprocess.run(comando, input=messaggio, capture_output=True, text=True, encoding='utf-8',
                                cwd=vuota, timeout=600)
    try:
        r = json.loads(uscita.stdout)
    except json.JSONDecodeError:
        quota.controlla_claude(uscita.stderr or uscita.stdout)
        return None, (uscita.stderr or uscita.stdout)[-200:]
    if r.get('is_error') or 'structured_output' not in r:
        quota.controlla_claude(r.get('result'))
        return None, str(r.get('result'))[-200:]
    nuovi = {x['n']: x['testo'].strip() for x in r['structured_output']['riassunti']}
    if set(nuovi) != set(range(1, len(testi) + 1)) or not all(nuovi.values()):
        return None, f'risposta incompleta: {len(nuovi)} su {len(testi)}'
    return [nuovi[n] for n in range(1, len(testi) + 1)], None


def riscrivi(manutenzione, incidenti, percorso_memoria):
    memoria = leggi_memoria(percorso_memoria)
    tutti = {e['riassunto'] for p in (manutenzione, incidenti) for a in leggi(p) for e in episodi(a) if e.get('riassunto')}
    da_fare = sorted(t for t in tutti if chiave(t) not in memoria)
    print(f'{len(tutti)} riassunti, {len(da_fare)} da riscrivere')
    gruppi = [da_fare[i:i + GRUPPO] for i in range(0, len(da_fare), GRUPPO)]
    scartati = errori = 0

    def uno(gruppo):
        return gruppo, *chiedi_haiku(gruppo)

    with open(percorso_memoria, 'a', encoding='utf-8', newline='\n') as f, ThreadPoolExecutor(PARALLELI) as pool:
        for gruppo, nuovi, errore in pool.map(uno, gruppi):
            if errore:
                errori += 1
                # Log delle Actions pubblico: il messaggio può contenere riassunti con nomi
                print('errore:', '' if os.environ.get('GITHUB_ACTIONS') else errore)
                continue
            for originale, nuovo in zip(gruppo, nuovi):
                motivo = problema(nuovo)
                scartati += bool(motivo)
                # Un riassunto che non passa il controllo resta in memoria senza testo: sul sito non va
                f.write(json.dumps({'chiave': chiave(originale), 'originale': originale,
                                    'riscritto': None if motivo else nuovo, 'motivo': motivo}, ensure_ascii=False) + '\n')
            f.flush()
    print(f'Fatto: {len(gruppi) - errori} gruppi su {len(gruppi)}, {scartati} riassunti scartati dal controllo'
          + (f'; {errori} gruppi con errore, da rilanciare' if errori else ''))


def mesi_da_caricare(manutenzione, incidenti, memoria, limite):
    """{mese: {'articoli': [...]}}: per articolo id, testata, link, giorno e gli episodi con il riassunto riscritto."""
    articoli = {}
    mancanti = 0
    for campo, percorso in (('manutenzione', manutenzione), ('incidenti', incidenti)):
        for a in leggi(percorso):
            if (a.get('pubblicato') or '')[:10] < limite:
                continue
            lista = []
            for e in episodi(a):
                e = dict(e)
                if e.get('riassunto'):
                    voce = memoria.get(chiave(e['riassunto']))
                    if voce is None:
                        mancanti += 1
                    e['riassunto'] = (voce or {}).get('riscritto')
                # Le scadenze sono brevi e Haiku non le riscrive: passano solo dal controllo fisso
                if e.get('scadenza') and problema(e['scadenza']):
                    e['scadenza'] = None
                lista.append(e)
            if lista:
                v = articoli.setdefault(a['id'], {'id': a['id'], 'fonte': a['fonte'], 'url': a['url'],
                                                  'pubblicato': a['pubblicato'][:10]})
                v[campo] = lista
    mesi = {}
    for v in sorted(articoli.values(), key=lambda x: (x['pubblicato'], x['id'])):
        mesi.setdefault(v['pubblicato'][:7], {'articoli': []})['articoli'].append(v)
    return mesi, mancanti


def client():
    """Come scripts/episodi_notizie.py: sulle Actions la chiave dell'account di servizio, sul PC l'accesso gcloud."""
    import os
    from raccogli_notizie import PROJECT_ID, client_firestore
    if os.environ.get('GOOGLE_APPLICATION_CREDENTIALS'):
        return client_firestore()
    from google.cloud import firestore
    from google.oauth2.credentials import Credentials
    gcloud = shutil.which('gcloud') or shutil.which('gcloud.cmd')
    token = subprocess.run([gcloud, 'auth', 'print-access-token'], capture_output=True, text=True, check=True).stdout.strip()
    return firestore.Client(project=PROJECT_ID, credentials=Credentials(token))


def analizzati(*percorsi):
    """Id degli articoli letti senza errore in tutti i file: per questi la lettura nuova vale più di quella salvata."""
    ok, errori = set(), set()
    for percorso in percorsi:
        for a in leggi(percorso):
            (errori if 'errore' in (a.get('estrazione') or {}) else ok).add(a['id'])
    return ok - errori


def unisci(raccolta, mesi, letti, solo_nuovi):
    """Scrive i mesi uniti a quelli già su Firestore. Il PC e le Actions (analisi.yml, dal 02/12/2026) scrivono nella
    stessa collezione, ognuno con i suoi articoli: nessuno dei due deve togliere quelli dell'altro.
    - PC (solo_nuovi falso): per gli articoli che ha letto vale la lettura del PC, anche quando non trova più niente;
      gli altri articoli salvati restano.
    - Actions (solo_nuovi vero): si aggiungono solo gli articoli che non ci sono già. Un articolo già salvato l'ha letto
      il PC, spesso con più contesto: una lettura nuova che non trova niente non deve toglierlo."""
    limite = (datetime.now(timezone.utc) - timedelta(days=CONSERVAZIONE_GIORNI)).date().isoformat()
    salvati = {d.id: d.to_dict() for d in raccolta.stream()}
    operazioni, aggiunti = [], 0
    for m in sorted(set(mesi) | set(salvati)):
        remoti = (salvati.get(m) or {}).get('articoli', [])
        locali = mesi.get(m, {}).get('articoli', [])
        if solo_nuovi:
            presenti = {a['id'] for a in remoti}
            nuovi = [a for a in locali if a['id'] not in presenti]
            tenuti = remoti + nuovi
            aggiunti += len(nuovi)
        else:
            sostituiti = letti | {a['id'] for a in locali}
            tenuti = [a for a in remoti if a['id'] not in sostituiti] + locali
        tenuti = [a for a in tenuti if a['pubblicato'] >= limite]
        tenuti.sort(key=lambda a: (a['pubblicato'], a['id']))
        voce = {'articoli': tenuti}
        if not tenuti:
            if m in salvati:
                operazioni.append(('delete', m, None))
        elif salvati.get(m) != voce:
            operazioni.append(('set', m, voce))
    for blocco in a_blocchi(operazioni):
        batch = raccolta._client.batch()
        for tipo, m, v in blocco:
            if tipo == 'set':
                batch.set(raccolta.document(m), v)
            else:
                batch.delete(raccolta.document(m))
        batch.commit()
    scritti = sum(t == 'set' for t, _, _ in operazioni)
    return scritti, len(operazioni) - scritti, aggiunti


def carica(manutenzione, incidenti, percorso_memoria, db=None, solo_nuovi=False):
    limite = (datetime.now(timezone.utc) - timedelta(days=CONSERVAZIONE_GIORNI)).date().isoformat()
    mesi, mancanti = mesi_da_caricare(manutenzione, incidenti, leggi_memoria(percorso_memoria), limite)
    if mancanti:
        print(f'{mancanti} riassunti non ancora riscritti: vanno su senza riassunto. Lancia prima "riscrivi".')
    raccolta = (db or client()).collection(COLLEZIONE)
    scritti, tolti, aggiunti = unisci(raccolta, mesi, analizzati(manutenzione, incidenti), solo_nuovi)
    print(f'{scritti} mesi scritti, {tolti} tolti; '
          f'{sum(len(v["articoli"]) for v in mesi.values())} articoli letti con episodi dal {limite}'
          + (f', {aggiunti} nuovi' if solo_nuovi else ''), flush=True)


def esporta(manutenzione, incidenti):
    righe = {'manutenzione': [], 'incidenti': []}
    for d in client().collection(COLLEZIONE).stream():
        for a in d.to_dict()['articoli']:
            for campo in righe:
                if a.get(campo):
                    righe[campo].append({'id': a['id'], 'fonte': a['fonte'], 'url': a.get('url'), 'pubblicato': a['pubblicato'],
                                         'estrazione': {'risposta': {'episodi': a[campo]}}})
    for campo, percorso in (('manutenzione', manutenzione), ('incidenti', incidenti)):
        with open(percorso, 'w', encoding='utf-8', newline='\n') as f:
            for r in sorted(righe[campo], key=lambda x: (x['pubblicato'], x['id'])):
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(f'Esportati {len(righe["manutenzione"])} articoli con temi e {len(righe["incidenti"])} con incidenti')


if __name__ == '__main__':
    comandi = {'riscrivi': (riscrivi, 3), 'carica': (carica, 3), 'esporta': (esporta, 2)}
    if len(sys.argv) < 2 or sys.argv[1] not in comandi or len(sys.argv) != comandi[sys.argv[1]][1] + 2:
        sys.exit(__doc__)
    comandi[sys.argv[1]][0](*sys.argv[2:])
