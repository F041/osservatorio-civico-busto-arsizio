"""Prova del motore delle notizie con Claude da Claude Code (`claude -p`), con l'abbonamento: niente API a pagamento.

Uso: uv run --no-project --python 3.12 python -I valutazione/prova_claude.py valutazione/dati/campione.jsonl \
         valutazione/dati/risposte-vie-haiku.jsonl [--modello haiku] [--paralleli 4]

Due passi, come nella pipeline:
1. filtro delle vie (scripts/vie_busto.py): l'articolo passa se nomina Busto e almeno una sua via o un suo luogo;
2. estrazione col modello, solo sugli articoli passati. Il campo `via` può essere solo una delle vie trovate.
Le chiamate partono da una cartella vuota, senza strumenti, impostazioni o server MCP, e non lasciano sessioni
salvate. Se il file di uscita esiste già, salta gli articoli fatti senza errori (si può riprendere).

L'abbonamento è lo stesso dell'analisi quotidiana del sito (analisi.yml, che usa questo file). Dal 13 al 16/12/2026 i
recuperi sul PC hanno finito la quota settimanale e il sito è rimasto quattro giorni senza fatti nuovi. Per questo,
solo sul PC (non nelle Actions):
- si parte solo se l'ultima analisi del sito è riuscita da meno di ORE_DOPO_IL_SITO ore (--subito per saltare il
  controllo);
- alla prima risposta «quota finita» il giro si ferma invece di provare tutti gli articoli.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

QUI = Path(__file__).parent
sys.path.insert(0, str(QUI.parent / 'scripts'))
import quota  # noqa: E402  (quote finite spiegate nei log delle Actions)
from vie_busto import Stradario, togli_copie  # noqa: E402

MAX_TESTO = 8000
CATEGORIE = ['furto', 'molestia', 'aggressione', 'vandalismo', 'spaccio', 'insicurezza', 'allagamento', 'altro']
FASCE = ['mattina', 'pomeriggio', 'sera', 'notte']
FATTORI = ['illuminazione', 'isolata', 'persone-moleste', 'degrado', 'trasporti', 'nessuno-intorno']

# Il log delle Actions è pubblico: lì l'errore di Haiku non si stampa, perché può contenere pezzi della risposta
# o dell'articolo
PUBBLICO = bool(os.environ.get('GITHUB_ACTIONS'))
REPO_SITO = 'F041/osservatorio-civico-busto-arsizio'
ORE_DOPO_IL_SITO = 20
ferma = threading.Event()


def sito_servito():
    """True se l'ultima analisi del sito è finita bene da meno di ORE_DOPO_IL_SITO ore; con gh che non risponde si
    va avanti, dicendolo."""
    try:
        uscita = subprocess.run([shutil.which('gh') or 'gh', 'run', 'list', '-R', REPO_SITO, '--workflow', 'analisi.yml',
                                 '--limit', '1', '--json', 'status,conclusion,updatedAt'],
                                capture_output=True, text=True, encoding='utf-8', timeout=60, check=True)
        ultima = json.loads(uscita.stdout)[0]
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        print(f'Non riesco a leggere lo stato dell\'analisi del sito ({type(e).__name__}): vado avanti', flush=True)
        return True
    ore = (datetime.now(timezone.utc) - datetime.fromisoformat(ultima['updatedAt'].replace('Z', '+00:00'))).total_seconds() / 3600
    if ultima['status'] == 'completed' and ultima['conclusion'] == 'success' and ore < ORE_DOPO_IL_SITO:
        return True
    stato = ultima['conclusion'] or ultima['status']
    print(f'Haiku sul PC in pausa: l\'ultima analisi del sito è «{stato}» di {ore:.0f} ore fa. Si riprende dopo la '
          f'prossima riuscita (o con --subito)', flush=True)
    return False


def schema(vie):
    nomi = [v['nome'] for v in vie]
    return {
        'type': 'object', 'additionalProperties': False, 'required': ['episodi', 'scarto'],
        'properties': {
            'episodi': {'type': 'array', 'items': {
                'type': 'object', 'additionalProperties': False,
                'required': ['categoria', 'data', 'fascia', 'via', 'incrocio', 'luogo', 'fattori', 'seguito'],
                'properties': {
                    'categoria': {'enum': CATEGORIE},
                    'data': {'type': ['string', 'null'], 'pattern': r'^\d{4}-\d{2}-\d{2}$'},
                    'fascia': {'enum': FASCE + [None]},
                    'via': {'enum': nomi},
                    'incrocio': {'enum': nomi + [None]},
                    'luogo': {'type': ['string', 'null'], 'maxLength': 80},
                    'fattori': {'type': 'array', 'items': {'enum': FATTORI}},
                    'seguito': {'type': 'boolean'},
                }}},
            'scarto': {'type': ['string', 'null'], 'maxLength': 160},
        },
    }


def chiedi(modello, prompt, sch, messaggio, cartella):
    comando = [shutil.which('claude') or 'claude', '-p', '--model', modello, '--system-prompt', prompt,
               '--json-schema', json.dumps(sch), '--output-format', 'json', '--tools', '',
               '--no-session-persistence', '--setting-sources', '', '--strict-mcp-config']
    inizio = time.monotonic()
    uscita = subprocess.run(comando, input=messaggio, capture_output=True, text=True, encoding='utf-8',
                            cwd=cartella, timeout=300)
    secondi = round(time.monotonic() - inizio, 1)
    try:
        r = json.loads(uscita.stdout)
    except json.JSONDecodeError:
        quota.controlla_claude(uscita.stderr or uscita.stdout)
        return {'errore': (uscita.stderr or uscita.stdout)[-300:], 'secondi': secondi}
    if r.get('is_error') or 'structured_output' not in r:
        quota.controlla_claude(r.get('result'))
        return {'errore': str(r.get('result'))[-300:], 'secondi': secondi}
    return {'risposta': r['structured_output'], 'secondi': secondi, 'costo_listino': r.get('total_cost_usd')}


def analizza(a, modello, prompt, stradario, cartella):
    if ferma.is_set():
        return None
    pulito, vie = stradario.filtro(a)
    riga = {'id': a['id'], 'modello': modello, 'vie': [v['nome'] for v in vie]}
    if not a.get('testo'):
        riga['senza_testo'] = True
    if not vie:
        return riga | {'estrazione': None}
    elenco = '\n'.join(f"- {v['nome']}" + (' (nome ambiguo nello stradario)' if v['ambigua'] else '') for v in vie)
    messaggio = (f"Testata: {a['fonte']}\nPubblicato: {(a.get('pubblicato') or a['visto'])[:10]}\n"
                 f"Titolo: {a['titolo']}\nVie e luoghi di Busto nel testo:\n{elenco}\n\nTesto:\n{pulito[:MAX_TESTO]}")
    return riga | {'estrazione': chiedi(modello, prompt, schema(vie), messaggio, cartella)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('campione')
    p.add_argument('uscita')
    p.add_argument('--modello', default='haiku')
    p.add_argument('--paralleli', type=int, default=4)
    p.add_argument('--subito', action='store_true', help="sul PC: non aspettare l'analisi del sito")
    arg = p.parse_args()
    if not PUBBLICO and not arg.subito and not sito_servito():
        return 0

    prompt = (QUI / 'prompt_estrazione.md').read_text(encoding='utf-8')
    stradario = Stradario()
    # Solo le righe complete: il file dei testi può essere ancora in scrittura
    articoli = togli_copie(json.loads(r) for r in open(arg.campione, encoding='utf-8') if r.endswith('\n') and r.strip())
    fatte = []
    if Path(arg.uscita).exists():
        fatte = [json.loads(r) for r in open(arg.uscita, encoding='utf-8') if r.strip()]
        fatte = [r for r in fatte if not (r['estrazione'] or {}).get('errore')]
        # Un articolo analizzato senza testo si rifà se nel frattempo il testo è arrivato
        testi = {a['id']: a.get('testo') for a in articoli}
        fatte = [r for r in fatte if not (r.get('senza_testo') and testi.get(r['id']))]
    noti = {r['id'] for r in fatte}
    da_fare = [a for a in articoli if a['id'] not in noti]
    print(f'{len(da_fare)} articoli da analizzare con {arg.modello}')

    cartella = tempfile.mkdtemp(prefix='prova-notizie-')
    # Si scrive in un file a parte che sostituisce quello vecchio solo alla fine: il 26/11/2026 il disco pieno ha
    # svuotato il file delle risposte, che veniva riscritto da capo. Con un errore di scrittura il file vecchio resta
    # com'era; con un'interruzione (Ctrl+C) si tiene quello che è già stato analizzato
    nuovo = Path(arg.uscita + '.nuovo')
    errori = risposte = 0
    try:
        with open(nuovo, 'w', encoding='utf-8', newline='\n') as f, ThreadPoolExecutor(arg.paralleli) as pool:
            for r in fatte:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
            for r in pool.map(lambda a: analizza(a, arg.modello, prompt, stradario, cartella), da_fare):
                if r is None:
                    continue  # saltato dopo la quota finita: si rifà al giro dopo
                est = r['estrazione']
                if not PUBBLICO and est and quota.tipo_errore(est.get('errore')) == 'quota finita':
                    if not ferma.is_set():
                        print(f"Quota finita ({est['errore'][:80]}): mi fermo, si riprende al giro dopo", flush=True)
                    ferma.set()
                    continue  # non si scrive: l'articolo resta da fare
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
                f.flush()
                errori += bool(est and 'errore' in est)
                risposte += bool(est and 'errore' not in est)
                stato = ('filtrato' if est is None else 'ERRORE ' + (quota.tipo_errore(est['errore']) if PUBBLICO else est['errore'][:80]) if 'errore' in est
                         else f"episodi={len(est['risposta']['episodi'])} in {est['secondi']}s")
                print(f"{r['id']} {stato}", flush=True)
    except OSError:
        nuovo.unlink(missing_ok=True)
        raise
    finally:
        if nuovo.exists():
            os.replace(nuovo, arg.uscita)
    # Dal 06/12 al 10/12/2026 Haiku non ha risposto a nessun articolo (molto probabilmente il token) e il workflow è rimasto verde:
    # nessuno se n'è accorto. Ora, se non risponde mai, il passo fallisce e GitHub manda la mail del workflow fallito.
    # Gli articoli con un errore si riprendono al giro dopo (analisi_giornaliera.py guarda gli ultimi 7 giorni)
    if errori and not risposte:
        quota.annota('Haiku non ha risposto', f'Nessuna risposta di Haiku su {errori} articoli: niente fatti nuovi '
                     'oggi. Il tipo di errore è scritto accanto a ogni articolo nel log.')
        return 1


if __name__ == '__main__':
    sys.exit(main())
