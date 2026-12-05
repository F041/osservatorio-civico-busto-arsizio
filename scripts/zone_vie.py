"""In quale delle 12 zone della pagina Popolazione sta ogni via della mappa: scrive data/zone-vie.json (issue #34).

Uso: uv run --no-project --python 3.12 python -I scripts/zone_vie.py
(solo libreria standard; si rilancia a mano quando cambiano data/mappa.json, i confini di data/quartieri.json o la
lista controllata in revisione/zone-vie.tsv)

Le 12 zone sono i gruppi di data/popolazione.json (senza le «Sezioni speciali»). Il PGT ha confini per 9 quartieri
(data/quartieri.json, campo confini). Regole:
1. Una via va nel quartiere del PGT dove sta la parte più lunga del suo tracciato: stessa regola e stessi conti di
   js/tassi-quartieri.js (tracciato diviso in pezzi di 10 m, punto nel poligono). Un luogo della mappa (parco,
   stazione) va nel quartiere che contiene il suo punto. Una via o un luogo fuori da tutti i poligoni (bordo del
   comune) va nel quartiere più vicino.
2. Sette quartieri del PGT sono anche zone. Gli altri due si dividono: San Giovanni in Centro, Frati e San Giuseppe;
   Beata Giuliana in Beata Giuliana e Redentore. Ogni pezzo della via dentro quel quartiere va alla zona col punto
   OpenStreetMap più vicino (lo stesso punto dei nomi sulla mappa, js/mappa.js: Centro usa il punto «San Giovanni»),
   e vince la zona con più metri. È una proposta: queste vie finiscono in `da_controllare`.
3. revisione/zone-vie.tsv è la lista che l'utente controlla a mano, una volta. Lo script la riscrive a ogni giro con
   tutte le vie dei due quartieri divisi; per correggere una via basta cambiare la colonna `zona`, per confermarla
   scrivere `si` in `controllata`. Una riga controllata (o con `zona` diversa da `proposta`) vince sulla proposta
   ed esce da `da_controllare`. Vale anche per vie di altri quartieri aggiunte a mano.
   Lo script disegna anche revisione/zone-vie.svg: la mappa delle vie dei due quartieri divisi, un colore per zona,
   col nome della via al passaggio del mouse (si apre nel browser).
"""
import csv
import json
import math
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
MAPPA = RADICE / 'data' / 'mappa.json'
QUARTIERI = RADICE / 'data' / 'quartieri.json'
POPOLAZIONE = RADICE / 'data' / 'popolazione.json'
USCITA = RADICE / 'data' / 'zone-vie.json'
LISTA = RADICE / 'revisione' / 'zone-vie.tsv'
DISEGNO = RADICE / 'revisione' / 'zone-vie.svg'

M_LAT = 1.11132  # metri per unità delle coordinate di data/mappa.json in latitudine (come js/tassi-quartieri.js)
PASSO = 10  # metri
# Quartieri del PGT senza una zona uguale: le zone in cui si dividono e il nome del punto OSM di ognuna
DIVISI = {
    'San Giovanni': {'Centro': 'San Giovanni', 'Frati': 'Frati', 'San Giuseppe': 'San Giuseppe'},
    'Beata Giuliana': {'Beata Giuliana': 'Beata Giuliana', 'Redentore': 'Redentore'},
}
COLONNE = ['via', 'zona', 'controllata', 'proposta', 'dettaglio']
SI = {'si', 'sì', 'x', 'ok'}
# Colori del disegno di controllo (palette categoriale della skill dataviz, validata)
COLORI = {'Centro': '#257de0', 'Frati': '#f47230', 'San Giuseppe': '#00b894', 'Beata Giuliana': '#f2a600',
          'Redentore': '#ee7fac'}


def tipografico(nome):
    return nome.replace("'", '’').strip()


def dentro(p, anello):
    x, y = p
    si = False
    j = len(anello) - 1
    for i in range(len(anello)):
        xi, yi = anello[i]
        xj, yj = anello[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            si = not si
        j = i
    return si


def distanza_segmento(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2)) if l2 else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def main():
    mappa = json.load(open(MAPPA, encoding='utf-8'))
    dati_q = json.load(open(QUARTIERI, encoding='utf-8'))
    zone = [g['nome'] for g in json.load(open(POPOLAZIONE, encoding='utf-8'))['gruppi']
            if not g['nome'].startswith('Sezioni speciali')]
    if len(zone) != 12:
        sys.exit(f'Attese 12 zone in popolazione.json, trovate {len(zone)}')

    m_lon = M_LAT * math.cos(math.radians(mappa['griglia']['lat0'] + 0.02))

    def metrico(flat):
        return [(flat[i + 1] * m_lon, flat[i] * M_LAT) for i in range(0, len(flat), 2)]

    quartieri = []
    for c in dati_q['confini']:
        anello = metrico(c['g'])
        xs, ys = [p[0] for p in anello], [p[1] for p in anello]
        quartieri.append((c['n'], anello, (min(xs), min(ys), max(xs), max(ys))))
    # Ogni quartiere del PGT diventa una zona o si divide: i nomi devono tornare con popolazione.json
    for n, *_ in quartieri:
        if n not in DIVISI and tipografico(n) not in zone:
            sys.exit(f'Il quartiere del PGT «{n}» non è tra le zone di popolazione.json')
    punti_osm = {q['n']: metrico(q['p'])[0] for q in dati_q['quartieri']}
    candidati = {pgt: {z: punti_osm[osm] for z, osm in zz.items()} for pgt, zz in DIVISI.items()}
    zone_divise = {z for zz in DIVISI.values() for z in zz}
    if not zone_divise | {tipografico(n) for n, *_ in quartieri} >= set(zone):
        sys.exit('Una zona di popolazione.json non ha né confini né punto OSM')

    def quartiere_di(p):
        for n, anello, (x0, y0, x1, y1) in quartieri:
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and dentro(p, anello):
                return n
        return None

    def quartiere_vicino(punti):
        migliore = (math.inf, None)
        for n, anello, _ in quartieri:
            for p in punti:
                for i in range(1, len(anello)):
                    d = distanza_segmento(p, anello[i - 1], anello[i])
                    if d < migliore[0]:
                        migliore = (d, n)
        return migliore[1]

    def zona_divisa(pgt, p):
        return min(candidati[pgt].items(), key=lambda kv: math.hypot(p[0] - kv[1][0], p[1] - kv[1][1]))[0]

    def zona_di(pgt):
        return tipografico(pgt)

    proposte = {}  # nome -> (zona, pgt, dettaglio)
    for v in mappa['vie']:
        pezzi = []  # (punto medio, lunghezza)
        for flat in v['g']:
            linea = metrico(flat)
            for i in range(1, len(linea)):
                a, b = linea[i - 1], linea[i]
                lungo = math.hypot(b[0] - a[0], b[1] - a[1])
                n = max(1, math.ceil(lungo / PASSO))
                for k in range(n):
                    t = (k + 0.5) / n
                    pezzi.append(((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), lungo / n))
        metri = {}
        per_pezzo = []
        for p, lungo in pezzi:
            q = quartiere_di(p)
            per_pezzo.append(q)
            if q:
                metri[q] = metri.get(q, 0) + lungo
        if metri:
            pgt = sorted(metri.items(), key=lambda kv: -kv[1])[0][0]
        else:
            pgt = quartiere_vicino([p for p, _ in pezzi])
        # Metri per zona, su tutti i pezzi: servono alla decisione nei quartieri divisi e al dettaglio della lista
        per_zona = {}
        for (p, lungo), q in zip(pezzi, per_pezzo):
            z = (zona_divisa(q, p) if q in DIVISI else zona_di(q)) if q else None
            per_zona[z] = per_zona.get(z, 0) + lungo
        if pgt in DIVISI:
            interni = {}
            for (p, lungo), q in zip(pezzi, per_pezzo):
                if q == pgt or not metri:
                    z = zona_divisa(pgt, p)
                    interni[z] = interni.get(z, 0) + lungo
            zona = sorted(interni.items(), key=lambda kv: -kv[1])[0][0]
        else:
            zona = zona_di(pgt)
        totale = sum(per_zona.values()) or 1
        dettaglio = ', '.join(f'{z or "fuori dal comune"} {round(100 * l / totale)}%'
                              for z, l in sorted(per_zona.items(), key=lambda kv: -kv[1]) if l / totale >= 0.05)
        proposte[v['n']] = (zona, pgt, dettaglio)
    for luogo in mappa['luoghi']:
        if luogo['n'] in proposte:
            continue
        p = metrico(luogo['p'])[0]
        pgt = quartiere_di(p) or quartiere_vicino([p])
        zona = zona_divisa(pgt, p) if pgt in DIVISI else zona_di(pgt)
        proposte[luogo['n']] = (zona, pgt, 'luogo (punto)')

    # Lista controllata a mano
    controllate = {}
    righe_vecchie = {}
    if LISTA.exists():
        with open(LISTA, encoding='utf-8-sig', newline='') as f:
            for i, r in enumerate(csv.DictReader(f, delimiter='\t'), start=2):
                via = (r.get('via') or '').strip()
                if not via:
                    continue
                zona = tipografico(r.get('zona') or '')
                trovata = next((z for z in zone if z.casefold() == zona.casefold()), None)
                if not trovata:
                    sys.exit(f'{LISTA.name}, riga {i}: «{r.get("zona")}» non è una delle 12 zone ({", ".join(zone)})')
                fatta = (r.get('controllata') or '').strip().casefold() in SI or trovata != tipografico(r.get('proposta') or '')
                righe_vecchie[via] = trovata
                if fatta:
                    controllate[via] = trovata
    sconosciute = sorted(v for v in controllate if v not in proposte)
    if sconosciute:
        print(f'Attenzione: {len(sconosciute)} vie controllate non sono più nella mappa: {", ".join(sconosciute[:10])}')

    vie = {}
    da_controllare = []
    for nome, (zona, pgt, _) in proposte.items():
        if nome in controllate:
            vie[nome] = controllate[nome]
        else:
            vie[nome] = zona
            if pgt in DIVISI:
                da_controllare.append(nome)
    chiave = lambda s: s.casefold()  # noqa: E731
    vie = dict(sorted(vie.items(), key=lambda kv: chiave(kv[0])))
    da_controllare.sort(key=chiave)

    # Riscrive la lista: tutte le vie dei quartieri divisi, più le righe controllate di altri quartieri
    ordine = list(DIVISI['San Giovanni']) + list(DIVISI['Beata Giuliana']) + zone
    righe = []
    for nome, (zona, pgt, dettaglio) in proposte.items():
        if pgt in DIVISI or nome in controllate:
            righe.append({'via': nome, 'zona': vie[nome], 'controllata': 'si' if nome in controllate else '',
                          'proposta': zona, 'dettaglio': dettaglio})
    for nome in sconosciute:
        righe.append({'via': nome, 'zona': controllate[nome], 'controllata': 'si', 'proposta': '',
                      'dettaglio': 'non più nella mappa'})
    righe.sort(key=lambda r: (ordine.index(r['proposta']) if r['proposta'] in ordine else 99, chiave(r['via'])))
    LISTA.parent.mkdir(exist_ok=True)
    with open(LISTA, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLONNE, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(righe)

    nota = ('Zona di ogni via e luogo di data/mappa.json, tra le 12 della pagina Popolazione. Una via sta nel quartiere '
            'del PGT con la parte più lunga del tracciato (come js/tassi-quartieri.js); San Giovanni si divide in '
            'Centro, Frati e San Giuseppe, Beata Giuliana in Beata Giuliana e Redentore, secondo il punto '
            'OpenStreetMap più vicino. Le vie di questi due quartieri non ancora controllate a mano sono in '
            'da_controllare (lista in revisione/zone-vie.tsv). Script: scripts/zone_vie.py. Nomi delle vie da '
            'OpenStreetMap (ODbL), confini dal PGT del Comune.')
    with open(USCITA, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n "nota": ' + json.dumps(nota, ensure_ascii=False) + ',\n')
        f.write(' "zone": ' + json.dumps(zone, ensure_ascii=False) + ',\n')
        f.write(' "vie": {\n' + ',\n'.join(f'  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}'
                                          for k, v in vie.items()) + '\n },\n')
        f.write(' "da_controllare": [\n' + ',\n'.join('  ' + json.dumps(v, ensure_ascii=False) for v in da_controllare)
                + '\n ]\n}\n')

    disegna(mappa, dati_q, metrico, proposte, vie)

    conta = {z: sum(1 for v in vie.values() if v == z) for z in zone}
    print(f'Scritto {USCITA.relative_to(RADICE)}: {len(vie)} vie e luoghi, {len(da_controllare)} da controllare, '
          f'{len(controllate)} controllate a mano')
    for z in zone:
        print(f'  {z}: {conta[z]}')


def disegna(mappa, dati_q, metrico, proposte, vie):
    """Mappa SVG di controllo: le vie dei due quartieri divisi colorate per zona, le altre in grigio."""
    tutte = [metrico(f) for v in mappa['vie'] for f in v['g']]
    xs = [p[0] for linea in tutte for p in linea]
    ys = [p[1] for linea in tutte for p in linea]
    x0, y1 = min(xs), max(ys)
    scala = 1000 / (max(xs) - x0)
    larghezza, altezza = 1000, round((y1 - min(ys)) * scala)

    def punti(linea):
        return ' '.join(f'{(x - x0) * scala:.1f},{(y1 - y) * scala:.1f}' for x, y in linea)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {larghezza} {altezza + 40}" '
           f'font-family="sans-serif" font-size="12">',
           '<title>Zone delle vie di San Giovanni e Beata Giuliana (proposta da controllare)</title>',
           f'<rect width="{larghezza}" height="{altezza + 40}" fill="#fff"/>']
    for v in mappa['vie']:
        zona, pgt, _ = proposte[v['n']]
        if pgt in DIVISI:
            continue
        for f in v['g']:
            out.append(f'<polyline points="{punti(metrico(f))}" fill="none" stroke="#d0d0d0" stroke-width="1"/>')
    for c in dati_q['confini']:
        out.append(f'<polygon points="{punti(metrico(c["g"]))}" fill="none" stroke="#8c7a5b" stroke-width="1.5" '
                   'stroke-dasharray="6 4"/>')
    for v in mappa['vie']:
        zona, pgt, dettaglio = proposte[v['n']]
        if pgt not in DIVISI:
            continue
        finale = vie[v['n']]
        titolo = f'{v["n"]}: {finale}' + (f' (proposta {zona})' if finale != zona else '') + f' · {dettaglio}'
        titolo = titolo.replace('&', '&amp;').replace('<', '&lt;')
        out.append(f'<g stroke="{COLORI.get(finale, "#555")}" stroke-width="2.5" fill="none"><title>{titolo}</title>')
        for f in v['g']:
            out.append(f'<polyline points="{punti(metrico(f))}"/>')
        out.append('</g>')
    for zz in DIVISI.values():
        for z, osm in zz.items():
            q = next(q for q in dati_q['quartieri'] if q['n'] == osm)
            x, y = metrico(q['p'])[0]
            px, py = (x - x0) * scala, (y1 - y) * scala
            out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="#222" stroke="#fff" stroke-width="2"/>'
                       f'<text x="{px + 8:.1f}" y="{py + 4:.1f}" fill="#222" stroke="#fff" stroke-width="3" '
                       f'paint-order="stroke">{z}</text>')
    x = 10
    for z, colore in COLORI.items():
        out.append(f'<rect x="{x}" y="{altezza + 14}" width="14" height="14" fill="{colore}"/>'
                   f'<text x="{x + 20}" y="{altezza + 26}" fill="#222">{z}</text>')
        x += 40 + 8 * len(z)
    out.append('</svg>')
    DISEGNO.write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
