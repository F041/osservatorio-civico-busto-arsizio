"""Riassunti, sottotipi e segni dei fatti dalle notizie, per la mappa e la pagina di revisione (revisione.html): 2 o 3
frasi su cosa è successo; per furti e vandalismi il sottotipo (build_notizie.SOTTOTIPI); per tutti i fatti i segni
(build_notizie.SEGNI: alcol, gelosia). Li scrive Haiku con `claude -p` e l'abbonamento (niente API a pagamento). Gira
sul PC, dopo `scripts/episodi_notizie.py carica`, perché servono i testi degli articoli, che restano solo sul PC.

Uso: uv run --no-project --python 3.12 --with google-cloud-firestore==2.34.1 python -I scripts/riassunti_notizie.py \
         <cartella con i testi *.jsonl> <memoria.jsonl> [--paralleli 2] [--rifai-dubbi]

Riassunto e dubbio sono due risposte separate (decisione dell'utente del 04/12/2026): il riassunto c'è sempre quando
l'articolo racconta il fatto, anche se il giorno, la via o il tipo non tornano; il dubbio va dopo, come «Dubbio: …», e
build_notizie.separa_dubbio lo tiene per la revisione. --rifai-dubbi chiede di nuovo i riassunti che sono solo un
dubbio (scritti prima di questa regola).

Lavora solo sui fatti che finiscono sulla mappa e non hanno ancora riassunto, sottotipo o segni: una domanda per fatto,
sul primo articolo (lo stesso che dà l'id al fatto; i fatti già pubblicati tengono il loro, vedi
build_notizie.primo_episodio, per questo legge data/notizie.json e revisione/notizie.tsv dal sito). Le risposte vanno
nel documento Firestore di quell'articolo, campi `riassunti`, `sottotipi` e `segni`, con chiave tipo|via|giorno;
build_notizie.py le mette in data/notizie.json. `memoria.jsonl` tiene le risposte già avute, fuori dal repo: se il giro
si interrompe (limite delle 5 ore) si riparte da lì.
Mai nomi, età o altri dettagli sulle persone: il riassunto è pubblico.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import quota  # noqa: E402  (quote finite spiegate nei log delle Actions)
from avviso_revisione import SITO  # noqa: E402
from build_notizie import (DUBBIO, FINESTRA_GIORNI, NESSUNO, SEGNI, SOTTOTIPI, chiave_riassunto,  # noqa: E402
                           episodi_validi, noti, primo_episodio, revisione, separa_dubbio)
from conciliazione import aggancia_seguiti, carica_mappa, raggruppa  # noqa: E402
from episodi_notizie import (RIASSUNTI, SEGNI as CAMPO_SEGNI, SOTTOTIPI as CAMPO_SOTTOTIPI,  # noqa: E402
                             aggiungi_riassunti, client, esporta, leggi)

MAX_TESTO = 8000
NOMI_TIPI = {'furto': 'furto', 'molestia': 'molestia', 'aggressione': 'aggressione', 'vandalismo': 'vandalismo o degrado',
             'spaccio': 'spaccio', 'insicurezza': 'problemi ricorrenti', 'allagamento': 'allagamento', 'altro': 'altro'}
# Le domande possibili per un fatto, con il campo Firestore dove va la risposta
CAMPI = {'riassunto': RIASSUNTI, 'sottotipo': CAMPO_SOTTOTIPI, 'segni': CAMPO_SEGNI}
PROMPT = """Riassumi un fatto raccontato in un articolo di una testata locale di Busto Arsizio. Il riassunto va in una \
pagina pubblica, accanto al tipo di fatto, e serve a chi controlla che il fatto sia giusto.

- 2 o 3 frasi, al massimo 300 caratteri, in italiano semplice.
- Scrivi cosa è successo e dove di preciso (via, negozio, parco, fermata). Se il testo dice come è finita (arresto,
denuncia, fuga), scrivilo; se non lo dice, non scrivere niente al riguardo.
- Il giorno è già accanto al riassunto: non ripeterlo, e non scrivere "a Busto Arsizio".
- Racconta solo il fatto indicato (tipo, via, giorno). Se l'articolo ne racconta altri, lasciali fuori.
- Mai nomi, età, nazionalità, provenienza, professioni, parentele o altri dettagli sulle persone: scrivi "un uomo", \
"due ragazzi", "una donna". Niente targhe e niente numeri civici.
- Niente citazioni e niente frasi copiate dall'articolo: usa parole tue.

Rispondi con due campi.
- "riassunto": scrivilo sempre se l'articolo racconta il fatto, anche se il giorno, la via o il tipo non tornano del \
tutto. Lascialo vuoto solo se l'articolo non racconta un episodio preciso (una proposta, un accenno generico, un ricordo \
senza data) o se il fatto è fuori da Busto Arsizio.
- "dubbio": vuoto se tutto torna. Altrimenti il motivo in una frase: per esempio l'articolo colloca il fatto in un altro \
giorno o in un'altra via, il fatto è di un altro tipo, l'articolo non racconta un episodio preciso, il fatto è fuori da \
Busto Arsizio. Non ripetere qui il riassunto.
La stazione di Castellanza delle Ferrovienord è nel territorio di Busto Arsizio: un fatto lì non è un dubbio."""
# Decisioni dell'utente del 28/11/2026: nel furto in casa entrano anche box, cantine e parti comuni dei condomini;
# negozio, edificio pubblico e politica aggiunti lo stesso giorno
REGOLE_SOTTOTIPO = {
    'furto': """Sottotipo del furto: "casa" se il furto o il tentato furto è avvenuto in un'abitazione o nelle sue \
pertinenze: appartamento, casa, villa, box o garage, cantina, solaio, parti comuni di un condominio (androne, cortile, \
scale, garage condominiale). "negozio" se è avvenuto in un esercizio aperto al pubblico: negozio, supermercato, centro \
commerciale, bar, ristorante, farmacia, edicola, tabaccheria, distributore (anche i taccheggi alle casse). "pubblico" \
se è avvenuto in un edificio pubblico o nel suo terreno: scuola, asilo, municipio e uffici pubblici, cimitero (anche le \
tombe e le cappelle), ospedale, biblioteca, museo, impianto sportivo del Comune. "nessuno" in tutti gli altri casi: \
aziende, uffici privati, magazzini, chiese, stazioni e treni, cantieri, auto o moto in strada, furti alle persone \
(borseggi, scippi, rapine in strada).""",
    'vandalismo': """Sottotipo del vandalismo o degrado: "rifiuti" se il fatto è un abbandono di rifiuti: sacchi, \
ingombranti, scarti edili, pneumatici, amianto, discariche abusive. "politica" se il danno ha un messaggio politico o \
colpisce una sede politica o sindacale: scritte o simboli politici, svastiche, insulti o minacce a politici, manifesti \
elettorali strappati, danni alla sede di un partito o di un sindacato. "nessuno" per gli altri danneggiamenti e per il \
degrado senza rifiuti abbandonati (scritte senza messaggio politico, vetri rotti, arredi rotti, incendi).""",
}
REGOLE_SEGNI = """Segni del fatto, solo se il testo li dice in modo esplicito per questo fatto (lista vuota se nessuno):
- "alcol": qualcuno coinvolto (chi ha fatto il fatto o chi l'ha subito) era ubriaco, aveva bevuto o era alterato \
dall'alcol, oppure il fatto è nato dal bere (per esempio una lite tra ubriachi). Non vale se l'alcol è solo la merce \
rubata o venduta, o se l'articolo parla di alcol in generale nella zona o in altri fatti.
- "gelosia": il fatto è nato da gelosia o da una persona contesa (per esempio una lite per una donna o per un uomo)."""
PROMPT_SENZA_RIASSUNTO = """Leggi un articolo di una testata locale di Busto Arsizio e rispondi su un fatto già \
individuato (tipo, via e giorno sono indicati). Guarda solo quel fatto, non gli altri dell'articolo."""


def schema(serve, tipo):
    proprieta = {}
    if 'riassunto' in serve:
        proprieta['riassunto'] = {'type': 'string', 'maxLength': 400}
        proprieta['dubbio'] = {'type': 'string', 'maxLength': 300}
    if 'sottotipo' in serve:
        proprieta['sottotipo'] = {'type': 'string', 'enum': [*SOTTOTIPI[tipo], NESSUNO]}
    if 'segni' in serve:
        proprieta['segni'] = {'type': 'array', 'items': {'type': 'string', 'enum': list(SEGNI)}, 'uniqueItems': True}
    return {'type': 'object', 'additionalProperties': False, 'required': list(proprieta), 'properties': proprieta}


def istruzioni(serve, tipo):
    parti = [PROMPT if 'riassunto' in serve else PROMPT_SENZA_RIASSUNTO]
    if 'sottotipo' in serve:
        parti.append(REGOLE_SOTTOTIPO[tipo])
    if 'segni' in serve:
        parti.append(REGOLE_SEGNI)
    return '\n\n'.join(parti)


def testi(cartella):
    """Testi degli articoli per link, da tutti i file .jsonl della cartella che hanno il campo testo."""
    out = {}
    for percorso in sorted(Path(cartella).glob('*.jsonl')):
        with open(percorso, encoding='utf-8') as f:
            for riga in f:
                if '"testo"' not in riga:
                    continue
                try:
                    a = json.loads(riga)
                except json.JSONDecodeError:
                    continue
                if a.get('url') and a.get('testo') and len(a['testo']) > len(out.get(a['url'], {}).get('testo', '')):
                    out[a['url']] = a
    return out


def pubblicati():
    """Id dei fatti già pubblicati o già nella revisione, dal sito."""
    with tempfile.TemporaryDirectory() as tmp:
        for nome in ('data/notizie.json', 'revisione/notizie.tsv'):
            try:
                with urllib.request.urlopen(SITO + nome, timeout=60) as r:
                    (Path(tmp) / Path(nome).name).write_bytes(r.read())
            except urllib.error.HTTPError as err:
                # Il file della revisione non c'è finché non arriva la prima revisione
                if err.code != 404 or nome.endswith('.json'):
                    raise
        return noti(Path(tmp) / 'notizie.json', revisione(Path(tmp) / 'notizie.tsv'))


def solo_dubbio(testo):
    """Un riassunto che non ha parte pubblica, solo la nota «Dubbio»."""
    return bool(testo) and separa_dubbio(testo)[0] is None


def da_fare(righe, ids, rifai_dubbi=False):
    """(articolo, chiave, tipo, via, giorno, domande che mancano) dei fatti sulla mappa."""
    oggi = date.today()
    mappa = carica_mappa()
    gia = {nome: {r['url']: r.get(campo) or {} for r in righe} for nome, campo in CAMPI.items()}
    out = []
    for gruppo in aggancia_seguiti(raggruppa(episodi_validi(righe, mappa, oggi - timedelta(days=FINESTRA_GIORNI), oggi), mappa)):
        _, primo, giorno, via = primo_episodio(gruppo, ids)
        tipo = gruppo[0]['categoria']
        chiave = chiave_riassunto(tipo, via, giorno)
        serve = {nome for nome in CAMPI
                 if (nome != 'sottotipo' or tipo in SOTTOTIPI) and chiave not in gia[nome].get(primo, {})}
        if rifai_dubbi and solo_dubbio(gia['riassunto'].get(primo, {}).get(chiave)):
            serve.add('riassunto')
        if serve:
            out.append((primo, chiave, tipo, via, giorno, serve))
    return out


def chiedi(messaggio, serve, tipo, cartella):
    comando = [shutil.which('claude') or 'claude', '-p', '--model', 'haiku', '--system-prompt', istruzioni(serve, tipo),
               '--json-schema', json.dumps(schema(serve, tipo)), '--output-format', 'json', '--tools', '',
               '--no-session-persistence', '--setting-sources', '', '--strict-mcp-config']
    uscita = subprocess.run(comando, input=messaggio, capture_output=True, text=True, encoding='utf-8',
                            cwd=cartella, timeout=300)
    try:
        r = json.loads(uscita.stdout)
    except json.JSONDecodeError:
        quota.controlla_claude(uscita.stderr or uscita.stdout)
        return None, (uscita.stderr or uscita.stdout)[-200:]
    if r.get('is_error') or 'structured_output' not in r:
        quota.controlla_claude(r.get('result'))
        return None, str(r.get('result'))[-200:]
    risposta = r['structured_output']
    if set(risposta) - {'dubbio'} != serve:
        return None, f'risposta incompleta: {sorted(risposta)}'
    risposta = {k: (sorted(v) if isinstance(v, list) else v.strip()) for k, v in risposta.items()}
    if 'riassunto' in serve:
        # Un campo solo in Firestore, come prima: il riassunto e poi «Dubbio: …» (build_notizie.separa_dubbio)
        riassunto, dubbio = risposta['riassunto'], DUBBIO.sub('', risposta.pop('dubbio', '')).lstrip(' :').strip()
        if DUBBIO.search(riassunto):
            riassunto, dubbio = '', ' '.join(x for x in (DUBBIO.sub('', riassunto).lstrip(' :'), dubbio) if x)
        if not riassunto and not dubbio:
            return None, 'riassunto e dubbio vuoti'
        risposta['riassunto'] = ' '.join(x for x in (riassunto, dubbio and f'Dubbio: {dubbio}') if x)
    return risposta, None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('testi')
    p.add_argument('memoria')
    p.add_argument('--paralleli', type=int, default=2)
    p.add_argument('--rifai-dubbi', action='store_true', help='chiedi di nuovo i riassunti che sono solo un dubbio')
    arg = p.parse_args()

    db = client()
    with tempfile.TemporaryDirectory() as tmp:
        esporta(db, Path(tmp) / 'episodi.jsonl')
        righe = leggi(Path(tmp) / 'episodi.jsonl')
    fatti = da_fare(righe, pubblicati(), arg.rifai_dubbi)
    # memoria: {(url, chiave): {'riassunto': ..., 'sottotipo': ..., 'segni': [...]}}; le righe vecchie non hanno tutto
    memoria = {}
    if Path(arg.memoria).exists():
        for r in leggi(arg.memoria):
            memoria.setdefault((r['url'], r['chiave']), {}).update({k: r[k] for k in CAMPI if k in r})
    if arg.rifai_dubbi:
        for url, chiave, *_ in fatti:
            if solo_dubbio(memoria.get((url, chiave), {}).get('riassunto')):
                del memoria[(url, chiave)]['riassunto']
    articoli = testi(arg.testi)
    domande = []
    for url, chiave, tipo, via, giorno, serve in fatti:
        resta = serve - set(memoria.get((url, chiave), {}))
        if resta and url in articoli:
            domande.append((url, chiave, tipo, via, giorno, resta))
    print(f'{len(fatti)} fatti con qualcosa da chiedere: {len(fatti) - len(domande)} già in memoria o senza testo, '
          f'{len(domande)} da chiedere a Haiku')

    def uno(domanda):
        url, chiave, tipo, via, giorno, serve = domanda
        a = articoli[url]
        messaggio = (f"Fatto: {NOMI_TIPI.get(tipo, tipo)}, in {via}, il {giorno}\n\n"
                     f"Testata: {a.get('fonte')}\nPubblicato: {(a.get('pubblicato') or a.get('visto') or '')[:10]}\n"
                     f"Titolo: {a.get('titolo', '')}\n\nTesto:\n{a['testo'][:MAX_TESTO]}")
        return domanda, *chiedi(messaggio, serve, tipo, cartella)

    cartella = tempfile.mkdtemp(prefix='riassunti-notizie-')
    errori = 0
    with open(arg.memoria, 'a', encoding='utf-8', newline='\n') as f, ThreadPoolExecutor(arg.paralleli) as pool:
        for (url, chiave, *_), risposta, errore in pool.map(uno, domande):
            if errore:
                errori += 1
                # Log delle Actions pubblico: il messaggio di Haiku può contenere pezzi del riassunto
                print(f'ERRORE {chiave}: ' + (quota.tipo_errore(errore) if os.environ.get('GITHUB_ACTIONS') else errore[:100]), flush=True)
                continue
            memoria.setdefault((url, chiave), {}).update(risposta)
            f.write(json.dumps({'url': url, 'chiave': chiave, **risposta}, ensure_ascii=False) + '\n')
            f.flush()
            extra = ([risposta['sottotipo']] if 'sottotipo' in risposta else []) + risposta.get('segni', [])
            print(f"ok {chiave}{' · ' + ', '.join(extra) if extra else ''}", flush=True)

    for nome, campo in CAMPI.items():
        nuovi = {}
        for url, chiave, *_ in fatti:
            if nome in memoria.get((url, chiave), {}):
                nuovi.setdefault(url, {})[chiave] = memoria[(url, chiave)][nome]
        aggiungi_riassunti(db, nuovi, campo)
    if errori:
        print(f'{errori} errori: rilancia lo stesso comando più tardi per finirli')


if __name__ == '__main__':
    sys.exit(main())
