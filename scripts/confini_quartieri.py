"""Confini dei 9 quartieri di Busto Arsizio dal Piano di Governo del Territorio (PGT) vigente, per la mappa.

Uso: uv run --no-project --python 3.12 --with pymupdf --with shapely --with scipy --with numpy \
         python -I scripts/confini_quartieri.py data/mappa.json data/quartieri.json [B2.pdf]
(si rilancia a mano, come build_quartieri.py; aggiorna solo i campi dei confini di data/quartieri.json). Con il terzo
argomento legge il PDF della tavola già scaricato invece di scaricarlo. La georeferenziazione (confine_metrico,
adatta) serve anche a scripts/servizi_pgt.py.

Fonte (trovata il 03/12/2026): Piano dei servizi, tavola B2 «Quadro conoscitivo dei servizi esistenti», scala
1:10.000, voce di legenda «Individuazione dei quartieri». Il PDF sta nella cartella pubblica Nextcloud del PGT vigente,
linkata dalla pagina del PGT sul sito del Comune. La relazione B7 (capitolo 3) nomina e numera i quartieri; nella
tavola le etichette dei servizi cominciano con quel numero (8Ib3 = quartiere 8, Beata Giuliana).

Come: i confini sono 9 tracciati vettoriali marroni. Il PDF non ha coordinate, quindi si adatta l'unione dei 9 al
confine comunale di OpenStreetMap (data/mappa.json) con una similitudine (scala, rotazione, traslazione). Verifica del
03/12/2026: sovrapposizione 99,4%, bordo a 4 m dal confine OSM in mediana, scala 3,528 m per punto (1:10.000 esatto),
rotazione 0,1 gradi; ogni poligono contiene quasi solo etichette col suo numero. Lo script si ferma se la
sovrapposizione scende sotto SOGLIA_IOU o se un poligono ha troppe etichette di altri quartieri.
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pymupdf
from scipy.optimize import minimize
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
from build_mappa import SEMPLIFICA, flat  # noqa: E402
from raccogli_notizie import USER_AGENT  # noqa: E402

PDF = ('https://nextcloud-municipium.maggiolicloud.it/public.php/webdav/Piano_dei_servizi/'
       'B2_Servizi%20esistenti.pdf')
CONDIVISIONE = '3K8sQSxYDE6GtQZ'  # cartella pubblica «PGT vigente», dalla pagina del PGT del Comune
PAGINA_PGT = 'https://www.comune.bustoarsizio.va.it/it/documenti_pubblici/pgt-piano-di-governo-del-territorio'
MARRONE = (0.537, 0.439, 0.267)
NOMI = {1: 'San Giovanni', 2: 'San Michele', 3: 'Santi Apostoli', 4: "Sant'Edoardo", 5: 'Sacconago', 6: 'Borsano',
        7: 'Madonna Regina', 8: 'Beata Giuliana', 9: "Sant'Anna"}
SOGLIA_IOU = 0.98
MAX_ESTRANEE = 0.05  # quota massima di etichette di altri quartieri dentro un poligono


def scarica(cartella):
    pdf = Path(cartella) / 'b2.pdf'
    subprocess.run(['curl', '-sSL', '--fail', '--max-time', '300', '-A', USER_AGENT, '-u', f'{CONDIVISIONE}:',
                    '-o', str(pdf), PDF], check=True)
    return pdf


def poligoni_pdf(pdf):
    pagina = pymupdf.open(pdf)[0]
    poligoni = []
    for dr in pagina.get_drawings():
        if tuple(round(x, 3) for x in (dr.get('color') or ())) != MARRONE or len(dr['items']) < 10:
            continue
        pts = []
        for it in dr['items']:
            seq = [it[1], it[-1]] if it[0] == 'l' else ([it[1], it[2], it[3], it[4]] if it[0] == 'c' else [])
            for q in seq:
                if not pts or abs(pts[-1][0] - q.x) > 1e-6 or abs(pts[-1][1] - q.y) > 1e-6:
                    pts.append((q.x, -q.y))  # y verso l'alto
        poligoni.append(Polygon(pts).buffer(0))
    etichette = [(int(w[0]), Point((x0 + x1) / 2, -(y0 + y1) / 2))
                 for x0, y0, x1, y1, w, *_ in pagina.get_text('words') if len(w) >= 3 and w[0].isdigit() and w[1].isalpha()]
    return poligoni, etichette


def confine_metrico(m):
    """Confine comunale di data/mappa.json in metri attorno al centro del comune, e la funzione inversa in gradi."""
    g = m['griglia']
    lat = np.array(m['confine'][0::2]) / g['scala'] + g['lat0']
    lon = np.array(m['confine'][1::2]) / g['scala'] + g['lon0']
    # Coordinate locali in metri attorno al centro del comune
    lat_m, lon_m = 111132.0, 111320.0 * math.cos(math.radians(lat.mean()))
    x0, y0 = lon.mean(), lat.mean()
    confine = Polygon(list(zip((lon - x0) * lon_m, (lat - y0) * lat_m)))
    in_gradi = lambda xy: [(x / lon_m + x0, y / lat_m + y0) for x, y in xy]  # noqa: E731
    return confine, in_gradi


def adatta(poligoni, confine):
    """Similitudine che porta l'unione dei poligoni del PDF sul confine OSM: (funzione, sovrapposizione, parametri)."""
    unione = unary_union(poligoni)
    cx, cy = unione.centroid.x, unione.centroid.y

    def trasforma(geom, s, th, tx, ty):
        geom = affinity.rotate(affinity.translate(geom, -cx, -cy), th, origin=(0, 0), use_radians=True)
        return affinity.translate(affinity.scale(geom, s, s, origin=(0, 0)), tx, ty)

    def costo(v):
        t = trasforma(unione, *v)
        return 1 - t.intersection(confine).area / t.union(confine).area

    inizio = [math.sqrt(confine.area / unione.area), 0, confine.centroid.x, confine.centroid.y]
    ris = minimize(costo, inizio, method='Nelder-Mead', options={'xatol': 1e-4, 'fatol': 1e-7, 'maxiter': 4000})
    iou = 1 - ris.fun
    print(f'Sovrapposizione col confine OSM {iou:.4f}, scala {ris.x[0]:.4f} m per punto, '
          f'rotazione {math.degrees(ris.x[1]):.2f} gradi')
    if iou < SOGLIA_IOU:
        sys.exit('Sovrapposizione troppo bassa: controllare a mano')
    return (lambda geom: trasforma(geom, *ris.x)), iou, ris.x


def main(mappa_path, quartieri_path, pdf=None):
    m = json.load(open(mappa_path, encoding='utf-8'))
    confine, in_gradi = confine_metrico(m)
    if pdf:
        poligoni, etichette = poligoni_pdf(pdf)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            poligoni, etichette = poligoni_pdf(scarica(tmp))
    if len(poligoni) != 9:
        sys.exit(f'Trovati {len(poligoni)} confini invece di 9: la tavola è cambiata, controllare a mano')
    sul_confine, _, _ = adatta(poligoni, confine)

    confini = []
    for p in poligoni:
        dentro = [n for n, pt in etichette if p.contains(pt)]
        numero = max(set(dentro), key=dentro.count)
        if sum(n != numero for n in dentro) > MAX_ESTRANEE * len(dentro):
            sys.exit(f'Quartiere {numero}: troppe etichette di altri quartieri, controllare a mano')
        geo = sul_confine(p).intersection(confine)
        if geo.geom_type != 'Polygon':
            geo = max(geo.geoms, key=lambda q: q.area)
        anello = Polygon(in_gradi(geo.exterior.coords)).simplify(SEMPLIFICA)
        centro = Polygon(in_gradi(geo.exterior.coords)).representative_point()
        confini.append({'n': NOMI[numero], 'km2': round(geo.area / 1e6, 2), 'p': flat([(centro.x, centro.y)]),
                        'g': flat(anello.exterior.coords)})
        print(f"{NOMI[numero]}: {confini[-1]['km2']} km2")
    if len({c['n'] for c in confini}) != 9:
        sys.exit('Due poligoni con lo stesso quartiere: controllare a mano')

    dati = json.load(open(quartieri_path, encoding='utf-8'))
    dati['fonte_confini'] = ('Comune di Busto Arsizio, PGT vigente, Piano dei servizi, tavola B2 '
                             '«Quadro conoscitivo dei servizi esistenti» (individuazione dei quartieri)')
    dati['link_confini'] = PAGINA_PGT
    dati['confini'] = sorted(confini, key=lambda c: c['n'])
    # Una voce per riga, come data/studi.json: il file resta leggibile e i diff piccoli
    righe = []
    for chiave, valore in dati.items():
        if isinstance(valore, list):
            voci = ',\n'.join('  ' + json.dumps(v, ensure_ascii=False) for v in valore)
            righe.append(f' {json.dumps(chiave)}: [\n{voci}\n ]')
        else:
            righe.append(f' {json.dumps(chiave)}: {json.dumps(valore, ensure_ascii=False)}')
    with open(quartieri_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(righe) + '\n}\n')
    print(f'Scritto {quartieri_path}: {len(confini)} confini')


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
