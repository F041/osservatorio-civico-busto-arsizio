"""Servizi esistenti per zona dalla tavola B2 del Piano dei servizi del PGT vigente: scrive data/servizi-pgt.json (issue #34).

Uso: uv run --no-project --python 3.12 --with pymupdf --with shapely --with scipy --with numpy \
         python -I scripts/servizi_pgt.py <B2_Servizi esistenti.pdf>
(si rilancia a mano dopo scripts/zone_vie.py; il PDF si scarica a mano dalla pagina del PGT sul sito del Comune,
cartella «PGT vigente», Piano_dei_servizi/B2_Servizi esistenti.pdf: il server dei file ha un robots.txt che chiude
tutto, quindi lo script non scarica niente)

Cosa c'è nella tavola: ogni servizio ha un'etichetta come «8Ib3» = quartiere 8 (Beata Giuliana), tipo Ib (istruzione
obbligatoria), numero 3. Numeri dei quartieri e tipi sono quelli della relazione B7 (capitolo 3, tabella 1) e della
legenda. Nomi e indirizzi non ci sono: stanno nelle schede B1, che non leggiamo.
Come: le etichette si georeferenziano con la stessa similitudine dei confini (scripts/confini_quartieri.py). Prova del
05/12/2026: 26 dei 32 parchi e giardini di data/mappa.json hanno un'etichetta Va entro 35 m, le stazioni un Ni entro
10 m. Per ogni servizio:
- zona: il quartiere del numero dell'etichetta; San Giovanni e Beata Giuliana si dividono con la zona della via più
  vicina in data/zone-vie.json (quindi valgono le correzioni a mano), se è una delle zone di quel quartiere;
  altrimenti col punto OpenStreetMap più vicino, come in scripts/zone_vie.py;
- via: la via di data/mappa.json più vicina all'etichetta (non l'indirizzo ufficiale);
- nome: solo se un luogo con nome di data/mappa.json dello stesso genere (parco, stazione, ospedale) sta entro
  DISTANZA_NOME metri, altrimenti null.
Più etichette con lo stesso codice (parcheggi grandi) sono un servizio solo.
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf
from shapely.geometry import LineString, Point

sys.path.insert(0, str(Path(__file__).parent))
from confini_quartieri import NOMI, PAGINA_PGT, adatta, confine_metrico, poligoni_pdf  # noqa: E402
from zone_vie import DIVISI, tipografico  # noqa: E402

RADICE = Path(__file__).resolve().parent.parent
MAPPA = RADICE / 'data' / 'mappa.json'
QUARTIERI = RADICE / 'data' / 'quartieri.json'
ZONE_VIE = RADICE / 'data' / 'zone-vie.json'
USCITA = RADICE / 'data' / 'servizi-pgt.json'
DISTANZA_NOME = 60  # metri
# Tipi della tavola B2 (legenda) e della relazione B7, tabella 1
TIPI = {
    'Ib': 'istruzione obbligatoria', 'Is': 'istruzione superiore', 'U': 'università',
    'Tc': 'cultura ed esposizioni', 'Ts': 'sport',
    'Si': 'istituzioni e uffici', 'Sc': 'caserme, giustizia, sicurezza',
    'As': 'sanità', 'Ap': 'servizi socio-assistenziali',
    'Rc': 'chiese', 'Ro': 'sale e oratori',
    'Gt': 'servizi generali e impianti tecnologici', 'Gc': 'cimiteri',
    'Va': 'verde', 'P': 'parcheggi', 'Ni': 'nodi di interscambio',
}
# Refusi nella tavola: lettere minuscole al posto delle maiuscole (5ls1, 9sc1, 6p10, 8va9)
REFUSI = {'ls': 'Is', 'sc': 'Sc', 'p': 'P', 'va': 'Va'}
# Generi dei luoghi con nome di data/mappa.json, per prendere il nome solo da un luogo dello stesso tipo
GENERE_LUOGO = [(re.compile(r'^(Parco|Giardin)'), 'Va'), (re.compile(r'^(Busto Arsizio (FS|Nord)|Stazione)'), 'Ni'),
                (re.compile(r'^ASST'), 'As')]


def leggi_codice(parola):
    m = re.fullmatch(r'([1-9])([A-Za-z]{1,2})(\d+)', parola)
    if not m:
        return None
    tipo = REFUSI.get(m.group(2), m.group(2))
    return (int(m.group(1)), tipo, int(m.group(3))) if tipo in TIPI else None


def main(pdf):
    mappa = json.load(open(MAPPA, encoding='utf-8'))
    dati_q = json.load(open(QUARTIERI, encoding='utf-8'))
    zone_vie = json.load(open(ZONE_VIE, encoding='utf-8'))
    confine, _ = confine_metrico(mappa)
    poligoni, _ = poligoni_pdf(pdf)
    if len(poligoni) != 9:
        sys.exit(f'Trovati {len(poligoni)} confini invece di 9: la tavola è cambiata, controllare a mano')
    sul_confine, iou, _ = adatta(poligoni, confine)

    # Coordinate di data/mappa.json nelle stesse coordinate metriche del confine
    g = mappa['griglia']
    lat = [v / g['scala'] + g['lat0'] for v in mappa['confine'][0::2]]
    lon = [v / g['scala'] + g['lon0'] for v in mappa['confine'][1::2]]
    lat_m, lon_m = 111132.0, 111320.0 * math.cos(math.radians(sum(lat) / len(lat)))
    x0, y0 = sum(lon) / len(lon), sum(lat) / len(lat)

    def locale(flat):
        return [((flat[i + 1] / g['scala'] + g['lon0'] - x0) * lon_m, (flat[i] / g['scala'] + g['lat0'] - y0) * lat_m)
                for i in range(0, len(flat), 2)]

    vie = [(v['n'], LineString(c)) for v in mappa['vie'] for c in map(locale, v['g']) if len(c) >= 2]
    luoghi = []
    for luogo in mappa['luoghi']:
        genere = next((t for r, t in GENERE_LUOGO if r.search(luogo['n'])), None)
        if genere:
            luoghi.append((luogo['n'], genere, Point(locale(luogo['p'])[0])))
    punti_osm = {q['n']: Point(locale(q['p'])[0]) for q in dati_q['quartieri']}
    nomi_pgt = {numero: nome for numero, nome in NOMI.items()}

    # Etichette: codice -> punti
    pagina = pymupdf.open(pdf)[0]
    etichette = {}
    scartate = []
    for x0_, y0_, x1_, y1_, parola, *_ in pagina.get_text('words'):
        if not re.fullmatch(r'[1-9][A-Za-z]{1,2}\d+', parola):
            continue
        cod = leggi_codice(parola)
        if not cod:
            scartate.append(parola)
            continue
        punto = sul_confine(Point((x0_ + x1_) / 2, -(y0_ + y1_) / 2))
        etichette.setdefault(cod, []).append(punto)
    if scartate:
        print('Etichette non riconosciute:', ', '.join(sorted(set(scartate))))
    if len(etichette) < 400:
        sys.exit(f'Solo {len(etichette)} servizi nella tavola: è cambiata, controllare a mano')

    servizi = []
    fuori = 0
    for (numero, tipo, n), punti in sorted(etichette.items()):
        # La via più vicina a ogni etichetta; con più etichette vince la via più frequente
        vicine = [min(((p.distance(linea), nome) for nome, linea in vie))[1] for p in punti]
        via = Counter(vicine).most_common(1)[0][0]
        centro = punti[0]
        pgt = nomi_pgt[numero]
        if pgt in DIVISI:
            zona = zone_vie['vie'].get(via)
            if zona not in DIVISI[pgt]:
                zona = min(DIVISI[pgt], key=lambda z: centro.distance(punti_osm[DIVISI[pgt][z]]))
        else:
            zona = tipografico(pgt)
        if not any(confine.buffer(50).contains(p) for p in punti):
            fuori += 1
        nome = None
        vicini = [(centro.distance(p), nl) for nl, genere, p in luoghi if genere == tipo]
        if vicini and min(vicini)[0] <= DISTANZA_NOME:
            nome = min(vicini)[1]
        servizi.append({'zona': zona, 'tipo': TIPI[tipo], 'nome': nome, 'via': via,
                        'codice': f'{numero}{tipo}{n}'})
    if fuori:
        print(f'Attenzione: {fuori} servizi con l\'etichetta fuori dal confine del comune')
    zone = zone_vie['zone']
    if any(s['zona'] not in zone for s in servizi):
        sys.exit('Una zona dei servizi non è tra le 12 di data/zone-vie.json')
    servizi.sort(key=lambda s: (zone.index(s['zona']), s['tipo'], s['codice']))

    dati = {
        'nota': ('Servizi esistenti (pubblici e privati di uso pubblico) disegnati nella tavola B2 del Piano dei servizi '
                 'del PGT vigente (tavola del dicembre 2018, censimento dei servizi del 2012): alcuni possono essere '
                 'cambiati. Tipo e quartiere vengono dal codice della tavola; la via è la via della mappa più vicina '
                 'all\'etichetta, non l\'indirizzo; il nome c\'è solo per parchi, stazioni e ospedale riconosciuti '
                 'sulla mappa. Script: scripts/servizi_pgt.py.'),
        'fonte': ('Comune di Busto Arsizio, PGT vigente, Piano dei servizi, tavola B2 «Quadro conoscitivo dei servizi '
                  'esistenti» e relazione B7; nomi di vie e luoghi da OpenStreetMap (ODbL)'),
        'link': PAGINA_PGT,
        'servizi': servizi,
    }
    with open(USCITA, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}'
                                   for k, v in dati.items() if k != 'servizi'))
        f.write(',\n "servizi": [\n' + ',\n'.join('  ' + json.dumps(s, ensure_ascii=False) for s in servizi) + '\n ]\n}\n')
    print(f'Scritto {USCITA.relative_to(RADICE)}: {len(servizi)} servizi (sovrapposizione dei confini {iou:.4f})')
    for z in zone:
        conta = Counter(s['tipo'] for s in servizi if s['zona'] == z)
        print(f'  {z}: {sum(conta.values())}  ' + ', '.join(f'{t} {c}' for t, c in conta.most_common()))
    print('Con nome:', sum(1 for s in servizi if s['nome']))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
