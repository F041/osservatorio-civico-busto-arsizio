"""Residenti dei 9 quartieri del PGT, dalle sezioni di censimento ISTAT, per i tassi dello studio sui quartieri.

Uso: uv run --no-project --python 3.12 --with pyshp --with shapely --with pyproj --with openpyxl \
         python -I scripts/residenti_quartieri.py data/mappa.json data/quartieri.json data/quartieri-residenti.json \
         [--basi R03_21.zip] [--dati Dati_regionali_2023.zip]
(si rilancia a mano quando cambiano i confini, cioè dopo scripts/confini_quartieri.py, o quando ISTAT pubblica un
anno nuovo; senza --basi e --dati scarica i due archivi in una cartella temporanea, circa 320 MB)

Fonti (ISTAT, licenza CC BY 4.0, https://www.istat.it/note-legali/):
- confini delle sezioni di censimento 2021 (basi territoriali, Lombardia, WGS84 UTM 32N): BASI;
- popolazione residente per sezione di censimento, censimento permanente, anno 2023 (file regionali): DATI.
Confini dei quartieri: data/quartieri.json, campo `confini` (PGT vigente, tavola B2, scripts/confini_quartieri.py).
La pagina Popolazione non usa questo file: lì restano le 12 zone stimate dagli elettori (decisione dell'utente).

Metodo: ogni sezione conta per il quartiere che la contiene. Una sezione a cavallo di due quartieri si divide in
proporzione all'area che cade in ognuno (si suppone che i residenti siano sparsi in modo uniforme nella sezione).
La somma dei 9 quartieri deve tornare con il totale del Comune: lo script si ferma se si perde più dello 0,5%.
"""
import json
import math
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import openpyxl
import shapefile
from pyproj import Transformer
from shapely.geometry import Polygon, shape

sys.path.insert(0, str(Path(__file__).parent))
from raccogli_notizie import USER_AGENT  # noqa: E402

BASI = 'https://www.istat.it/storage/cartografia/basi_territoriali/2021/R03_21.zip'
DATI = 'https://esploradati.istat.it/databrowser/DWL/PERMPOP/SUBCOM/Dati_regionali_2023.zip'
PAGINA_BASI = 'https://www.istat.it/notizia/basi-territoriali-e-variabili-censuarie/'
ANNO = 2023
PRO_COM = 12026  # Busto Arsizio
FOGLIO_DATI = 'Dati_regionali_2023/R03_Lombardia_2023_sezioni.xlsx'
SHP = 'SHP/R03_21_WGS84'
QUOTA_A_CAVALLO = (0.05, 0.95)  # una sezione è «a cavallo» se nessun quartiere ne ha più del 95% dell'area
PERDITA_MASSIMA = 0.005
DISTANZA_MASSIMA = 200  # metri: una sezione abitata fuori dai confini e più lontana di così ferma lo script


def scarica(url, destinazione):
    subprocess.run(['curl', '-sSL', '--fail', '--max-time', '1800', '-A', USER_AGENT, '-o', str(destinazione), url],
                   check=True)
    return destinazione


def sezioni(basi_zip, cartella):
    """Confini delle sezioni di Busto: {SEZ21_ID: poligono in metri (UTM 32N)}."""
    with zipfile.ZipFile(basi_zip) as z:
        for est in ('.shp', '.shx', '.dbf', '.prj'):
            z.extract(SHP + est, cartella)
    out = {}
    with shapefile.Reader(str(Path(cartella) / SHP), encoding='latin-1') as lettore:
        campi = [f[0] for f in lettore.fields[1:]]
        i_com, i_sez = campi.index('PRO_COM'), campi.index('SEZ21_ID')
        for rec, forma in zip(lettore.iterRecords(), lettore.iterShapes()):
            if int(rec[i_com]) == PRO_COM:
                out[int(rec[i_sez])] = shape(forma.__geo_interface__).buffer(0)
    return out


def residenti(dati_zip, cartella):
    """Residenti per sezione di Busto: {SEZ21_ID: P1}."""
    with zipfile.ZipFile(dati_zip) as z:
        z.extract(FOGLIO_DATI, cartella)
    libro = openpyxl.load_workbook(Path(cartella) / FOGLIO_DATI, read_only=True)
    righe = libro.worksheets[0].iter_rows(values_only=True)
    testa = next(righe)
    i_com, i_sez, i_p1 = testa.index('PROCOM'), testa.index('SEZ21_ID'), testa.index('P1')
    out = {int(r[i_sez]): int(r[i_p1] or 0) for r in righe if r[i_com] is not None and int(r[i_com]) == PRO_COM}
    libro.close()  # su Windows il file aperto impedirebbe di cancellare la cartella temporanea
    return out


def quartieri(mappa_path, quartieri_path):
    """Confini del PGT in metri (UTM 32N): {nome: poligono}."""
    g = json.load(open(mappa_path, encoding='utf-8'))['griglia']
    utm = Transformer.from_crs('EPSG:4326', 'EPSG:32632', always_xy=True)
    out = {}
    for q in json.load(open(quartieri_path, encoding='utf-8'))['confini']:
        lon = [g['lon0'] + v / g['scala'] for v in q['g'][1::2]]
        lat = [g['lat0'] + v / g['scala'] for v in q['g'][0::2]]
        out[q['n']] = Polygon(list(zip(*utm.transform(lon, lat)))).buffer(0)
    return out


def main(mappa_path, quartieri_path, out_path, basi_zip=None, dati_zip=None):
    with tempfile.TemporaryDirectory() as tmp:
        basi_zip = basi_zip or scarica(BASI, Path(tmp) / 'basi.zip')
        dati_zip = dati_zip or scarica(DATI, Path(tmp) / 'dati.zip')
        sez = sezioni(basi_zip, tmp)
        pop = residenti(dati_zip, tmp)
    quart = quartieri(mappa_path, quartieri_path)
    totale = sum(pop.values())
    senza_confine = sum(p for s, p in pop.items() if s not in sez)
    if senza_confine:
        sys.exit(f'{senza_confine} residenti in sezioni senza confine: le basi territoriali non sono quelle del 2021')

    per_quartiere = defaultdict(float)
    a_cavallo = []
    fuori = []
    for s, poligono in sez.items():
        p = pop.get(s, 0)
        quote = {n: poligono.intersection(q).area / poligono.area for n, q in quart.items()}
        quote = {n: v for n, v in quote.items() if v > 0}
        dentro = sum(quote.values())
        if not dentro:
            # Sezione sul bordo del Comune, fuori dai 9 confini (che seguono il confine di OpenStreetMap, non quello
            # ISTAT): va al quartiere più vicino
            vicino = min(quart, key=lambda n: quart[n].distance(poligono))
            if p and quart[vicino].distance(poligono) > DISTANZA_MASSIMA:
                sys.exit(f'Sezione {s} ({p} residenti) lontana da tutti i quartieri: controllare i confini')
            quote, dentro = {vicino: 1.0}, 1.0
            fuori.append((s, p))
        # Le piccole parti fuori dai 9 confini (il PGT combacia col confine OSM al 99%) vanno ai quartieri toccati
        for n, v in quote.items():
            per_quartiere[n] += p * v / dentro
        if max(quote.values()) / dentro < QUOTA_A_CAVALLO[1] and p:
            a_cavallo.append((s, p))

    assegnati = sum(per_quartiere.values())
    if abs(assegnati - totale) > PERDITA_MASSIMA * totale:
        sys.exit(f'Assegnati {assegnati:.0f} residenti su {totale}: controllare i confini')
    # Arrotondamento che conserva il totale (metodo dei resti più grandi)
    interi = {n: math.floor(v) for n, v in per_quartiere.items()}
    for n in sorted(per_quartiere, key=lambda n: per_quartiere[n] - interi[n], reverse=True)[:totale - sum(interi.values())]:
        interi[n] += 1

    dati = {
        'generato': date.today().isoformat(),
        'fonte': f'ISTAT, popolazione residente per sezione di censimento, censimento permanente, anno {ANNO}; '
                 'confini delle sezioni di censimento 2021 (basi territoriali). Quartieri: PGT vigente del Comune, '
                 'tavola B2 del Piano dei servizi.',
        'licenza': 'CC BY 4.0 (ISTAT)',
        'link': [PAGINA_BASI, DATI],
        'anno': ANNO,
        'metodo': 'Ogni sezione di censimento conta per il quartiere che la contiene; una sezione a cavallo di due '
                  'quartieri si divide in proporzione all\'area che cade in ognuno.',
        'residenti_comune': totale,
        'sezioni': len(sez),
        'sezioni_a_cavallo': len(a_cavallo),
        'residenti_sezioni_a_cavallo': sum(p for _, p in a_cavallo),
        'quartieri': [{'n': n, 'residenti': interi[n], 'km2': round(quart[n].area / 1e6, 2)} for n in sorted(interi)],
    }
    righe = []
    for chiave, valore in dati.items():
        if chiave == 'quartieri':
            voci = ',\n'.join('  ' + json.dumps(v, ensure_ascii=False) for v in valore)
            righe.append(f' {json.dumps(chiave)}: [\n{voci}\n ]')
        else:
            righe.append(f' {json.dumps(chiave)}: {json.dumps(valore, ensure_ascii=False)}')
    with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(righe) + '\n}\n')
    print(f'Sezioni fuori dai 9 confini, date al quartiere più vicino: {len(fuori)} ({sum(p for _, p in fuori)} residenti)')
    print(f'Scritto {out_path}: {totale} residenti in {len(sez)} sezioni, {len(a_cavallo)} a cavallo '
          f'({dati["residenti_sezioni_a_cavallo"]} residenti)')
    for q in dati['quartieri']:
        print(f"  {q['n']}: {q['residenti']}")


if __name__ == '__main__':
    argomenti = sys.argv[1:]
    opzioni = {}
    for nome in ('--basi', '--dati'):
        if nome in argomenti:
            i = argomenti.index(nome)
            opzioni[nome[2:] + '_zip'] = argomenti[i + 1]
            del argomenti[i:i + 2]
    if len(argomenti) != 3:
        sys.exit(__doc__)
    main(*argomenti, **opzioni)
