"""Feed RSS dei fatti delle notizie (feed.xml), per chi vuole sapere dei fatti nuovi senza aprire la mappa.

Uso: python scripts/build_feed.py data/notizie.json revisione/notizie.tsv feed.xml

Solo i fatti già controllati nella revisione (con un esito in revisione/notizie.tsv): un lettore RSS tiene le voci che ha
scaricato anche se poi il fatto si toglie, quindi un fatto sbagliato non si potrebbe più ritirare. Gli ultimi N per
giorno. Ogni voce ha tipo, via, giorno, riassunto e testate, e porta al fatto nella pagina Ultimi fatti
(ultimi-fatti.html#fatto-ID, che mostra gli stessi 30): nel feed niente link agli articoli, perché nel sito restano 24 mesi (privacy.html) e nei lettori resterebbero per sempre. Come data/notizie.json
si crea durante la pubblicazione e non sta nel repo.
"""
import json
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent))
from build_notizie import revisione  # noqa: E402

SITO = 'https://f041.github.io/osservatorio-civico-busto-arsizio/'
N = 30
# Le stesse etichette di js/notizie.js
TIPI = {'furto': 'Furto o tentato furto', 'aggressione': 'Aggressione o minaccia', 'molestia': 'Molestia',
        'vandalismo': 'Vandalismo o degrado', 'spaccio': 'Spaccio',
        'insicurezza': 'Problemi ricorrenti denunciati dai residenti', 'allagamento': 'Allagamento', 'altro': 'Altro'}
SOTTOTIPI = {'casa': 'in casa o condominio', 'negozio': 'in un negozio o supermercato', 'pubblico': 'in un edificio pubblico',
             'rifiuti': 'abbandono di rifiuti', 'politica': 'scritte o danni politici'}
TESTATE = {'ilbustese': 'ilBustese', 'malpensa24': 'Malpensa24', 'prealpina': 'Prealpina', 'varesenews': 'VareseNews'}
MESI = ('gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
        'novembre', 'dicembre')


def voce(canale, f):
    giorno = datetime.fromisoformat(f['data'][:10]).replace(hour=12, tzinfo=timezone.utc)
    tipo = TIPI.get(f['tipo'], f['tipo'])
    if f.get('sottotipo') in SOTTOTIPI:
        tipo += f" ({SOTTOTIPI[f['sottotipo']]})"
    testate = sorted({TESTATE.get(a['fonte'], a['fonte']) for a in f['articoli']}, key=str.lower)
    testo = [f"{giorno.day} {MESI[giorno.month - 1]} {giorno.year}, {f['via']}."]
    if f.get('riassunto'):
        testo.append(f['riassunto'])
    testo.append(f"Raccontato da {', '.join(testate)}.")
    item = ET.SubElement(canale, 'item')
    ET.SubElement(item, 'title').text = f"{tipo}, {f['via']}"
    ET.SubElement(item, 'link').text = SITO + f"ultimi-fatti.html#fatto-{f['id']}"
    ET.SubElement(item, 'description').text = ' '.join(testo)
    ET.SubElement(item, 'category').text = TIPI.get(f['tipo'], f['tipo'])
    ET.SubElement(item, 'guid', isPermaLink='false').text = f"osservatorio-busto-fatto-{f['id']}"
    ET.SubElement(item, 'pubDate').text = format_datetime(giorno)


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    notizie, tsv, uscita = argv
    esiti = revisione(tsv)
    fatti = [f for f in json.load(open(notizie, encoding='utf-8'))['fatti'] if f['id'] in esiti]
    fatti = sorted(fatti, key=lambda f: (f['data'], f['id']), reverse=True)[:N]

    ET.register_namespace('atom', 'http://www.w3.org/2005/Atom')
    rss = ET.Element('rss', version='2.0')
    canale = ET.SubElement(rss, 'channel')
    ET.SubElement(canale, 'title').text = 'Osservatorio civico Busto Arsizio: fatti nelle notizie'
    ET.SubElement(canale, 'link').text = SITO + 'ultimi-fatti.html'
    ET.SubElement(canale, 'description').text = (
        'Furti, aggressioni, vandalismi e altri fatti avvenuti in una via di Busto Arsizio, raccontati dalle testate '
        'locali e controllati a mano. Solo i fatti arrivati sui giornali.')
    ET.SubElement(canale, 'language').text = 'it'
    ET.SubElement(canale, 'lastBuildDate').text = format_datetime(datetime.now(timezone.utc))
    ET.SubElement(canale, '{http://www.w3.org/2005/Atom}link', href=SITO + 'feed.xml', rel='self',
                  type='application/rss+xml')
    for f in fatti:
        voce(canale, f)
    ET.indent(rss)
    ET.ElementTree(rss).write(uscita, encoding='utf-8', xml_declaration=True)
    print(f'Scritto {uscita}: {len(fatti)} fatti controllati, dal {fatti[-1]["data"] if fatti else "-"}')


if __name__ == '__main__':
    main(sys.argv[1:])
