"""Doppioni fra i fatti dalle notizie: lo stesso fatto raccontato da due testate in giorni diversi, con la via scritta in
due modi, o da un articolo letto come due tipi di fatto. La conciliazione (scripts/conciliazione.py) unisce solo gli
episodi dello stesso tipo, nello stesso posto e a pochi giorni; qui si guardano le coppie rimaste.

Uso: uv run --no-project --python 3.12 python -I scripts/doppioni_notizie.py <notizie.json con i riassunti> \
         revisione/doppioni.tsv [--paralleli 2] [--solo-elenco]

1. Coppie candidate: fatti a non più di GIORNI giorni che hanno un articolo in comune, oppure la stessa via o quasi
   (Azzimonti e Azimonti), oppure riassunti con molte parole in comune; e fatti dello stesso tipo a non più di
   GIORNI_TIPO giorni, anche in vie diverse (dal 03/12/2026: ilBustese dà spesso allo stesso fatto un'altra via).
   Del fatto si guardano il riassunto e la nota «Dubbio», che per alcuni fatti è l'unico testo.
2. Haiku (`claude -p`, abbonamento) legge i due riassunti con giorno, via, tipo e testate e dice se sono lo stesso
   fatto e quale dei due tipi gli va meglio.
3. La risposta va in revisione/doppioni.tsv, anche quando i fatti sono diversi, così la coppia non si richiede.
   build_notizie.py e build_studi.py uniscono le coppie con esito `si`. Per disfare un'unione: esito `no` a mano.

Gira ogni giorno in .github/workflows/analisi.yml, dopo i riassunti (richiesta dell'utente del 03/12/2026: niente più
giri a mano), e salva revisione/doppioni.tsv nel repo.

Il file dei fatti è quello costruito sul PC con i link (mai nel repo); revisione/doppioni.tsv ha solo id, giorni, vie
e tipi, che sono già pubblici in data/notizie.json.
"""
import argparse
import csv
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import quota  # noqa: E402  (quote finite spiegate nei log delle Actions)
from build_notizie import doppioni, revisione, unisci_doppioni  # noqa: E402

GIORNI = 21
GIORNI_TIPO = 3
COLONNE = ('tenuto', 'doppione', 'esito', 'tipo', 'data_tenuto', 'via_tenuto', 'data_doppione', 'via_doppione')
NOMI_TIPI = {'furto': 'furto', 'molestia': 'molestia', 'aggressione': 'aggressione', 'vandalismo': 'vandalismo o degrado',
             'spaccio': 'spaccio', 'insicurezza': 'problemi ricorrenti', 'allagamento': 'allagamento', 'altro': 'altro'}
PAROLE_VUOTE = set('''della delle dello degli nella nelle nello negli dalla dalle dagli alla alle allo agli sono stato
stata stati state hanno aveva avevano dopo prima mentre anche dove quando come però perché ancora sulla sulle sugli
questo questa quello quella loro essere fatto uomo donna ragazzo ragazzi persone persona polizia carabinieri locale
busto arsizio denuncia denunciato denunciata arrestato arrestata arresto dubbio articolo'''.split())
PROMPT = """Ti mostro due fatti presi da articoli di testate locali di Busto Arsizio, con giorno, via, tipo, testate e \
un riassunto. Dimmi se raccontano lo stesso fatto: lo stesso evento, nello stesso posto, con le stesse persone, anche \
se le testate danno giorni un po' diversi, scrivono la via in modo diverso o lo hanno letto come due tipi diversi.

- Due furti nella stessa via in giorni diversi sono fatti diversi, se il riassunto non dice che è lo stesso.
- Un fatto e il suo seguito (l'arresto per un furto di giorni prima, il processo) sono lo stesso fatto.
- In "tipo" scegli quale dei due tipi va meglio al fatto; se sono fatti diversi, scegli il tipo del primo."""


def normale(testo):
    testo = unicodedata.normalize('NFKD', testo.lower())
    return ''.join(c for c in testo if not unicodedata.combining(c))


def nome_via(via):
    v = normale(via)
    v = re.sub(r'^(via|viale|piazza|piazzale|corso|largo|vicolo|strada|parco|piazzetta)\s+', '', v)
    v = re.sub(r'\b(cavalier|cav|don|san|santa|dei|del|della|delle|di|de)\b', ' ', v)
    return ' '.join(v.split())


def parole(testo):
    return {p[:6] for p in re.findall(r'[a-z]+', normale(testo or '')) if len(p) >= 4 and p not in PAROLE_VUOTE}


def stessa_via(a, b):
    va, vb = nome_via(a), nome_via(b)
    if va == vb or difflib.SequenceMatcher(None, va, vb).ratio() >= 0.85:
        return True
    # Il cognome scritto in due modi: via Azzimonti e via cavalier Carlo Azimonti
    ua, ub = (va.split() or [''])[-1], (vb.split() or [''])[-1]
    return min(len(ua), len(ub)) >= 5 and difflib.SequenceMatcher(None, ua, ub).ratio() >= 0.85


def testo(f):
    """Riassunto e nota «Dubbio» del fatto (build_notizie.separa_dubbio): un fatto può avere solo la nota."""
    return ' '.join(x for x in (f.get('riassunto'), f.get('dubbio')) if x)


def simili(a, b):
    """Motivo per cui due fatti vicini nel tempo potrebbero essere lo stesso, o None. Due fatti dello stesso tipo in
    due vie diverse dello stesso articolo (i furti di una notte in più vie, le strade allagate da un temporale) restano
    fatti diversi e non si guardano."""
    if stessa_via(a['via'], b['via']):
        return 'stessa via'
    if {x['url'] for x in a['articoli']} & {x['url'] for x in b['articoli']}:
        return 'articolo in comune' if a['tipo'] != b['tipo'] else None
    pa, pb = parole(testo(a)), parole(testo(b))
    if pa and pb and len(pa & pb) >= 4 and len(pa & pb) / len(pa | pb) >= 0.2:
        return 'riassunti simili'
    if a['tipo'] == b['tipo'] and abs((date.fromisoformat(b['data']) - date.fromisoformat(a['data'])).days) <= GIORNI_TIPO:
        return 'stesso tipo'
    return None


def candidate(fatti, gia):
    out = []
    fatti = sorted(fatti, key=lambda f: f['data'])
    for i, a in enumerate(fatti):
        for b in fatti[i + 1:]:
            if (date.fromisoformat(b['data']) - date.fromisoformat(a['data'])).days > GIORNI:
                break
            if frozenset((a['id'], b['id'])) in gia:
                continue
            motivo = simili(a, b)
            if motivo:
                out.append((a, b, motivo))
    return out


def descrivi(n, f):
    testate = ', '.join(sorted({x['fonte'] for x in f['articoli']}))
    return (f"Fatto {n}: {NOMI_TIPI.get(f['tipo'], f['tipo'])}, {f['via']}, {f['data']}, testate: {testate}\n"
            f"Riassunto: {f.get('riassunto') or '(nessuno)'}"
            + (f"\nNota di chi l'ha letto: {f['dubbio']}" if f.get('dubbio') else ''))


def chiedi(a, b, cartella):
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['uguali', 'tipo'],
              'properties': {'uguali': {'type': 'boolean'}, 'tipo': {'type': 'string', 'enum': sorted({a['tipo'], b['tipo']})}}}
    comando = [shutil.which('claude') or 'claude', '-p', '--model', 'haiku', '--system-prompt', PROMPT,
               '--json-schema', json.dumps(schema), '--output-format', 'json', '--tools', '',
               '--no-session-persistence', '--setting-sources', '', '--strict-mcp-config']
    uscita = subprocess.run(comando, input=descrivi(1, a) + '\n\n' + descrivi(2, b), capture_output=True, text=True,
                            encoding='utf-8', cwd=cartella, timeout=300)
    try:
        r = json.loads(uscita.stdout)
    except json.JSONDecodeError:
        quota.controlla_claude(uscita.stderr or uscita.stdout)
        return None, (uscita.stderr or uscita.stdout)[-200:]
    if r.get('is_error') or 'structured_output' not in r:
        quota.controlla_claude(r.get('result'))
        return None, str(r.get('result'))[-200:]
    return r['structured_output'], None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('fatti')
    p.add_argument('tsv')
    p.add_argument('--paralleli', type=int, default=2)
    p.add_argument('--solo-elenco', action='store_true', help='mostra le coppie candidate senza chiedere niente')
    arg = p.parse_args()

    with open(arg.fatti, encoding='utf-8') as f:
        fatti = json.load(f)['fatti']
    coppie = doppioni(arg.tsv)
    gia = {frozenset((c['tenuto'], c['doppione'])) for c in coppie}
    fatti, _ = unisci_doppioni(fatti, coppie)
    controllati = set(revisione(Path(arg.tsv).with_name('notizie.tsv')))
    lista = candidate(fatti, gia)
    print(f'{len(lista)} coppie da guardare')
    if arg.solo_elenco:
        for a, b, motivo in lista:
            print(f"{motivo:18} {a['data']} {a['tipo']:11} {a['via'][:28]:28} | {b['data']} {b['tipo']:11} {b['via'][:28]}")
        return

    cartella = tempfile.mkdtemp(prefix='doppioni-notizie-')
    nuovo = not Path(arg.tsv).exists()
    errori = uniti = 0
    with open(arg.tsv, 'a', encoding='utf-8', newline='') as f, ThreadPoolExecutor(arg.paralleli) as pool:
        scrivi = csv.writer(f, delimiter='\t', lineterminator='\n')
        if nuovo:
            scrivi.writerow(COLONNE)
        for (a, b, motivo), (risposta, errore) in zip(lista, pool.map(lambda c: chiedi(c[0], c[1], cartella), lista)):
            if errore:
                errori += 1
                # Log delle Actions pubblico: il messaggio di Haiku può contenere pezzi dei riassunti
                print(f"ERRORE {a['id']} {b['id']}: " + (quota.tipo_errore(errore) if os.environ.get('GITHUB_ACTIONS') else errore[:100]),
                      flush=True)
                continue
            # Resta il fatto già controllato a mano, poi il più vecchio: la revisione vale per id
            tenuto, doppione = sorted((a, b), key=lambda x: (x['id'] not in controllati, x['data'], x['id']))
            esito = 'si' if risposta['uguali'] else 'no'
            uniti += esito == 'si'
            scrivi.writerow((tenuto['id'], doppione['id'], esito, risposta['tipo'] if esito == 'si' else '',
                             tenuto['data'], tenuto['via'], doppione['data'], doppione['via']))
            f.flush()
            print(f"{esito:2} {motivo:18} {a['data']} {a['via'][:25]:25} | {b['data']} {b['via'][:25]}", flush=True)
    print(f'{uniti} doppioni su {len(lista) - errori} coppie guardate')
    if errori:
        print(f'{errori} errori: rilancia lo stesso comando più tardi per finirli')


if __name__ == '__main__':
    sys.exit(main())
