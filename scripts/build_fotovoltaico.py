"""Fotovoltaico sui tetti pubblici di Busto Arsizio: scrive data/fotovoltaico.json.

Uso: python scripts/build_fotovoltaico.py data/fotovoltaico.json [--cache CARTELLA] [--elenco CSV] [--dettagli]
     python scripts/build_fotovoltaico.py --estrai-elenco elenco.pdf data/fotovoltaico/immobili-comune-2025.csv

Solo libreria standard, così gira su GitHub Actions con python3 (aggiornamento mensile o semestrale). Tre richieste
in tutto (Overpass, PVGIS due volte, CENED una), con una pausa. Con --cache le risposte si salvano in quella
cartella, che deve stare fuori dal repo, e si riusano per CACHE_GIORNI: durante lo sviluppo non si interroga Overpass
a raffica.

Decisioni dell'utente del 02/12/2026:
- Prima versione solo edifici pubblici: Comune di Busto Arsizio, ALER, ASST (ospedale), Provincia di Varese, Agesp.
  Niente edifici privati, case unifamiliari o particelle catastali, niente dati Zornade.
- Il calcolo è nostro: sagome da OpenStreetMap (© OpenStreetMap contributors, licenza ODbL) e resa da PVGIS (JRC).
- Lo stato dell'impianto non si controlla a mano: «presente» solo se una fonte automatica lo dice, altrimenti
  «non noto». Mai «libero». Fonti: OSM (un generatore solare dentro la sagoma, o un tag roof:* o building:* con
  solar) e i certificati energetici CENED dal CENED_DAL che dichiarano un impianto fotovoltaico, solo se l'indirizzo
  del certificato porta a una sagoma sola; allora l'impianto è «presente almeno dal» giorno del certificato. Un
  certificato senza fotovoltaico non dice che il tetto è libero. Atlaimpianti del GSE, Gaudì e ortofoto AGEA non si
  possono usare (offline, riservati, o licenza che vieta le elaborazioni): niente riconoscimento da foto aeree.
- Nessun abbinamento a mano: gli immobili dell'elenco che non trovano una sagoma restano fuori dalla mappa, contati
  in non_abbinati con nome e indirizzo (già pubblici nel PDF del Comune).

Fonti:
1. Elenco degli immobili di proprietà o in possesso del Comune al 31/12/2025 (PDF, pagina ELENCO_URL). Il testo è
   estratto una volta in data/fotovoltaico/immobili-comune-2025.csv (nome, indirizzo, funzione), perché leggere il
   PDF richiede pdfplumber. Per rifarlo con un elenco nuovo: scaricare il PDF dalla pagina, poi
     uv run --no-project --python 3.12 --with pdfplumber python -I scripts/build_fotovoltaico.py
         --estrai-elenco <pdf> <csv>
   e cambiare ELENCO_DATA. Da qui si tolgono terreni, aree, orti, cimiteri, colonie fuori Busto, alloggi in
   condominio (il tetto non è pubblico), chioschi, posti auto e cabine elettriche (ESCLUSI).
2. OpenStreetMap con una sola richiesta a Overpass: edifici, nodi con indirizzo, vie con nome, impianti solari, aree
   di scuole, ospedali e impianti sportivi, oggetti con operator o owner di un ente pubblico.
3. PVGIS PVcalc 5.3, due chiamate al centro della città: tetto piano (inclinazione e orientamento ottimali) e tetto a
   falde (15° verso sud).
4. CENED+2 (Regione Lombardia, licenza CC0, API Socrata), una richiesta: i certificati di Busto con fotovoltaico.
   Valgono solo quelli dell'intero edificio o di un edificio di proprietà o uso pubblico.

Abbinamento elenco ↔ sagome: per indirizzo (via e numero civico di un nodo indirizzo o di un edificio; vale la
sagoma che contiene il punto, o la più vicina entro VICINO_M se non è più piccola di VICINO_MIN_M2) e, per scuole e
impianti sportivi, per nome (l'area di OSM con un nome simile, vicina alla via dell'elenco, con tutti i suoi edifici;
vale se comprende la sagoma dell'indirizzo, quando c'è). Fuori dall'elenco del Comune: ASST per gli edifici dentro
l'area dell'ospedale, Agesp e gli altri enti quando operator o owner lo dicono, la Provincia per le scuole superiori
statali che non hanno edifici nell'elenco del Comune (per la legge 23/1996 gli edifici delle superiori sono in carico
alle Province: proprietà dedotta, affidabilità bassa).

Calcolo per edificio: pianta della sagoma in m² (proiezione locale), meno un margine di MARGINE_M dal bordo
(area - perimetro × margine + 4 × margine²), per un coefficiente secondo il tetto; potenza = superficie utile × kWp/m²;
produzione = potenza × resa PVGIS. Tetto da roof:shape; se manca, piano per scuole, sport e capannoni, prudente
(coefficiente più basso, kWp/m² del piano, resa delle falde) per gli altri. Sotto MIN_UTILE_M2 di superficie utile il
tetto non entra nel file.
"""
import argparse
import csv
import json
import math
import re
import sys
import time
import unicodedata
from collections import defaultdict
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

USER_AGENT = 'OsservatorioCivicoBusto/0.1 (+https://f041.github.io/osservatorio-civico-busto-arsizio/)'
OVERPASS = 'https://overpass-api.de/api/interpreter'
PVGIS = 'https://re.jrc.ec.europa.eu/api/v5_3/PVcalc'
PVGIS_VERSIONE = 'PVGIS 5.3 (PVcalc), banca dati PVGIS-SARAH3'
CENTRO = (45.6115, 8.8505)  # centro di Busto Arsizio, per PVGIS
PERDITE = 14  # perdite di sistema in %, il valore proposto da PVGIS
FALDE_GRADI = 15  # inclinazione delle falde (10-20° nei tetti della zona)
CACHE_GIORNI = 30

ELENCO_CSV = Path(__file__).resolve().parent.parent / 'data' / 'fotovoltaico' / 'immobili-comune-2025.csv'
ELENCO_NOME = "Elenco degli immobili di proprietà o in possesso del Comune di Busto Arsizio"
ELENCO_URL = ('https://bustoarsizio.trasparenza-valutazione-merito.it/web/trasparenza/papca-g/-/papca/display/'
              '4590157?p_p_state=pop_up')
ELENCO_DATA = '2025-12-31'

CENED_API = 'https://www.dati.lombardia.it/resource/bbky-sde5.json'
CENED_PAGINA = 'https://www.dati.lombardia.it/d/bbky-sde5'
CENED_NOME = 'CENED+2, certificati di prestazione energetica della Regione Lombardia'
CENED_DAL = '2017-01-01'  # certificati più vecchi non contano: l'impianto può essere stato tolto o rifatto

# Ipotesi del calcolo (decisioni dell'utente del 02/12/2026)
KWP_M2_PIANO = 0.15  # file distanziate sul tetto piano
KWP_M2_FALDE = 0.20  # moduli appoggiati sulla falda
COEFF_PIANO = 0.6  # quota della superficie netta che resta tra file, distanze e impianti
COEFF_FALDE = 0.5  # solo le falde esposte bene
COEFF_PRUDENTE = 0.5  # tetto non noto, edificio che non è scuola, sport o capannone
MARGINE_M = 1
VICINO_M = 20  # un nodo indirizzo fuori da ogni sagoma vale per la sagoma più vicina entro questa distanza
VICINO_MIN_M2 = 100
VIA_M = 250  # un abbinamento per nome vale solo se l'area è entro questa distanza dalla via dell'elenco
MIN_UTILE_M2 = 10  # sotto, il tetto non entra nel file (cabine, tettoie)
SEMPLIFICA_M = 0.7

DEBUG = False
R_TERRA = 6371008.8
LAT0 = math.radians(CENTRO[0])

FALDE = {'gabled', 'hipped', 'pyramidal', 'half-hipped', 'side_hipped', 'mansard', 'gambrel', 'saltbox',
         'quadruple_saltbox', 'skillion', 'sawtooth', 'crosspitched', 'round', 'dome', 'onion', 'many', 'butterfly'}
# Senza roof:shape questi edifici hanno quasi sempre il tetto piano o a shed
TIPI_PIANO = {'school', 'kindergarten', 'college', 'university', 'industrial', 'warehouse', 'sports_hall',
              'sports_centre', 'gymnasium', 'stadium', 'grandstand', 'hospital', 'commercial', 'retail', 'hangar'}
NON_TETTI = {'roof', 'ruins', 'construction', 'proposed', 'no', 'demolished', 'collapsed', 'destroyed', 'abandoned',
             'carport', 'greenhouse'}

# Righe dell'elenco da togliere: (motivo, regola sul nome, regola sull'indirizzo, regola sulla funzione)
ESCLUSI = (
    ('terreno o area', r'^(TERRENO|AREA\b|AREE\b|PARCO\b|MERCATO SCOPERTO)', None, None),
    ('cimitero', r'^CIMITERO', None, None),
    ('fuori Busto', None, r'ALASSIO|CORTENO|BERBENNO|APRICA|CASTELLANZA|OLGIATE', None),
    ('alloggi in condominio', r'^ALLOGGI IN CONDOMINIO|^PORZIONE STABILE|^NEGOZI$',
     r'MONOLOCALE|BILOCALE|NEGOZIO$', None),
    ('chiosco', r'^CHIOSCO', None, None),
    ('posti auto', r'^AUTOSILO|^AUTORIMESSE$|^PARCHEGGIO', None, None),
    ('cabina elettrica', r'^CABINA', None, None),
)

FUNZIONI = (
    ('Sport', r'^(STADIO|PALASPORT|PALAZZETTO|PALESTRA|NUOVA PALESTRA|CAMPI DA TENNIS|CENTRO ATLETICA'
              r'|IMPIANTO SPORTIVO|COMPLESSO NATATORIO)'),
    ('Scuola', r'^(SCUOLA|ELEM|MEDIA|MATERNA|ASILO|LICEO|ISTITUTO|POLIPLESSO|EX-SCUOLA)|^VILLA COMERIO'),
    ('Case popolari', r'ERP|^ABITAZION|^FABBRICATO$.*ALLOGGI'),
    ('Sicurezza', r'CARABINIERI|POLIZIA|GUARDIA DI FINANZA|COMMISSARIATO|PROTEZIONE CIVILE|CASERMA'),
    ('Uffici', r'^PALAZZO COMUNALE|^UFFICI|UFFICI PUBBLICI|I\.N\.P\.S|TRIBUNALE|AGESP'),
    ('Cultura', r'BIBLIOTEC|MUSEO|CINEMA|NOVECENTO|SALA|CICOGNA|UNIVERSITA'),
    ('Sociale', r'ANZIANI|DISABILI|SOCIALE|RIPOSO|ASSOCIAZION|SALUTE|RICOVERO|CROCE ROSSA'),
    ('Servizi', r'ACQUEDOTTO|DEPURAZIONE|AUTOBUS|MAGAZZIN|VIVAIO|CANILE|DEPOSITO'),
)

# Enti pubblici riconosciuti in operator, owner o (per gli ospedali) nel nome
ENTI = (
    ('ASST', r'\basst\b|azienda socio.?sanitaria|azienda sanitaria'),
    ('ALER', r'\baler\b'),
    ('Provincia', r'provincia di varese'),
    ('Agesp', r'\bagesp\b'),
    ('Comune', r'comune di busto|citt[aà] di busto'),
)
FUNZIONE_ENTE = {'ASST': 'Sociale', 'ALER': 'Case popolari', 'Provincia': 'Scuola', 'Agesp': 'Servizi',
                 'Comune': 'Altro'}
SUPERIORE_STATALE = r'\bstatale\b|\bdi stato\b|^liceo\b'
# Aree di OSM buone per l'abbinamento per nome
AREE_PER_NOME = {'school', 'kindergarten', 'college', 'community_centre', 'sports_centre', 'stadium', 'sports_hall'}

ABBREVIAZIONI = {'p.za': 'piazza', 'p.zza': 'piazza', 'pza': 'piazza', 'v.le': 'viale', 'v.': 'via',
                 'c.so': 'corso', 'p.le': 'piazzale', 'f.lli': 'fratelli', 'flli': 'fratelli', 'l.go': 'largo',
                 'ii': 'secondo', 'cav.': 'cavaliere', 'card.': 'cardinale', 'cardinal': 'cardinale'}
TIPI_VIA = {'via', 'viale', 'piazza', 'piazzale', 'corso', 'largo', 'vicolo', 'strada', 'galleria', 'passaggio'}
PAROLE_GENERICHE = {'scuola', 'scuole', 'elementare', 'elementari', 'elem', 'media', 'medie', 'materna', 'asilo',
                    'nido', 'istituto', 'comprensivo', 'poliplesso', 'liceo', 'nuova', 'palestra', 'piscina',
                    'stadio', 'campo', 'impianto', 'sportivo', 'statale', 'primaria', 'secondaria', 'primo',
                    'grado', 'infanzia', 'dell', 'della', 'del', 'di', 'de', 'comunale', 'professionale',
                    'palazzo', 'villa', 'centro', 'complesso', 'succur', 'succursale', 'leggera', 'atletica'}
GRADI_SCUOLA = (('primaria', r'elementar|elem\b|primaria'), ('secondaria', r'\bmedi[ae]\b|secondaria'),
                ('infanzia', r'materna|infanzia'), ('nido', r'\bnido\b'))


# --- Lettura delle fonti -------------------------------------------------------------------------------------------

def scarica(url, dati=None, attese=(30, 90)):
    """Un errore momentaneo (429, 5xx, rete) si riprova dopo le attese; gli altri fermano lo script."""
    req = urllib.request.Request(url, data=dati, headers={'User-Agent': USER_AGENT})
    for attesa in (*attese, None):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return r.read()
        except urllib.error.HTTPError as err:
            if (err.code != 429 and err.code < 500) or attesa is None:
                raise
            print(f'{url}: {err.code}, riprovo tra {attesa} s')
        except (urllib.error.URLError, TimeoutError) as err:
            if attesa is None:
                raise
            print(f'{url}: {err}, riprovo tra {attesa} s')
        time.sleep(attesa)


def con_cache(cache, nome, leggi):
    """La risposta salvata in cache vale CACHE_GIORNI; senza cache si scarica sempre."""
    if cache:
        file = Path(cache) / nome
        if file.exists() and time.time() - file.stat().st_mtime < CACHE_GIORNI * 86400:
            return json.loads(file.read_text(encoding='utf-8'))
    dati = json.loads(leggi())
    if cache:
        Path(cache).mkdir(parents=True, exist_ok=True)
        (Path(cache) / nome).write_text(json.dumps(dati, ensure_ascii=False), encoding='utf-8')
    return dati


def query_overpass():
    area = 'area["boundary"="administrative"]["admin_level"="8"]["name"="Busto Arsizio"]->.a;'
    servizi = ('school|kindergarten|college|university|hospital|clinic|townhall|library|community_centre|'
               'social_facility|police|fire_station|courthouse|arts_centre|theatre|nursing_home|recycling')
    sport = 'sports_centre|stadium|sports_hall'
    enti = 'aler|asst|provincia|agesp|comune'
    return f"""[out:json][timeout:300];
{area}
(
  way["building"](area.a);
  relation["building"](area.a);
  node["addr:housenumber"](area.a);
  way["addr:housenumber"](area.a);
  way["highway"]["name"](area.a);
  nwr["generator:source"="solar"](area.a);
  nwr["plant:source"="solar"](area.a);
  nwr["power"="generator"](area.a);
  nwr["amenity"~"^({servizi})$"](area.a);
  nwr["leisure"~"^({sport})$"](area.a);
  nwr["operator"~"{enti}",i](area.a);
  nwr["owner"~"{enti}",i](area.a);
)->.tutto;
way.tutto;
out tags geom qt;
node.tutto;
out qt;
relation.tutto;
out geom qt;"""


def leggi_osm(cache):
    dati = con_cache(cache, 'osm.json',
                     lambda: scarica(OVERPASS, urllib.parse.urlencode({'data': query_overpass()}).encode()))
    return dati


def leggi_pvgis(cache):
    base = {'lat': CENTRO[0], 'lon': CENTRO[1], 'peakpower': 1, 'loss': PERDITE, 'outputformat': 'json'}
    piano = con_cache(cache, 'pvgis-piano.json', lambda: scarica(
        PVGIS + '?' + urllib.parse.urlencode({**base, 'optimalangles': 1})))
    time.sleep(1)
    falde = con_cache(cache, 'pvgis-falde.json', lambda: scarica(
        PVGIS + '?' + urllib.parse.urlencode({**base, 'angle': FALDE_GRADI, 'aspect': 0})))
    resa = lambda d: d['outputs']['totals']['fixed']['E_y']  # noqa: E731
    pendenza = piano['inputs']['mounting_system']['fixed']['slope']['value']
    banca = piano['inputs']['meteo_data']['radiation_db']
    return {'versione': f'PVGIS 5.3 (PVcalc), {banca}, perdite {PERDITE}%',
            'resa_piano_kwh_kwp': round(resa(piano)), 'resa_falde_kwh_kwp': round(resa(falde)),
            'inclinazione_piano_gradi': pendenza, 'inclinazione_falde_gradi': FALDE_GRADI}


def leggi_cened(cache):
    """Una richiesta: i certificati di Busto che dichiarano un impianto fotovoltaico. Si tengono quelli dal
    CENED_DAL, con l'indirizzo, la data e la potenza dichiarata (kW di picco, se c'è)."""
    campi = ('cod_ape,data_ins,indirizzo,proprieta_pubblica,uso_pubblico,intero_edificio,pfr_tipo_impianto_1,'
             'pfr_tipo_impianto_2,pfr_potenza_nominale_1,pfr_potenza_nominale_2')
    dove = ("comune='BUSTO ARSIZIO' AND (pfr_tipo_impianto_1='Fotovoltaico' OR "
            "pfr_tipo_impianto_2='Fotovoltaico')")
    url = CENED_API + '?' + urllib.parse.urlencode({'$select': campi, '$where': dove, '$limit': 50000})
    righe = con_cache(cache, 'cened-fv.json', lambda: scarica(url))
    certificati = []
    for r in righe:
        g, m, a = (r.get('data_ins') or '//').split('/')[:3]
        data = f'{a}-{m}-{g}'
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', data) or data < CENED_DAL or not r.get('indirizzo'):
            continue
        # Il certificato di un appartamento privato non parla del tetto di un edificio pubblico: valgono solo quelli
        # dell'intero edificio o di un edificio di proprietà o di uso pubblico (02/12/2026, via Ugo Foscolo 6 ha 36
        # certificati di appartamenti con la loro quota di un impianto condominiale)
        if not (r.get('intero_edificio') or r.get('proprieta_pubblica') or r.get('uso_pubblico')):
            continue
        kw = None
        for i in (1, 2):
            if r.get(f'pfr_tipo_impianto_{i}') == 'Fotovoltaico':
                try:
                    kw = float(r.get(f'pfr_potenza_nominale_{i}') or '') or None
                except ValueError:
                    pass
        certificati.append({'indirizzo': r['indirizzo'], 'data': data, 'kw': kw})
    return certificati


def leggi_elenco(percorso):
    with open(percorso, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def estrai_elenco(pdf, uscita):
    """Fase preparatoria (serve pdfplumber): la tabella del PDF in un CSV nome, indirizzo, funzione. Le righe senza
    nome continuano lo stabile della riga prima (gli appartamenti dello stesso indirizzo)."""
    import pdfplumber
    righe, nome = [], ''
    with pdfplumber.open(pdf) as doc:
        for pagina in doc.pages:
            for tabella in pagina.extract_tables():
                for riga in tabella:
                    celle = [' '.join((c or '').split()) for c in riga] + ['', '', '']
                    if celle[0].startswith('ELENCO IMMOBILI') or celle[0] == 'BENI IMMOBILI':
                        continue
                    nome = celle[0] or nome
                    righe.append({'nome': nome, 'indirizzo': celle[1], 'funzione': celle[2]})
    Path(uscita).parent.mkdir(parents=True, exist_ok=True)
    with open(uscita, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['nome', 'indirizzo', 'funzione'], lineterminator='\n')
        w.writeheader()
        w.writerows(righe)
    print(f'{len(righe)} righe in {uscita}')


# --- Geometria (proiezione locale in metri attorno al centro) -------------------------------------------------------

def xy(lat, lon):
    return (R_TERRA * math.radians(lon - CENTRO[1]) * math.cos(LAT0), R_TERRA * math.radians(lat - CENTRO[0]))


def latlon(x, y):
    return (CENTRO[0] + math.degrees(y / R_TERRA), CENTRO[1] + math.degrees(x / (R_TERRA * math.cos(LAT0))))


def area_anello(p):
    return sum(p[i][0] * p[i + 1][1] - p[i + 1][0] * p[i][1] for i in range(len(p) - 1)) / 2


def perimetro(p):
    return sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))


def baricentro(p):
    a = area_anello(p)
    if abs(a) < 1e-9:
        return (sum(x for x, _ in p[:-1]) / (len(p) - 1), sum(y for _, y in p[:-1]) / (len(p) - 1))
    cx = sum((p[i][0] + p[i + 1][0]) * (p[i][0] * p[i + 1][1] - p[i + 1][0] * p[i][1]) for i in range(len(p) - 1))
    cy = sum((p[i][1] + p[i + 1][1]) * (p[i][0] * p[i + 1][1] - p[i + 1][0] * p[i][1]) for i in range(len(p) - 1))
    return (cx / (6 * a), cy / (6 * a))


def dentro(punto, anello):
    x, y = punto
    d = False
    for i in range(len(anello) - 1):
        (x1, y1), (x2, y2) = anello[i], anello[i + 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            d = not d
    return d


def dist_segmento(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.dist(p, (ax + t * dx, ay + t * dy))


def dist_anello(p, anello):
    return min(dist_segmento(p, anello[i], anello[i + 1]) for i in range(len(anello) - 1))


def semplifica(p, tolleranza):
    """Douglas-Peucker su un anello chiuso: si tengono il primo punto e il più lontano da lui."""
    if len(p) <= 5:
        return p
    lontano = max(range(len(p) - 1), key=lambda i: math.dist(p[0], p[i]))

    def dp(punti):
        if len(punti) < 3:
            return punti
        i, dmax = 0, 0
        for k in range(1, len(punti) - 1):
            d = dist_segmento(punti[k], punti[0], punti[-1])
            if d > dmax:
                i, dmax = k, d
        if dmax <= tolleranza:
            return [punti[0], punti[-1]]
        return dp(punti[:i + 1])[:-1] + dp(punti[i:])

    risultato = dp(p[:lontano + 1])[:-1] + dp(p[lontano:])
    return risultato if len(risultato) >= 4 else p


def anelli_relazione(rel):
    """Anelli esterni e interni di un multipoligono: i pezzi di way si uniscono dagli estremi."""
    anelli = {'outer': [], 'inner': []}
    for ruolo in anelli:
        pezzi = [[(g['lat'], g['lon']) for g in m['geometry']] for m in rel.get('members', [])
                 if m.get('type') == 'way' and m.get('role', 'outer') in (ruolo, '' if ruolo == 'outer' else '-')
                 and m.get('geometry')]
        while pezzi:
            anello = pezzi.pop(0)
            cambiato = True
            while anello[0] != anello[-1] and cambiato:
                cambiato = False
                for i, pz in enumerate(pezzi):
                    if pz[0] == anello[-1]:
                        anello += pz[1:]
                    elif pz[-1] == anello[-1]:
                        anello += pz[-2::-1]
                    else:
                        continue
                    pezzi.pop(i)
                    cambiato = True
                    break
            if anello[0] == anello[-1] and len(anello) >= 4:
                anelli[ruolo].append(anello)
    return anelli


class Forma:
    """Un edificio o un'area di OSM in metri: anelli esterni, interni, area, perimetro, baricentro e riquadro."""

    def __init__(self, el):
        self.el, self.tag = el, el.get('tags', {})
        self.id = f"osm-{el['type']}-{el['id']}"
        if el['type'] == 'way':
            esterni = [[(g['lat'], g['lon']) for g in el.get('geometry', [])]]
            interni = []
        else:
            a = anelli_relazione(el)
            esterni, interni = a['outer'], a['inner']
        self.esterni = [[xy(*p) for p in r] for r in esterni if len(r) >= 4 and r[0] == r[-1]]
        self.interni = [[xy(*p) for p in r] for r in interni]
        self.valida = bool(self.esterni)
        if not self.valida:
            return
        self.area = abs(sum(area_anello(r) for r in self.esterni)) - sum(abs(area_anello(r)) for r in self.interni)
        self.perimetro = sum(perimetro(r) for r in self.esterni + self.interni)
        principale = max(self.esterni, key=lambda r: abs(area_anello(r)))
        self.principale = principale
        self.centro = baricentro(principale)
        xs = [x for r in self.esterni for x, _ in r]
        ys = [y for r in self.esterni for _, y in r]
        self.riquadro = (min(xs), min(ys), max(xs), max(ys))

    def contiene(self, p):
        return (any(dentro(p, r) for r in self.esterni) and not any(dentro(p, r) for r in self.interni))

    def distanza(self, p):
        if self.contiene(p):
            return 0
        return min(dist_anello(p, r) for r in self.esterni + self.interni)  # anche dal bordo del cortile


class Griglia:
    """Indice spaziale a celle di LATO metri per trovare in fretta le forme vicine a un punto."""
    LATO = 100

    def __init__(self, forme):
        self.celle = {}
        for f in forme:
            x0, y0, x1, y1 = f.riquadro
            for cx in range(int(x0 // self.LATO), int(x1 // self.LATO) + 1):
                for cy in range(int(y0 // self.LATO), int(y1 // self.LATO) + 1):
                    self.celle.setdefault((cx, cy), []).append(f)

    def vicine(self, p, raggio=0):
        cx0, cy0 = int((p[0] - raggio) // self.LATO), int((p[1] - raggio) // self.LATO)
        cx1, cy1 = int((p[0] + raggio) // self.LATO), int((p[1] + raggio) // self.LATO)
        visti = {}
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                for f in self.celle.get((cx, cy), []):
                    visti[f.id] = f
        return list(visti.values())


# --- Indirizzi e nomi -------------------------------------------------------------------------------------------------

def senza_accenti(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def parole_via(via):
    """«Via F.lli d'Italia» -> (tipo 'via', ['fratelli', 'd', 'italia']); le abbreviazioni restano con il punto."""
    s = senza_accenti(via.lower()).replace("'", ' ').replace('’', ' ').replace('`', ' ')
    s = re.sub(r'\s*-\s*(busto arsizio|sacconago|borsano)$', '', s)
    for corta, lunga in ABBREVIAZIONI.items():  # prima delle iniziali, che si staccano ai punti
        if '.' in corta:
            s = re.sub(r'(?<![a-z])' + re.escape(corta) + r'\s*', lunga + ' ', s)
    parole = []
    for p in re.findall(r"[a-z0-9]+\.?", re.sub(r'\.(?=\S)', '. ', s)):
        p = ABBREVIAZIONI.get(p, p)
        parole += p.split()
    tipo = parole.pop(0) if parole and parole[0] in TIPI_VIA else None
    return tipo, parole


def stessa_via(elenco, osm):
    """Le parole dell'elenco devono comparire in ordine fra quelle di OSM e l'ultima deve coincidere; una parola col
    punto (o di una lettera) è l'iniziale di un nome. OSM può avere nomi in più («Via A. Volta» = «Via Alessandro
    Volta»). Vale anche l'uguaglianza senza spazi («Montenero» = «Monte Nero»)."""
    (t1, p1), (t2, p2) = elenco, osm
    if t1 and t2 and t1 != t2:
        return False
    if ''.join(x.rstrip('.') for x in p1) == ''.join(p2):
        return True
    if not p1 or not p2 or p1[-1].rstrip('.') != p2[-1]:
        return False
    j = len(p2) - 2
    for parola in reversed(p1[:-1]):
        iniziale = parola.endswith('.') or len(parola) == 1
        parola = parola.rstrip('.')
        while j >= 0 and not (p2[j] == parola or (iniziale and p2[j].startswith(parola))
                              or (len(parola) >= 4 and p2[j].startswith(parola))):
            j -= 1
        if j < 0:
            return False
        j -= 1
    return True


def quasi_uguali(a, b):
    """Una lettera di differenza in parole lunghe («Battista» per «Battisti»)."""
    if len(a) != len(b) or len(a) < 7:
        return False
    return sum(x != y for x, y in zip(a, b)) == 1


def civici(numero):
    """«3 - 5» -> ['3', '5']; «9/11» -> ['9/11', '9', '11']; «62/B» -> ['62b']; «84/ter» -> ['84ter']."""
    n = senza_accenti(numero.lower()).replace(' ', '')
    if not n:
        return []
    m = re.fullmatch(r'(\d+)[/-](\d+)', n)
    if m:
        return [n.replace('-', '/'), m.group(1), m.group(2)]
    return [re.sub(r'[/.]', '', n)]


def separa_indirizzo(indirizzo):
    """«Via F.lli d'Italia, 12» -> («Via F.lli d'Italia», «12»); «Via Savona 2» -> («Via Savona», «2»)."""
    s = re.sub(r'\s+[–-]\s+(sacconago|borsano|monolocale|bilocale|negozio)$', '', indirizzo.strip(), flags=re.I)
    s = re.sub(r'\s+angolo\s+.*$', '', s, flags=re.I)
    m = re.match(r'^(.*?\D)[,\s]\s*(\d+\s*(?:[-/]\s*\w+)?)\s*$', s)
    if m and re.search(r'[A-Za-z]', m.group(1)):
        return m.group(1).strip(' ,'), re.sub(r'\s+', ' ', m.group(2)).strip()
    return s.strip(' ,'), ''


def parole_nome(nome):
    s = senza_accenti(nome.lower()).replace("'", ' ')
    return [p for p in re.findall(r'[a-z]+', s) if len(p) >= 3 and p not in PAROLE_GENERICHE]


def grado(nome):
    s = senza_accenti(nome.lower())
    return {g for g, rx in GRADI_SCUOLA if re.search(rx, s)}


def bel_nome(nome):
    """Il nome dell'elenco, in maiuscolo nel PDF, con le iniziali maiuscole."""
    minuscole = {'di', 'del', 'della', 'dello', 'dei', 'delle', 'e', 'a', 'al', 'alla', 'in', 'per', 'da'}
    sigle = {'ERP', 'II', 'XXV', 'XXIV', 'XX', 'XIII'}

    def parola(s):
        if s in sigle or re.fullmatch(r'([A-Z]\.)+', s):
            return s
        return re.sub(r'[A-Za-zÀ-ÿ]+', lambda m: m.group()[:1].upper() + m.group()[1:].lower(), s, count=1) \
            if s[:1].isalpha() or s[:1] == '"' else s.lower()

    parole = []
    for i, p in enumerate(nome.split()):
        if i and p.lower() in minuscole:
            parole.append(p.lower())
        else:
            parole.append('-'.join('/'.join(parola(s) for s in q.split('/')) for q in p.split('-')))
    s = ' '.join(parole).replace('"', '«', 1).replace('"', '»', 1)
    return re.sub(r"\b([Dd])'(\w)", lambda m: m.group(1) + "'" + m.group(2).upper(), s)


# --- Classificazione --------------------------------------------------------------------------------------------------

def motivo_esclusione(riga):
    nome, indirizzo, funzione = riga['nome'].upper(), riga['indirizzo'].upper(), riga['funzione'].upper()
    for motivo, rx_nome, rx_ind, rx_fun in ESCLUSI:
        if ((rx_nome and re.search(rx_nome, nome)) or (rx_ind and re.search(rx_ind, indirizzo))
                or (rx_fun and re.search(rx_fun, funzione))):
            return motivo
    return None


def funzione_di(nome, funzione):
    for testo in (nome.upper(), funzione.upper()):
        for etichetta, rx in FUNZIONI:
            if re.search(rx, testo):
                return etichetta
    return 'Altro'


def ente_di(tag, nomi=False):
    campi = [tag.get('operator', ''), tag.get('owner', '')]
    if nomi:
        campi.append(tag.get('name', ''))
    testo = ' '.join(campi).lower()
    for ente, rx in ENTI:
        if re.search(rx, testo):
            return ente
    return None


def tetto_di(tag, funzione):
    forma = tag.get('roof:shape', '').lower()
    if forma == 'flat':
        return 'piano', 'piano'
    if forma in FALDE:
        return 'falde', 'falde'
    if funzione in ('Scuola', 'Sport') or tag.get('building') in TIPI_PIANO:
        return 'non noto', 'piano'
    return 'non noto', 'prudente'


def ha_solare(tag):
    for k, v in tag.items():
        if (k.startswith('roof:') or k.startswith('building:')) and 'solar' in f'{k}={v}'.lower():
            return True
    return False


def e_generatore_solare(tag):
    return (tag.get('generator:source') == 'solar' or tag.get('plant:source') == 'solar'
            or (tag.get('power') in ('generator', 'plant') and 'photovoltaic' in tag.get('generator:method', '')))


# --- Programma -----------------------------------------------------------------------------------------------------

def costruisci(elenco, osm, pvgis, cened):
    elementi = osm['elements']
    edifici = []
    for el in elementi:
        tag = el.get('tags', {})
        if el['type'] in ('way', 'relation') and 'building' in tag and tag['building'] not in NON_TETTI:
            f = Forma(el)
            if f.valida and f.area > 0:
                edifici.append(f)
    griglia = Griglia(edifici)

    # Punti indirizzo: nodi, edifici e aree con via e numero civico
    indirizzi = []  # (via in parole, civico, punto, forma o None)
    for el in elementi:
        tag = el.get('tags', {})
        if 'addr:street' not in tag or 'addr:housenumber' not in tag:
            continue
        via = parole_via(tag['addr:street'])
        for numero in re.split(r'[;,]', tag['addr:housenumber']):
            for n in civici(numero):
                if el['type'] == 'node':
                    indirizzi.append((via, n, xy(el['lat'], el['lon']), None))
                else:
                    f = Forma(el)
                    if f.valida:
                        diretto = f if 'building' in tag and tag['building'] not in NON_TETTI else None
                        indirizzi.append((via, n, f.centro, diretto))
    vie_osm = {}
    for el in elementi:
        tag = el.get('tags', {})
        if el['type'] == 'way' and 'highway' in tag and 'name' in tag:
            punti = [xy(g['lat'], g['lon']) for g in el.get('geometry', [])]
            vie_osm.setdefault(tag['name'], []).extend(punti)

    # Aree con un nome (scuole, sport) e aree di enti pubblici
    aree = []
    for el in elementi:
        tag = el.get('tags', {})
        if el['type'] in ('way', 'relation') and (tag.get('amenity') or tag.get('leisure')) and tag.get('name'):
            f = Forma(el)
            if f.valida:
                aree.append(f)

    def edifici_dentro(area):
        return [e for e in griglia.vicine(area.centro, max(area.riquadro[2] - area.riquadro[0],
                                                             area.riquadro[3] - area.riquadro[1]))
                if e.id != area.id and area.contiene(e.centro)]

    def sagoma_per_punto(p):
        candidati = griglia.vicine(p, VICINO_M)
        # un punto nel cortile interno vale come dentro: il cortile è dell'edificio
        contengono = [e for e in candidati if any(dentro(p, r) for r in e.esterni)]
        if contengono:
            return min(contengono, key=lambda e: e.area), True
        vicini = [(e.distanza(p), e) for e in candidati]
        # fuori da ogni sagoma il punto è di solito sul cancello: la più vicina può essere la guardiola o un box,
        # che non sono l'immobile dell'elenco, e allora meglio nessuna
        vicini = [(d, e) for d, e in vicini if d <= VICINO_M and e.area >= VICINO_MIN_M2]
        if vicini:
            return min(vicini, key=lambda t: t[0])[1], False
        return None, False

    def punti_via(parole):
        """Punti di OSM (vie e indirizzi) sulla via dell'elenco, per controllare gli abbinamenti per nome."""
        punti = []
        for nome, pts in vie_osm.items():
            if stessa_via(parole, parole_via(nome)):
                punti += pts
        for via, _, p, _ in indirizzi:
            if stessa_via(parole, via):
                punti.append(p)
        return punti

    assegnati = {}  # id della forma -> dati dell'edificio
    conteggi = {'righe_elenco': len(elenco), 'escluse': {}, 'tenute': 0, 'abbinate': 0,
                'abbinate_per_indirizzo': 0, 'abbinate_per_nome': 0, 'tetti_troppo_piccoli': 0}
    non_abbinati = []

    def assegna(forma, proprietario, fonte, nome, indirizzo, funzione, motivi, voce=None):
        if forma.id in assegnati:
            if voce:
                assegnati[forma.id]['voci'].append(voce)
            return
        assegnati[forma.id] = {'forma': forma, 'proprietario': proprietario, 'fonte': fonte, 'nome': nome,
                               'indirizzo': indirizzo, 'funzione': funzione, 'motivi': list(motivi),
                               'voci': [voce] if voce else []}

    def per_indirizzo(via, numero):
        """Le sagome dei punti con la stessa via e lo stesso civico: prima com'è scritto, poi le alternative
        (9/11 -> 9 e 11), poi senza la lettera; per ultima una lettera di differenza nel nome della via."""
        if not numero or not via[1]:
            return []
        prove = civici(numero)
        base = re.match(r'\d+', prove[0])
        base = base.group() if base else None
        if base and base not in prove:
            prove.append(base)
        for simile in (False, True):
            for n in prove:
                trovate = []
                for v, civ, p, diretto in indirizzi:
                    if civ != n:
                        continue
                    if simile:
                        if not (v[1] and len(via[1]) == len(v[1])
                                and quasi_uguali(via[1][-1].rstrip('.'), v[1][-1])):
                            continue
                    elif not stessa_via(via, v):
                        continue
                    forma, contiene = (diretto, True) if diretto else sagoma_per_punto(p)
                    if forma and forma.id not in [f.id for f, _ in trovate]:
                        m = []
                        if not contiene:
                            m.append("abbinamento approssimativo: l'indirizzo è vicino alla sagoma, non dentro")
                        if n == base and n != prove[0]:
                            m.append('numero civico senza la lettera')
                        if simile:
                            m.append("via scritta in modo diverso nell'elenco")
                        trovate.append((forma, m))
                if trovate:
                    return trovate
        return []

    def per_nome(riga, via, numero):
        """Scuole e impianti sportivi di OSM con una parola del nome in comune, vicini alla via dell'elenco. Se la via
        non si trova in OSM, vale solo un'area che ha tutte le parole del nome ed è l'unica in città."""
        chiave = set(parole_nome(riga['nome'] + ' ' + (riga['indirizzo'] if not via[1] else '')))
        if not chiave:
            return []
        g_elenco = grado(riga['nome'])
        punti = punti_via(via) if via[1] else []
        candidati = []
        for area in aree:
            if not (area.tag.get('amenity') in AREE_PER_NOME or area.tag.get('leisure') in AREE_PER_NOME):
                continue
            if g_elenco and area.tag.get('amenity') not in ('school', 'kindergarten', 'college'):
                continue  # una materna non è un oratorio con lo stesso nome
            if via[1] and area.tag.get('addr:street') and not stessa_via(via, parole_via(area.tag['addr:street'])):
                continue  # l'area ha un altro indirizzo: è un'altra sede (per esempio la succursale)
            comuni = chiave & set(parole_nome(area.tag['name']))
            if not comuni or (not punti and comuni != chiave):
                continue
            g_osm = grado(area.tag['name'])
            if g_elenco and g_osm and not (g_elenco & g_osm):
                continue
            vicinanza = min((math.dist(area.centro, p) for p in punti), default=None)
            if punti and vicinanza > VIA_M:
                continue
            candidati.append((-len(comuni), vicinanza or 0, area))
        if not candidati or (not punti and len(candidati) > 1):
            return []
        area = min(candidati, key=lambda t: t[:2])[2]
        aree_comune.add(area.tag['name'])
        interni = [area] if area.tag.get('building', 'no') not in NON_TETTI else edifici_dentro(area)
        m = ['abbinato per nome'] + ([] if punti else ['via non trovata in OSM'])
        return [(e, list(m)) for e in interni if e.area >= 30]

    # 1. Elenco del Comune
    aree_comune = set()  # nomi delle aree di OSM abbinate per nome a una voce dell'elenco
    per_voce = []  # (via, civico, sagome) di ogni voce abbinata, per i certificati energetici
    for riga in elenco:
        motivo = motivo_esclusione(riga)
        if motivo:
            conteggi['escluse'][motivo] = conteggi['escluse'].get(motivo, 0) + 1
            continue
        conteggi['tenute'] += 1
        via_testo, numero = separa_indirizzo(riga['indirizzo'])
        via = parole_via(via_testo)
        funzione = funzione_di(riga['nome'], riga['funzione'])
        nome = bel_nome(riga['nome'])
        indirizzo = f'{via_testo}, {numero}' if numero else via_testo
        # Scuole e impianti sportivi sono complessi di più edifici: vale il nome, che li prende tutti, purché comprenda
        # la sagoma dell'indirizzo quando c'è (altrimenti è un'altra sede, per esempio una succursale)
        trovate = per_indirizzo(via, numero)
        come = 'indirizzo'
        if funzione in ('Scuola', 'Sport'):
            per_n = per_nome(riga, via, numero)
            if per_n and (not trovate or {f.id for f, _ in trovate} & {f.id for f, _ in per_n}):
                trovate, come = per_n, 'nome'
        if trovate:
            conteggi[f'abbinate_per_{come}'] += 1
        if not trovate:
            if not via[1]:
                perche = 'indirizzo senza via'
            elif not numero:
                perche = 'senza numero civico, nome non trovato in OSM'
            else:
                perche = 'indirizzo non trovato in OSM'
            non_abbinati.append({'nome': nome, 'indirizzo': indirizzo, 'motivo': perche})
            continue
        conteggi['abbinate'] += 1
        per_voce.append((via, numero, [f.id for f, _ in trovate]))
        for forma, m in trovate:
            assegna(forma, 'Comune', 'elenco-comune', nome, indirizzo, funzione, m, voce=nome)

    # 2. Enti pubblici da OSM: edifici con operator/owner, edifici dentro le aree di un ente (l'ospedale per nome).
    # I parcheggi no: Agesp li gestisce, e il tetto è fatto di posti auto.
    for el in elementi:
        tag = el.get('tags', {})
        if el['type'] == 'node' or tag.get('amenity') == 'parking' or tag.get('building') in ('parking', 'garages'):
            continue
        ospedale = tag.get('amenity') == 'hospital' or tag.get('building') == 'hospital'
        ente = ente_di(tag, nomi=ospedale)
        if not ente:
            continue
        f = Forma(el)
        if not f.valida:
            continue
        interni = [f] if 'building' in tag and tag['building'] not in NON_TETTI else edifici_dentro(f)
        for e in interni:
            if e.area < 15 or e.tag.get('building') in ('parking', 'garages'):
                continue
            nome = e.tag.get('name') or tag.get('name') or f'Edificio di {ente}'
            via = e.tag.get('addr:street')
            indirizzo = f"{via}, {e.tag['addr:housenumber']}" if via and e.tag.get('addr:housenumber') else via
            if ospedale:
                motivi = []
            elif tag.get('owner'):
                motivi = ['proprietà da owner di OSM']
            else:
                motivi = ['ente che gestisce, non per forza proprietario']
            assegna(e, ente, 'osm', nome, indirizzo, 'Sociale' if ospedale else FUNZIONE_ENTE[ente], motivi)

    # 3. Provincia: scuole superiori statali (edifici delle Province per la legge 23/1996). Se anche un solo edificio
    # della scuola è nell'elenco del Comune, la scuola resta fuori: la proprietà è mista e non si sa di chi è il resto.
    for area in aree:
        tag = area.tag
        if tag.get('amenity') not in ('school', 'college') or tag.get('operator:type') == 'private':
            continue
        nome = senza_accenti(tag['name'].lower())
        superiore = tag.get('isced:level') in ('3', '3;4') or re.search(r'^(liceo|istituto (tecnico|professionale))',
                                                                        nome)
        if not superiore or 'paritari' in nome or not re.search(SUPERIORE_STATALE, nome):
            continue
        interni = [area] if tag.get('building', 'no') not in NON_TETTI else edifici_dentro(area)
        if tag['name'] in aree_comune or any(assegnati.get(e.id, {}).get('proprietario') == 'Comune'
                                             for e in interni):
            continue
        for e in interni:
            if e.area < 30:
                continue
            via = e.tag.get('addr:street')
            indirizzo = f"{via}, {e.tag['addr:housenumber']}" if via and e.tag.get('addr:housenumber') else via
            assegna(e, 'Provincia', 'osm', tag['name'], indirizzo, 'Scuola',
                    ['proprietà dedotta: scuola superiore statale, in carico alla Provincia per la legge 23/1996'])

    # Impianti solari di OSM: un generatore dentro la sagoma
    impianti = {}  # id della forma -> {'fonte', 'dal', 'kw'}
    for el in elementi:
        tag = el.get('tags', {})
        if not e_generatore_solare(tag):
            continue
        if el['type'] == 'node':
            p = xy(el['lat'], el['lon'])
        else:
            f = Forma(el)
            if not f.valida:
                g = el.get('geometry') or []
                if not g:
                    continue
                p = xy(sum(x['lat'] for x in g) / len(g), sum(x['lon'] for x in g) / len(g))
            else:
                p = f.centro
        for e in griglia.vicine(p):
            if e.contiene(p):
                impianti[e.id] = {'fonte': 'osm', 'dal': None, 'kw': None}
    for forma_id, dati in assegnati.items():
        if forma_id not in impianti and ha_solare(dati['forma'].tag):
            impianti[forma_id] = {'fonte': 'osm', 'dal': None, 'kw': None}

    # Impianti dai certificati energetici CENED: l'indirizzo del certificato deve portare a una sola sagoma, o per
    # la voce dell'elenco con lo stesso indirizzo (se ha una sagoma sola) o per un punto indirizzo dentro la sagoma.
    conteggi['cened_certificati_fv'] = len(cened)  # dal CENED_DAL, intero edificio o edificio pubblico
    conteggi['cened_abbinati'] = 0
    for cert in cened:
        via_testo, numero = separa_indirizzo(cert['indirizzo'])
        via = parole_via(via_testo)
        if not numero or not via[1]:
            continue
        sagome = set()
        for v, n, ids in per_voce:
            if n and civici(n)[0] == civici(numero)[0] and stessa_via(via, v) and len(ids) == 1:
                sagome.update(ids)
        if not sagome:
            for forma, m in per_indirizzo(via, numero):
                if not m:  # punto dentro la sagoma, civico e via uguali
                    sagome.add(forma.id)
        sagome &= set(assegnati)
        if len(sagome) != 1:
            continue
        forma_id = sagome.pop()
        conteggi['cened_abbinati'] += 1
        if DEBUG:
            print('CENED', cert, '->', forma_id, assegnati[forma_id]['nome'])
        attuale = impianti.get(forma_id)
        if attuale and attuale['fonte'] == 'osm':
            attuale['fonte'] = 'osm+cened'
        if not attuale:
            attuale = impianti[forma_id] = {'fonte': 'cened', 'dal': None, 'kw': None}
        # «presente almeno dal» il certificato più vecchio che lo dichiara; la potenza dal più recente
        if not attuale['dal'] or cert['data'] < attuale['dal']:
            attuale['dal'] = cert['data']
        if cert['kw'] is not None and (attuale.get('kw_data') or '') <= cert['data']:
            attuale['kw'], attuale['kw_data'] = cert['kw'], cert['data']

    # Calcolo
    uscita = []
    for dati in assegnati.values():
        forma, tag = dati['forma'], dati['forma'].tag
        tetto, calcolo = tetto_di(tag, dati['funzione'])
        coeff, kwp_m2, resa = {
            'piano': (COEFF_PIANO, KWP_M2_PIANO, pvgis['resa_piano_kwh_kwp']),
            'falde': (COEFF_FALDE, KWP_M2_FALDE, pvgis['resa_falde_kwh_kwp']),
            'prudente': (COEFF_PRUDENTE, KWP_M2_PIANO, pvgis['resa_falde_kwh_kwp']),
        }[calcolo]
        netta = max(0.0, forma.area - forma.perimetro * MARGINE_M + 4 * MARGINE_M ** 2)
        utile = netta * coeff
        if utile < MIN_UTILE_M2:
            conteggi['tetti_troppo_piccoli'] += 1
            continue
        potenza = round(utile * kwp_m2, 1)
        motivi = list(dati['motivi'])
        if tetto == 'non noto':
            motivi.append('tetto non noto')
        if len(dati['voci']) > 1:
            altre = sorted(set(dati['voci'][1:]) - {dati['nome']})
            if altre:
                motivi.append('nella stessa sagoma anche: ' + '; '.join(altre))
        impianto = impianti.get(forma.id)
        dubbi = [m for m in motivi if not m.startswith('nella stessa sagoma')]
        if any(m.startswith('proprietà dedotta') for m in dubbi):
            affidabilita = 'bassa'
        else:
            affidabilita = 'alta' if not dubbi else 'media' if len(dubbi) == 1 else 'bassa'
        anello = [latlon(x, y) for x, y in semplifica(forma.principale, SEMPLIFICA_M)]
        sagoma = [[round(a, 5), round(b, 5)] for a, b in anello]
        if sagoma[0] != sagoma[-1]:
            sagoma.append(sagoma[0])
        centro = latlon(*forma.centro)
        uscita.append({
            'id': forma.id,
            'nome': dati['nome'],
            'indirizzo': dati['indirizzo'] or None,
            'proprietario': dati['proprietario'],
            'funzione': dati['funzione'],
            'fonte_proprieta': dati['fonte'],
            'tetto': tetto,
            'calcolo': calcolo,
            'superficie_m2': round(forma.area),
            'superficie_utile_m2': round(utile),
            'potenza_kwp': potenza,
            'produzione_kwh_anno': round(potenza * resa),
            'impianto': 'presente' if impianto else 'non noto',
            'fonte_impianto': impianto['fonte'] if impianto else None,
            'impianto_dal': impianto['dal'] if impianto else None,
            'impianto_kw': impianto['kw'] if impianto else None,
            'affidabilita': affidabilita,
            'motivi': motivi,
            'centro': [round(centro[0], 5), round(centro[1], 5)],
            'sagoma': sagoma,
        })
    distingui_nomi(uscita)
    uscita.sort(key=lambda e: (-e['potenza_kwp'], e['id']))
    return uscita, non_abbinati, conteggi


def distingui_nomi(edifici):
    """Più sagome con lo stesso nome (i padiglioni dell'ospedale, i corpi di una scuola, le case ERP in vie diverse) non
    si distinguevano nella tabella (decisione dell'utente del 03/12/2026): se gli indirizzi sono diversi si aggiunge
    l'indirizzo; più sagome allo stesso indirizzo diventano «edificio 1 di N», dalla più grande."""
    gruppi = defaultdict(list)
    for e in edifici:
        gruppi[e['nome']].append(e)
    for nome, stessi in gruppi.items():
        if len(stessi) < 2:
            continue
        per_indirizzo = defaultdict(list)
        for e in stessi:
            per_indirizzo[e['indirizzo']].append(e)
        for indirizzo, voci in per_indirizzo.items():
            base = f'{nome}, {indirizzo}' if len(per_indirizzo) > 1 and indirizzo else nome
            voci.sort(key=lambda e: (-e['superficie_m2'], e['id']))
            for i, e in enumerate(voci, 1):
                e['nome'] = f'{base}, edificio {i} di {len(voci)}' if len(voci) > 1 else base


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('uscita', nargs='?', help='file JSON da scrivere, di solito data/fotovoltaico.json')
    ap.add_argument('--cache', help='cartella (fuori dal repo) dove tenere le risposte di Overpass e PVGIS')
    ap.add_argument('--elenco', default=str(ELENCO_CSV), help="CSV dell'elenco degli immobili del Comune")
    ap.add_argument('--estrai-elenco', nargs=2, metavar=('PDF', 'CSV'),
                    help="estrae dal PDF del Comune il CSV dell'elenco (serve pdfplumber) ed esce")
    ap.add_argument('--dettagli', action='store_true', help='stampa gli abbinamenti dei certificati CENED')
    args = ap.parse_args()
    global DEBUG
    DEBUG = args.dettagli
    if args.estrai_elenco:
        estrai_elenco(*args.estrai_elenco)
        return
    if not args.uscita:
        ap.error('manca il file da scrivere')

    elenco = leggi_elenco(args.elenco)
    pvgis = leggi_pvgis(args.cache)
    cened = leggi_cened(args.cache)
    osm = leggi_osm(args.cache)
    letto = (osm.get('osm3s', {}).get('timestamp_osm_base') or date.today().isoformat())[:10]
    edifici, non_abbinati, conteggi = costruisci(elenco, osm, pvgis, cened)
    if not edifici:
        sys.exit('Nessun edificio: OSM o elenco vuoti, il file non si tocca')

    dati = {
        'generato': date.today().isoformat(),
        'fonti': {
            'immobili': {'nome': ELENCO_NOME, 'url': ELENCO_URL, 'data': ELENCO_DATA},
            'osm': {'nome': 'OpenStreetMap', 'licenza': 'ODbL', 'letto': letto},
            'pvgis': pvgis,
            'cened': {'nome': CENED_NOME, 'url': CENED_PAGINA, 'licenza': 'CC0', 'letto': date.today().isoformat(),
                      'certificati_dal': CENED_DAL},
        },
        'ipotesi': {'kwp_m2_piano': KWP_M2_PIANO, 'kwp_m2_falde': KWP_M2_FALDE, 'coeff_piano': COEFF_PIANO,
                    'coeff_falde': COEFF_FALDE, 'coeff_prudente': COEFF_PRUDENTE, 'margine_m': MARGINE_M,
                    'min_utile_m2': MIN_UTILE_M2},
        'conteggi': conteggi,
        'non_abbinati': {'numero': len(non_abbinati), 'elenco': non_abbinati},
        'edifici': edifici,
    }
    testo = json.dumps(dati, ensure_ascii=False, separators=(',', ':'))
    # Un edificio per riga: il file resta piccolo e git ne mostra i cambiamenti per edificio
    testo = testo.replace(',"edifici":[{', ',"edifici":[\n{').replace('},{"id":"osm-', '},\n{"id":"osm-')
    Path(args.uscita).write_text(testo + '\n', encoding='utf-8')
    tot = sum(e['potenza_kwp'] for e in edifici)
    print(f"{len(edifici)} edifici, {tot:.0f} kWp; elenco: {conteggi['tenute']} tenute, {conteggi['abbinate']} "
          f"abbinate, {len(non_abbinati)} non abbinate")


if __name__ == '__main__':
    main()
