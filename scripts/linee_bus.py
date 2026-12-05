"""Linee degli autobus che passano a Busto Arsizio, da OpenStreetMap (ODbL), per le Proposte (issue #34, terzo giro,
decisioni dell'utente del 05/12/2026): per ogni linea numero, nome, gestore se c'è e le vie di Busto che percorre, con
i nomi di data/zone-vie.json. Lo usa scripts/proposte.py per dire a Haiku quali linee passano in ogni via (effetti di
una proposta sugli autobus). Il sito non fa richieste: il file si scrive a mano, una volta, e va nel repo.

Uso:
  scripts/linee_bus.py scarica <grezzo.json>     una sola richiesta a Overpass, risposta salvata fuori dal repo
  scripts/linee_bus.py scrivi <grezzo.json>      scrive data/linee-bus.json dal file grezzo

Server Overpass: overpass-api.de, lo stesso di scripts/build_mappa.py e build_fotovoltaico.py. Il suo robots.txt esclude
/api/ per i crawler; qui è una sola richiesta all'API, come prevede la sua politica d'uso. Il 05/12/2026 gli altri
server (overpass.kumi.systems, overpass.private.coffee, senza robots.txt) rispondevano con un errore del database.
I dati di fermatareale.it non si usano: l'utente è in contatto con l'autore, arriveranno dopo.
"""
import json
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RADICE = Path(__file__).parents[1]
ZONE_VIE = RADICE / 'data' / 'zone-vie.json'
USCITA = RADICE / 'data' / 'linee-bus.json'
OVERPASS = 'https://overpass-api.de/api/interpreter'
UA = 'OsservatorioCivicoBusto/0.1 (+https://f041.github.io/osservatorio-civico-busto-arsizio/)'
# Le relazioni route=bus con almeno un membro nel comune, con i loro membri; poi le sole vie nel comune, con i nomi
LUNGA_PERCORRENZA = {'Flixbus'}
QUERY = """[out:json][timeout:180];
area["boundary"="administrative"]["admin_level"="8"]["name"="Busto Arsizio"]->.a;
rel(area.a)["route"="bus"]->.r;
.r out body;
way(r.r)(area.a)["name"];
out tags;"""


def chiave(nome):
    """Nomi confrontabili: senza accenti, apostrofi e maiuscole."""
    n = unicodedata.normalize('NFKD', nome.replace('’', "'")).encode('ascii', 'ignore').decode().casefold()
    return ' '.join(n.replace("'", ' ').split())


def scarica(grezzo):
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({'data': QUERY}).encode(),
                                 headers={'User-Agent': UA})
    # Sotto carico il server risponde 502 o 504: si riprova al massimo 3 volte, con una pausa
    for tentativo in range(3):
        try:
            dati = urllib.request.urlopen(req, timeout=300).read()
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or tentativo == 2:
                raise
            print(f'Overpass: {e.code}, riprovo tra 60 secondi')
            time.sleep(60)
    if not dati.lstrip().startswith(b'{'):
        sys.exit('Overpass non ha risposto con JSON: ' + dati[:300].decode('utf-8', 'ignore'))
    Path(grezzo).write_bytes(dati)
    print(f'{len(json.loads(dati)["elements"])} elementi in {grezzo}')


def scrivi(grezzo):
    elementi = json.loads(Path(grezzo).read_text(encoding='utf-8'))['elements']
    vie_note = {chiave(v): v for v in json.loads(ZONE_VIE.read_text(encoding='utf-8'))['vie']}
    nomi = {e['id']: e['tags']['name'] for e in elementi if e['type'] == 'way'}
    linee, ignote = {}, set()
    for r in (e for e in elementi if e['type'] == 'relation'):
        t = r.get('tags', {})
        # Pullman a lunga percorrenza: passano in autostrada e non fermano nei quartieri
        if LUNGA_PERCORRENZA & {t.get('network'), t.get('operator')}:
            continue
        vie = []
        for m in r.get('members', []):
            nome = nomi.get(m['ref']) if m['type'] == 'way' else None
            if not nome:
                continue
            via = vie_note.get(chiave(nome))
            if via is None:
                ignote.add(nome)
            elif via not in vie:
                vie.append(via)
        if not vie:
            continue
        numero = t.get('ref') or ''
        nome = t.get('name') or ''
        # Andata e ritorno sono due relazioni: una linea sola, con le vie di tutte e due
        k = (numero, t.get('operator') or '', t.get('network') or '') if numero else (nome, '', '')
        l = linee.setdefault(k, {'numero': numero or None, 'nome': nome, 'gestore': t.get('operator') or None,
                                 'rete': t.get('network') or None, 'osm': [], 'vie': []})
        l['osm'].append(r['id'])
        l['vie'].extend(v for v in vie if v not in l['vie'])
    uscita = {
        'generato': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'nota': 'Linee degli autobus che passano a Busto Arsizio e le vie del comune che percorrono, dalle relazioni '
                'route=bus di OpenStreetMap. I nomi delle vie sono quelli di data/zone-vie.json; le vie senza nome in '
                'OpenStreetMap non ci sono. Senza i pullman a lunga percorrenza (Flixbus), che passano in autostrada. '
                'Non sono orari né fermate: possono mancare linee o tratti non ancora mappati. Script: '
                'scripts/linee_bus.py.',
        'fonte': 'OpenStreetMap, contributori di OpenStreetMap',
        'licenza': 'ODbL 1.0, https://opendatacommons.org/licenses/odbl/',
        'linee': sorted(linee.values(), key=lambda l: (l['numero'] is None, len(l['numero'] or ''),
                                                     l['numero'] or '', l['nome'])),
    }
    for l in uscita['linee']:
        l['osm'].sort()
    with open(USCITA, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(uscita, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(f'{len(uscita["linee"])} linee in {USCITA}; nomi di via OSM non in zone-vie.json: {len(ignote)}')
    for n in sorted(ignote):
        print('  ', n)


if __name__ == '__main__':
    {'scarica': scarica, 'scrivi': scrivi}[sys.argv[1]](sys.argv[2])
