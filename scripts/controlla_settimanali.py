"""Controllo mensile degli appuntamenti fissi della pagina Eventi (data/settimanali.json, riquadro «Ogni settimana»).

Uso: python scripts/controlla_settimanali.py data/settimanali.json <avviso.md>

Decisione dell'utente del 03/12/2026: gli appuntamenti che si ripetono ogni settimana (Alcolisti Anonimi, sportello
della Comunità Marco Riva) stanno sopra il calendario. L'elenco è scritto a mano; per ogni appuntamento `controllo`
dice quale pagina della fonte leggere (con `dati`, una richiesta POST come quella del modulo di ricerca del sito) e
quali frasi ci devono essere: giorno, orario e indirizzo come li scrive la fonte. Se ci sono tutte, `controllato`
diventa la data di oggi. Se ne manca una, o la pagina non si legge, l'appuntamento finisce in <avviso.md> e lo
script stampa quanti sono: il workflow settimanali.yml apre una issue, perché va ricontrollato a mano. Nel file non
cambia niente finché qualcuno non lo corregge. Il log è pubblico: si stampano solo id e numeri.
"""
import html
import json
import re
import subprocess
import sys
from datetime import date
from urllib.parse import urlencode

USER_AGENT = 'osservatorio-civico-busto/1.0 (+https://github.com/F041/osservatorio-civico-busto-arsizio)'


def scarica(url, dati=None):
    comando = ['curl', '-sSL', '--fail', '--max-time', '60', '-A', USER_AGENT, url]
    if dati:
        comando += ['--data', urlencode(dati)]
    return subprocess.run(comando, capture_output=True, check=True).stdout.decode('utf-8', 'replace')


def testo_semplice(pagina):
    """Testo della pagina senza tag, con gli spazi uniti. Una risposta JSON (il modulo di ricerca) vale per il suo
    html. Le maiuscole non contano."""
    try:
        pagina = json.loads(pagina).get('data', {}).get('html', '') or pagina
    except (ValueError, AttributeError):
        pass
    pagina = re.sub(r'<(script|style)\b.*?</\1>', ' ', pagina, flags=re.S | re.I)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', pagina)).split()).lower()


def mancanti(appuntamento):
    c = appuntamento['controllo']
    try:
        t = testo_semplice(scarica(c['url'], c.get('dati')))
    except subprocess.CalledProcessError:
        return ['la pagina non si legge']
    return [f'non c\'è più «{frase}»' for frase in c['cerca'] if ' '.join(frase.split()).lower() not in t]


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    percorso, avviso = argv
    dati = json.load(open(percorso, encoding='utf-8'))
    problemi = {a['id']: m for a in dati['appuntamenti'] if (m := mancanti(a))}
    for a in dati['appuntamenti']:
        print(f"{a['id']}: {'da ricontrollare' if a['id'] in problemi else 'come prima'}")
    if problemi:
        righe = ['Il controllo mensile degli appuntamenti fissi della pagina Eventi (`data/settimanali.json`) non ha '
                 'ritrovato sulla pagina della fonte quello che c\'è scritto nel sito. Va ricontrollato a mano: se è '
                 'cambiato, si corregge il file (o si toglie l\'appuntamento); se è cambiata solo la pagina, si '
                 'aggiornano le frasi in `cerca`.', '']
        for a in dati['appuntamenti']:
            if a['id'] in problemi:
                righe.append(f"- **{a['titolo']}** ({a['fonte']}): {'; '.join(problemi[a['id']])}")
        open(avviso, 'w', encoding='utf-8').write('\n'.join(righe) + '\n')
    else:
        dati['controllato'] = date.today().isoformat()
        with open(percorso, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(dati, f, ensure_ascii=False, indent=1)
            f.write('\n')
    print(len(problemi))


if __name__ == '__main__':
    main(sys.argv[1:])
