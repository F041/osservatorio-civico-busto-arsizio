"""Quote finite spiegate in chiaro nei log delle GitHub Actions (richiesta dell'utente del 09/12/2026).

Due quote fermano i workflow:
- Firestore (piano gratuito): oltre le letture o scritture del giorno risponde RESOURCE_EXHAUSTED «Quota exceeded»,
  come il 26/11/2026 in Raccogli notizie. Basta importare questo modulo: un errore così, non gestito, diventa una riga
  ::error:: con il titolo «Quota Firestore finita» invece di un traceback lungo da leggere.
- Claude (`claude -p` con il piano Pro): finita la quota del periodo, ogni chiamata risponde con un errore che parla di
  limite. Chi chiama Claude passa il testo dell'errore a controlla_claude(), che scrive la riga ::error:: una volta sola.
Le righe ::error:: compaiono nel riepilogo del workflow su GitHub; fuori da GitHub si stampano e basta.
I log delle Actions sono pubblici: qui non si scrivono mai link, titoli o testi degli articoli.
"""
import os
import re
import sys

# Parole dei messaggi di Claude Code quando la quota è finita («usage limit reached», «You've hit your limit · resets
# 3pm», «5-hour limit reached»). Larghe di proposito: meglio un avviso in più che un errore muto
CLAUDE = re.compile(r'usage limit|limit reached|hit your (?:usage )?limit|out of (?:extra )?usage|rate.?limit', re.I)
_detti = set()


def annota(titolo, testo):
    """Una riga ::error:: per titolo, una volta sola per processo."""
    if titolo in _detti:
        return
    _detti.add(titolo)
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        print(f'::error title={titolo}::{testo}', flush=True)
    else:
        print(f'{titolo}: {testo}', file=sys.stderr, flush=True)


def controlla_claude(messaggio):
    """True se il messaggio d'errore di `claude -p` dice che la quota è finita (e lo annota)."""
    if messaggio and CLAUDE.search(str(messaggio)):
        annota('Quota Claude finita', 'Il piano Claude ha finito la quota di questo periodo e le chiamate a Haiku non '
               'rispondono. Il workflow riprova al prossimo giro; per non aspettare si rilancia a mano quando la quota '
               'si ricarica.')
        return True
    return False


def _firestore_finita(errore):
    while errore is not None:
        if type(errore).__name__ == 'ResourceExhausted' or 'RESOURCE_EXHAUSTED' in str(errore) \
                or 'Quota exceeded' in str(errore):
            return True
        errore = errore.__cause__ or errore.__context__
    return False


_gancio_prima = sys.excepthook


def _gancio(tipo, errore, traccia):
    if _firestore_finita(errore):
        annota('Quota Firestore finita', 'Firestore ha finito le letture o le scritture gratuite di oggi. Il workflow '
               'riprova al prossimo giro; la quota si ricarica a mezzanotte ora del Pacifico, di solito le 9 in Italia.')
    _gancio_prima(tipo, errore, traccia)


sys.excepthook = _gancio
