"""Quote finite spiegate in chiaro nei log delle GitHub Actions (richiesta dell'utente del 09/12/2026).

Due quote fermano i workflow:
- Firestore (piano gratuito): oltre le letture o scritture del giorno risponde RESOURCE_EXHAUSTED «Quota exceeded»,
  come il 26/11/2026 in Raccogli notizie. Basta importare questo modulo: un errore così, non gestito, diventa una riga
  ::error:: con il titolo «Quota Firestore finita» invece di un traceback lungo da leggere.
- Claude (`claude -p` con il piano Pro): finita la quota del periodo, ogni chiamata risponde con un errore che parla di
  limite. Chi chiama Claude passa il testo dell'errore a controlla_claude(), che scrive la riga ::error:: una volta sola.
  Lo stesso vale per il token CLAUDE_CODE_OAUTH_TOKEN scaduto o revocato: dal 06/12/2026 tutte le chiamate di Haiku
  nell'analisi quotidiana fallivano e il log diceva solo «ERRORE», senza tipo. Per questo tipo_errore() dà una parola
  sola sul tipo di errore, che si può stampare nel log pubblico al posto del testo.
Le righe ::error:: compaiono nel riepilogo del workflow su GitHub; fuori da GitHub si stampano e basta.
I log delle Actions sono pubblici: qui non si scrivono mai link, titoli o testi degli articoli.
"""
import os
import re
import sys

# Parole dei messaggi di Claude Code quando la quota è finita («usage limit reached», «You've hit your limit · resets
# 3pm», «5-hour limit reached»; dal 13/12/2026 anche «You've hit your weekly limit» e «You've hit your 5-hour limit»,
# che finivano in «altro» e hanno nascosto per quattro giorni la causa dell'analisi fallita). Larghe di proposito:
# meglio un avviso in più che un errore muto
CLAUDE = re.compile(r'usage limit|limit reached|hit your (?:[\w-]+ )?limit|out of (?:extra )?usage|rate.?limit', re.I)
# Parole dei messaggi quando Claude rifiuta il token («Invalid API key · Please run /login», «OAuth token has expired»,
# «401», «authentication_error»)
ACCESSO = re.compile(r'invalid api key|/login|oauth|\b40[13]\b|authenticat|unauthori|expired|revoked|credential', re.I)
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


def tipo_errore(messaggio):
    """Il tipo di un errore di `claude -p` in poche parole, da stampare nel log pubblico al posto del testo."""
    testo = str(messaggio or '')
    if CLAUDE.search(testo):
        return 'quota finita'
    if ACCESSO.search(testo):
        return 'token rifiutato'
    if re.search(r'timeout|timed out', testo, re.I):
        return 'tempo scaduto'
    return 'altro'


def controlla_claude(messaggio):
    """True se il messaggio d'errore di `claude -p` dice che la quota è finita o il token non vale (e lo annota)."""
    tipo = tipo_errore(messaggio)
    if tipo == 'quota finita':
        annota('Quota Claude finita', 'Il piano Claude ha finito la quota di questo periodo e le chiamate a Haiku non '
               'rispondono. Il workflow riprova al prossimo giro; per non aspettare si rilancia a mano quando la quota '
               'si ricarica.')
        return True
    if tipo == 'token rifiutato':
        annota('Token Claude non valido', 'Claude rifiuta il segreto CLAUDE_CODE_OAUTH_TOKEN: è scaduto o revocato, e '
               'le chiamate a Haiku non partono. Si rinnova con «claude setup-token» e poi «gh secret set '
               'CLAUDE_CODE_OAUTH_TOKEN».')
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
