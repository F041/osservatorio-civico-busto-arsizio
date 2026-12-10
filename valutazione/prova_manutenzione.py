"""Prova: problemi di manutenzione, lavori e promesse del Comune dagli articoli locali con Haiku (`claude -p`, abbonamento),
per capire se reggono una mappa della manutenzione, un elenco di promesse e cantieri e un elenco di interventi piccoli
e ripetuti (richiesta dell'utente del 29/11/2026: solo fatti e conteggi, mai chi ha ragione e mai nomi di partiti).
Solo in locale: i testi e le risposte non vanno nel repo.

Uso: uv run --no-project --python 3.12 python -I valutazione/prova_manutenzione.py USCITA.jsonl AAAA-MM[:AAAA-MM] TESTI.jsonl [...]

Tiene gli articoli dei mesi che nominano una via di Busto (lo stesso filtro della raccolta) e una parola da manutenzione o
lavori; riprende da dove era (gli id già nell'uscita si saltano) e riprova gli errori dopo un'ora, come prova_incidenti.py.
"""
import json
import os
import re
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

QUI = Path(__file__).parent
sys.path.insert(0, str(QUI.parent / 'scripts'))
sys.path.insert(0, str(QUI))
from vie_busto import Stradario, togli_copie  # noqa: E402
import prova_incidenti  # noqa: E402
import quota  # noqa: E402  (tipo degli errori di Claude nei log delle Actions)

MAX_TESTO = 8000
PAROLE = re.compile(r'\bbuch[ea]\b|asfalt|marciapied|dissest|lampion|illuminazione|al buio|potatur|alber[oi]|'
                    r'rifiuti|degrado|sporciz|segnaletica|strisce pedonali|tombin|allagat|manutenzion|cantier|'
                    r'riqualific|ristruttur|barriere architettoniche|parco giochi|panchin|lavori (in|di|per|sulla|nella)|'
                    r'contromano|senso vietato|senso unico',
                    re.I)
TIPI = ['strada', 'marciapiede', 'illuminazione', 'verde', 'rifiuti', 'segnaletica', 'acqua', 'accessibilita',
        'edificio', 'arredo', 'traffico', 'progetto', 'altro']
# Chi deve intervenire: dopo la prima prova (29/11/2026) molti episodi erano di Ferrovie Nord, CAP, RFI o di privati
COMPETENZE = ['comune', 'altro_ente', 'privato', 'non_chiaro']
# Piani per tutto il comune (dopo la seconda prova: «Busto al buio», piano pluriennale dei lampioni, era stato scartato)
TUTTA_LA_CITTA = 'Tutta la città'
GENERI = ['segnalazione', 'intervento', 'annuncio']
DA_CHI = ['residenti', 'comitato', 'consiglio', 'comune', 'giornale', 'altro']

PROMPT = """Leggi un articolo di una testata locale e trova i problemi di manutenzione pubblica, i lavori pubblici e gli
annunci di lavori nel comune di Busto Arsizio (frazioni comprese: Sacconago, Borsano, Beata Giuliana, Madonna in Campagna
e le altre). Non interessano altri comuni (Gallarate, Castellanza, Legnano, Olgiate Olona e gli altri).
Eccezione: la stazione di Castellanza delle Ferrovienord è nel territorio di Busto Arsizio (nello stradario è «Stazione di Castellanza»): i fatti nella stazione, sui binari, nel sottopasso o nel suo parcheggio contano.

Per ogni episodio, uno per via e per problema:
- tipo: strada (buche, asfalto, dissesto), marciapiede, illuminazione (lampioni spenti o mancanti), verde (alberi,
  potature, aiuole, parchi), rifiuti (abbandono, sporcizia, degrado), segnaletica (cartelli, strisce, semafori; anche
  auto che entrano contromano o in senso vietato, perché i cartelli non si vedono o non si capiscono),
  acqua (tombini, allagamenti, fognature), accessibilita (barriere per disabili, passeggini), edificio (scuole, palestre,
  edifici comunali, cimiteri, monumenti; anche edifici privati abbandonati o pericolanti, con competenza privato), arredo (panchine, giochi, fontanelle, aree cani), traffico (code, deviazioni
  e disagi per un cantiere o per la viabilità), progetto (grandi opere e piani urbanistici: torri, supermercati,
  ferrovie, aree da riqualificare), altro.
- competenza: chi deve intervenire secondo l'articolo: comune, altro_ente (Ferrovie Nord, RFI, CAP, Provincia, Regione,
  Aler e simili), privato (proprietari, aziende, condomini), non_chiaro.
- genere: segnalazione (qualcuno denuncia un problema che c'è), intervento (lavori fatti o in corso), annuncio (lavori
  promessi o programmati, non ancora iniziati).
- da_chi: chi solleva o annuncia la cosa: residenti, comitato, consiglio (qualunque consigliere comunale, anche quando
  fa un sopralluogo o raccoglie le lamentele della gente, oppure interrogazioni e mozioni; senza dire di quale partito),
  comune (sindaco, giunta, assessori, consiglieri delegati, uffici), giornale (lo nota il giornalista), altro.
- via: la via, scelta solo dall'elenco; «Tutta la città» se riguarda tutto il comune o molte vie insieme (un piano
  per l'illuminazione, le asfaltature dell'anno, la raccolta dei rifiuti).
- data: il giorno dei fatti o dell'annuncio (AAAA-MM-GG), contando «ieri» e simili dalla data di pubblicazione; null se
  non si capisce.
- scadenza: per gli annunci, quando dovrebbero finire o partire i lavori, come lo dice l'articolo («entro marzo 2027»,
  «in estate»); null altrimenti.
- costo_euro: il costo dei lavori in euro se l'articolo lo dice, null altrimenti.
- ripetuto: true se l'articolo dice che il problema dura da tempo o è già stato segnalato prima.
- riassunto: una frase neutra di massimo 160 caratteri. Mai nomi, età o professioni delle persone, mai partiti, mai
  giudizi su chi ha ragione.

Conta solo quello che è attuale al momento dell'articolo: non un problema ricordato in un necrologio o in una storia
del passato. Se più persone nello stesso articolo parlano dello stesso problema nella stessa via, è un solo episodio.
Il riassunto racconta il problema principale dell'episodio, non un dettaglio secondario.

Non contano: eventi, feste e mercati; cronaca nera; lavori privati (condomini, negozi, cantieri di aziende); opinioni
generali senza una via; bilanci e delibere senza un lavoro preciso.
Se l'articolo non racconta niente di questo, episodi è vuoto e scarto dice perché in poche parole."""


def schema(vie):
    nomi = [v['nome'] for v in vie] + [TUTTA_LA_CITTA]
    return {
        'type': 'object', 'additionalProperties': False, 'required': ['episodi', 'scarto'],
        'properties': {
            'episodi': {'type': 'array', 'items': {
                'type': 'object', 'additionalProperties': False,
                'required': ['tipo', 'competenza', 'genere', 'da_chi', 'via', 'data', 'scadenza', 'costo_euro', 'ripetuto',
                             'riassunto'],
                'properties': {
                    'tipo': {'enum': TIPI},
                    'competenza': {'enum': COMPETENZE},
                    'genere': {'enum': GENERI},
                    'da_chi': {'enum': DA_CHI},
                    'via': {'enum': nomi},
                    'data': {'type': ['string', 'null'], 'pattern': r'^\d{4}-\d{2}-\d{2}$'},
                    'scadenza': {'type': ['string', 'null'], 'maxLength': 60},
                    'costo_euro': {'type': ['integer', 'null'], 'minimum': 0},
                    'ripetuto': {'type': 'boolean'},
                    'riassunto': {'type': 'string', 'maxLength': 160},
                }}},
            'scarto': {'type': ['string', 'null'], 'maxLength': 160},
        },
    }


def analizza(a, vie, pulito, cartella):
    elenco = '\n'.join(f"- {v['nome']}" + (' (nome ambiguo nello stradario)' if v['ambigua'] else '') for v in vie)
    messaggio = (f"Testata: {a['fonte']}\nPubblicato: {(a.get('pubblicato') or a['visto'])[:10]}\n"
                 f"Titolo: {a['titolo']}\nVie e luoghi di Busto nel testo:\n{elenco}\n\nTesto:\n{pulito[:MAX_TESTO]}")
    prova_incidenti.PROMPT = PROMPT  # chiedi() usa il prompt del modulo
    return {'id': a['id'], 'url': a['url'], 'fonte': a['fonte'], 'pubblicato': (a.get('pubblicato') or a['visto'])[:10],
            'titolo': a['titolo'], 'estrazione': prova_incidenti.chiedi(schema(vie), messaggio, cartella)}


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    uscita, mesi, testi = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    dal, _, al = mesi.partition(':')
    al = al or dal
    articoli = togli_copie(json.loads(r) for t in testi for r in open(t, encoding='utf-8') if r.endswith('\n') and r.strip())
    articoli = [a for a in articoli if dal <= (a.get('pubblicato') or a['visto'])[:7] <= al and a.get('testo')]
    stradario = Stradario()
    scelti = []
    for a in articoli:
        if not PAROLE.search(a['titolo'] + ' ' + a['testo']):
            continue
        pulito, vie = stradario.filtro(a)
        if vie:
            scelti.append((a, vie, pulito))
    cartella = tempfile.mkdtemp(prefix='prova-manutenzione-')
    # Sul PC si riprova per due giorni dopo gli errori (limite di uso dell'abbonamento); su Actions (analisi.yml) un giro
    # solo, GIRI=1: gli articoli con errore restano da fare e li riprende il giro del giorno dopo
    for giro in range(int(os.environ.get('GIRI', 48))):
        fatti = set()
        if uscita.exists():
            fatti = {r['id'] for r in map(json.loads, open(uscita, encoding='utf-8')) if 'errore' not in r['estrazione']}
        da_fare = [s for s in scelti if s[0]['id'] not in fatti]
        print(f'{time.strftime("%d/%m %H:%M")} {len(articoli)} articoli, {len(scelti)} con una via di Busto e una parola '
              f'da manutenzione, {len(da_fare)} da analizzare', flush=True)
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
                      else f"episodi={len(est['risposta']['episodi'])}", flush=True)
        if not errori:
            break


if __name__ == '__main__':
    main()
