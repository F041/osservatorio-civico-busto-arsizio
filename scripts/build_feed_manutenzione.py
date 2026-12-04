"""Feed RSS della sezione Manutenzione (feed-manutenzione.xml): i temi nuovi, per chi vuole saperli senza aprire la mappa.

Uso: python scripts/build_feed_manutenzione.py data/manutenzione.json feed-manutenzione.xml

Richiesta dell'utente del 03/12/2026: un feed per sezione (Sicurezza in feed.xml, Manutenzione qui; in futuro
Statistiche e studi; gli Eventi hanno già i loro .ics). Gli ultimi N temi per giorno dell'articolo più recente: buche,
lampioni, rifiuti, lavori fatti o annunciati. I temi li legge un modello linguistico e arrivano nel feed
prima del controllo a mano (revisione-manutenzione.html, dal 04/12/2026), e il feed lo dice. Ogni voce ha tipo, via, giorno, riassunto e testate e porta
alla Mappa (problemi segnalati) o a Lavori e promesse; niente link agli articoli, come in feed.xml, perché nel sito
restano 24 mesi e nei lettori resterebbero per sempre. Come data/manutenzione.json si crea durante la pubblicazione e
non sta nel repo.
"""
import json
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from xml.etree import ElementTree as ET

SITO = 'https://f041.github.io/osservatorio-civico-busto-arsizio/'
N = 30
# Le stesse etichette di js/manutenzione-tipi.js
TIPI = {
    'strada': 'Strade e asfalto', 'marciapiede': 'Marciapiedi', 'illuminazione': 'Illuminazione',
    'verde': 'Verde e parchi', 'rifiuti': 'Rifiuti abbandonati e degrado', 'segnaletica': 'Segnaletica',
    'acqua': 'Acqua, fognature e allagamenti', 'accessibilita': 'Barriere architettoniche',
    'edificio': 'Edifici pubblici', 'edificio_privato': 'Edifici privati', 'arredo': 'Panchine, giochi e fontanelle',
    'traffico': 'Traffico e viabilità', 'progetto': 'Progetti e grandi opere', 'altro': 'Altro',
}
TESTATE = {'ilbustese': 'ilBustese', 'malpensa24': 'Malpensa24', 'prealpina': 'Prealpina', 'varesenews': 'VareseNews'}
MESI = ('gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
        'novembre', 'dicembre')


def genere(t):
    """Cosa racconta il tema, nel titolo della voce: un problema batte i lavori, i lavori fatti battono gli annunci."""
    if 'segnalazione' in t['generi']:
        return 'problema segnalato'
    if 'intervento' in t['generi']:
        return 'lavori fatti o in corso'
    return 'lavori annunciati'


def voce(canale, t):
    giorno = datetime.fromisoformat(max(t['giorni'])).replace(hour=12, tzinfo=timezone.utc)
    tipo = TIPI.get(t['tipo'], t['tipo'])
    testate = sorted({TESTATE.get(x, x) for x in t['testate']}, key=str.lower)
    testo = [f"{giorno.day} {MESI[giorno.month - 1]} {giorno.year}, {t['via']}."]
    testo += t['riassunti'][:1]
    testo.append(f"Raccontato da {', '.join(testate)}.")
    # La Mappa mostra solo i problemi segnalati (senza i progetti); il resto sta in Lavori e promesse
    pagina = 'manutenzione.html' if 'segnalazione' in t['generi'] and t['tipo'] != 'progetto' else 'promesse.html'
    item = ET.SubElement(canale, 'item')
    ET.SubElement(item, 'title').text = f"{tipo}, {t['via']}: {genere(t)}"
    ET.SubElement(item, 'link').text = SITO + pagina
    ET.SubElement(item, 'description').text = ' '.join(testo)
    ET.SubElement(item, 'category').text = tipo
    # Un tema è una via, un tipo e un mese: si arricchisce con gli articoli dello stesso mese, la voce resta la stessa
    ET.SubElement(item, 'guid', isPermaLink='false').text = f"osservatorio-busto-manutenzione-{t['id']}"
    ET.SubElement(item, 'pubDate').text = format_datetime(giorno)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    entrata, uscita = argv
    temi = [t for t in json.load(open(entrata, encoding='utf-8'))['temi'] if t.get('giorni') and t.get('riassunti')]
    temi = sorted(temi, key=lambda t: (max(t['giorni']), t['id']), reverse=True)[:N]

    ET.register_namespace('atom', 'http://www.w3.org/2005/Atom')
    rss = ET.Element('rss', version='2.0')
    canale = ET.SubElement(rss, 'channel')
    ET.SubElement(canale, 'title').text = 'Osservatorio civico Busto Arsizio: manutenzione'
    ET.SubElement(canale, 'link').text = SITO + 'manutenzione.html'
    ET.SubElement(canale, 'description').text = (
        'Buche, lampioni, verde, rifiuti abbandonati e lavori in una via di Busto Arsizio, raccontati dalle testate '
        'locali. Li legge in automatico un modello linguistico, prima del controllo a mano: può sbagliare via o tipo.')
    ET.SubElement(canale, 'language').text = 'it'
    ET.SubElement(canale, 'lastBuildDate').text = format_datetime(datetime.now(timezone.utc))
    ET.SubElement(canale, '{http://www.w3.org/2005/Atom}link', href=SITO + 'feed-manutenzione.xml', rel='self',
                  type='application/rss+xml')
    for t in temi:
        voce(canale, t)
    ET.indent(rss)
    ET.ElementTree(rss).write(uscita, encoding='utf-8', xml_declaration=True)
    print(f'Scritto {uscita}: {len(temi)} temi, dal {max(temi[-1]["giorni"]) if temi else "-"}')


if __name__ == '__main__':
    main(sys.argv[1:])
