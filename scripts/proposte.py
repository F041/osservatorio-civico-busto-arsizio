"""Proposte per quartiere (issue #34, decisioni dell'utente del 05/12/2026): per ognuna delle 12 zone della Popolazione
Haiku legge i dati pubblici del sito e propone interventi di 4 tipi (strada, biblioteca, servizi, regole) su due scale
(decisioni dell'utente del 05/12/2026, secondo giro): progetti di quartiere, che tengono insieme più vie e più fatti
(zona 30, una piazza da ripensare, un percorso casa-scuola sicuro, un'area da animare), e piccoli interventi. Una
proposta può prendere spunto da un'idea già provata altrove, dal catalogo scritto a mano data/idee-altrove.json (con il
link alla fonte): Haiku cita l'id, il codice controlla che esista. L'utente accetta, corregge o scarta ogni proposta;
sul sito va solo quello che ha accettato. Le scartate restano in Firestore, mai cancellate.

FATTI CHE NON PORTANO MAI A UNA PROPOSTA (decisione dell'utente del 05/12/2026): filtro fisso nel codice, prima di
Haiku, una costante per motivo (ESCLUSI_*). Questi fatti non entrano nel contesto di Haiku e quindi nemmeno nei
perché. Quanti sono per motivo va in data/proposte.json (campo esclusi), e la pagina lo dice sotto «Da sapere».

PROFILO DEL QUARTIERE (terzo giro): oltre ai fatti Haiku riceve i servizi della tavola B2 e gli incidenti ogni 1000
residenti stimati (pagina Popolazione), con la media della città e il posto tra le 12 zone, le vie con più incidenti e
le linee degli autobus di ogni via, e deve partire da cosa manca alla zona rispetto alle altre. I vincoli della tavola
A13 del PGT non ci sono ancora.

GIRI DI PROVA (09/12/2026, sempre con --prova):
- --biblioteca: solo proposte di tipo biblioteca, a partire dagli eventi della zona degli ultimi 2 anni con cosa sono e
  chi li organizza (associazione, parrocchia o ente, mai una persona). Ogni proposta ha almeno 2 eventi nel perché; un
  gruppo nominato («associazione X», «circolo X»...) deve essere l'organizzatore di un evento elencato (GRUPPO).
- --profilo: almeno una proposta deve partire dalla voce più debole del profilo (tra VOCI_PROFILO, la più sotto la
  media della città in aree ogni 1000 residenti); il perché la cita con una riga di genere profilo, scritta dal codice
  con la fonte (FONTE_PROFILO).
- Biblioteca delle cose, sempre: solo oggetti che una persona porta a mano; una proposta che nomina gazebo, sedie,
  tavoli, panche, palchi, tende o tensostrutture si scarta (INGOMBRANTI).
- --modello sonnet: lo stesso contesto chiesto a Sonnet, per confrontarlo con Haiku; con --ignora-pubblicate il
  modello non vede le proposte già pubblicate. Il workflow proposte.yml resta con Haiku.

Tre comandi:

  genera <cartella dati> [--prova <cartella>] [--zone "A,B"] [--max-chiamate N]
      La cartella dati ha data/notizie.json, data/manutenzione.json e data/incidenti.json come sono pubblicati sul sito
      (non stanno nel repo). Per ogni zona costruisce il contesto (fatti di Sicurezza, incidenti, problemi e lavori della
      Manutenzione, servizi del PGT se c'è data/servizi-pgt.json, residenti, eventi del calendario, proposte già fatte) e
      chiede a Haiku le proposte con uno schema JSON (`claude -p --model haiku`, senza strumenti, come
      scripts/riassunti_notizie.py; abbonamento, niente API a pagamento). Poi controlla ogni proposta (CONTROLLI sotto)
      e scarta il resto. Senza --prova le proposte vanno nella collezione Firestore chiusa `proposte_candidate` (account
      di servizio, workflow proposte.yml) e una zona i cui dati non sono cambiati dall'ultima volta si salta
      (`proposte_zone`, impronta del contesto). Con --prova niente Firestore: tutto in file nella cartella indicata.
      Il log è pubblico: stampa solo numeri e nomi delle zone, mai testi delle proposte o errori di Haiku.

  esporta <file.json>
      Sul PC (accesso gcloud): scarica da Firestore le proposte non ancora decise in revisione/proposte.tsv, da aprire
      con la pagina revisione-proposte.html. Il file va tenuto fuori dal repo o in valutazione/dati/ (escluso da git e
      dal sito).

  applica <file.json esportato> <decisioni.tsv>
      Le decisioni scaricate dalla pagina di revisione entrano in revisione/proposte.tsv (vince l'ultima per id) e si
      riscrive data/proposte.json con le sole proposte accettate (esito ok o corretta), con le correzioni.

CONTROLLI dopo Haiku (una proposta che non li passa non arriva mai all'utente):
- tipo tra i 4, scala progetto o piccolo; titolo fino a 80 caratteri, testo fino a 400 (600 per i progetti);
- un progetto ha almeno 2 vie della zona e almeno 3 perche con un id vero, se no si scarta;
- idea: vuota o un id di data/idee-altrove.json, se no la proposta si scarta (un id inventato è un errore di Haiku);
- terzo giro (decisioni dell'utente del 05/12/2026): un progetto unisce almeno 2 generi di intervento diversi
  (GENERI_INTERVENTO), se no diventa un piccolo; una proposta che dice cosa il Comune ha o non ha (SUL_COMUNE) si
  scarta; una riga del perché si toglie se il suo dato non sta in una via della proposta o se nomina un luogo diverso;
  ogni effetto su altro (campo effetti) deve citare in rif un dato fornito: una linea degli autobus che passa in una
  via della proposta (data/linee-bus.json, OpenStreetMap), un servizio della tavola B2 in una via della proposta o
  l'id di un fatto, problema, incidente o evento; se no si toglie;
- vie solo tra quelle della zona (data/zone-vie.json), le altre si tolgono;
- perche: un id vale solo se è nel contesto della zona con il suo genere (fatto, tema = problema segnalato, incidente,
  evento); servizio e residenti senza id. Senza almeno un perche con un id vero la proposta si scarta;
- niente nomi di ruoli, partiti o età (manutenzione_notizie.problema) e niente parole d'accusa (ACCUSE);
- non uguale a una proposta già fatta nella zona (parole del titolo in comune);
- costo: Haiku sceglie solo voci di VOCI (prezzario regionale) e quantità, mai euro; la fascia la calcola il codice.
  Per la Biblioteca delle cose niente costo: il prezzario delle opere pubbliche non ha quegli oggetti.
- quarto passaggio (05/12/2026): le righe del perché che rimandano agli stessi articoli (uno contiene tutti quelli
  dell'altro, anche tra fonti diverse: un fatto di Sicurezza e un tema di Manutenzione) diventano una riga sola, con i
  luoghi insieme quando il testo cambia solo nel luogo.

MISURA (campo misura, calcolato dal codice, mai da Haiku): quanti fatti di Sicurezza (senza gli esclusi), problemi di
manutenzione segnalati e incidenti stradali ci sono stati nelle vie della proposta, nell'ultimo anno e da quando ci
sono i dati per via (l'inizio più tardo dei tre file). Due dati con gli stessi articoli contano una volta. Serve per
contare di nuovo dopo un intervento: non è una stima di quanti fatti si eviterebbero.

Uso: uv run --no-project --python 3.12 [--with google-cloud-firestore==2.34.1] python -I -X utf8 scripts/proposte.py ...
"""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import quota  # noqa: E402  (quote finite spiegate nei log delle Actions)
from manutenzione_notizie import problema  # noqa: E402
from vie_busto import Stradario  # noqa: E402

RADICE = Path(__file__).parents[1]
ZONE_VIE = RADICE / 'data' / 'zone-vie.json'
SERVIZI = RADICE / 'data' / 'servizi-pgt.json'
IDEE = RADICE / 'data' / 'idee-altrove.json'
LINEE_BUS = RADICE / 'data' / 'linee-bus.json'
RESIDENTI = RADICE / 'data' / 'quartieri-residenti.json'
POPOLAZIONE = RADICE / 'data' / 'popolazione.json'
CALENDARIO = RADICE / 'data' / 'calendario.json'
PUBBLICATE = RADICE / 'data' / 'proposte.json'
REVISIONE = RADICE / 'revisione' / 'proposte.tsv'

COLLEZIONE = 'proposte_candidate'
ZONE_FIRESTORE = 'proposte_zone'
ESCLUSI_DOC = '_esclusi'  # documento di proposte_zone con i conteggi dei fatti esclusi (nessuna zona ha questo slug)
TIPI = ['strada', 'biblioteca', 'servizi', 'regole']
SCALE = ['progetto', 'piccolo']
# Generi di intervento (terzo giro, decisione dell'utente del 05/12/2026): un progetto ne unisce almeno 2 diversi (per
# esempio luce + attraversamento + regola); lo stesso intervento ripetuto in più vie resta un piccolo
GENERI_INTERVENTO = ['luce', 'attraversamenti', 'segnaletica', 'velocità', 'arredi', 'verde', 'spazio pubblico',
                     'sosta', 'limiti al traffico', 'servizio', 'presidio', 'prestito di oggetti', 'altro']
MIN_GENERI_PROGETTO = 2
# Effetti su altro («dipendenze»): ognuno viene da un dato fornito, citato in rif
FONTI_EFFETTI = ['osm-bus', 'pgt', 'articoli']
MAX_EFFETTI = 3
MAX_EFFETTO = 200
GENERI_PERCHE = ['fatto', 'tema', 'incidente', 'evento', 'servizio', 'residenti', 'profilo']
CON_ID = {'fatto', 'tema', 'incidente', 'evento'}
TUTTA_LA_CITTA = 'Tutta la città'  # js/manutenzione-comune.js
MAX_TITOLO, MAX_TESTO, MAX_RIGA = 80, 400, 160
MAX_PER_ELENCO = 120   # righe per elenco nel contesto, le più recenti
MAX_PERCHE = 5
ORGANIZZATORI_NOMINABILI = {'Associazione', 'Parrocchia', 'Comune', 'Ente pubblico'}
MIN_EVENTI_BIBLIOTECA = 2
# La Biblioteca delle cose presta oggetti che una persona porta a mano (decisione dell'utente del 09/12/2026)
INGOMBRANTI = re.compile(r"\b(gazeb[oi]|sedi[ae]|tavol[oi]|tavolin[oi]|panc[ah]e?|panche|palc[oh]i?|"
                         r"tend[ae](?!\s+a\b)|tensostruttur[ae])\b", re.I)
# Voci del profilo da cui può partire una proposta di quartiere (le altre, come cimiteri o impianti tecnologici, no)
VOCI_PROFILO = ['cultura ed esposizioni', 'sanità', 'servizi socio-assistenziali', 'sport', 'verde', 'sale e oratori']
FONTE_PROFILO = 'PGT, tavola B2, censimento dei servizi 2012'
PROFILO = """
RICHIESTA DI QUESTO GIRO: PARTIRE DAL PROFILO
Almeno una proposta deve partire dalla voce più debole del profilo del quartiere, quella dove la zona è più sotto la
media della città: {riga}. Pensa a cosa potrebbe mancare a chi abita qui per questa voce e proponi qualcosa di
concreto (uno spazio, un servizio, un orario, un'attività, anche in un luogo che c'è già). Nel perché di questa proposta
metti una riga di genere "profilo" con id "{voce}" (il testo lo scrive il codice), più i fatti, temi o eventi che la
sostengono. Non dire che il servizio manca del tutto: il dato conta le aree della tavola B2 del 2012, non quello che
c'è oggi.
"""
MODELLI = ['haiku', 'sonnet']
BIBLIOTECA = """
RICHIESTA DI QUESTO GIRO: SOLO BIBLIOTECA DELLE COSE
Proponi solo proposte di tipo "biblioteca" e scala "piccolo": oggetti che la Biblioteca delle cose di Busto potrebbe
prestare e che servirebbero a più eventi o gruppi di questo quartiere. Solo oggetti che una persona porta a mano (per
esempio un impianto audio portatile, un proiettore e un telo, un microfono, attrezzi): niente gazebo, sedie, tavoli,
panche, palchi, tende o tensostrutture, troppo ingombranti per una biblioteca. Parti dagli EVENTI DEL QUARTIERE CON L'ORGANIZZATORE qui sotto, non dai
fatti di cronaca. Ogni proposta ha almeno 2 righe del perché di genere "evento", con l'id dell'evento, e dice quali
eventi potrebbero usare gli oggetti. Gli eventi quasi mai dicono di cosa hanno bisogno: non inventarlo, scrivi
"potrebbe servire" e collega l'oggetto a cosa è l'evento (festa all'aperto, concerto, mercatino, laboratorio). Puoi
nominare un'associazione o una parrocchia solo se è l'organizzatore di un evento elencato; mai nomi di persone. Al
massimo 3 proposte; nessuna se gli eventi non bastano.

EVENTI DEL QUARTIERE NEGLI ULTIMI 2 ANNI CON L'ORGANIZZATORE, genere evento (id | giorno | luogo | cosa | organizzatore | titolo)
"""
# Un gruppo nominato nel testo («associazione X», «circolo X»...): nel giro Biblioteca deve essere un organizzatore
GRUPPO = re.compile(r"\b(?:[Aa]ssociazion[ei]|[Gg]rupp[oi]|[Cc]ircol[oi]|[Cc]omitat[oi]|[Pp]ro [Ll]oco|[Cc]lub|[Bb]anda|"
                    r"[Cc]orale|[Cc]oro|[Cc]ompagnia|[Ss]ociet[àa]|[Pp]arrocchia|[Oo]ratorio)\s+(?:[a-z'’]+\s+){0,2}?"
                    r"([A-ZÀ-Ý][\w'’]+)")
# Progetti di quartiere: più vie e più fatti insieme, un testo un po' più lungo
MAX_TESTO_PROGETTO = 600
MAX_PERCHE_PROGETTO = 8
MIN_VIE_PROGETTO = 2
MIN_PERCHE_PROGETTO = 3
SOMIGLIANZA = 0.6      # parole del titolo in comune oltre cui due proposte sono la stessa
TSV = ['id', 'esito', 'deciso', 'tipo', 'titolo', 'testo', 'vie', 'costo', 'perche_tolti', 'scala', 'idea',
       'effetti_tolti']
ESITI = {'ok', 'no', 'corretta'}

# Parole d'accusa: il tono è «si potrebbe», mai colpe (decisione dell'utente)
ACCUSE = re.compile(r"\b(colp[ae]|vergogn|scandal|incapac|inerzi|immobilism|menefreghism|abbandonat[oi] dal comune|"
                    r"nessuno fa niente|promess[ae] mancat|disastro|inaccettabil|assurd|"
                    r"senza che (il problema |nulla |niente )?(sia|venga|fosse|è stato) (stato )?risolt)", re.I)

# Prezzario regionale delle opere pubbliche, Regione Lombardia, edizione 2026 (LOM261, DGR XII/6071 del 27/04/2026),
# file XLS scaricati dalla pagina della Regione il 05/12/2026: «Parte 1 - Elenco prezzi - Civile, Urbanizzazione».
# Prezzi con spese generali e utile d'impresa, IVA esclusa. Ogni voce: codice, cosa è in parole semplici, unità di
# misura, prezzo, quantità massima che Haiku può chiedere. Il cartello unisce due voci (pannello di 0,3 m² e posa del
# sostegno con fondazione). Le voci incomplete (pali nuovi della luce senza scavi e cavi, alberi senza la pianta) non
# ci sono: per quelle proposte il costo resta vuoto.
# ---------------------------------------------------------------------------------------------------------------
# Fatti esclusi (decisione dell'utente del 05/12/2026). Non portano mai a una proposta: non vanno nel contesto di Haiku
# e quindi nemmeno nei perché. Un fatto conta per il primo motivo che lo prende, nell'ordine di MOTIVI_ESCLUSI.

# Violenza tra conoscenti: il segno «gelosia», o liti in famiglia e con ex partner quando il riassunto lo dice. Non è
# un problema del luogo: un intervento in strada non la cambia.
ESCLUSI_CONOSCENTI = {
    'segni': {'gelosia'},
    'tipi': {'aggressione', 'molestia', 'altro'},
    'parole': re.compile(r"\b(ex[ -]?(compagn[oa]|fidanzat[oa]|marito|moglie|partner|convivente)|"
                         r"(sua|propria|la) (compagna|moglie|ex)|(suo|proprio|il) (compagno|marito|ex)|"
                         r"convivente|familiar[ei]|in famiglia|tra parenti|maltrattament\w*|violenza domestica|"
                         r"stalking|atti persecutori)\b", re.I),
}
# Vandalismi a sfondo politico (sottotipo «politica»): proporre qualcosa vorrebbe dire entrare nello scontro politico
ESCLUSI_POLITICA = {'tipo': 'vandalismo', 'sottotipo': 'politica'}
# Spaccio e reati da indagine (truffe, bande, furti o rapine in serie): li seguono le forze dell'ordine, non sono cose
# da risolvere con un intervento nel quartiere
ESCLUSI_INDAGINE = {
    'tipi': {'spaccio'},
    'parole': re.compile(r"\b(truff\w*|raggir\w*|band[ae] (di|del|dei|della|che)|sgominat\w*|"
                         r"associazione (per|a) delinquere|inchiesta|"
                         r"serie di (furti|rapine|colpi|truffe|spaccate)|(furti|rapine|colpi) in serie)\b", re.I),
}
# Aggressioni con il segno «alcol»: contano solo se nella stessa via o luogo ce ne sono almeno 2 nel periodo dei dati;
# un caso isolato non dice niente del posto
ESCLUSI_ALCOL = {'tipo': 'aggressione', 'segno': 'alcol', 'minimo_stessa_via': 2}
MOTIVI_ESCLUSI = ['conoscenti', 'politica', 'indagine', 'alcol_isolato']


# Affermazioni su cosa il Comune ha o non ha (personale, mezzi, soldi, orari, regolamenti): Haiku non le può sapere
# dai dati, quindi una proposta che le fa si scarta (terzo giro: «Il Comune oggi non ha personale...» era senza fonte)
SUL_COMUNE = re.compile(r"\b(comune|amministrazione|polizia locale|vigili)\b[^.;]{0,50}?\b(non ha|non hanno|non dispone|"
                        r"non dispongono|manca|mancano|è senza|sono senza|non c'è|non ci sono|ha già|hanno già|"
                        r"non riesce|non riescono|non copre|non coprono)\b", re.I)


def motivo_escluso(f, alcol_per_via):
    """Il motivo per cui il fatto f non porta mai a una proposta, o None."""
    segni, testo = set(f.get('segni') or []), f.get('riassunto') or ''
    if segni & ESCLUSI_CONOSCENTI['segni'] or (
            f['tipo'] in ESCLUSI_CONOSCENTI['tipi'] and ESCLUSI_CONOSCENTI['parole'].search(testo)):
        return 'conoscenti'
    if f['tipo'] == ESCLUSI_POLITICA['tipo'] and f.get('sottotipo') == ESCLUSI_POLITICA['sottotipo']:
        return 'politica'
    if f['tipo'] in ESCLUSI_INDAGINE['tipi'] or ESCLUSI_INDAGINE['parole'].search(testo):
        return 'indagine'
    if (f['tipo'] == ESCLUSI_ALCOL['tipo'] and ESCLUSI_ALCOL['segno'] in segni
            and alcol_per_via.get(f['via'], 0) < ESCLUSI_ALCOL['minimo_stessa_via']):
        return 'alcol_isolato'
    return None


def filtra_fatti(fatti):
    """(fatti tenuti, {motivo: quanti esclusi}) su tutti i fatti, prima di dividerli per zona."""
    alcol_per_via = {}
    for f in fatti:
        if f['tipo'] == ESCLUSI_ALCOL['tipo'] and ESCLUSI_ALCOL['segno'] in (f.get('segni') or []):
            alcol_per_via[f['via']] = alcol_per_via.get(f['via'], 0) + 1
    tenuti, esclusi = [], dict.fromkeys(MOTIVI_ESCLUSI, 0)
    for f in fatti:
        motivo = motivo_escluso(f, alcol_per_via)
        if motivo:
            esclusi[motivo] += 1
        else:
            tenuti.append(f)
    return tenuti, esclusi


PREZZARIO = 'Prezzario regionale delle opere pubbliche, Regione Lombardia 2026'
VOCI = {
    'paletti': ('LOM261.OC.ITA.Pa02.D3002.Sb031.0000', 'paletto dissuasore fisso in ghisa', 'pezzi', 235.27, 80),
    'archetti': ('LOM261.OC.ITA.Pa02.D3000.Sb008.0005', 'archetto parapedonale in acciaio, 1 m', 'pezzi', 138.53, 80),
    'cartelli': ('LOM261.OC.ITA.Pa02.D4202.Sa000.0005 + D4200.Za000.0010', 'cartello stradale con sostegno', 'pezzi',
                 round(0.3 * 236.96 + 29.15, 2), 40),
    'strisce': ('LOM261.OC.ITA.Pa42.D4202.Da040.0005', 'segnaletica a terra (un attraversamento pedonale è circa 20 m²)',
                'm²', 7.25, 2000),
    'bande_sonore': ('LOM261.OC.ITA.Pa42.D4202.Da040.0010', 'bande rumorose a terra che fanno rallentare', 'm²', 32.66,
                     200),
    'dossi': ('LOM261.OC.ITA.Pa02.D9720.E0000.0005', 'dosso in gomma (un dosso su una strada è circa 7 m)', 'm', 207.49,
              100),
    'attraversamento_colorato': ('LOM261.OC.ITA.Pa04.D1201.J0009.0510',
                                 'asfalto rosso per rendere visibile un attraversamento (circa 40 m² ognuno)', 'm²',
                                 28.51, 600),
    'specchi': ('LOM261.OC.EEA.Pa02.D4203.Za000.0005', 'specchio stradale da 90 cm', 'pezzi', 134.99, 20),
    'rastrelliere': ('LOM261.OC.ITA.Pa02.D7020.Sb003.0000', 'rastrelliera per 6 biciclette', 'pezzi', 879.31, 20),
    'panchine': ('LOM261.OC.EEA.Pa02.B7020.Sb001.0000', 'panchina in acciaio con schienale', 'pezzi', 593.86, 30),
    'cestini': ('LOM261.OC.ITA.Pa02.D7010.Sb007.0000', 'cestino portarifiuti in acciaio', 'pezzi', 322.93, 40),
    'luci_led': ('LOM261.OC.EEA.Pa01.G8210.Za001.0510', 'lampada a led su un palo della luce che c\'è già', 'pezzi',
                 170.16, 60),
    'scivoli': ('LOM261.OC.ITA.Pa02.D9735.J0001.0005', 'scivolo sul marciapiede per carrozzine e passeggini', 'pezzi',
                753.53, 30),
    'misuratore_velocita': ('LOM261.OC.ITA.Pa02.D4202.Za001.0000', 'cartello luminoso che mostra la velocità', 'pezzi',
                            9896.37, 4),
}
# Fasce, IVA esclusa: fino a 5.000 euro basso, da 5.000 a 50.000 medio, oltre alto (decise con l'utente; sulla pagina
# si leggono in euro: js/proposte.js e js/revisione-proposte.js, COSTI)
FASCE = [(5000, 'basso'), (50000, 'medio'), (float('inf'), 'alto')]

ISTRUZIONI = """Aiuti i comitati di quartiere di Busto Arsizio. Ricevi i dati pubblici di un quartiere: fatti di cronaca raccontati dai giornali, incidenti stradali, problemi di manutenzione segnalati, lavori già fatti o annunciati, servizi esistenti, eventi, linee degli autobus, un profilo del quartiere rispetto alle altre zone e un catalogo di idee già provate in altri comuni. Proponi interventi concreti che il Comune o il quartiere potrebbero fare.

Parti dal profilo del quartiere: cosa manca a questa zona rispetto alle altre (servizi ogni 1000 residenti sotto la media della città, vie con molti incidenti, incidenti o fatti sopra la media) e cosa chiede chi ci abita. Il singolo articolo serve a dire dove e perché, non a decidere da solo la proposta. Non limitarti a interventi minimi che chiunque potrebbe chiedere (un cestino, un cartello): servono anche proposte che cambiano qualcosa per il quartiere.

Due scale di proposta (campo "scala"):
- progetto: un progetto di quartiere che unisce generi di intervento diversi in un'idea sola, per esempio luce + attraversamenti + limite di velocità per un percorso casa-scuola, o arredi + verde + regole di traffico per una piazza da ripensare. Lo stesso intervento ripetuto in più vie (luci in cinque vie, rastrelliere in tre piazze) NON è un progetto: è un piccolo, anche se tocca molte vie. Almeno 2 vie dall'elenco, almeno 2 generi diversi in "interventi" e almeno 3 elementi in "perche" con il loro id. Da 0 a 2 progetti. Se un'idea del catalogo si adatta al problema, il progetto parte da lì e la cita nel campo idea.
- piccolo: un intervento solo, in un punto o in una o più vie. Da 0 a 5.

"interventi": i pezzi della proposta, ognuno con il suo genere e una riga breve su cosa si fa. Un piccolo ne ha uno.

Quattro tipi di proposta (campo "tipo"):
- strada: interventi in strada: segnaletica, strisce, dissuasori, dossi, rastrelliere, panchine, cestini, luce in più sui pali che ci sono già, specchi; per un progetto anche il ridisegno di una piazza o di un incrocio.
- biblioteca: oggetti da prestare con la Biblioteca delle cose, che a Busto esiste già. Solo se nei dati c'è un bisogno preciso che l'oggetto risolve (per esempio attrezzi per pulire un'area dove i problemi di rifiuti tornano).
- servizi: servizi e spazi (uno spazio, un orario, un servizio, un presidio in certe ore).
- regole: regole e vincoli (limiti di velocità, zona 30, ZTL, divieti, orari).

Il campo "tipo" è il tipo principale. Considera tutti e quattro i tipi: per ognuno chiediti se i dati mostrano un bisogno. Regole e servizi servono spesso dove un intervento in strada non basta (per esempio molti incidenti nella stessa via, mezzi pesanti, problemi che tornano sempre nello stesso posto).

Idee già provate altrove (campo "idea"): se una proposta adatta al quartiere un'idea del catalogo IDEE GIÀ PROVATE ALTROVE, metti il suo id esatto e scrivi nel testo come andrebbe fatta qui, in queste vie. Usala solo se risponde a un problema che i dati del quartiere mostrano davvero. Altrimenti "". Non citare idee che non sono nel catalogo e non nominare comuni o progetti che non sono nel catalogo.

Regole:
- Ogni proposta nasce dai dati. In "perche" metti gli elementi dei dati che la sostengono (da 1 a 5 per un piccolo, da 3 a 8 per un progetto): genere, id copiato esatto dalla lista (mai inventato) e una riga breve e neutra, in parole tue, al massimo 160 caratteri: cosa, dove, quando (mese e anno), per esempio "Pedone investito sulle strisce in via Roma, marzo 2026". Niente dettagli su vittime o autori (sesso, età, ferite, reati sessuali). Per servizi e residenti l'id è "". Serve almeno un fatto, incidente, problema o evento con il suo id: senza, non proporre.
- Non proporre quello che c'è già: guarda i lavori fatti o annunciati (anche quelli per tutta la città), i servizi esistenti e le proposte già fatte. Se nella stessa via ci sono già lavori fatti o annunciati dello stesso genere (illuminazione, segnaletica, rilevatori, giochi, asfalto) o un progetto che rifà la zona, lascia stare. Non ripetere le proposte già fatte e non proporne varianti.
- Non scrivere cosa il Comune o la Polizia locale hanno o non hanno (personale, mezzi, soldi, orari, regolamenti, controlli) se non sta scritto nei dati forniti. Niente supposizioni sul perché una cosa non è stata fatta.
- Nelle righe di "perche" nomina solo il luogo del dato (la via della riga), che deve essere una delle vie della proposta. Non cambiare via o piazza.
- "effetti": cosa cambierebbe per altri, solo se un dato fornito lo dice. fonte "osm-bus" con rif = numero o nome della linea che passa in una via della proposta (per esempio una zona 30 o un senso unico rallentano o spostano una linea); fonte "pgt" con rif = tipo o nome di un servizio esistente in una via della proposta (per esempio una scuola o un parcheggio toccati); fonte "articoli" con rif = id di un fatto, problema, incidente o evento. Testo breve e concreto, al massimo 200 caratteri, senza giudizi. Lista vuota se nessun dato fornito dice un effetto: mai inventarli.
- Tono di proposta: "si potrebbe", "potrebbe aiutare". Mai accuse, colpe o giudizi su chi ha ragione. Mai partiti, mai nomi di persone, mai ruoli (sindaco, assessore, consiglieri), mai nomi di negozi o aziende private.
- Se i dati raccontano una scelta contestata (per esempio un senso unico con proteste), non prendere posizione: proponi solo cose che non riguardano la scelta contestata, o niente.
- Una cosa sola per proposta: niente "si potrebbe anche..." in coda; se le idee sono due, fai due proposte. Un progetto è una cosa sola anche se tocca più vie. Niente frasi su cosa la proposta non è.
- Non ripetere la stessa soluzione (per esempio un presidio, delle rastrelliere) in posti diversi: se lo stesso bisogno torna in più punti vicini, fai un progetto che li tiene insieme; se no scegli il posto dove i dati sono più forti. Prima di scrivere un progetto guarda il catalogo delle idee: se una risponde allo stesso problema, adattala.
- Titolo: al massimo 80 caratteri, dice cosa fare e dove. Testo: al massimo 400 caratteri per un piccolo, 600 per un progetto: cosa fare, dove e perché aiuta, in italiano semplice. Non copiare i riassunti dei dati.
- "vie": solo nomi presi dall'elenco VIE DELLA ZONA, scritti uguali. Lista vuota se un piccolo vale per tutto il quartiere.
- "costo_voci": scegli dall'elenco VOCI DEL PREZZARIO quelle che servono e quante (numeri realistici per la proposta). Mai cifre in euro. Lista vuota se nessuna voce va bene e sempre vuota per il tipo biblioteca.
- Meglio poche proposte solide che tante deboli. Se i dati non bastano rispondi con una lista vuota."""


def schema(id_idee=()):
    return {
        'type': 'object',
        'properties': {'proposte': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {
                'scala': {'type': 'string', 'enum': SCALE},
                'tipo': {'type': 'string', 'enum': TIPI},
                'idea': {'type': 'string', 'enum': ['', *id_idee]},
                'titolo': {'type': 'string'},
                'testo': {'type': 'string'},
                'vie': {'type': 'array', 'items': {'type': 'string'}},
                'perche': {'type': 'array', 'items': {
                    'type': 'object',
                    'properties': {'genere': {'type': 'string', 'enum': GENERI_PERCHE},
                                   'id': {'type': 'string'}, 'testo': {'type': 'string'}},
                    'required': ['genere', 'id', 'testo'],
                }},
                'interventi': {'type': 'array', 'items': {
                    'type': 'object',
                    'properties': {'genere': {'type': 'string', 'enum': GENERI_INTERVENTO},
                                   'cosa': {'type': 'string'}},
                    'required': ['genere', 'cosa'],
                }},
                'effetti': {'type': 'array', 'items': {
                    'type': 'object',
                    'properties': {'fonte': {'type': 'string', 'enum': FONTI_EFFETTI},
                                   'rif': {'type': 'string'}, 'testo': {'type': 'string'}},
                    'required': ['fonte', 'rif', 'testo'],
                }},
                'costo_voci': {'type': 'array', 'items': {
                    'type': 'object',
                    'properties': {'voce': {'type': 'string', 'enum': list(VOCI)},
                                   'quantita': {'type': 'integer', 'minimum': 1}},
                    'required': ['voce', 'quantita'],
                }},
            },
            'required': ['scala', 'tipo', 'idea', 'titolo', 'testo', 'vie', 'interventi', 'perche', 'effetti',
                         'costo_voci'],
        }}},
        'required': ['proposte'],
    }


# ---------------------------------------------------------------------------------------------------------------
# Dati

def carica(percorso, vuoto=None):
    p = Path(percorso)
    if not p.exists():
        return vuoto
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def chiave_nome(nome):
    """Nomi delle zone confrontabili: Sant’Anna e Sant'Anna sono la stessa."""
    return unicodedata.normalize('NFC', nome).replace('’', "'").casefold().strip()


def leggi_tsv(percorso=REVISIONE):
    if not Path(percorso).exists():
        return {}
    with open(percorso, encoding='utf-8', newline='') as f:
        return {r['id']: r for r in csv.DictReader(f, delimiter='\t') if r.get('id')}


def zone_popolazione():
    """Le 12 zone della pagina Popolazione, senza le sezioni speciali: valgono finché manca data/zone-vie.json."""
    return [g['nome'] for g in (carica(POPOLAZIONE, {}) or {}).get('gruppi', []) if not g['nome'].startswith('Sezioni')]


def residenti_zone(zone):
    """{zona: (residenti, fonte)}: ISTAT 2023 dove la zona è un quartiere del PGT, se no la stima della Popolazione."""
    istat = {chiave_nome(q['n']): q['residenti'] for q in (carica(RESIDENTI, {}) or {}).get('quartieri', [])}
    stime = {chiave_nome(g['nome']): g['residenti_stimati'] for g in (carica(POPOLAZIONE, {}) or {}).get('gruppi', [])}
    out = {}
    for z in zone:
        k = chiave_nome(z)
        if k in istat:
            out[z] = (istat[k], 'ISTAT 2023')
        elif k in stime:
            out[z] = (stime[k], 'stima dagli elettori, pagina Popolazione')
    return out


def stime_zone(zone):
    """{zona: residenti stimati} dalla pagina Popolazione: la stessa misura per tutte le 12 zone, per i confronti."""
    stime = {chiave_nome(g['nome']): g['residenti_stimati'] for g in (carica(POPOLAZIONE, {}) or {}).get('gruppi', [])}
    return {z: stime[chiave_nome(z)] for z in zone if chiave_nome(z) in stime}


def numero(x, cifre=1):
    return f'{x:.{cifre}f}'.replace('.', ',')


def profilo(out, stime, incidenti_zona, fatti_zona):
    """{zona: righe del PROFILO DEL QUARTIERE}: servizi della tavola B2 e incidenti ogni 1000 residenti stimati, con la
    media della città e il posto tra le 12 zone (1 = la più alta), e le vie della zona con più incidenti."""
    zone = [z for z in out if stime.get(z)]
    totale_res = sum(stime[z] for z in zone)
    tipi = sorted({s['tipo'] for z in zone for s in out[z]['servizi']})
    righe = {z: [] for z in out}

    def confronto(nome, conta, unita='ogni 1000 residenti', voce=None):
        valori = {z: conta(z) / stime[z] * 1000 for z in zone}
        media = sum(conta(z) for z in zone) / totale_res * 1000
        ordine = sorted(zone, key=lambda z: -valori[z])
        for z in zone:
            righe[z].append(f'{nome}: {numero(valori[z], 2)} {unita} (media della città {numero(media, 2)}; '
                            f'posto {ordine.index(z) + 1} su {len(zone)})')
            if voce:
                out[z]['profilo'][voce] = (valori[z], media, ordine.index(z) + 1, len(zone))

    for z in out:
        out[z]['profilo'] = {}
    for t in tipi:
        confronto(f'Servizi «{t}» nella tavola B2 del PGT (numero di aree, non superficie)',
                  lambda z, t=t: sum(1 for s in out[z]['servizi'] if s['tipo'] == t), voce=t)
    confronto('Incidenti stradali raccontati dai giornali', lambda z: incidenti_zona.get(z, 0))
    confronto('Fatti di cronaca usati per le proposte', lambda z: fatti_zona.get(z, 0))
    for z, c in out.items():
        per_via = {}
        for i in c['incidenti']:
            per_via[i['via']] = per_via.get(i['via'], 0) + 1
        prime = sorted(per_via.items(), key=lambda x: (-x[1], x[0]))[:6]
        if prime:
            righe[z].append('Vie con più incidenti stradali nella zona: ' + '; '.join(f'{v} {n}' for v, n in prime))
    return righe


def voce_debole(profilo_zona):
    """La voce di VOCI_PROFILO più sotto la media della città (differenza in aree ogni 1000 residenti), o None."""
    sotto = [(m - v, -p, voce) for voce, (v, m, p, _) in profilo_zona.items() if voce in VOCI_PROFILO and v < m]
    return max(sotto)[2] if sotto else None


def riga_profilo(voce, dato):
    """La riga del perché per una voce del profilo, scritta dal codice con la fonte."""
    v, m, p, n = dato
    return (f'{voce[:1].upper()}{voce[1:]}: {numero(v, 2)} aree ogni 1000 residenti, media della città {numero(m, 2)}, '
            f'posto {p} su {n} ({FONTE_PROFILO})')


def linee_per_via(linee):
    """{via: [linee]} dalle linee degli autobus di OpenStreetMap (data/linee-bus.json)."""
    out = {}
    for l in (linee or {}).get('linee', []):
        nome = l['numero'] or l['nome']
        for v in l['vie']:
            out.setdefault(v, []).append(nome)
    return out


def zona_eventi(calendario, vie_zona):
    """{id evento: zona} per gli eventi il cui luogo nomina una via o un luogo dello stradario."""
    stradario = Stradario()
    out = {}
    for e in calendario.get('eventi', []):
        if e.get('doppione') or not e.get('luogo'):
            continue
        for via in stradario.trova(e['luogo']):
            if not via['ambigua'] and via['nome'] in vie_zona:
                out[e['id']] = vie_zona[via['nome']]
                break
    return out


def pulito(testo, n=220):
    testo = ' '.join(str(testo or '').split())
    return testo if len(testo) <= n else testo[:n - 1].rsplit(' ', 1)[0] + '…'


def url_articoli(link):
    """Gli indirizzi degli articoli di un dato, confrontabili (senza schema, www e barra finale)."""
    out = set()
    for a in link if isinstance(link, list) else []:
        u = (a.get('url') or '') if isinstance(a, dict) else ''
        u = re.sub(r'^https?://(www\.)?', '', u.strip()).rstrip('/').casefold()
        if u:
            out.add(u)
    return frozenset(out)


def dati_misura(dati, fatti):
    """({(genere, id): articoli}, [(giorno, vie, articoli)] dei fatti, problemi segnalati e incidenti, giorno da cui
    ci sono i dati per via). I fatti sono già senza gli esclusi."""
    articoli, misurabili, inizi = {}, [], []
    for f in fatti:
        a = url_articoli(f.get('articoli'))
        articoli[('fatto', f['id'])] = a
        misurabili.append((f['data'], {f['via']}, a))
    for t in dati['manutenzione'].get('temi', []):
        a = url_articoli(t.get('link'))
        articoli[('tema', t['id'])] = a
        if t['via'] != TUTTA_LA_CITTA and 'segnalazione' in t['generi'] and t['tipo'] != 'progetto':
            misurabili.append((max(t.get('giorni') or [t['mese'] + '-01']), {t['via']}, a))
    for i in dati['incidenti'].get('incidenti', []):
        a = url_articoli(i.get('link'))
        articoli[('incidente', i['id'])] = a
        misurabili.append((i['giorno'], {i['via'], i.get('incrocio')} - {None, ''}, a))
    # Da quando ci sono tutti e tre: l'inizio più tardo dei tre file (i fatti restano 24 mesi, l'inizio si sposta)
    if dati['notizie'].get('da'):
        inizi.append(dati['notizie']['da'])
    periodo = dati['manutenzione'].get('periodo') or []
    if periodo:
        inizi.append(periodo[0] + '-01')
    periodo = dati['incidenti'].get('periodo') or []
    if periodo:
        inizi.append(periodo[0])
    dal = max(inizi) if inizi else min((g for g, _, _ in misurabili), default=None)
    return articoli, misurabili, dal


def stessi_articoli(a, b):
    """Due dati raccontati dagli stessi articoli: uno ha tutti gli articoli dell'altro."""
    return bool(a) and bool(b) and (a <= b or b <= a)


def misura(vie, contesto, oggi):
    """{'dal', 'al', 'ultimo_anno', 'totale'}: i dati nelle vie della proposta, contati una volta sola se hanno gli
    stessi articoli. None se la proposta non ha vie o se non si sa da quando ci sono i dati."""
    misurabili, dal = contesto.get('misura') or ([], None)
    vie = set(vie)
    if not vie or not dal:
        return None
    gruppi = []  # [ultimo giorno, articoli]
    for giorno, dove, art in sorted(misurabili, key=lambda x: x[0]):
        if giorno < dal or giorno > oggi or not dove & vie:
            continue
        g = next((g for g in gruppi if stessi_articoli(art, g[1])), None)
        if g:
            g[0], g[1] = max(g[0], giorno), g[1] | art
        else:
            gruppi.append([giorno, art])
    anno = (date.fromisoformat(oggi) - timedelta(days=365)).isoformat()
    return {'dal': dal, 'al': oggi, 'ultimo_anno': sum(1 for g in gruppi if g[0] >= anno), 'totale': len(gruppi)}


PAROLA = re.compile(r"\w[\w'’]*|[^\w\s]")
POSTI = {'via', 'viale', 'piazza', 'piazzale', 'piazzetta', 'corso', 'vicolo', 'largo', 'parco'}


def unisci_righe(a, b):
    """Una riga sola da due righe uguali tranne il luogo («Piazza San Giovanni: x» e «Piazza Santa Maria: x» danno
    «Piazza San Giovanni e piazza Santa Maria: x»); la più lunga se una contiene l'altra; None se dicono cose diverse."""
    pa, pb = list(PAROLA.finditer(a)), list(PAROLA.finditer(b))
    n = min(len(pa), len(pb))
    inizio = 0
    while inizio < n and pa[inizio].group().casefold() == pb[inizio].group().casefold():
        inizio += 1
    fine = 0
    while fine < n - inizio and pa[-1 - fine].group().casefold() == pb[-1 - fine].group().casefold():
        fine += 1
    ma, mb = pa[inizio:len(pa) - fine], pb[inizio:len(pb) - fine]
    if not ma or not mb:
        return a if len(a) >= len(b) else b
    if len(ma) > 6 or len(mb) > 6 or inizio + fine < 0.6 * max(len(pa), len(pb)):
        return None
    pezzo_b = b[mb[0].start():mb[-1].end()]
    if mb[0].group().casefold() in POSTI:
        pezzo_b = pezzo_b[0].lower() + pezzo_b[1:]
    elif inizio and pa[inizio - 1].group().casefold() in POSTI:
        pezzo_b = pa[inizio - 1].group().lower() + ' ' + pezzo_b
    return f'{a[:ma[-1].end()]} e {pezzo_b}{a[ma[-1].end():]}'


MESE_FINALE = re.compile(r",?\s*(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|"
                         r"dicembre)\s+\d{4}\.?\s*$")


def accoda_righe(a, b):
    """«Aggressione in via X, aprile 2025.» e «Illuminazione scarsa in via X, aprile 2025.» danno «Aggressione in via
    X; illuminazione scarsa in via X, aprile 2025.»"""
    ma, mb = MESE_FINALE.search(a), MESE_FINALE.search(b)
    if ma and mb and ma.group().strip(' ,.') == mb.group().strip(' ,.'):
        a = a[:ma.start()]
    else:
        a = a.rstrip(' .')
    return f'{a}; {b[:1].lower()}{b[1:]}'


def unisci_doppioni(perche, articoli, scarta):
    """Le righe del perché che rimandano agli stessi articoli diventano una: resta l'id con più articoli."""
    unite = []  # [riga, articoli]
    for r in perche:
        art = articoli.get((r['genere'], r['id']), frozenset()) if r['id'] else frozenset()
        doppio = next((u for u in unite if stessi_articoli(art, u[1])), None)
        if doppio is None:
            unite.append([r, art])
            continue
        prima = doppio[0]
        scarta('righe del perché con gli stessi articoli, da fonti diverse (unite)' if prima['genere'] != r['genere']
               else 'righe del perché con gli stessi articoli (unite)')
        testo = unisci_righe(prima['testo'], r['testo'])
        if not testo or len(testo) > MAX_RIGA:
            # Cose diverse dallo stesso articolo: una dopo l'altra, con il mese una volta sola, se ci stanno
            testo = accoda_righe(prima['testo'], r['testo'])
        if len(testo) > MAX_RIGA:
            testo = prima['testo']
        base = r if len(art) > len(doppio[1]) else prima
        doppio[0], doppio[1] = {**base, 'testo': testo}, doppio[1] | art
    return [u[0] for u in unite]


def contesti(dati, zone_vie, oggi=None):
    """({zona: {'righe': {genere: {id: riga}}, 'testo': messaggio per Haiku senza le proposte già fatte, ...}},
    {motivo: fatti esclusi}). I fatti esclusi (ESCLUSI_*) non entrano in nessuna zona."""
    oggi = oggi or date.today()
    vie_zona = zone_vie['vie']
    zone = zone_vie['zone']
    out = {z: {'zona': z, 'vie': sorted(v for v, q in vie_zona.items() if q == z),
               'fatti': [], 'incidenti': [], 'problemi': [], 'lavori': [], 'servizi': [], 'eventi': []} for z in zone}

    fatti, esclusi = filtra_fatti(dati['notizie'].get('fatti', []))
    for f in fatti:
        z = vie_zona.get(f['via'])
        if z in out:
            out[z]['fatti'].append(f)
    for i in dati['incidenti'].get('incidenti', []):
        z = vie_zona.get(i['via']) or vie_zona.get(i.get('incrocio') or '')
        if z in out:
            out[z]['incidenti'].append(i)
    citta = []
    for t in dati['manutenzione'].get('temi', []):
        lavori = any(g in ('intervento', 'annuncio') for g in t['generi'])
        if t['via'] == TUTTA_LA_CITTA:
            if lavori:
                citta.append(t)
            continue
        z = vie_zona.get(t['via'])
        if z not in out:
            continue
        if 'segnalazione' in t['generi'] and t['tipo'] != 'progetto':
            out[z]['problemi'].append(t)
        if lavori:
            out[z]['lavori'].append(t)
    for s in (dati.get('servizi') or {}).get('servizi', []):
        z = next((x for x in zone if chiave_nome(x) == chiave_nome(s.get('zona', ''))), None)
        if z:
            out[z]['servizi'].append(s)
    da = (oggi - timedelta(days=365)).isoformat()
    da_biblioteca = (oggi - timedelta(days=2 * 365)).isoformat()
    per_evento = zona_eventi(dati['calendario'], vie_zona)
    for z in out:
        out[z]['eventi_biblioteca'] = []
    for e in dati['calendario'].get('eventi', []):
        z = per_evento.get(e['id'])
        if z in out and (e.get('al') or e['dal']) >= da:
            out[z]['eventi'].append(e)
        if z in out and (e.get('al') or e['dal']) >= da_biblioteca:
            out[z]['eventi_biblioteca'].append(e)
    residenti = residenti_zone(zone)
    stime = stime_zone(zone)
    profili = profilo(out, stime, {z: len(c['incidenti']) for z, c in out.items()},
                      {z: len(c['fatti']) for z, c in out.items()})
    bus = linee_per_via(dati.get('linee_bus'))
    articoli, misurabili, dal = dati_misura(dati, fatti)

    for z, c in out.items():
        c['fatti'].sort(key=lambda x: x['data'], reverse=True)
        c['incidenti'].sort(key=lambda x: x['giorno'], reverse=True)
        c['problemi'].sort(key=lambda x: x['mese'], reverse=True)
        c['lavori'].sort(key=lambda x: x['mese'], reverse=True)
        c['eventi'].sort(key=lambda x: x['dal'], reverse=True)
        righe = {'fatto': {}, 'incidente': {}, 'tema': {}, 'evento': {}}
        for f in c['fatti'][:MAX_PER_ELENCO]:
            tipo = f['tipo'] + (f' ({f["sottotipo"]})' if f.get('sottotipo') else '')
            righe['fatto'][f['id']] = f'{f["id"]} | {f["data"]} | {tipo} | {f["via"]} | {pulito(f.get("riassunto"))}'
        for i in c['incidenti'][:MAX_PER_ELENCO]:
            dove = i['via'] + (f' angolo {i["incrocio"]}' if i.get('incrocio') else '')
            esito = f'feriti {i.get("feriti", 0)}, morti {i.get("morti", 0)}' + (', grave' if i.get('gravi') else '')
            righe['incidente'][i['id']] = (f'{i["id"]} | {i["giorno"]} | {dove} | {", ".join(i.get("mezzi", []))} | '
                                           f'{esito} | {i.get("fascia") or ""} | {pulito(i.get("riassunto"))}')
        for t in c['problemi'][:MAX_PER_ELENCO]:
            ripetuto = ' | ricorrente' if t.get('ripetuto') else ''
            righe['tema'][t['id']] = (f'{t["id"]} | {t["mese"]} | {t["tipo"]} | {t["via"]}{ripetuto} | '
                                      f'{pulito((t.get("riassunti") or [""])[0])}')
        for e in c['eventi'][:MAX_PER_ELENCO]:
            righe['evento'][e['id']] = (f'{e["id"]} | {e["dal"]} | {e.get("luogo")} | {", ".join(e.get("temi", []))} | '
                                        f'{pulito(e.get("titolo"), 100)}')
        lavori = [f'{t["mese"]} | {t["tipo"]} | {t["via"]} | {"/".join(t["generi"])} | '
                  f'{pulito((t.get("riassunti") or [""])[0])}' for t in c['lavori'][:MAX_PER_ELENCO]]
        lavori_citta = [f'{t["mese"]} | {t["tipo"]} | {"/".join(t["generi"])} | {pulito((t.get("riassunti") or [""])[0])}'
                        for t in sorted(citta, key=lambda x: x['mese'], reverse=True)[:60]]
        servizi = [f'{s.get("tipo", "")} | {s.get("nome", "")} | {s.get("via", "")}' for s in c['servizi']]
        idee = [f'{i["id"]} | {i["titolo"]} | {i["comune"]}{", " + str(i["anno"]) if i.get("anno") else ""} | '
                f'{i["tipo"]} | {", ".join(i["problemi"])} | {i["cosa"]}' for i in (dati.get('idee') or {}).get('idee', [])]
        n, fonte = residenti.get(z, (None, None))
        linee_zona = [f'{v}: {", ".join(bus[v])}' for v in c['vie'] if v in bus]
        c['bus'] = {v: bus[v] for v in c['vie'] if v in bus}
        parti = [f'QUARTIERE: {z}',
                 f'RESIDENTI: {n} ({fonte})' if n else 'RESIDENTI: non noti',
                 f'RESIDENTI STIMATI PER I CONFRONTI: {stime[z]} (pagina Popolazione)' if z in stime else '',
                 'VIE DELLA ZONA: ' + '; '.join(c['vie']),
                 '\nPROFILO DEL QUARTIERE RISPETTO ALLE ALTRE 11 ZONE', *profili.get(z, []),
                 '\nLINEE DEGLI AUTOBUS NELLE VIE DELLA ZONA, da OpenStreetMap, fonte osm-bus (via: linee)',
                 *(linee_zona or ['nessuna linea nei dati']),
                 '\nFATTI DI CRONACA (id | giorno | tipo | via | riassunto)', *righe['fatto'].values(),
                 '\nINCIDENTI STRADALI (id | giorno | dove | mezzi | esito | fascia | riassunto)',
                 *righe['incidente'].values(),
                 '\nPROBLEMI DI MANUTENZIONE SEGNALATI, genere tema (id | mese | tipo | via | riassunto)',
                 *righe['tema'].values(),
                 '\nLAVORI GIÀ FATTI O ANNUNCIATI NEL QUARTIERE: non proporli di nuovo (mese | tipo | via | genere | riassunto)',
                 *lavori,
                 '\nLAVORI GIÀ FATTI O ANNUNCIATI PER TUTTA LA CITTÀ: non proporli di nuovo', *lavori_citta,
                 '\nSERVIZI ESISTENTI DAL PIANO DEI SERVIZI DEL PGT, genere servizio (tipo | nome | via)',
                 *(servizi or ['elenco non disponibile']),
                 '\nEVENTI NEL QUARTIERE NELL\'ULTIMO ANNO (id | giorno | luogo | temi | titolo)', *righe['evento'].values(),
                 '\nIDEE GIÀ PROVATE ALTROVE, campo idea (id | titolo | comune, anno | tipo | problemi | cosa è)',
                 *(idee or ['catalogo non disponibile']),
                 '\nVOCI DEL PREZZARIO (voce: cosa è, unità)',
                 *[f'{k}: {v[1]}, in {v[2]}' for k, v in VOCI.items()]]
        c['righe'] = righe
        # Giro Biblioteca delle cose (--biblioteca): gli eventi degli ultimi 2 anni con cosa sono e chi li organizza,
        # solo se è un'associazione, una parrocchia o un ente (mai una persona)
        c['eventi_biblioteca'].sort(key=lambda x: x['dal'], reverse=True)
        c['righe_biblioteca'], c['organizzatori'] = {}, set()
        for e in c['eventi_biblioteca'][:MAX_PER_ELENCO]:
            chi = e.get('organizzatore') if e.get('tipo_organizzatore') in ORGANIZZATORI_NOMINABILI else None
            if chi:
                c['organizzatori'].add(chi)
            c['righe_biblioteca'][e['id']] = (f'{e["id"]} | {e["dal"]} | {e.get("luogo")} | {e.get("cosa") or ""} | '
                                             f'{chi or ""} | {pulito(e.get("titolo"), 100)}')
        # Dove sta ogni dato, per controllare che le righe del perché parlino delle vie della proposta
        c['dove'] = {'fatto': {f['id']: {f['via']} for f in c['fatti']},
                     'tema': {t['id']: {t['via']} for t in c['problemi']},
                     'incidente': {i['id']: {i['via'], i.get('incrocio')} - {None, ''} for i in c['incidenti']}}
        c['articoli'] = articoli
        c['misura'] = (misurabili, dal)
        c['testo'] = '\n'.join(parti)
        c['impronta'] = hashlib.sha1(c['testo'].encode('utf-8')).hexdigest()[:16]
        c['residenti'] = n
    return out, esclusi


# ---------------------------------------------------------------------------------------------------------------
# Controlli

def parole(testo):
    vuote = {'di', 'a', 'da', 'in', 'con', 'su', 'per', 'tra', 'fra', 'il', 'lo', 'la', 'i', 'gli', 'le', 'un', 'una',
             'e', 'del', 'della', 'dei', 'delle', 'nel', 'nella', 'al', 'alla', 'via', 'viale', 'piazza'}
    norm = unicodedata.normalize('NFKD', testo.casefold())
    return {p for p in re.findall(r'[a-z0-9]+', ''.join(c for c in norm if not unicodedata.combining(c)))
            if p not in vuote and len(p) > 2}


def simile(a, b):
    pa, pb = parole(a), parole(b)
    return bool(pa and pb) and len(pa & pb) / len(pa | pb) >= SOMIGLIANZA


def id_proposta(zona, tipo, titolo):
    base = f'{chiave_nome(zona)}|{tipo}|{" ".join(sorted(parole(titolo)))}'
    return 'pr-' + hashlib.sha1(base.encode('utf-8')).hexdigest()[:8]


def testo_sbagliato(testo):
    """Il motivo per cui un testo non può andare all'utente, o None."""
    if problema(testo):
        return 'nomi o ruoli'
    if ACCUSE.search(testo):
        return 'accusa'
    return None


MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre',
        'novembre', 'dicembre']


def mese(iso):
    return f'{MESI[int(iso[5:7]) - 1]} {iso[:4]}'


def riga_dati(genere, riga):
    """Una riga del perche scritta dal codice, quando quella di Haiku non va: tipo, via e mese, già pubblici."""
    pezzi = [p.strip() for p in riga.split('|')]
    if genere == 'fatto':
        return f'{pezzi[2].capitalize()} in {pezzi[3]}, {mese(pezzi[1])}'
    if genere == 'incidente':
        return f'Incidente in {pezzi[2]}, {mese(pezzi[1])}'
    if genere == 'tema':
        return f'Problema di manutenzione ({pezzi[2]}) in {pezzi[3].split(" | ")[0]}, {mese(pezzi[1])}'
    return f'Evento a {pezzi[2]}, {mese(pezzi[1])}'


def costo(voci, tipo):
    """(fascia, fonte) dalle voci scelte da Haiku, o (None, None)."""
    if tipo == 'biblioteca':
        return None, None
    totale, usate = 0.0, []
    for v in voci:
        if v.get('voce') not in VOCI:
            continue
        codice, nome, unita, prezzo, massimo = VOCI[v['voce']]
        q = max(1, min(int(v.get('quantita') or 0), massimo))
        totale += q * prezzo
        usate.append(f'{nome} ({codice}), {q} {unita}')
    if not usate:
        return None, None
    fascia = next(nome for soglia, nome in FASCE if totale <= soglia)
    return fascia, f'{PREZZARIO}: ' + '; '.join(usate)


# Un luogo nominato in una riga: «via», «piazza»... seguito (dopo eventuali particelle) da un nome con la maiuscola o
# da un numero («via Culin», «piazza XX Settembre»). «via di fuga» non è un luogo.
LUOGO = re.compile(r"\b(?:[Vv]ia|[Vv]iale|[Pp]iazza|[Pp]iazzale|[Pp]iazzetta|[Cc]orso|[Vv]icolo|[Ll]argo|[Pp]arco)\s+"
                   r"(?:(?:di|del|della|dei|delle|degli|dello|don|san|santa|sant|santo|monsignor|generale|fratelli|padre|"
                   r"cardinale|papa)\s+|sant['’])*([A-ZÀ-Ý0-9][\w'’]*)")


def luoghi_fuori(testo, ammessi, fonte=''):
    """I luoghi nominati nel testo che non sono tra gli ammessi (vie della proposta e del dato) e non sono nemmeno
    nella riga del dato da cui viene il testo (per esempio l'incrocio citato dall'articolo)."""
    nomi = set().union(*(parole(a) for a in ammessi)) if ammessi else set()
    gia = parole(fonte)
    fuori = []
    for m in LUOGO.finditer(testo):
        p = parole(m.group(1))
        if p and not p & nomi and not p <= gia:
            fuori.append(m.group(0))
    return fuori


def controlla(risposta, contesto, gia, residenti_noti, servizi_noti, oggi, idee_note=frozenset(), biblioteca=False):
    """Proposte valide e conteggio degli scarti per motivo. idee_note: gli id di data/idee-altrove.json.
    biblioteca: giro Biblioteca delle cose (solo tipo biblioteca, almeno 2 eventi nel perché, gruppi solo se
    organizzatori di un evento)."""
    tenute, scarti = [], {}
    if biblioteca:
        contesto = {**contesto, 'righe': {**contesto['righe'],
                                          'evento': {**contesto['righe']['evento'], **contesto['righe_biblioteca']}}}
        organizzatori = set().union(*(parole(o) for o in contesto['organizzatori'])) if contesto['organizzatori'] \
            else set()

    def scarta(motivo):
        scarti[motivo] = scarti.get(motivo, 0) + 1

    vie_zona = set(contesto['vie'])
    for p in risposta.get('proposte', []):
        tipo, titolo, testo = p.get('tipo'), ' '.join(p.get('titolo', '').split()), ' '.join(p.get('testo', '').split())
        scala, idea = p.get('scala'), (p.get('idea') or '').strip() or None
        if tipo not in TIPI or scala not in SCALE:
            scarta('tipo o scala')
            continue
        if not titolo or len(titolo) > MAX_TITOLO or not testo or len(testo) > MAX_TESTO_PROGETTO:
            scarta('lunghezza')
            continue
        if testo_sbagliato(titolo) or testo_sbagliato(testo):
            scarta('testo')
            continue
        if SUL_COMUNE.search(titolo) or SUL_COMUNE.search(testo):
            scarta('affermazione sul Comune senza fonte')
            continue
        if idea and idea not in idee_note:
            scarta('idea non nel catalogo')
            continue
        if tipo == 'biblioteca' and any(INGOMBRANTI.search(x) for x in [titolo, testo, *(
                (i.get('cosa') or '') for i in p.get('interventi', []))]):
            scarta('Biblioteca: oggetti troppo ingombranti')
            continue
        if biblioteca:
            if tipo != 'biblioteca':
                scarta('giro Biblioteca: tipo diverso')
                continue
            tutto = ' '.join([titolo, testo, *(r.get('testo') or '' for r in p.get('perche', []))])
            if any(not parole(m.group(1)) <= organizzatori for m in GRUPPO.finditer(tutto)):
                scarta('giro Biblioteca: gruppo che non organizza eventi elencati')
                continue
        vie = [v for v in dict.fromkeys(p.get('vie', [])) if v in vie_zona]
        interventi = []
        for x in p.get('interventi', []):
            cosa = ' '.join((x.get('cosa') or '').split())
            if x.get('genere') in GENERI_INTERVENTO and cosa and len(cosa) <= MAX_RIGA and not testo_sbagliato(cosa):
                interventi.append({'genere': x['genere'], 'cosa': cosa})
        perche, visti = [], set()
        for r in p.get('perche', []):
            genere, i = r.get('genere'), (r.get('id') or '').strip()
            dove = set()
            if genere in CON_ID:
                riga = contesto['righe'][genere].get(i)
                if not riga or (genere, i) in visti:
                    continue
                visti.add((genere, i))
                dove = contesto['dove'].get(genere, {}).get(i, set())
                # Il dato deve stare in una delle vie della proposta (se la proposta ne ha)
                if vie and dove and not dove & set(vie):
                    scarta('riga del perché fuori dalle vie (tolta)')
                    continue
            elif genere == 'residenti' and residenti_noti:
                i, riga = None, None
            elif genere == 'servizio' and servizi_noti:
                i, riga = None, None
            elif genere == 'profilo':
                # Solo una voce davvero sotto la media della città; il testo lo scrive il codice, con la fonte
                dato = contesto.get('profilo', {}).get(i)
                if not dato or dato[0] >= dato[1] or ('profilo', i) in visti:
                    scarta('riga del profilo senza un dato sotto la media (tolta)')
                    continue
                visti.add(('profilo', i))
                perche.append({'genere': 'profilo', 'id': i, 'testo': riga_profilo(i, dato)})
                continue
            else:
                continue
            frase = ' '.join((r.get('testo') or '').split())
            if not frase or len(frase) > MAX_RIGA or testo_sbagliato(frase):
                if not riga:
                    continue
                frase = riga_dati(genere, riga)
            # Ogni luogo nominato nella riga deve essere una via della proposta o del dato (nel secondo giro Haiku
            # aveva cambiato il luogo di una riga)
            if luoghi_fuori(frase, [*vie, *dove] if vie or dove else vie_zona, riga or ''):
                scarta('riga del perché con un luogo sbagliato (tolta)')
                continue
            perche.append({'genere': genere, 'id': i, 'testo': frase})
        perche = unisci_doppioni(perche, contesto.get('articoli', {}), scarta)
        con_id = sum(1 for x in perche if x['id'] and x['genere'] in CON_ID)
        if not con_id:
            scarta('perche senza id veri')
            continue
        if biblioteca and sum(1 for x in perche if x['genere'] == 'evento') < MIN_EVENTI_BIBLIOTECA:
            scarta('giro Biblioteca: meno di 2 eventi nel perché')
            continue
        progetto = scala == 'progetto'
        if progetto and len({x['genere'] for x in interventi}) < MIN_GENERI_PROGETTO:
            # Lo stesso intervento in più vie è un piccolo, anche se tocca molte vie
            if len(testo) > MAX_TESTO:
                scarta('progetto con un solo genere di intervento, troppo lungo per un piccolo')
                continue
            scarta('progetto con un solo genere di intervento (diventato piccolo)')
            scala, progetto = 'piccolo', False
        if not progetto and len(testo) > MAX_TESTO:
            scarta('lunghezza')
            continue
        if progetto and (len(vie) < MIN_VIE_PROGETTO or con_id < MIN_PERCHE_PROGETTO):
            scarta('progetto con poche vie o pochi perché')
            continue
        effetti = []
        for e in p.get('effetti', []):
            fonte, rif, frase = e.get('fonte'), (e.get('rif') or '').strip(), ' '.join((e.get('testo') or '').split())
            if not frase or len(frase) > MAX_EFFETTO or testo_sbagliato(frase) or SUL_COMUNE.search(frase):
                scarta('effetto con testo non valido (tolto)')
                continue
            if fonte == 'osm-bus':
                buono = any(rif in contesto['bus'].get(v, []) for v in (vie or contesto['vie']))
            elif fonte == 'pgt':
                buono = any(rif in (s.get('tipo'), s.get('nome')) and (not vie or s.get('via') in vie)
                            for s in contesto['servizi'])
            elif fonte == 'articoli':
                buono = any(rif in contesto['righe'][g] for g in CON_ID)
            else:
                buono = False
            if not buono:
                scarta('effetto senza un dato che lo sostiene (tolto)')
                continue
            effetti.append({'testo': frase, 'fonte': fonte, 'rif': rif})
        if any(simile(titolo, g) for g in gia):
            scarta('già proposta')
            continue
        fascia, fonte = costo(p.get('costo_voci', []), tipo)
        nuova = {'id': id_proposta(contesto['zona'], tipo, titolo), 'zona': contesto['zona'], 'vie': vie,
                 'scala': scala, 'tipo': tipo, 'titolo': titolo, 'testo': testo, 'idea': idea,
                 'interventi': interventi, 'costo': fascia, 'costo_fonte': fonte,
                 'perche': perche[:MAX_PERCHE_PROGETTO if progetto else MAX_PERCHE],
                 'effetti': effetti[:MAX_EFFETTI],
                 # Prestare oggetti non cambia i fatti di Sicurezza o gli incidenti: niente misura per la Biblioteca
                 'misura': misura(vie, contesto, oggi) if tipo != 'biblioteca' else None, 'creata': oggi}
        gia.append(titolo)
        tenute.append(nuova)
    return tenute, scarti


# ---------------------------------------------------------------------------------------------------------------
# Haiku

def chiedi(messaggio, cartella, id_idee=(), modello='haiku'):
    """Risposta strutturata del modello (Haiku, o Sonnet per i confronti), o (None, motivo). Gira senza strumenti,
    impostazioni o server MCP."""
    comando = [shutil.which('claude') or 'claude', '-p', '--model', modello, '--system-prompt', ISTRUZIONI,
               '--json-schema', json.dumps(schema(id_idee)), '--output-format', 'json', '--tools', '',
               '--no-session-persistence', '--setting-sources', '', '--strict-mcp-config']
    try:
        uscita = subprocess.run(comando, input=messaggio, capture_output=True, text=True, encoding='utf-8',
                                cwd=cartella, timeout=600)
    except subprocess.TimeoutExpired:
        return None, 'tempo scaduto'
    try:
        r = json.loads(uscita.stdout)
    except json.JSONDecodeError:
        quota.controlla_claude(uscita.stderr or uscita.stdout)
        return None, (uscita.stderr or uscita.stdout)[-300:]
    if r.get('is_error') or 'structured_output' not in r:
        quota.controlla_claude(r.get('result'))
        return None, str(r.get('result'))[-300:]
    return r['structured_output'], None


def messaggio(contesto, gia, biblioteca=False, profilo=False):
    elenco = '\n'.join(f'- {t}' for t in gia) or 'nessuna'
    testo = f'{contesto["testo"]}\n\nPROPOSTE GIÀ FATTE PER QUESTO QUARTIERE (non ripeterle):\n{elenco}\n'
    voce = voce_debole(contesto.get('profilo', {})) if profilo else None
    if voce:
        testo += PROFILO.format(riga=riga_profilo(voce, contesto['profilo'][voce]), voce=voce)
    if biblioteca:
        testo += BIBLIOTECA + '\n'.join(contesto['righe_biblioteca'].values()) + '\n'
    return testo


# ---------------------------------------------------------------------------------------------------------------
# Firestore (solo con l'account di servizio sulle Actions o con gcloud sul PC; mai in --prova)

def db():
    from episodi_notizie import client
    return client()


def candidate_firestore(client):
    return [d.to_dict() | {'id': d.id} for d in client.collection(COLLEZIONE).stream()]


def slug(zona):
    return re.sub(r'[^a-z0-9]+', '-', chiave_nome(zona)).strip('-')


# ---------------------------------------------------------------------------------------------------------------
# Comandi

def genera(arg):
    su_actions = bool(os.environ.get('GITHUB_ACTIONS'))
    zone_vie = carica(arg.zone_vie)
    if not zone_vie:
        sys.exit(f'Manca {arg.zone_vie}')
    dati = {'notizie': carica(Path(arg.dati) / 'notizie.json'), 'manutenzione': carica(Path(arg.dati) / 'manutenzione.json'),
            'incidenti': carica(Path(arg.dati) / 'incidenti.json'), 'calendario': carica(CALENDARIO, {}),
            'servizi': carica(SERVIZI), 'idee': carica(IDEE, {}), 'linee_bus': carica(LINEE_BUS, {})}
    if not all(dati[k] for k in ('notizie', 'manutenzione', 'incidenti')):
        sys.exit('Mancano notizie.json, manutenzione.json o incidenti.json nella cartella dei dati')
    oggi = date.today().isoformat()
    tutti, esclusi = contesti(dati, zone_vie)
    id_idee = [i['id'] for i in dati['idee'].get('idee', [])]
    scelte = [z.strip() for z in arg.zone.split(',')] if arg.zone else list(tutti)
    ignote = [z for z in scelte if z not in tutti]
    if ignote:
        sys.exit(f'Zone sconosciute: {ignote}')

    # Proposte già fatte: tutte le candidate (anche scartate o in attesa) e le pubblicate, per zona
    if arg.prova:
        uscita = Path(arg.prova)
        uscita.mkdir(parents=True, exist_ok=True)
        precedenti = carica(uscita / 'candidate.json', {'candidate': []})['candidate']
        impronte = carica(uscita / 'impronte.json', {})
        client = None
    else:
        client = db()
        precedenti = candidate_firestore(client)
        impronte = {d.id: d.to_dict().get('impronta') for d in client.collection(ZONE_FIRESTORE).stream()
                    if d.id != ESCLUSI_DOC}
    # Per i confronti tra modelli (--ignora-pubblicate, solo in prova) il modello non vede le proposte già pubblicate
    pubblicate = [] if arg.prova and arg.ignora_pubblicate else (carica(PUBBLICATE, {}) or {}).get('proposte', [])
    gia_id = {p['id'] for p in precedenti} | {p['id'] for p in pubblicate}

    nuove, chiamate, saltate, errori, scarti = [], 0, 0, 0, {}
    with tempfile.TemporaryDirectory() as vuota:
        for z in scelte:
            c = tutti[z]
            if arg.biblioteca and not c['righe_biblioteca']:
                print(f'{z}: nessun evento, saltata')
                continue
            if not c['fatti'] and not c['incidenti'] and not c['problemi'] and not c['eventi']:
                print(f'{z}: nessun dato, saltata')
                continue
            if impronte.get(slug(z)) == c['impronta'] and not arg.forza:
                saltate += 1
                print(f'{z}: dati uguali all\'ultima volta, saltata')
                continue
            if chiamate >= arg.max_chiamate:
                print(f'{z}: raggiunto il massimo di {arg.max_chiamate} chiamate, rimandata')
                continue
            gia = [p['titolo'] for p in [*precedenti, *pubblicate, *nuove] if chiave_nome(p['zona']) == chiave_nome(z)]
            testo = messaggio(c, gia, arg.biblioteca, arg.profilo)
            if arg.prova:
                (uscita / f'contesto-{slug(z)}.txt').write_text(testo, encoding='utf-8')
            if arg.solo_contesto:
                print(f'{z}: {len(c["fatti"])} fatti, {len(c["incidenti"])} incidenti, {len(c["problemi"])} problemi, '
                      f'{len(c["lavori"])} lavori, {len(c["eventi"])} eventi, {len(testo)} caratteri')
                continue
            chiamate += 1
            inizio = time.monotonic()
            risposta, errore = chiedi(testo, vuota, id_idee, arg.modello)
            durata = round(time.monotonic() - inizio)
            print(f'{z}: {arg.modello}, {durata} secondi')
            if risposta is None:
                errori += 1
                # Su Actions il log è pubblico: l'errore di Haiku può ripetere pezzi del contesto
                print(f'{z}: errore di Haiku' + ('' if su_actions else f': {errore}'))
                continue
            if arg.prova:
                with open(uscita / 'risposte-grezze.jsonl', 'a', encoding='utf-8') as f:
                    f.write(json.dumps({'zona': z, 'modello': arg.modello, 'biblioteca': arg.biblioteca,
                                        'secondi': durata, 'risposta': risposta}, ensure_ascii=False) + '\n')
            tenute, scartate = controlla(risposta, c, gia, c['residenti'] is not None, bool(c['servizi']), oggi,
                                         set(id_idee), arg.biblioteca)
            tenute = [p for p in tenute if p['id'] not in gia_id]
            for k, v in scartate.items():
                scarti[k] = scarti.get(k, 0) + v
            if arg.profilo:
                voce = voce_debole(c['profilo'])
                usata = any(r['genere'] == 'profilo' and r['id'] == voce for x in tenute for r in x['perche'])
                print(f'{z}: voce più debole del profilo «{voce}», ' + ('usata' if usata else 'NON usata'))
            nuove.extend(tenute)
            impronte[slug(z)] = c['impronta']
            print(f'{z}: {len(risposta.get("proposte", []))} proposte da Haiku, {len(tenute)} tenute')

    if arg.solo_contesto:
        return
    if arg.prova:
        with open(uscita / 'candidate.json', 'w', encoding='utf-8') as f:
            json.dump({'esportato': oggi, 'esclusi': esclusi, 'candidate': [*precedenti, *nuove]}, f,
                      ensure_ascii=False, indent=1)
        with open(uscita / 'impronte.json', 'w', encoding='utf-8') as f:
            json.dump(impronte, f, ensure_ascii=False, indent=1)
    else:
        lotto = client.batch()
        for p in nuove:
            lotto.set(client.collection(COLLEZIONE).document(p['id']), {k: v for k, v in p.items() if k != 'id'})
        for z in scelte:
            if slug(z) in impronte and impronte[slug(z)] == tutti[z]['impronta']:
                lotto.set(client.collection(ZONE_FIRESTORE).document(slug(z)), {'impronta': tutti[z]['impronta'],
                                                                                'giro': oggi})
        # Quanti fatti non usiamo, per motivo: esporta li porta fino a data/proposte.json
        lotto.set(client.collection(ZONE_FIRESTORE).document(ESCLUSI_DOC), {'esclusi': esclusi, 'giro': oggi})
        lotto.commit()
    motivi = ', '.join(f'{k} {v}' for k, v in sorted(scarti.items())) or 'nessuno'
    print('Fatti esclusi per motivo: ' + ', '.join(f'{k} {v}' for k, v in esclusi.items()))
    print(f'Chiamate a Haiku: {chiamate}, errori {errori}, zone saltate perché uguali: {saltate}. '
          f'Proposte nuove: {len(nuove)}. Scartate dai controlli: {motivi}')


def esporta(arg):
    decise = leggi_tsv()
    client = db()
    candidate = [p for p in candidate_firestore(client) if arg.tutte or p['id'] not in decise]
    candidate.sort(key=lambda p: (p['zona'], p.get('creata', ''), p['id']))
    doc = client.collection(ZONE_FIRESTORE).document(ESCLUSI_DOC).get()
    esclusi = (doc.to_dict() or {}).get('esclusi') if doc.exists else None
    Path(arg.file).parent.mkdir(parents=True, exist_ok=True)
    with open(arg.file, 'w', encoding='utf-8') as f:
        json.dump({'esportato': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'esclusi': esclusi,
                   'candidate': candidate}, f, ensure_ascii=False, indent=1)
    print(f'{len(candidate)} proposte da decidere in {arg.file}')


def una_riga(testo):
    return ' '.join(str(testo or '').replace('\t', ' ').split())


def applica_decisioni(righe, nuove):
    """righe: {id: riga del tsv}; nuove: righe delle decisioni. Vince l'ultima decisione per id."""
    cambiate = 0
    for r in nuove:
        i, esito = (r.get('id') or '').strip(), (r.get('esito') or '').strip()
        if not re.fullmatch(r'pr-[0-9a-f]{8}', i) or esito not in ESITI:
            continue
        riga = {c: una_riga(r.get(c)) for c in TSV}
        riga['deciso'] = riga['deciso'] or date.today().isoformat()
        if esito != 'corretta':
            riga.update({c: '' for c in TSV[3:]})
        righe[i] = riga
        cambiate += 1
    return cambiate


def corretta(p, r, idee_note=frozenset()):
    """La proposta p con le correzioni della riga r del tsv."""
    p = dict(p)
    if r['tipo'] in TIPI:
        p['tipo'] = r['tipo']
    if r.get('scala') in SCALE:
        p['scala'] = r['scala']
    if r.get('idea'):
        # '-' toglie l'idea; un id che non è nel catalogo si ignora
        if r['idea'] == '-':
            p['idea'] = None
        elif r['idea'] in idee_note:
            p['idea'] = r['idea']
    progetto = p.get('scala') == 'progetto'
    for campo, massimo in (('titolo', MAX_TITOLO), ('testo', MAX_TESTO_PROGETTO if progetto else MAX_TESTO)):
        if r[campo]:
            p[campo] = r[campo][:massimo]
    if r['vie']:
        vie = [] if r['vie'] == '-' else [v.strip() for v in r['vie'].split(';') if v.strip()]
        if vie != p.get('vie'):
            # La misura era per le vie di prima: qui non ci sono i dati per rifarla
            p['vie'], p['misura'] = vie, None
    if r['costo']:
        nuovo = None if r['costo'] == 'null' else r['costo']
        if nuovo != p.get('costo'):
            p['costo'] = nuovo
            p['costo_fonte'] = (f'{p["costo_fonte"]} (fascia corretta a mano)' if nuovo and p.get('costo_fonte')
                                else None)
    if r.get('effetti_tolti'):
        tolti = {int(x) for x in r['effetti_tolti'].split() if x.isdigit()}
        p['effetti'] = [x for n, x in enumerate(p.get('effetti', [])) if n not in tolti]
    if r['perche_tolti']:
        tolti = {int(x) for x in r['perche_tolti'].split() if x.isdigit()}
        p['perche'] = [x for n, x in enumerate(p['perche']) if n not in tolti]
    return p


def pubblica(candidate, righe, zone, precedente=PUBBLICATE, esclusi=None, idee_note=frozenset()):
    """data/proposte.json: le proposte già pubblicate e le candidate accettate, con le correzioni del tsv."""
    vecchio = carica(precedente, {}) or {}
    prima = {p['id']: p for p in vecchio.get('proposte', [])}
    da_firestore = {p['id']: p for p in candidate}
    proposte, mancanti = [], 0
    for i, r in righe.items():
        if r['esito'] not in ('ok', 'corretta'):
            continue
        base = da_firestore.get(i) or prima.get(i)
        if not base:
            mancanti += 1
            continue
        p = corretta(base, r, idee_note) if r['esito'] == 'corretta' else dict(base)
        if not p['perche']:
            print(f'{i}: senza nessuna riga del perché, non pubblicata')
            continue
        if testo_sbagliato(p['titolo']) or testo_sbagliato(p['testo']):
            print(f'{i}: titolo o testo con nomi, ruoli o accuse, non pubblicata: correggila')
            continue
        # Le proposte del primo giro non avevano scala e idea: erano tutte piccole
        idea = p.get('idea') if p.get('idea') in idee_note else None
        proposte.append({'id': i, 'zona': p['zona'], 'vie': p.get('vie', []), 'scala': p.get('scala') or 'piccolo',
                         'tipo': p['tipo'], 'titolo': p['titolo'], 'testo': p['testo'], 'idea': idea,
                         'interventi': p.get('interventi', []),
                         'costo': p.get('costo'),
                         'costo_fonte': p.get('costo_fonte') if p.get('costo') else None,
                         'perche': [{'genere': x['genere'], 'id': x.get('id'), 'testo': x['testo']} for x in p['perche']],
                         'effetti': [{'testo': x['testo'], 'fonte': x['fonte'], 'rif': x['rif']}
                                     for x in p.get('effetti', [])],
                         'misura': p.get('misura'),
                         'accettata': r['deciso']})
    proposte.sort(key=lambda p: (zone.index(p['zona']) if p['zona'] in zone else 99, SCALE.index(p['scala']),
                                 p['tipo'], p['titolo']))
    return {'generato': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'nota': 'Proposte per quartiere scritte con Haiku dai dati pubblici del sito e accettate a mano: progetti di quartiere e piccoli interventi. '
                    'I motivi (campo perche) rimandano agli id di data/notizie.json, manutenzione.json, incidenti.json e calendario.json; il campo idea a data/idee-altrove.json.',
            'zone': zone,
            # Conteggi dell'ultimo giro (dal file esportato); se mancano restano quelli di prima
            'esclusi': esclusi if esclusi is not None else vecchio.get('esclusi', {}),
            'proposte': proposte}, mancanti


def applica(arg):
    esportato = carica(arg.candidate, {'candidate': []})
    candidate = esportato['candidate']
    idee_note = {i['id'] for i in carica(IDEE, {}).get('idee', [])}
    with open(arg.decisioni, encoding='utf-8', newline='') as f:
        nuove = list(csv.DictReader(f, delimiter='\t'))
    tsv, file_json = Path(arg.tsv), Path(arg.json)
    righe = leggi_tsv(tsv)
    # Solo decisioni su proposte che esistono: nel file esportato o già pubblicate
    note = {p['id'] for p in candidate} | {p['id'] for p in (carica(file_json, {}) or {}).get('proposte', [])}
    ignote = [r for r in nuove if r.get('id') not in note]
    if ignote:
        print(f'{len(ignote)} decisioni su proposte che non sono nel file esportato: ignorate')
    cambiate = applica_decisioni(righe, [r for r in nuove if r.get('id') in note])
    tsv.parent.mkdir(parents=True, exist_ok=True)
    with open(tsv, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=TSV, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(righe.values(), key=lambda r: (r['deciso'], r['id'])))
    zone = (carica(arg.zone_vie, {}) or {}).get('zone') or zone_popolazione()
    uscita, mancanti = pubblica(candidate, righe, zone, file_json, esportato.get('esclusi'), idee_note)
    with open(file_json, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(uscita, f, ensure_ascii=False, indent=1)
        f.write('\n')
    esiti = {}
    for r in righe.values():
        esiti[r['esito']] = esiti.get(r['esito'], 0) + 1
    print(f'{cambiate} decisioni lette; nel tsv: {esiti}; in data/proposte.json {len(uscita["proposte"])} proposte'
          + (f'; {mancanti} accettate senza testo (manca il file esportato giusto)' if mancanti else ''))


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sotto = p.add_subparsers(dest='comando', required=True)
    g = sotto.add_parser('genera')
    g.add_argument('dati', help='cartella con notizie.json, manutenzione.json e incidenti.json pubblicati')
    g.add_argument('--prova', help='niente Firestore: proposte e contesti in questa cartella')
    g.add_argument('--zone', help='solo queste zone, separate da virgole')
    g.add_argument('--max-chiamate', type=int, default=12)
    g.add_argument('--forza', action='store_true', help='chiedi anche per le zone con i dati uguali all\'ultima volta')
    g.add_argument('--solo-contesto', action='store_true', help='scrivi i contesti e conta, senza chiamare Haiku')
    g.add_argument('--zone-vie', default=str(ZONE_VIE))
    g.add_argument('--modello', choices=MODELLI, default='haiku',
                   help='sonnet solo per i confronti in prova; il workflow usa haiku')
    g.add_argument('--biblioteca', action='store_true',
                   help='giro Biblioteca delle cose: solo proposte di tipo biblioteca, dagli eventi della zona')
    g.add_argument('--profilo', action='store_true',
                   help='chiedi almeno una proposta che parta dalla voce più debole del profilo del quartiere')
    g.add_argument('--ignora-pubblicate', action='store_true',
                   help='solo con --prova: il modello non vede le proposte già pubblicate (confronti tra modelli)')
    e = sotto.add_parser('esporta')
    e.add_argument('file')
    e.add_argument('--tutte', action='store_true', help='anche quelle già decise')
    a = sotto.add_parser('applica')
    a.add_argument('candidate', help='il file scritto da esporta')
    a.add_argument('decisioni', help='il file scaricato da revisione-proposte.html')
    a.add_argument('--zone-vie', default=str(ZONE_VIE))
    a.add_argument('--tsv', default=str(REVISIONE), help='per le prove: un altro file al posto di revisione/proposte.tsv')
    a.add_argument('--json', default=str(PUBBLICATE), help='per le prove: un altro file al posto di data/proposte.json')
    arg = p.parse_args()
    {'genera': genera, 'esporta': esporta, 'applica': applica}[arg.comando](arg)


if __name__ == '__main__':
    main()
