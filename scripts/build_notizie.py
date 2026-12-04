"""Dati pubblici della vista Notizie della mappa, dagli episodi già approvati nella revisione.

Uso: python scripts/build_notizie.py episodi.jsonl data/notizie.json [revisione/notizie.tsv [precedente.json
         [incidenti.jsonl [manutenzione.jsonl]]]]

`precedente.json` è data/notizie.json com'è pubblicato adesso: i fatti già pubblicati tengono il loro id (vedi
primo_episodio). `incidenti.jsonl` è l'export degli incidenti stradali (scripts/manutenzione_notizie.py esporta): serve
a togliere i fatti «altro» che sono incidenti (e_incidente). `manutenzione.jsonl`, dallo stesso export, toglie i fatti
che sono un tema della Manutenzione (e_tema).

`episodi.jsonl` ha una riga per articolo: fonte, url, pubblicato, episodi (categoria, data, fascia, via, incrocio,
seguito) e, se ci sono, riassunti e sottotipi dei fatti (scripts/riassunti_notizie.py). Unisce gli episodi che raccontano lo stesso fatto (scripts/conciliazione.py) e scrive un fatto per riga:
giorno, via o luogo, tipo, riassunto e link agli articoli. Il periodo lo sceglie chi guarda la mappa (js/notizie.js), quindi
conteggi, soglia e tipi si calcolano nella pagina: per un periodo qualsiasi servono i singoli fatti.
Non pubblica titoli, testi, nomi o età. I conteggi non si sommano mai a quelli delle segnalazioni (build_sicurezza.py).
"""
import csv
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from conciliazione import aggancia_seguiti, carica_mappa, compatta, parole, quadrati, raggruppa  # noqa: E402
from raccogli_notizie import CONSERVAZIONE_GIORNI  # noqa: E402

# Decisioni dell'utente del 24/11/2026: soglia 2, perché i fatti nelle notizie sono pochi e sparsi su molte vie (le
# segnalazioni dei cittadini restano a 3); periodo scelto a mano sulla mappa. La mappa arriva indietro quanto la raccolta tiene gli articoli (24 mesi)
SOGLIA = 2
FINESTRA_GIORNI = CONSERVAZIONE_GIORNI
RIASSUNTI = ('prealpina.it/video/tg/',)
# Sottotipi (decisione dell'utente del 28/11/2026): un campo in più accanto al tipo, non tipi nuovi, così l'id dei
# fatti non cambia. casa: furti e tentati furti in case, appartamenti, box, cantine e parti comuni dei condomini;
# rifiuti: abbandono di rifiuti, dentro vandalismo o degrado. Lo stesso giorno: negozio (negozi, supermercati, centri
# commerciali, bar e farmacie), pubblico (scuole, municipio, cimiteri, ospedali e altri edifici pubblici; non chiese e
# stazioni) e politica (scritte, simboli o danni con un messaggio politico, sedi di partiti e sindacati). `nessuno` dice
# che il fatto è stato guardato e non ne ha. Un sottotipo nuovo: vedi CLAUDE.md, "Sottotipi", per i fatti già
# controllati con `nessuno`
SOTTOTIPI = {'furto': ('casa', 'negozio', 'pubblico'), 'vandalismo': ('rifiuti', 'politica')}
NESSUNO = 'nessuno'
# Segni (decisione dell'utente del 28/11/2026): per tutti i fatti di qualsiasi tipo, uno o più o nessuno. alcol:
# qualcuno coinvolto aveva bevuto o il fatto è nato dal bere; gelosia: il fatto è nato da gelosia o da una persona
# contesa. Non servono la revisione a mano: sono un'informazione in più, non tolgono e non spostano fatti
SEGNI = ('alcol', 'gelosia')


def episodi_validi(righe, mappa, inizio, oggi):
    """Episodi della finestra con una via sulla mappa. Senza data vale la pubblicazione, tranne per i seguiti: un
    articolo su un processo non è un fatto di quel giorno."""
    out = []
    for r in righe:
        # I notiziari video ripetono le notizie del giorno già raccontate negli articoli
        if any(parte in r['url'] for parte in RIASSUNTI):
            continue
        pubblicato = (r.get('pubblicato') or r.get('visto') or '')[:10]
        for e in compatta(r.get('episodi', [])):
            if not e.get('data') and e.get('seguito'):
                continue
            giorno = e.get('data') or pubblicato
            if giorno and inizio <= date.fromisoformat(giorno) <= oggi and quadrati(e, mappa):
                out.append({**e, 'data': giorno, 'senza_data': not e.get('data'), 'articolo': r['url'],
                            'fonte': r['fonte'], 'uscita': pubblicato or giorno})
    return out


def candidati(gruppo):
    """(id, articolo, giorno, via) per ogni articolo del fatto, in ordine di link; giorno e via sono quelli che
    l'articolo dà al fatto (un articolo può raccontare due furti in due vie)."""
    out = []
    for articolo in sorted({e['articolo'] for e in gruppo}):
        giorno, via = min((e['data'], e['via']) for e in gruppo if e['articolo'] == articolo)
        i = hashlib.sha256(f"{articolo}|{giorno}|{via}|{gruppo[0]['categoria']}".encode('utf-8')).hexdigest()[:12]
        out.append((i, articolo, giorno, via))
    return out


def primo_episodio(gruppo, noti=frozenset()):
    """Id, articolo, giorno e via che identificano il fatto; dallo stesso articolo vengono le chiavi di riassunto e
    sottotipo. Un fatto nuovo prende l'id dal primo articolo per link. Un fatto già pubblicato o già nella revisione
    (`noti`) tiene il suo anche quando arriva un articolo che viene prima nell'ordine dei link, per esempio dal recupero
    dell'archivio di ilBustese: altrimenti la revisione già fatta su quel fatto andrebbe persa."""
    tutti = candidati(gruppo)
    return next((c for c in tutti if c[0] in noti), tutti[0])


def noti(precedente, esiti):
    """Id dei fatti già pubblicati (data/notizie.json di adesso) o già nella revisione."""
    ids = set(esiti)
    if precedente and Path(precedente).exists():
        with open(precedente, encoding='utf-8') as f:
            ids |= {fatto['id'] for fatto in json.load(f)['fatti']}
    return frozenset(ids)


# Haiku scrive «Dubbio: …» quando l'articolo non torna con il fatto, anche a metà riassunto
DUBBIO = re.compile(r'\bDubbio\b')


def separa_dubbio(testo):
    """Il riassunto per i lettori e la nota «Dubbio», che è per la revisione (decisione dell'utente del 03/12/2026: le
    note non vanno nel testo pubblico, solo in revisione.html). Un riassunto che è tutto un dubbio non ha parte
    pubblica."""
    if not testo:
        return None, None
    m = DUBBIO.search(testo)
    if not m:
        return testo, None
    return testo[:m.start()].strip() or None, testo[m.start():].strip()


def chiave_riassunto(categoria, via, giorno):
    """Chiave del riassunto nel campo `riassunti` dell'articolo (scripts/riassunti_notizie.py)."""
    return f'{categoria}|{via}|{giorno}'


def id_fatto(gruppo, noti=frozenset()):
    """Serve alla revisione (revisione/notizie.tsv) per riconoscere i fatti già visti (vedi primo_episodio)."""
    return primo_episodio(gruppo, noti)[0]


TIPI = ('furto', 'molestia', 'aggressione', 'vandalismo', 'spaccio', 'insicurezza', 'allagamento', 'altro')


def in_manutenzione(fatto):
    """Allagamenti e abbandono di rifiuti stanno nella sezione Manutenzione (decisione dell'utente del 30/11/2026):
    Sicurezza tiene i reati e i pericoli per le persone. Il modello li riconosce ancora (tipo `allagamento`, sottotipo
    `rifiuti` del vandalismo) proprio per toglierli; si tolgono dopo la revisione, che può cambiare tipo e sottotipo.
    Dal 01/12/2026 li tolgono anche gli studi statistici (build_studi.py); per gli anni recuperati sul PC il sottotipo
    dei vandalismi lo dà valutazione/sottotipi_storico.py."""
    return fatto['tipo'] == 'allagamento' or (fatto['tipo'], fatto.get('sottotipo')) == ('vandalismo', 'rifiuti')


def incidenti_stradali(percorso):
    """Incidenti stradali letti negli articoli (export di scripts/manutenzione_notizie.py): {url: [(giorno, parole
    della via)]}, con la via e l'incrocio. Vuoto se il file non c'è."""
    out = {}
    if not percorso or not Path(percorso).exists():
        return out
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            if not riga.strip():
                continue
            r = json.loads(riga)
            pubblicato = (r.get('pubblicato') or '')[:10]
            for e in ((r.get('estrazione') or {}).get('risposta') or {}).get('episodi') or []:
                giorno = e.get('data') or pubblicato
                for via in (e.get('via'), e.get('incrocio')):
                    if r.get('url') and giorno and via:
                        out.setdefault(r['url'], []).append((date.fromisoformat(giorno[:10]), parole(via)))
    return out


def e_incidente(fatto, incidenti):
    """Un fatto «altro» che è un incidente stradale (decisione dell'utente del 03/12/2026: va nella Manutenzione, non
    nella Sicurezza). Il prompt della Sicurezza esclude gli incidenti, ma Haiku a volte li legge come «altro»: se ogni
    articolo del fatto racconta anche un incidente nella stessa via (o incrocio) a un giorno al massimo, il fatto è
    quell'incidente, che sta già in data/incidenti.json. Solo «altro»: un furto finito con un incidente resta un furto."""
    if fatto['tipo'] != 'altro' or not incidenti:
        return False
    via = parole(fatto['via'])
    return bool(via) and all(
        any(p == via and abs((g - date.fromisoformat(a['data'])).days) <= 1 for g, p in incidenti.get(a['url'], ()))
        for a in fatto['articoli'])


# Decisione dell'utente del 04/12/2026, dopo la revisione dei fatti di ilBustese: edifici abbandonati o pericolanti
# (intrusioni, rischio di crollo) e guida pericolosa senza incidente (contromano) sono temi della Manutenzione. Un fatto
# di questi tipi di Sicurezza esce dalla mappa se ogni suo articolo ha, nella stessa via, un tema di questi tipi
TEMI_FUORI_SICUREZZA = {'altro': ('edificio', 'segnaletica', 'traffico'), 'insicurezza': ('edificio',)}


def temi_manutenzione(percorso):
    """Temi della Manutenzione letti negli articoli (export di scripts/manutenzione_notizie.py): {url: [(tipo, parole
    della via)]}. Vuoto se il file non c'è."""
    out = {}
    if not percorso or not Path(percorso).exists():
        return out
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            if not riga.strip():
                continue
            r = json.loads(riga)
            for e in ((r.get('estrazione') or {}).get('risposta') or {}).get('episodi') or []:
                if r.get('url') and e.get('via') and e.get('tipo'):
                    out.setdefault(r['url'], []).append((e['tipo'], parole(e['via'])))
    return out


def e_tema(fatto, temi):
    """Un fatto di Sicurezza che è un tema della Manutenzione (TEMI_FUORI_SICUREZZA): ogni articolo del fatto ha, nella
    stessa via, un tema di uno di quei tipi. Il tema sta già in data/manutenzione.json."""
    ammessi = TEMI_FUORI_SICUREZZA.get(fatto['tipo'])
    if not ammessi or not temi:
        return False
    via = parole(fatto['via'])
    return bool(via) and all(any(t in ammessi and p == via for t, p in temi.get(a['url'], ())) for a in fatto['articoli'])


def revisione(percorso):
    """Esiti della revisione per id: colonna esito (`no` toglie il fatto), tipo_giusto (corregge il tipo) e
    sottotipo_giusto (corregge il sottotipo; `nessuno` lo toglie)."""
    if not percorso or not Path(percorso).exists():
        return {}
    with open(percorso, encoding='utf-8', newline='') as f:
        return {r['id']: r for r in csv.DictReader(f, delimiter='\t')}


def da_controllare(fatto, esiti):
    """Fatto mai inviato nella revisione, o di un tipo con sottotipi inviato prima che i sottotipi ci fossero (senza
    sottotipo_giusto). La stessa regola è in js/revisione.js."""
    r = esiti.get(fatto['id'])
    return r is None or (fatto['tipo'] in SOTTOTIPI and r.get('esito') != 'no' and not (r.get('sottotipo_giusto') or '').strip())


def applica(fatti, esiti):
    """Toglie i fatti con esito `no` e corregge tipo e sottotipo dove la revisione ne ha indicato altri. Un sottotipo
    che non vale per il tipo corretto cade."""
    tenuti, tolti, corretti = [], 0, 0
    for f in fatti:
        r = esiti.get(f['id'], {})
        if (r.get('esito') or '').strip().lower() == 'no':
            tolti += 1
            continue
        prima = (f['tipo'], f.get('sottotipo'))
        giusto = (r.get('tipo_giusto') or '').strip()
        if giusto in TIPI and giusto != f['tipo']:
            f = {**f, 'tipo': giusto}
        sottotipo = (r.get('sottotipo_giusto') or '').strip() or f.get('sottotipo')
        f = {k: v for k, v in f.items() if k != 'sottotipo'}
        if sottotipo in SOTTOTIPI.get(f['tipo'], ()):
            f['sottotipo'] = sottotipo
        corretti += (f['tipo'], f.get('sottotipo')) != prima
        tenuti.append(f)
    return tenuti, tolti, corretti


def doppioni(percorso):
    """Coppie di fatti che raccontano la stessa cosa (revisione/doppioni.tsv, scripts/doppioni_notizie.py): colonne
    tenuto, doppione, esito (`si` li unisce, `no` dice che sono fatti diversi) e tipo del fatto unito."""
    if not percorso or not Path(percorso).exists():
        return []
    with open(percorso, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def unisci_doppioni(fatti, coppie):
    """Unisce ogni doppione (esito `si`) nel fatto tenuto: articoli insieme, giorno il più vecchio, segni insieme,
    tipo quello della coppia. L'id resta quello del tenuto, così vale la sua revisione. Va prima di applica()."""
    dove = {}

    def capo(i):
        while i in dove:
            i = dove[i]
        return i

    per_id = {f['id']: f for f in fatti}
    uniti = 0
    for c in coppie:
        if (c.get('esito') or '').strip().lower() != 'si':
            continue
        tenuto, doppione = capo(c['tenuto'].strip()), capo(c['doppione'].strip())
        if tenuto == doppione or tenuto not in per_id or doppione not in per_id:
            continue
        a, b = per_id[tenuto], per_id.pop(doppione)
        dove[doppione] = tenuto
        tipo = (c.get('tipo') or '').strip()
        tipo = tipo if tipo in (a['tipo'], b['tipo']) else a['tipo']
        sottotipo = (a if tipo == a['tipo'] else b).get('sottotipo') or (b if tipo == b['tipo'] else a).get('sottotipo')
        articoli = {x['url']: x for x in b['articoli'] + a['articoli']}
        segni = sorted(set(a.get('segni', [])) | set(b.get('segni', [])))
        unito = {k: v for k, v in a.items() if k not in ('sottotipo', 'segni', 'riassunto', 'dubbio')}
        # Riassunto e dubbio dello stesso fatto, per non mescolare due testi
        testi = a if a.get('riassunto') or a.get('dubbio') else b
        unito.update({
            'data': min(a['data'], b['data']), 'tipo': tipo,
            **({'sottotipo': sottotipo} if sottotipo in SOTTOTIPI.get(tipo, ()) else {}),
            **({'segni': segni} if segni else {}),
            **({'riassunto': testi['riassunto']} if testi.get('riassunto') else {}),
            **({'dubbio': testi['dubbio']} if testi.get('dubbio') else {}),
            'articoli': sorted(articoli.values(), key=lambda x: (x['data'], x['fonte'], x['url']), reverse=True),
        })
        per_id[tenuto] = unito
        uniti += 1
    tenuti = sorted((per_id[f['id']] for f in fatti if f['id'] in per_id), key=lambda f: (f['data'], f['via'], f['id']))
    return tenuti, uniti


def costruisci(righe, mappa, adesso, noti=frozenset(), inizio=None):
    """`inizio`: primo giorno dei fatti; senza, quello della finestra della raccolta (build_studi.py va più indietro)."""
    oggi = adesso.date()
    inizio = inizio or oggi - timedelta(days=FINESTRA_GIORNI)
    riassunti = {r['url']: r.get('riassunti') or {} for r in righe}
    sottotipi = {r['url']: r.get('sottotipi') or {} for r in righe}
    segni = {r['url']: r.get('segni') or {} for r in righe}
    fatti = []
    for gruppo in aggancia_seguiti(raggruppa(episodi_validi(righe, mappa, inizio, oggi), mappa)):
        # Il fatto va sulla via nominata da più articoli; a pari merito (due vie dello stesso incrocio) sulla più
        # corta, la più precisa
        per_via = {}
        for e in gruppo:
            per_via.setdefault(e['via'], set()).add(e['articolo'])
        via = min(per_via, key=lambda v: (-len(per_via[v]), len(quadrati({'via': v}, mappa)), v))
        i, primo, giorno, via_primo = primo_episodio(gruppo, noti)
        tipo = gruppo[0]['categoria']
        chiave = chiave_riassunto(tipo, via_primo, giorno)
        riassunto, dubbio = separa_dubbio(riassunti.get(primo, {}).get(chiave))
        sottotipo = sottotipi.get(primo, {}).get(chiave)
        segni_fatto = [s for s in SEGNI if s in (segni.get(primo, {}).get(chiave) or ())]
        # `data` è il giorno del fatto secondo quell'articolo, `uscita` il giorno in cui è uscito (studio-argomenti.html)
        articoli = {e['articolo']: {'fonte': e['fonte'], 'data': e['data'], 'uscita': e.get('uscita') or e['data'],
                                    'url': e['articolo']} for e in gruppo}
        fatti.append({
            'id': i,
            'data': min(e['data'] for e in gruppo),
            'via': via,
            'tipo': tipo,
            **({'sottotipo': sottotipo} if sottotipo in SOTTOTIPI.get(tipo, ()) else {}),
            **({'segni': segni_fatto} if segni_fatto else {}),
            **({'riassunto': riassunto} if riassunto else {}),
            **({'dubbio': dubbio} if dubbio else {}),
            'articoli': sorted(articoli.values(), key=lambda a: (a['data'], a['fonte'], a['url']), reverse=True),
        })
    fatti.sort(key=lambda f: (f['data'], f['via'], f['id']))
    # La raccolta può coprire meno di FINESTRA_GIORNI: la serie parte dal primo articolo, non da prima
    pubblicati = [(r.get('pubblicato') or r.get('visto') or '')[:10] for r in righe]
    primo = max(date.fromisoformat(min((p for p in pubblicati if p), default=inizio.isoformat())), inizio)
    return {
        'generato': adesso.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'soglia': SOGLIA,
        'da': primo.isoformat(),
        'a': oggi.isoformat(),
        'fatti': fatti,
    }


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4, 5, 6, 7):
        sys.exit(__doc__)
    with open(sys.argv[1], encoding='utf-8') as f:
        righe = [json.loads(r) for r in f if r.strip()]
    esiti = revisione(sys.argv[3] if len(sys.argv) > 3 else None)
    dati = costruisci(righe, carica_mappa(), datetime.now(timezone.utc),
                      noti(sys.argv[4] if len(sys.argv) > 4 else None, esiti))
    # I doppioni stanno accanto alla revisione, in revisione/doppioni.tsv
    dati['fatti'], uniti = unisci_doppioni(dati['fatti'], doppioni(Path(sys.argv[3]).with_name('doppioni.tsv')
                                                                   if len(sys.argv) > 3 and sys.argv[3] else None))
    if uniti:
        print(f'Doppioni: {uniti} fatti uniti a un altro')
    dati['fatti'], tolti, corretti = applica(dati['fatti'], esiti)
    if tolti or corretti:
        print(f'Revisione: {tolti} fatti tolti, {corretti} con il tipo o il sottotipo corretto')
    spostati = [f for f in dati['fatti'] if in_manutenzione(f)]
    dati['fatti'] = [f for f in dati['fatti'] if not in_manutenzione(f)]
    print(f'Allagamenti e abbandono di rifiuti, nella sezione Manutenzione: {len(spostati)} fatti tolti dalla mappa')
    incidenti = incidenti_stradali(sys.argv[5] if len(sys.argv) > 5 else None)
    stradali = [f for f in dati['fatti'] if e_incidente(f, incidenti)]
    dati['fatti'] = [f for f in dati['fatti'] if not e_incidente(f, incidenti)]
    print(f'Incidenti stradali letti come «altro», nella sezione Manutenzione: {len(stradali)} fatti tolti dalla mappa')
    temi = temi_manutenzione(sys.argv[6] if len(sys.argv) > 6 else None)
    di_manutenzione = [f for f in dati['fatti'] if e_tema(f, temi)]
    dati['fatti'] = [f for f in dati['fatti'] if not e_tema(f, temi)]
    print(f'Edifici abbandonati e contromano, temi della Manutenzione: {len(di_manutenzione)} fatti tolti dalla mappa')
    with open(sys.argv[2], 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    print(f"Scritto {sys.argv[2]}: {len(dati['fatti'])} fatti dal {dati['da']} al {dati['a']}")
