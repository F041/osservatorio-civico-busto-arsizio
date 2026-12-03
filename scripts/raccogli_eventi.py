"""Calendario degli eventi a Busto Arsizio (issue #12): scrive data/calendario.json e data/calendario.ics.

Uso: python scripts/raccogli_eventi.py data/calendario.json data/calendario.ics [--storico]
     --storico rilegge tutto l'archivio delle fonti (il portale ha eventi dal 2024), non solo i cambiati

Scrive anche un .ics per fonte (data/calendario-comune.ics, data/calendario-associazioni.ics): la pagina dà l'indirizzo
di quello del filtro scelto.

Gira una volta al giorno in calendario.yml, prima della pubblicazione. Solo libreria standard: niente Firestore e niente
modelli linguistici, perché i dati arrivano già ordinati e sono pubblici (decisione dell'utente del 02/12/2026). Il file
sta nel repo: git ne tiene la storia.

Fonti (verificate il 02/12/2026, robots.txt aperto per entrambe):
- «Comune e patrocinati»: il portale del Comune bustoeventi.it, WordPress. L'API /wp-json/wp/v2/evento dà luogo,
  categoria e organizzatore, ma non le date: quelle stanno solo nella pagina dell'evento (riquadro «Quando»), che si
  apre una volta per ogni evento nuovo o cambiato, con una pausa. L'etichetta vale per tutto il portale (decisione
  dell'utente del 02/12/2026), anche se non tutti gli eventi del portale sono del Comune.
- «Associazioni»: il Circolo Gagarin, WordPress. Gli eventi sono articoli, con il giorno scritto nel testo senza
  l'anno: l'anno è quello, dopo la data dell'articolo, in cui quel giorno cade in quel giorno della settimana.

Cosa si pubblica, per decisione dell'utente del 02/12/2026:
- Il titolo e l'inizio del testo dell'evento, come li scrive la fonte (decisione dell'utente del 02/12/2026, che
  sostituisce quella di non mostrare mai il titolo: «BA Teatro · luogo» non comunicava). Dal testo si tolgono sempre
  email, numeri di telefono e nomi di profili social («@nome», spesso di persone).
- L'organizzatore solo se è un ente o un'associazione riconoscibile dal nome (TIPI_ORGANIZZATORE). Gli altri, che
  possono essere persone, band o negozi, restano senza nome.
- Tutti gli eventi, anche passati: servono come serie storica per le statistiche (richiesta dell'utente del
  02/12/2026, per capire se in città ci sono pochi eventi concentrati in alcuni mesi). La pagina ne mostra solo una
  finestra (js/calendario.js); i .ics solo quelli da oggi in poi.
"""
import html
import json
import re
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from raccogli_notizie import scarica  # noqa: E402

PORTALE = 'https://www.bustoeventi.it/wp-json/wp/v2'
GAGARIN = 'https://www.circologagarin.it/wp-json/wp/v2'
# Al primo giro, senza il file, si aprono le pagine degli eventi pubblicati negli ultimi PRIMO_GIRO_GIORNI: quelli più
# vecchi sono finiti (il portale ha eventi dal 2024)
PRIMO_GIRO_GIORNI = 240
# Gli articoli del Gagarin escono qualche settimana prima della serata
GAGARIN_GIORNI = 120
# Categorie del Gagarin che sono serate o incontri; «Associazione», «Comunicati», «Diritti» e «corsi» no
GAGARIN_CATEGORIE = {8: 'Concerti', 35: 'Eventi', 44: 'Festival', 37: 'Libri', 16: 'Cinema'}
PAUSA = 2
TIPI_ORGANIZZATORE = (
    ('Comune', r'^amministrazione comunale$|^comune di busto|biblioteca comunale|^busto arsizio sport$'),
    ('Ente pubblico', r'^regione lombardia|^provincia di varese|^ats |^ats$|^asst|^aler|^agesp|^camera di commercio'
                      r'|^distretto del commercio|universit|^istituto comprensivo|^liceo|^istituto statale'),
    ('Parrocchia', r'parrocchi|oratori|decanato'),
    ('Associazione', r'associazion|\bass\.|\ba\.?s\.?d\b|\ba\.?p\.?s\b|\bodv\b|\bets\b|onlus|circolo|comitato'
                     r'|fondazione|croce rossa|alpini|bersaglieri|\banpi\b|\bcai\b|lions|rotary|pro loco|caritas'
                     r'|accademia|corpo musicale|^coro |^orchestra|filarmonica'),
)
MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
        'novembre', 'dicembre']
GIORNI = ['lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica']


def testo(s):
    return ' '.join(lettere_normali(html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).split())


def lettere_normali(s):
    """Le lettere «grassetto» e «corsivo» dei post social (𝗚𝗮𝗺𝗶𝗻𝗴) sono simboli matematici Unicode: gli screen reader le
    leggono male e la ricerca non le trova. Tornano lettere normali; il resto del testo (anche i «…») resta com'è."""
    return re.sub('[𝐀-𝟿]', lambda m: unicodedata.normalize('NFKC', m.group()), s)


# Nomi di profili social nel testo («a cura di @nome»), spesso di persone: mai sul sito. Si toglie anche la «@» rimasta
# sola («dell'@ Assessorato»). Va usato dopo EMAIL, che toglie gli indirizzi interi.
PROFILO = re.compile(r'(?<![\w.])@(?:[\w.]*\w)?')


def senza_profili(t):
    t = re.sub(r"([’'])@\s*", r'\1', t)
    t = ' '.join(PROFILO.sub('', t).split())
    return re.sub(r'\s+([,.;:!?…])', r'\1', t)


DESCRIZIONE_MAX = 200
# Contatti nella descrizione (spesso di una persona): mai sul sito
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
# Numeri di telefono: almeno 9 cifre, con spazi, punti o trattini (non «/», per non toccare le date)
TELEFONO = re.compile(r'(?:\+39[\s.]?)?\b[03]\d(?:[\s.-]?\d){7,10}\b')


def descrizione_breve(contenuto, titolo):
    """L'inizio del testo dell'evento, al massimo DESCRIZIONE_MAX caratteri tagliati a fine parola, senza il titolo
    ripetuto in testa e senza email e numeri di telefono. Il resto è sulla pagina dell'evento (link)."""
    t = senza_profili(TELEFONO.sub('…', EMAIL.sub('…', testo(contenuto))))
    i = t.lower().find(titolo.lower()) if titolo and len(titolo.lower()) == len(titolo) else -1
    if 0 <= i < 150:
        t = t[i + len(titolo):]
    t = ' '.join(t.strip(' .,:;|-').split())
    if len(t) > DESCRIZIONE_MAX:
        t = t[:DESCRIZIONE_MAX].rsplit(' ', 1)[0].rstrip(' .,:;|-') + '…'
    return t or None


def json_da(url):
    return json.loads(scarica(url))


def tutte_le_pagine(url):
    """Le API WordPress danno al massimo 100 voci per pagina; una pagina oltre l'ultima risponde 400."""
    voci, pagina = [], 1
    while True:
        try:
            blocco = json_da(f'{url}&per_page=100&page={pagina}')
        except Exception as err:
            if pagina > 1 and '400' in str(err):
                return voci
            raise
        voci += blocco
        if len(blocco) < 100:
            return voci
        pagina += 1
        time.sleep(1)


def tipo_organizzatore(nome):
    for tipo, schema in TIPI_ORGANIZZATORE:
        if re.search(schema, nome, re.I):
            return tipo
    return None


def bel_nome(nome):
    """«BA TEATRO» → «BA Teatro»: le categorie del portale sono spesso in maiuscolo."""
    nome = testo(nome)
    if nome.upper() != nome:
        return nome
    return ' '.join(p if len(p) <= 3 else p.capitalize() for p in nome.split())


def data_it(s):
    g, m, a = s.split('/')
    return date(int(a), int(m), int(g))


def ora_da(s):
    """La prima ora scritta («Dalle 21.00», «dalle 13»), come HH:MM; None se non c'è."""
    m = re.search(r'\b(?:dalle|alle|ore)\s+(\d{1,2})(?:[.:](\d{2}))?\b', s or '', re.I)
    if not m or int(m.group(1)) > 23:
        return None
    return f'{int(m.group(1)):02d}:{m.group(2) or "00"}'


def date_portale(pagina):
    """(dal, al, ora) dal riquadro «Quando» della pagina dell'evento: «11/12/2026» o «Dal 20/11/2026 al 05/12/2026».
    L'ora solo per gli eventi di un giorno: per gli altri il testo descrive orari diversi per giorno."""
    m = re.search(r'class="[^"]*it-evento-date"[^>]*>(.*?)</div>', pagina, re.S)
    if not m:
        return None
    giorni = re.findall(r'\d{1,2}/\d{1,2}/\d{4}', testo(m.group(1)))
    if not giorni:
        return None
    dal, al = data_it(giorni[0]), data_it(giorni[-1])
    o = re.search(r'class="it-evento-ore"[^>]*>(.*?)</div>', pagina, re.S)
    ora = ora_da(testo(o.group(1))) if o and dal == al else None
    return dal, al, ora


def nomi(tassonomia):
    return {t['id']: testo(t['name']) for t in tutte_le_pagine(f'{PORTALE}/{tassonomia}?_fields=id,name')}


def portale(vecchi, oggi, storico=False):
    """Eventi del portale cambiati dopo l'ultimo giro (o, al primo, pubblicati negli ultimi PRIMO_GIRO_GIORNI; con
    storico tutti)."""
    letto_fino = max((e['cambiato'] for e in vecchi.values() if e['fonte'] == 'comune'), default=None)
    if storico:
        filtro = 'after=2000-01-01T00:00:00'
    elif letto_fino:
        # Un giorno di margine: il giro di ieri può aver letto la lista mentre il portale la cambiava
        filtro = 'modified_after=' + (datetime.fromisoformat(letto_fino) - timedelta(days=1)).isoformat()
    else:
        filtro = 'after=' + (oggi - timedelta(days=PRIMO_GIRO_GIORNI)).isoformat() + 'T00:00:00'
    campi = 'id,link,modified_gmt,title,content,location-evento,categoria-evento,tema-evento,organizzatore-evento'
    cambiati = tutte_le_pagine(f'{PORTALE}/evento?{filtro}&orderby=modified&order=asc&_fields={campi}')
    print(f'portale: {len(cambiati)} eventi nuovi o cambiati', flush=True)
    if not cambiati:
        return {}
    luoghi, categorie, temi, organizzatori = (nomi(t) for t in (
        'location-evento', 'categoria-evento', 'tema-evento', 'organizzatore-evento'))
    nuovi, senza_date = {}, 0
    for e in cambiati:
        id_evento = f'comune-{e["id"]}'
        vecchio = vecchi.get(id_evento)
        titolo = senza_profili(testo(e['title']['rendered'])) or None
        descrizione = descrizione_breve(e['content']['rendered'], titolo)
        if vecchio and vecchio['cambiato'] == e['modified_gmt']:
            # Titolo e descrizione vengono dalla lista, senza aprire la pagina: si aggiornano anche quando cambia solo
            # il modo di pulirli
            if (vecchio.get('titolo'), vecchio.get('descrizione')) != (titolo, descrizione):
                nuovi[id_evento] = {**vecchio, 'titolo': titolo, 'descrizione': descrizione}
            continue
        try:
            date_evento = date_portale(scarica(e['link']).decode('utf-8', errors='replace'))
        except Exception as err:
            print(f'portale: errore {type(err).__name__}', flush=True)
            date_evento = None
        time.sleep(PAUSA)
        if not date_evento:
            senza_date += 1
            continue
        dal, al, ora = date_evento
        cosa = [temi[t] for t in e['tema-evento'] if t in temi] or \
               [bel_nome(categorie[c]) for c in e['categoria-evento'] if c in categorie]
        # Dopo un trattino a volte ci sono nomi di persone (dediche, responsabili): si tiene solo la parte prima
        org = [(tipo_organizzatore(organizzatori[o]), organizzatori[o].split(' - ')[0].strip()) for o in e['organizzatore-evento']
               if o in organizzatori]
        org = [o for o in org if o[0]]
        nuovi[id_evento] = {
            'id': id_evento, 'fonte': 'comune', 'dal': dal.isoformat(), 'al': al.isoformat(), 'ora': ora,
            'titolo': titolo, 'descrizione': descrizione, 'cosa': cosa[0] if cosa else 'Evento',
            'luogo': next((luoghi[x] for x in e['location-evento'] if x in luoghi), None),
            'organizzatore': org[0][1] if org else None, 'tipo_organizzatore': org[0][0] if org else None,
            'link': e['link'], 'cambiato': e['modified_gmt'],
        }
    print(f'portale: {len(nuovi)} eventi letti, {senza_date} senza date nella pagina', flush=True)
    return nuovi


def data_gagarin(contenuto, uscita):
    """Il primo «venerdì 22 gennaio» del testo, con l'anno in cui quel giorno è davvero un venerdì, a partire dall'anno
    dell'articolo. None se il testo non ha un giorno così."""
    m = re.search(r'\b(' + '|'.join(GIORNI) + r')\s+(\d{1,2})\s+(' + '|'.join(MESI) + r')\b', contenuto, re.I)
    if not m:
        return None
    giorno_settimana, giorno, mese = GIORNI.index(m.group(1).lower()), int(m.group(2)), MESI.index(m.group(3).lower()) + 1
    for anno in (uscita.year, uscita.year + 1):
        try:
            d = date(anno, mese, giorno)
        except ValueError:
            continue
        if d.weekday() == giorno_settimana and d >= uscita - timedelta(days=7):
            return d
    return None


def gagarin(oggi, storico=False):
    da = '2000-01-01T00:00:00' if storico else (oggi - timedelta(days=GAGARIN_GIORNI)).isoformat() + 'T00:00:00'
    categorie = ','.join(str(c) for c in GAGARIN_CATEGORIE)
    articoli = tutte_le_pagine(f'{GAGARIN}/posts?after={da}&categories={categorie}&_fields=id,date,link,title,categories,content')
    nuovi, senza_data = {}, 0
    for a in articoli:
        contenuto = testo(a['content']['rendered'])
        giorno = data_gagarin(contenuto, date.fromisoformat(a['date'][:10]))
        if not giorno:
            senza_data += 1
            continue
        cosa = next((GAGARIN_CATEGORIE[c] for c in a['categories'] if c in GAGARIN_CATEGORIE), 'Evento')
        id_evento = f'gagarin-{a["id"]}'
        titolo = senza_profili(testo(a['title']['rendered'])) or None
        nuovi[id_evento] = {
            'id': id_evento, 'fonte': 'associazioni', 'dal': giorno.isoformat(), 'al': giorno.isoformat(),
            'ora': ora_da(contenuto), 'titolo': titolo,
            'descrizione': descrizione_breve(a['content']['rendered'], titolo), 'cosa': cosa, 'luogo': None,
            'organizzatore': 'Circolo Gagarin', 'tipo_organizzatore': 'Associazione',
            'link': a['link'], 'cambiato': a['date'],
        }
    print(f'gagarin: {len(articoli)} articoli, {len(nuovi)} eventi, {senza_data} senza giorno nel testo', flush=True)
    return nuovi


def riga_ics(chiave, valore):
    """Una riga iCalendar con i caratteri speciali protetti e piegata a 75 byte (RFC 5545)."""
    valore = valore.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')
    riga, righe = f'{chiave}:{valore}'.encode(), []
    while len(riga) > 75:
        taglio = 75 if not righe else 74
        while taglio and (riga[taglio] & 0xC0) == 0x80:  # mai a metà di un carattere UTF-8
            taglio -= 1
        righe.append(riga[:taglio])
        riga = riga[taglio:]
    righe.append(riga)
    return b'\r\n '.join(righe).decode()


def scrivi_ics(eventi, percorso, adesso, nome='Eventi a Busto Arsizio'):
    timbro = adesso.strftime('%Y%m%dT%H%M%SZ')
    righe = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Osservatorio civico Busto Arsizio//Calendario//IT',
             'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', riga_ics('X-WR-CALNAME', nome),
             'X-WR-TIMEZONE:Europe/Rome',
             # Fuso di Roma, con le regole europee dell'ora legale
             'BEGIN:VTIMEZONE', 'TZID:Europe/Rome',
             'BEGIN:DAYLIGHT', 'TZOFFSETFROM:+0100', 'TZOFFSETTO:+0200', 'TZNAME:CEST', 'DTSTART:19700329T020000',
             'RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU', 'END:DAYLIGHT',
             'BEGIN:STANDARD', 'TZOFFSETFROM:+0200', 'TZOFFSETTO:+0100', 'TZNAME:CET', 'DTSTART:19701025T030000',
             'RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU', 'END:STANDARD', 'END:VTIMEZONE']
    for e in eventi:
        dal, al = date.fromisoformat(e['dal']), date.fromisoformat(e['al'])
        righe += ['BEGIN:VEVENT', f'UID:{e["id"]}@osservatorio-civico-busto-arsizio', f'DTSTAMP:{timbro}']
        if e['ora']:
            righe.append(f'DTSTART;TZID=Europe/Rome:{dal.strftime("%Y%m%d")}T{e["ora"].replace(":", "")}00')
        else:
            righe += [f'DTSTART;VALUE=DATE:{dal.strftime("%Y%m%d")}',
                      f'DTEND;VALUE=DATE:{(al + timedelta(days=1)).strftime("%Y%m%d")}']
        righe.append(riga_ics('SUMMARY', e.get('titolo') or ' · '.join(x for x in (e['cosa'], e['luogo']) if x)))
        if e['luogo']:
            righe.append(riga_ics('LOCATION', e['luogo'] + ', Busto Arsizio'))
        righe += [riga_ics('DESCRIPTION', ''.join(x + '\n\n' for x in [e.get('descrizione')] if x)
                           + f'Programma e orari sulla pagina dell\'evento: {e["link"]}'),
                  riga_ics('URL', e['link']), 'END:VEVENT']
    righe.append('END:VCALENDAR')
    Path(percorso).write_bytes(('\r\n'.join(righe) + '\r\n').encode())


FONTI = {
    'comune': {'nome': 'Comune e patrocinati', 'sito': 'https://www.bustoeventi.it/'},
    'associazioni': {'nome': 'Associazioni', 'sito': 'https://www.circologagarin.it/'},
}


def scrivi_json(dati, percorso):
    """Un evento per riga: il file cresce con lo storico e così git mostra solo le righe cambiate."""
    testa = {k: v for k, v in dati.items() if k != 'eventi'}
    righe = [json.dumps(e, ensure_ascii=False) for e in dati['eventi']]
    corpo = json.dumps(testa, ensure_ascii=False, indent=1)[:-2]
    corpo += ',\n "eventi": [\n' + ',\n'.join(righe) + '\n ]\n}\n'
    json.loads(corpo)  # deve restare JSON valido
    Path(percorso).write_text(corpo, encoding='utf-8')


def main():
    argomenti = [a for a in sys.argv[1:] if a != '--storico']
    if len(argomenti) != 2:
        sys.exit('Uso: python scripts/raccogli_eventi.py data/calendario.json data/calendario.ics [--storico]')
    storico = '--storico' in sys.argv
    percorso_json, percorso_ics = Path(argomenti[0]), Path(argomenti[1])
    adesso = datetime.now(timezone.utc)
    oggi = adesso.date()
    vecchi = {}
    if percorso_json.exists():
        vecchi = {e['id']: e for e in json.loads(percorso_json.read_text(encoding='utf-8'))['eventi']}
    eventi = dict(vecchi)
    eventi.update(portale(vecchi, oggi, storico))
    # Il Gagarin si rilegge ogni giorno per gli ultimi GAGARIN_GIORNI (una richiesta sola): gli eventi più vecchi restano
    eventi.update(gagarin(oggi, storico))
    tenuti = sorted(eventi.values(), key=lambda e: (e['dal'], e['al'], e['id']))
    scrivi_json({'aggiornato': oggi.isoformat(), 'fonti': FONTI, 'eventi': tenuti}, percorso_json)
    futuri = [e for e in tenuti if e['al'] >= oggi.isoformat()]
    scrivi_ics(futuri, percorso_ics, adesso)
    for fonte, voce in FONTI.items():
        scrivi_ics([e for e in futuri if e['fonte'] == fonte], percorso_ics.with_name(f'{percorso_ics.stem}-{fonte}.ics'),
                   adesso, f'Eventi a Busto Arsizio: {voce["nome"]}')
    print(f'{len(tenuti)} eventi nel calendario, {len(futuri)} da oggi in poi', flush=True)


if __name__ == '__main__':
    main()
