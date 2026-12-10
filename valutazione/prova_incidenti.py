"""Prova: incidenti stradali dagli articoli locali con Haiku (`claude -p`, abbonamento), per capire se una pagina sulla
sicurezza stradale regge. Solo in locale: i testi e le risposte non vanno nel repo.

Uso: uv run --no-project --python 3.12 python -I valutazione/prova_incidenti.py USCITA.jsonl AAAA-MM[:AAAA-MM] TESTI.jsonl [...]

Dagli articoli dei mesi (uno, o dal primo all'ultimo compresi) tiene quelli che nominano una via di Busto (lo stesso filtro della raccolta) e una parola da
incidente; a ognuno chiede gli incidenti avvenuti a Busto Arsizio. Riprende da dove era: gli id già nell'uscita si saltano.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

QUI = Path(__file__).parent
sys.path.insert(0, str(QUI.parent / 'scripts'))
import quota  # noqa: E402  (quote finite spiegate nei log delle Actions)
from vie_busto import Stradario, togli_copie  # noqa: E402

MAX_TESTO = 8000
PAROLE = re.compile(r'incident|investit|scontr|tamponament|ribalt|schiant|carambol|fuori strada|fuoristrada|'
                    r'pirata della strada|sinistro strad|travolt|caduto dalla moto|caduta dalla bici', re.I)
MEZZI = ['auto', 'moto', 'bici', 'monopattino', 'pedone', 'camion', 'autobus']
FASCE = ['mattina', 'pomeriggio', 'sera', 'notte']
# La statale si nomina spesso senza «corso» («sul Sempione»), e il filtro delle vie vuole il prefisso
SEMPIONE = re.compile(r'\b(sul|lungo il|statale del) sempione\b|\bss ?33\b', re.I)

PROMPT = """Leggi un articolo di una testata locale e trova gli incidenti stradali avvenuti nel comune di Busto Arsizio
(frazioni comprese: Sacconago, Borsano, Beata Giuliana, Madonna in Campagna e le altre).

Un incidente stradale è uno scontro fra veicoli, un veicolo che investe un pedone o un ciclista, un veicolo che esce di
strada o si ribalta, una caduta da moto, bici o monopattino in strada.
Non sono incidenti stradali: infortuni sul lavoro, persone investite da un treno, malori senza scontro, liti fra
automobilisti senza incidente, controlli e multe, incidenti in altri comuni (Gallarate, Castellanza tranne la sua stazione, che è nel territorio di Busto, Legnano, Olgiate
Olona e gli altri), statistiche o bilanci di un anno.

Per ogni incidente:
- data: il giorno dell'incidente (AAAA-MM-GG). «Ieri», «sabato» e simili si contano dalla data di pubblicazione. null se
  non si capisce.
- fascia: mattina (6-12), pomeriggio (12-18), sera (18-24), notte (0-6); null se l'articolo non lo dice.
- via: la via dell'incidente, scelta solo dall'elenco. incrocio: l'altra via se è avvenuto a un incrocio o rotonda, null
  altrimenti.
- mezzi: i mezzi e le persone coinvolte (auto, moto, bici, monopattino, pedone, camion, autobus). Scooter e motorini sono
  moto. «Veicoli», «vetture» o «macchine» senza altri dettagli, come in un tamponamento a catena, sono auto.
- feriti e morti: quanti, solo se l'articolo lo dice o si conta dal testo; null se non si sa. Un ferito «grave» o in
  «codice rosso» conta fra i feriti.
- gravi: true se almeno un ferito è grave (codice rosso, prognosi riservata, elisoccorso), false se l'articolo dice che
  sono lievi, null se non lo dice.
- fuga: true se qualcuno coinvolto è scappato senza soccorrere.
- seguito: true se l'articolo racconta un incidente già successo nei giorni prima (indagini, un ferito morto dopo,
  processo) e non è la prima notizia.
- ricordato: true se l'incidente è avvenuto più di un mese prima della pubblicazione e l'articolo lo ricorda
  (anniversari, processi, «l'anno scorso», un precedente citato per confronto). In quel caso data è il giorno
  dell'incidente se si capisce, altrimenti null. Un incidente di pochi giorni prima raccontato di nuovo è seguito, non
  ricordato.
- alcol: true se l'articolo dice che un conducente coinvolto era ubriaco, positivo all'alcoltest o sotto l'effetto di
  droghe; false se non lo dice.
- riassunto: una frase neutra di massimo 160 caratteri su cosa è successo. Mai nomi, età, nazionalità, targhe o
  professioni delle persone.

Se l'articolo non racconta incidenti stradali a Busto Arsizio, episodi è vuoto e scarto dice perché in poche parole."""


def schema(vie):
    nomi = [v['nome'] for v in vie]
    numero = {'type': ['integer', 'null'], 'minimum': 0}
    return {
        'type': 'object', 'additionalProperties': False, 'required': ['episodi', 'scarto'],
        'properties': {
            'episodi': {'type': 'array', 'items': {
                'type': 'object', 'additionalProperties': False,
                'required': ['data', 'fascia', 'via', 'incrocio', 'mezzi', 'feriti', 'morti', 'gravi', 'fuga', 'seguito',
                             'ricordato', 'alcol', 'riassunto'],
                'properties': {
                    'data': {'type': ['string', 'null'], 'pattern': r'^\d{4}-\d{2}-\d{2}$'},
                    'fascia': {'enum': FASCE + [None]},
                    'via': {'enum': nomi},
                    'incrocio': {'enum': nomi + [None]},
                    'mezzi': {'type': 'array', 'items': {'enum': MEZZI}, 'uniqueItems': True},
                    'feriti': numero,
                    'morti': numero,
                    'gravi': {'type': ['boolean', 'null']},
                    'fuga': {'type': 'boolean'},
                    'seguito': {'type': 'boolean'},
                    'ricordato': {'type': 'boolean'},
                    'alcol': {'type': 'boolean'},
                    'riassunto': {'type': 'string', 'maxLength': 160},
                }}},
            'scarto': {'type': ['string', 'null'], 'maxLength': 160},
        },
    }


def chiedi(sch, messaggio, cartella):
    comando = [shutil.which('claude') or 'claude', '-p', '--model', 'haiku', '--system-prompt', PROMPT,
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
    return {'risposta': r['structured_output'], 'secondi': secondi}


def vecchio_schema(r):
    """Un articolo con incidenti letto prima del 10/12/2026, senza i campi `ricordato` e `alcol` (richiesta dell'utente:
    nessun incidente diceva dell'alcol, e gli incidenti vecchi ricordati finivano sulla mappa con il giorno
    dell'articolo). Si rilegge; quelli senza incidenti no, perché i campi nuovi non cambiano niente."""
    return any('alcol' not in e for e in (r['estrazione'].get('risposta') or {}).get('episodi') or [])


def analizza(a, vie, pulito, cartella):
    elenco = '\n'.join(f"- {v['nome']}" + (' (nome ambiguo nello stradario)' if v['ambigua'] else '') for v in vie)
    messaggio = (f"Testata: {a['fonte']}\nPubblicato: {(a.get('pubblicato') or a['visto'])[:10]}\n"
                 f"Titolo: {a['titolo']}\nVie e luoghi di Busto nel testo:\n{elenco}\n\nTesto:\n{pulito[:MAX_TESTO]}")
    return {'id': a['id'], 'url': a['url'], 'fonte': a['fonte'], 'pubblicato': (a.get('pubblicato') or a['visto'])[:10],
            'titolo': a['titolo'], 'estrazione': chiedi(schema(vie), messaggio, cartella)}


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    uscita, mesi, testi = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    dal, _, al = mesi.partition(':')
    al = al or dal
    articoli = togli_copie(json.loads(r) for t in testi for r in open(t, encoding='utf-8') if r.endswith('\n') and r.strip())
    articoli = [a for a in articoli if dal <= (a.get('pubblicato') or a['visto'])[:7] <= al and a.get('testo')]
    stradario = Stradario()
    sempione = next(v for v in stradario.vie if v['nome'] == 'Corso Sempione')
    scelti = []
    for a in articoli:
        if not PAROLE.search(a['titolo'] + ' ' + a['testo']):
            continue
        pulito, vie = stradario.filtro(a)
        if vie and 'Corso Sempione' not in {v['nome'] for v in vie} and SEMPIONE.search(a['titolo'] + ' ' + pulito):
            vie = vie + [{'nome': 'Corso Sempione', 'tipo': 'via', 'celle': sempione['celle'], 'ambigua': False}]
        if vie:
            scelti.append((a, vie, pulito))
    cartella = tempfile.mkdtemp(prefix='prova-incidenti-')
    # Con il limite delle 5 ore gli articoli in errore si riprovano dopo un'ora, finché non ne restano
    # Sul PC si riprova per due giorni dopo gli errori (limite di uso dell'abbonamento); su Actions (analisi.yml) un giro
    # solo, GIRI=1: gli articoli con errore restano da fare e li riprende il giro del giorno dopo
    for giro in range(int(os.environ.get('GIRI', 48))):
        fatti = set()
        if uscita.exists():
            fatti = {r['id'] for r in map(json.loads, open(uscita, encoding='utf-8')) if 'errore' not in r['estrazione']
                     and not vecchio_schema(r)}
        da_fare = [s for s in scelti if s[0]['id'] not in fatti]
        print(f'{time.strftime("%d/%m %H:%M")} {len(articoli)} articoli, {len(scelti)} con una via di Busto e una parola '
              f'da incidente, {len(da_fare)} da analizzare', flush=True)
        if not da_fare:
            break
        if giro:
            time.sleep(3600)
        errori = 0
        with open(uscita, 'a', encoding='utf-8', newline='\n') as f, ThreadPoolExecutor(2) as pool:
            for r in pool.map(lambda s: analizza(*s, cartella), da_fare):
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
                f.flush()
                est = r['estrazione']
                errori += 'errore' in est
                print(r['id'], 'ERRORE ' + (quota.tipo_errore(est['errore']) if os.environ.get('GITHUB_ACTIONS') else est['errore'][:80]) if 'errore' in est
                      else f"incidenti={len(est['risposta']['episodi'])}", flush=True)
        if not errori:
            break


if __name__ == '__main__':
    main()
