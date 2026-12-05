"""Temi della manutenzione per la sezione Manutenzione (manutenzione.html, promesse.html; proposte.html ne prende i link), dagli episodi
estratti dagli articoli con valutazione/prova_manutenzione.py.

Uso: python -I scripts/build_manutenzione.py manutenzione.jsonl data/manutenzione.json [revisione/manutenzione.tsv]

`manutenzione.jsonl` viene da `scripts/manutenzione_notizie.py esporta` (in pubblica.yml), con i riassunti già
riscritti senza nomi, ruoli o partiti; sul PC si può usare anche il file di Haiku. Un tema è una via, un tipo e un
mese: gli articoli che raccontano la stessa cosa nello stesso mese diventano una riga. Del singolo articolo restano
testata, giorno e link (dal 01/12/2026, decisione dell'utente), mai il titolo. data/manutenzione.json non va mai nel
repo (.gitignore): si costruisce durante la pubblicazione.

Revisione (revisione-manutenzione.html, .github/workflows/revisione.yml, scripts/applica_revisione_manutenzione.py;
issue #14, 04/12/2026): revisione/manutenzione.tsv ha una riga per tema controllato, con il suo id. Esito `no` lo
toglie; tipo_giusto e generi_giusti, se ci sono, correggono tipo e generi. Un tema corretto tiene il suo id; se con il
tipo nuovo cade su un tema che c'è già (stessa via e stesso mese), i due diventano uno, con l'id di quello che c'era. La
colonna articoli dice quanti articoli aveva il tema quando è stato controllato: se ne arrivano altri, il tema torna da
controllare (e torna sul sito anche se era stato tolto).
"""
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

# I tipi e i generi di un tema, come in js/manutenzione-tipi.js e js/manutenzione-comune.js (GENERI) e nello schema
TIPI = ('strada', 'marciapiede', 'illuminazione', 'verde', 'rifiuti', 'segnaletica', 'acqua', 'accessibilita', 'edificio',
        'edificio_privato', 'arredo', 'traffico', 'progetto', 'altro')
GENERI = ('segnalazione', 'intervento', 'annuncio')

# Un episodio con una data di più di un mese prima dell'articolo è un fatto ricordato: conta il giorno dell'articolo
RICORDO_GIORNI = 31


def leggi(percorso):
    """L'ultima risposta per articolo: il file si allunga a ogni giro e un articolo può ripetersi."""
    ultimi = {}
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            if riga.strip():
                r = json.loads(riga)
                ultimi[r['id']] = r
    return ultimi.values()


def link(articoli):
    """Gli articoli di un tema o di un incidente, dal più recente: testata, giorno e link, come in data/notizie.json."""
    visti = {a['id']: a for a in articoli if a.get('url')}
    return sorted(({'fonte': a['fonte'], 'data': a['pubblicato'][:10], 'url': a['url']} for a in visti.values()),
                  key=lambda x: (x['data'], x['fonte']), reverse=True)


# Un edificio abbandonato o dismesso: «ex Cral Enel», «ex fonderia», «ruderi», «fatiscente»
ABBANDONATO = re.compile(r'\bex\b|abbandon|dismess|ruder|fatiscent', re.I)


def tipo_di(e, pubblico):
    """Il tipo del tema. Un edificio di cui l'articolo dice che deve occuparsi un privato (l'ex Carrefour abbandonato di
    via delle Allodole, ruderi, case vuote) non è un edificio pubblico: va in «Edifici privati» (segnalazione
    dell'utente del 03/12/2026). Ci va anche l'edificio abbandonato o dismesso segnalato senza dire di chi è (l'ex Cral
    Enel di via dei Mille, l'ex fonderia di via Sorrento: segnalazione dell'utente del 03/12/2026), perché un edificio
    pubblico abbandonato gli articoli lo dicono del Comune o di un ente. `pubblico` è vero se nella stessa via e nello
    stesso mese c'è un episodio su un edificio di competenza del Comune o di un ente: allora resta tutto tra gli edifici
    pubblici (il Conventino, l'e-Work Arena)."""
    if e['tipo'] != 'edificio':
        return e['tipo']
    if e.get('competenza') == 'privato':
        return 'edificio_privato'
    if (not pubblico and e.get('competenza') == 'non_chiaro' and e.get('genere') == 'segnalazione'
            and ABBANDONATO.search(e.get('riassunto') or '')):
        return 'edificio_privato'
    return 'edificio'


def codice(via, tipo, mese):
    """Id del tema: lo stesso finché non cambiano via, tipo e mese."""
    return hashlib.sha1(f'{via}|{tipo}|{mese}'.encode()).hexdigest()[:10]


def revisione(percorso):
    """Righe di revisione/manutenzione.tsv per id; il file non c'è finché non arriva la prima revisione."""
    if not percorso:
        return {}
    try:
        with open(percorso, encoding='utf-8', newline='') as f:
            return {r['id']: r for r in csv.DictReader(f, delimiter='\t')}
    except FileNotFoundError:
        return {}


def generi_giusti(valore):
    """I generi scelti nella revisione («segnalazione+intervento»), solo quelli validi; vuoto se non ce ne sono."""
    return sorted({g for g in (valore or '').split('+') if g in GENERI})


def applica(temi, esiti):
    """Toglie i temi con esito `no`, corregge tipo e generi, segna `controllato`. Un tema con più articoli di quando è
    stato controllato torna da controllare: se era tolto torna, così com'è; se era corretto resta corretto."""
    tenuti, conti = [], {'tolti': 0, 'corretti': 0, 'riaperti': 0}
    for t in temi:
        r = esiti.get(t['id'])
        if not r:
            tenuti.append({'id': t['id'], 'controllato': False, **t})
            continue
        visti = int(r['articoli']) if (r.get('articoli') or '').strip().isdigit() else None
        nuovi = visti is not None and t['articoli'] > visti
        conti['riaperti'] += nuovi
        esito = (r.get('esito') or '').strip().lower()
        if esito == 'no' and not nuovi:
            conti['tolti'] += 1
            continue
        t = {'id': t['id'], 'controllato': esito == 'ok' and not nuovi, **t}
        if esito != 'no':
            tipo, generi = (r.get('tipo_giusto') or '').strip(), generi_giusti(r.get('generi_giusti'))
            corretto = False
            if tipo in TIPI and tipo != t['tipo']:
                t['tipo'], corretto = tipo, True
            if generi and generi != t['generi']:
                t['generi'], corretto = generi, True
            conti['corretti'] += corretto
        tenuti.append(t)
    return unisci(tenuti), conti


def unisci(temi):
    """Due temi con la stessa via, lo stesso tipo e lo stesso mese (succede quando la revisione corregge il tipo) diventano
    uno, con l'id che il tema avrebbe senza correzioni; è controllato solo se lo erano tutti e due."""
    gruppi = defaultdict(list)
    for t in temi:
        gruppi[(t['via'], t['tipo'], t['mese'])].append(t)
    out = []
    for chiave, voci in sorted(gruppi.items()):
        if len(voci) == 1:
            out.append(voci[0])
            continue
        naturale = codice(*chiave)
        voci.sort(key=lambda t: t['id'] != naturale)
        primo = voci[0]
        url = {x['url']: x for t in voci for x in t['link']}
        riassunti = []
        for t in voci:
            riassunti += [r for r in t['riassunti'] if r not in riassunti]
        out.append({
            **primo,
            'controllato': all(t['controllato'] for t in voci),
            'giorni': sorted({g for t in voci for g in t['giorni']}),
            'generi': sorted({g for t in voci for g in t['generi']}),
            'competenze': sorted({c for t in voci for c in t['competenze']}),
            'da_chi': sorted({c for t in voci for c in t['da_chi']}),
            'ripetuto': any(t['ripetuto'] for t in voci),
            'scadenze': sorted({s for t in voci for s in t['scadenze']}),
            'costo_euro': max((t['costo_euro'] for t in voci if t['costo_euro']), default=None),
            'riassunti': riassunti[:3],
            'testate': sorted({x for t in voci for x in t['testate']}),
            # Lo stesso articolo può stare in tutti e due i temi: si conta una volta, per link
            'articoli': sum(t['articoli'] for t in voci) - (sum(len(t['link']) for t in voci) - len(url)),
            'link': sorted(url.values(), key=lambda x: (x['data'], x['fonte']), reverse=True),
        })
    return out


def main(entrata, uscita, tsv=None):
    episodi = []
    for a in leggi(entrata):
        risposta = (a.get('estrazione') or {}).get('risposta') or {}
        pubblicato = a['pubblicato'][:10]
        primo = (date.fromisoformat(pubblicato) - timedelta(days=RICORDO_GIORNI)).isoformat()
        for e in risposta.get('episodi') or []:
            giorno = e.get('data') or pubblicato
            if not primo <= giorno <= pubblicato:
                giorno = pubblicato
            episodi.append((a, e, giorno))
    pubblici = {(e['via'], giorno[:7]) for _, e, giorno in episodi
                if e['tipo'] == 'edificio' and e.get('competenza') in ('comune', 'altro_ente')}
    gruppi = defaultdict(list)
    for a, e, giorno in episodi:
        gruppi[(e['via'], tipo_di(e, (e['via'], giorno[:7]) in pubblici), giorno[:7])].append((a, e, giorno))

    temi = []
    for (via, tipo, mese), voci in sorted(gruppi.items()):
        riassunti = []
        for _, e, _ in sorted(voci, key=lambda v: v[2]):
            if e['riassunto'] and e['riassunto'] not in riassunti:
                riassunti.append(e['riassunto'])
        temi.append({
            'id': codice(via, tipo, mese),
            'via': via,
            'tipo': tipo,
            'mese': mese,
            'giorni': sorted({g for _, _, g in voci}),
            'generi': sorted({e['genere'] for _, e, _ in voci}),
            'competenze': sorted({e['competenza'] for _, e, _ in voci}),
            'da_chi': sorted({e['da_chi'] for _, e, _ in voci}),
            'ripetuto': any(e.get('ripetuto') for _, e, _ in voci),
            'scadenze': sorted({e['scadenza'] for _, e, _ in voci if e.get('scadenza')}),
            'costo_euro': max((e['costo_euro'] for _, e, _ in voci if e.get('costo_euro')), default=None),
            'riassunti': riassunti[:3],
            'testate': sorted({a['fonte'] for a, _, _ in voci}),
            'articoli': len({a['id'] for a, _, _ in voci}),
            'link': link(a for a, _, _ in voci),
        })
    temi, conti = applica(temi, revisione(tsv))

    mesi = [t['mese'] for t in temi]
    out = {
        'generato': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'nota': 'Temi di manutenzione raccontati dalle testate locali: una riga per via, tipo e mese.',
        'periodo': [min(mesi), max(mesi)] if mesi else [],
        'temi': temi,
    }
    with open(uscita, 'w', encoding='utf-8', newline='\n') as f:
        testa = json.dumps({k: v for k, v in out.items() if k != 'temi'}, ensure_ascii=False)[:-1]
        f.write(testa + ',\n "temi": [\n' + ',\n'.join('  ' + json.dumps(t, ensure_ascii=False) for t in temi) + '\n ]\n}\n')
    episodi = sum(len(v) for v in gruppi.values())
    print(f'Scritto {uscita}: {len(temi)} temi da {episodi} episodi, {len({t["via"] for t in temi})} vie; revisione: '
          f'{sum(t["controllato"] for t in temi)} controllati, {conti["tolti"]} tolti, {conti["corretti"]} corretti, '
          f'{conti["riaperti"]} di nuovo da controllare per articoli nuovi')


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
