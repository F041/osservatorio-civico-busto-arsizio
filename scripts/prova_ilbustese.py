"""Prova una tantum per l'issue #13 (Haiku su GitHub Actions): ilBustese risponde ai runner di GitHub anche per le
pagine degli articoli, non solo per gli RSS? Legge gli RSS, scarica pochi articoli uno alla volta con una pausa lunga,
come lo scaricatore del PC (stesso User-Agent dichiarato, nessun finto browser), e ne estrae il testo con trafilatura.

Il log di un repo pubblico è pubblico: stampa solo esito, byte della pagina e caratteri del testo, mai link, titoli o
testi (i link contengono i titoli, con nomi di persone). Non salva niente.

Uso: python scripts/prova_ilbustese.py [quanti]
"""
import sys
import time

import trafilatura

from raccogli_notizie import ilbustese, scarica_entro

PAUSA = 10


def main(quanti=3):
    articoli = list({a['url']: a for a in ilbustese()}.values())
    print(f'RSS: {len(articoli)} articoli', flush=True)
    riusciti = 0
    for i, a in enumerate(articoli[:quanti], 1):
        inizio = time.monotonic()
        try:
            pagina = scarica_entro(a['url']).decode('utf-8', errors='replace')
            testo = trafilatura.extract(pagina, include_comments=False, include_tables=False) or ''
            riusciti += bool(testo)
            print(f'articolo {i}: pagina {len(pagina)} byte, testo {len(testo)} caratteri, '
                  f'{time.monotonic() - inizio:.1f} s', flush=True)
        except Exception as err:
            # Solo il tipo e il codice dell'errore: il messaggio di curl può contenere il link
            print(f'articolo {i}: errore {type(err).__name__} {str(err).split(":")[0]}', flush=True)
        time.sleep(PAUSA)
    print(f'Con testo: {riusciti} su {min(quanti, len(articoli))}', flush=True)
    sys.exit(0 if riusciti else 1)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
