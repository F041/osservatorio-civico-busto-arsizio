# Osservatorio civico Busto Arsizio

Sito statico su GitHub Pages (https://f041.github.io/osservatorio-civico-busto-arsizio/), pubblicato
dal ramo `main`. Cinque sezioni: Sicurezza (fatti dalle notizie; il modulo anonimo è chiuso), Pagamenti (dati
dal repo della pipeline, aggiornati da `update_database_from_release.yml`), Manutenzione (temi e incidenti dalle notizie), Popolazione (residenti stimati per
quartiere) e Statistiche e studi (`studi.html`, prima «Studi statistici», rinominata il 29/11/2026 su richiesta dell'utente, l'elenco delle domande, e una pagina `studio-*.html` per studio).
Lingua del sito e dei commit: italiano.

## Come si costruisce (Astro, dal 29/11/2026, richiesta dell'utente)
- Ogni pagina `x.html` del sito si scrive in `src/pages/x.astro`: le pagine citate sotto come `x.html` sono lì.
  Testata, menu delle sezioni e schede (`src/components/Testata.astro`, voci in `src/sezioni.js`), piede
  (`src/components/Piede.astro`) e `<head>` comune (`src/layouts/Base.astro`) stanno in un posto solo: una pagina nuova
  li riceve da sola. Script e stili delle pagine hanno `is:inline`, così Astro non li tocca; gli script vanno in
  `slot="fine"`, le righe in più del `<head>` in `slot="head"`.
- Tutto il resto (css, js, img, vendor, data, revisione, busto_pagamenti.db...) resta nella radice, dove lo scrivono gli
  script Python e i workflow; `astro.config.mjs` lo copia in `dist/` a fine build. Link sempre relativi (`css/style.css`).
- In locale: `npm install`, poi `npm run dev` (anteprima che si aggiorna da sola) oppure `npm run build` e si serve
  `dist/`. `pubblica.yml` fa i passi Python, poi `npm ci && npm run build`, e pubblica `dist/`.
- Il carattere Titillium Web sta in `fonts/` (da @fontsource, licenza OFL in `fonts/OFL.txt`), non su Google Fonts:
  il sito non fa richieste a server esterni (decisione dell'utente del 30/11/2026). Non rimettere link a Google Fonts.
- `dati-aperti.html#limiti` (Limiti noti): da aggiornare quando un limite cambia (fine del recupero di ilBustese,
  revisione del 2023-2024, nuovi trimestri dei pagamenti). Le vulnerabilità si segnalano in privato su GitHub (SECURITY.md).

## Dove stanno le cose
- Popolazione ha due schede dal 01/12/2026 (decisione dell'utente): Panoramica (`popolazione.html`) e Comitati di
  quartiere (`comitati.html`, per ora vuota con l'avviso «Lavori in corso»). Dal 05/12/2026 (issue #34) la terza è
  Proposte (`proposte.html`, stesso indirizzo, prima in Manutenzione).
- Proposte (issue #34, decisioni dell'utente del 05/12/2026; lettori: prima di tutto i comitati): `js/proposte.js` legge
  `data/proposte.json` (nel repo, solo le proposte accettate a mano; schema `data/schemi/proposte.schema.json`, voce in
  dati-aperti). In alto la scelta del quartiere (le 12 zone di `data/popolazione.json`, anche senza proposte) e, se
  nel quartiere ci sono almeno due tipi, il filtro del tipo (`strada`, `biblioteca`, `servizi`, `regole`); tutti e
  due nell'indirizzo (`proposte.html#zona=Sant'Anna&tipo=strada`, apostrofo dritto o tipografico) per mandare il link.
  Ogni scheda: tipo, vie, testo, costo solo come fascia con la voce del prezzario, e «Perché»: ogni voce ha l'id di un
  fatto, tema, incidente o evento, e la pagina prende i link da data/notizie.json, manutenzione.json, incidenti.json o
  calendario.json (letti una volta sola, solo se servono; `fonti` di js/manutenzione-comune.js). Se l'id non c'è più
  resta solo il testo. La lista «Problemi che tornano» non c'è più: le sue regole servono solo a scegliere i fatti del
  «Perché». Stile di stampa nella pagina (pulsante «Stampa o salva in PDF»: niente menu, filtri e piede, l'indirizzo in
  alto). Il riquadro «In costruzione» sparisce quando c'è almeno una proposta. Mai proposte finte nel repo: per
  l'anteprima si mettono solo in `dist/data/proposte.json`, con «PROVA» nel titolo. Secondo giro (decisioni
  dell'utente del 05/12/2026): due scale (campo `scala`): in alto i progetti di quartiere per esteso (bordo blu), sotto i
  piccoli interventi in un elenco compatto (`details`, si aprono tutti in stampa e con `#id` nell'indirizzo). Se la
  proposta ha `idea`, la riga «Idea già provata altrove» porta alla fonte del catalogo `data/idee-altrove.json` (schema
  `data/schemi/idee-altrove.schema.json`, voce in dati-aperti; scritto a mano, ogni link aperto e controllato, data nel
  campo `verificato`; l'utente lo deve ricontrollare). Sotto «Da sapere» la riga `#prp-esclusi` dice quali fatti non
  usiamo e quanti per motivo, dai numeri del campo `esclusi` di data/proposte.json, mai scritti a mano. Terzo giro
  (05/12/2026): un progetto mostra «Cosa comprende» (campo `interventi`) e ogni proposta può avere «Cosa cambia per
  altri» (campo `effetti`, con il dato da cui viene); riga ODbL per le linee degli autobus sotto «Da sapere».
  Sotto l'elenco, prima di «Da sapere», il riquadro statico «Idee per tutta la città» (`#idee-citta`, richiesta
  dell'utente dell'11/12/2026, issue #39): idee scritte a mano, non dai fatti dei giornali, con la stessa scheda dei
  progetti (cosa comprende, idea già provata, costo, perché) e il «Perché» da fonti pubbliche non giornalistiche (ARPA,
  ISS, Scuola in Chiaro, ATS Insubria, Altroconsumo). Oggi: kit di strumenti da prestare (consumi, CO2, umidità), radon
  (cancerogeno: non si presta, la misura valida dura un anno; campagna gratuita ATS/Regione), laboratori 3D delle scuole.
  Per gli strumenti vale il costo per prestito (TCO): ipotesi nel riquadro `#idee-tco` (5 anni, 10 prestiti l'anno, 10%
  perso, 10 minuti di personale a 25 € l'ora), da sostituire con i prestiti veri. Stampante 3D, termocamera e fonometro
  sono fuori per costo. Prezzi dei negozi online dell'11/12/2026, da ricontrollare. Il catalogo della Biblioteca delle
  cose non si legge dagli strumenti (verifica del browser): controllarlo a mano.
- Fotovoltaico (decisioni dell'utente del 01-03/12/2026): `fotovoltaico.html` (`js/fotovoltaico.js`), mappa e tabella
  dei tetti degli edifici pubblici (Comune, ASST, Provincia, Agesp; ALER per ora senza edifici, punto aperto nel
  backlog) con potenza ed energia stimate. Dati in `data/fotovoltaico.json`, scritto da `scripts/build_fotovoltaico.py`
  (fonti, ipotesi e regole nella sua intestazione), schema in `data/schemi/fotovoltaico.schema.json`. Licenze: il file
  è ODbL per le sagome di OpenStreetMap; l'elenco degli immobili del Comune trascritto in
  `data/fotovoltaico/immobili-comune-2025.csv` è CC-BY 4.0 (note legali del sito del Comune, verificate il 03/12/2026).
  Mai «libero»: «impianto presente» solo da OSM o da un certificato CENED, altrimenti «non sappiamo». Niente dati
  Zornade, niente controlli a mano dei tetti. Nomi doppi distinti con l'indirizzo o «edificio 1 di N»; gli abbinamenti
  a una sagoma vicina all'indirizzo sono «abbinamento approssimativo»; la Provincia per le superiori è dedotta dalla
  legge 23/1996; per Agesp OSM dice chi gestisce, non per forza chi possiede. Workflow di aggiornamento: da fare.
- Eventi (issue #12, decisioni dell'utente del 02/12/2026): `eventi.html` è un calendario (`js/calendario.js`, griglia
  del mese sul computer, elenco per giorno sul telefono, filtro «Chi organizza» e mese nell'indirizzo). Dati in
  `data/calendario.json` e `data/calendario.ics`, nel repo perché pubblici, scritti ogni mattina da
  `scripts/raccogli_eventi.py` (solo libreria standard, niente Firestore né Haiku) nel workflow `calendario.yml`, che
  poi fa partire `pubblica.yml`. Fonti: il portale del Comune bustoeventi.it, etichetta «Comune e patrocinati» per
  tutto il portale (le date solo nella pagina di ogni evento, che si apre una volta, con una pausa), e «Associazioni»:
  il Circolo Gagarin (il giorno nel testo senza l'anno) e, dal 04/12/2026 (issue #12, fase 3, richiesta dell'utente:
  «e delle associazioni», il Gagarin era solo la più rapida), l'Associazione Mandolinisti Bustesi (WordPress con
  EventON: elenco dall'API, giorno, ora, luogo e organizzatore dal blocco schema.org Event della pagina; un'altra
  associazione con EventON è una riga in `ASSOCIAZIONI_EVENTON`). Solo siti con un formato leggibile (API, feed, iCal,
  schema.org), robots.txt aperto, mai social, mai siti con login, mai aggirare le pagine anti-bot (il 04/12/2026 il
  Gagarin rispondeva con la pagina di controllo di SiteGround: se una fonte delle associazioni non si legge restano i
  suoi eventi già letti e il workflow scrive un avviso). Fonti scartate il 04/12/2026, con il motivo,
  nell'intestazione di `scripts/raccogli_eventi.py`. Un evento delle associazioni che è anche sul portale (stessi giorni, stessa ora, titoli con
  parole in comune) ha `doppione` = id dell'evento del portale: in «Tutti» e in `calendario.ics` si vede solo quello
  dell'associazione, nei filtri e nei .ics per fonte tutti e due. Filtri «Tema» e «Ingresso» (issue #27,
  pubblicati il 04/12/2026): tema dalle categorie della fonte o, se mancano, da parole del titolo (`temi_da`);
  ingresso dal riquadro «Prezzo» del portale o dal testo, mai «gratuito» per default; si combinano con «Chi
  organizza» e stanno nell'indirizzo, gli .ics seguono solo «Chi organizza». `solo_soci` (serate riservate ai soci
  ARCI del Gagarin) è un campo a parte, non un valore di ingresso: decisione dell'utente del 05/12/2026, una
  categoria «Solo soci» nel filtro Ingresso solo se anche altre associazioni hanno eventi riservati ai soci (al
  05/12/2026 solo il Gagarin, 144 eventi). Titolo e inizio della descrizione (200 caratteri) come li
  scrive la fonte, decisione dell'utente del 02/12/2026 che supera il «mai il titolo» del giorno prima: dalla
  descrizione si tolgono sempre email e numeri di telefono. L'organizzatore solo se è un ente o un'associazione riconoscibile dal nome (tagliato al
  primo « - », dopo ci sono a volte nomi di persone). Il file tiene tutto lo storico, per le statistiche (`--storico`
  rilegge l'archivio); la pagina mostra da 10 giorni fa a 30 giorni avanti e l'indirizzo .ics segue il filtro (un file
  per fonte), decisioni dell'utente del 02/12/2026. Dopo: oratori e privati con un modulo da approvare, mai leggendo i social.
  Non c'entra con `data/eventi.json` (le date sui grafici).
- Manutenzione (decisioni dell'utente del 30/11 e del 01/12/2026): sezione a sé nel menu, schede Mappa
  (`manutenzione.html`, `js/manutenzione.js`: solo i problemi segnalati, con il filtro dei tipi), Lavori e promesse
  (`promesse.html`, `js/promesse.js`: mappa dei lavori fatti e annunciati, poi gli annunci con scadenza) e Segnala.
  Proposte è passata in Popolazione il 05/12/2026 (vedi sopra). Il filtro dei tipi della Mappa è come
  quello di Sicurezza («Tutti» o un tipo solo) e «Progetti e grandi opere» sta solo in Lavori e promesse (01/12/2026). I lavori sono usciti dalla Mappa il 01/12/2026 perché
  aveva troppi filtri. Mappa, navigatore del periodo, tabella e dettaglio dei temi in `js/vista-temi.js`; pezzi comuni in
  `js/manutenzione-comune.js`, icone Lucide in `js/icone-manutenzione.js` (generate da lucide-static 1.70.0, non
  scriverle a mano). Le mappe usano il navigatore e le icone di Sicurezza (`navigatore`, `icona`, `diradaIcone`
  esportati da `js/notizie.js`) e mostrano solo le vie con almeno 2 temi o incidenti nel periodo (`SOGLIA`).
  Sicurezza tiene i reati e i pericoli per le persone, Manutenzione lo stato della città: allagamenti e abbandono di
  rifiuti stanno qui (tipi «acqua» e «rifiuti»), e `build_notizie.in_manutenzione` li toglie dalla mappa di Sicurezza e,
  dal 01/12/2026, anche dagli studi in tutti gli anni. Per la stessa regola gli incidenti stradali sono la scheda
  «Incidenti stradali» di Sicurezza (`incidenti.html`, `js/incidenti.js`, dal 01/12/2026), ma i dati e la pipeline sono
  quelli della Manutenzione. Temi e incidenti coprono gli stessi 24 mesi della mappa di Sicurezza (temi allargati a
  dicembre 2024 il 01/12/2026).
  Dati: `scripts/build_manutenzione.py` (tema = via, tipo, mese) e `scripts/build_incidenti.py` (incidente = giorno e
  via; senza data il giorno dell'articolo; scartati quelli di più di 31 giorni prima). Sul PC
  `bash valutazione/aggiorna_manutenzione.sh` (dopo aver scaricato i testi nuovi) estrae con Haiku temi e incidenti
  (`valutazione/prova_manutenzione.py`, `valutazione/prova_incidenti.py`), fa riscrivere a Haiku i riassunti senza nomi,
  ruoli o partiti con un controllo fisso dopo (`scripts/manutenzione_notizie.py riscrivi`, memoria in
  valutazione/dati/riassunti-manutenzione-memoria.jsonl) e li carica nella collezione Firestore `manutenzione_mesi`, un
  documento per mese, con testata, giorno e link degli articoli ma mai i titoli (`carica`; i link dal 01/12/2026,
  decisione dell'utente, come nella mappa di Sicurezza). `pubblica.yml` li esporta e costruisce `data/manutenzione.json`
  e `data/incidenti.json` (campo `link` per tema e incidente), che non vanno mai nel repo (.gitignore). Schemi in
  `data/schemi/manutenzione.schema.json` e `incidenti.schema.json`. Le pagine dicono «In prova» finché non c'è una
  revisione a mano.
  Revisione degli incidenti (decisione dell'utente del 01/12/2026): pagina a parte, `revisione-incidenti.html`
  (`js/revisione-incidenti.js`, fuori dai menu), con i link agli articoli. Stesso giro di Sicurezza: Giusto, Togli o
  Correggi i numeri (feriti e morti), Invia apre una issue «Revisione incidenti» che `revisione.yml` applica con
  `scripts/applica_revisione_incidenti.py` a `revisione/incidenti.tsv`; build_incidenti.py toglie i `no`, corregge i
  numeri e segna `controllato`. L'id di un incidente è giorno e via. Il riquadro «In prova» di incidenti.html dice
  quanti sono controllati e sparisce quando lo sono tutti.
  Revisione dei temi (issue #14, 04/12/2026): `revisione-manutenzione.html` (`js/revisione-manutenzione.js`, fuori dai
  menu, noindex), con i link agli articoli, il filtro «Quali temi» (problemi, lavori fatti, lavori annunciati) e 50 righe
  alla volta. Giusto, Togli o Correggi (tipo e generi; la via sbagliata è Togli). Invia apre una issue che si chiama
  «Controllo temi di manutenzione» (mai «Revisione notizie» o «Revisione incidenti»), con solo id e codici; `revisione.yml`
  la applica con `scripts/applica_revisione_manutenzione.py` a `revisione/manutenzione.tsv` (id, esito, mese, tipo, via,
  articoli, tipo_giusto, generi_giusti; mai link, titoli o riassunti) e il log stampa solo numeri.
  `build_manutenzione.py` (terzo argomento in pubblica.yml) toglie i `no`, corregge tipo e generi e segna `controllato`.
  Un tema corretto tiene il suo id; se cade su un tema con stessa via, tipo e mese i due si uniscono con l'id di quello
  che c'era. Se arrivano articoli dopo il controllo (colonna articoli) il tema torna da controllare, anche se era tolto.
  I riquadri «In prova» di manutenzione.html e promesse.html dicono quanti temi sono controllati e spariscono quando lo
  sono tutti. La revisione non tocca `build_notizie.e_tema` né gli studi, che leggono l'export, non data/manutenzione.json.
- Proposte per quartiere (issue #34, decisioni dell'utente del 05/12/2026): Haiku propone, l'utente accetta, corregge o
  scarta, online va solo l'accettato. `scripts/proposte.py genera` (workflow `proposte.yml`, la domenica alle 3:53 UTC,
  abbonamento Pro e `CLAUDE_CODE_OAUTH_TOKEN` come analisi.yml) costruisce per ognuna delle 12 zone di
  `data/zone-vie.json` il contesto (fatti, incidenti, problemi e lavori della Manutenzione dai file pubblicati, servizi
  di `data/servizi-pgt.json` se c'è, residenti, eventi del calendario il cui luogo nomina una via, proposte già fatte)
  e chiede a Haiku proposte di 4 tipi (strada, biblioteca, servizi, regole) su 2 scale (progetto di quartiere: almeno 2
  vie e 3 perché con id, testo fino a 600; piccolo) con uno schema JSON, senza strumenti; nel contesto c'è il catalogo
  `data/idee-altrove.json` e Haiku può citare un'idea per id (enum nello schema; un id fuori catalogo scarta la
  proposta). Prima di Haiku un filtro fisso toglie i fatti che non portano mai a una proposta, una costante per motivo
  (`ESCLUSI_CONOSCENTI`: segno gelosia, liti in famiglia o con ex partner dal riassunto; `ESCLUSI_POLITICA`: vandalismo
  sottotipo politica; `ESCLUSI_INDAGINE`: spaccio, truffe, bande, furti o rapine in serie; `ESCLUSI_ALCOL`: aggressione
  con segno alcol se nella stessa via ce n'è meno di 2): non entrano nel contesto né nel perché. I conteggi per motivo
  vanno in candidate.json (`--prova`) o nel documento `proposte_zone/_esclusi`, `esporta` li copia nel file e
  `applica` li scrive nel campo `esclusi` di data/proposte.json (se mancano restano quelli di prima). Le scartate restano
  in Firestore, mai cancellate. Terzo giro (decisioni dell'utente del 05/12/2026): nel contesto c'è il PROFILO DEL
  QUARTIERE (servizi della tavola B2 e incidenti ogni 1000 residenti stimati di data/popolazione.json, con media della
  città e posto tra le 12 zone; vie con più incidenti) e le linee degli autobus di ogni via (`data/linee-bus.json`,
  OpenStreetMap ODbL, scritto una volta da `scripts/linee_bus.py` con una richiesta a Overpass; niente richieste dal
  sito; fermatareale.it NON si usa, i dati arriveranno dall'autore). Haiku deve partire da cosa manca alla zona.
  Controlli in più: un progetto unisce almeno 2 generi di `GENERI_INTERVENTO` (campo `interventi`), se no diventa
  piccolo; `SUL_COMUNE` scarta le proposte che dicono cosa il Comune ha o non ha; una riga del perché si toglie se il
  suo dato non sta in una via della proposta o se nomina un altro luogo (`luoghi_fuori`); ogni `effetti` (fonte
  osm-bus, pgt o articoli) deve citare in `rif` un dato vero (linea in una via della proposta, servizio B2, id), se no
  si toglie; in revisione si possono togliere (colonna `effetti_tolti`). I vincoli della tavola A13 non ci sono ancora.
  Quarto passaggio (05/12/2026): le righe del perché con gli stessi articoli (anche tra Sicurezza e Manutenzione)
  diventano una (`unisci_doppioni`); campo `misura` calcolato dal codice (fatti, problemi segnalati e incidenti nelle
  vie della proposta, ultimo anno e da `dal`, l'inizio dei dati per via), mai una stima dei fatti evitati; il costo
  sulla pagina si legge in euro (fino a 5.000 €, da 5.000 a 50.000 €, oltre 50.000 €, IVA esclusa in «Da sapere»).
  Giri di prova del 09/12/2026 (solo `--prova`): `--biblioteca` chiede solo proposte Biblioteca delle cose dagli eventi
  della zona (ultimi 2 anni, con l'organizzatore se associazione, parrocchia o ente; almeno 2 eventi nel perché; un
  gruppo nominato deve organizzare un evento elencato); `--modello sonnet` con `--ignora-pubblicate` per confrontare
  Sonnet e Haiku sullo stesso contesto. proposte.yml resta con Haiku. Le proposte Biblioteca non hanno `misura`.
  Biblioteca delle cose: solo oggetti che una persona porta a mano; gazebo, sedie, tavoli, panche, palchi, tende e
  tensostrutture fanno scartare la proposta (`INGOMBRANTI`). `--profilo` chiede almeno una proposta dalla voce più
  debole del profilo (`VOCI_PROFILO`, la più sotto la media in aree ogni 1000 residenti); nel perché una riga di genere
  `profilo` (id = tipo di servizio B2), con il testo scritto dal codice e la fonte. Il filtro sui partiti
  (manutenzione_notizie.VIE) non scatta su «via Fratelli d'Italia», «via Lega Lombarda» e «piazzetta don Pio Chieppi»
  (provato su tutte le vie di data/zone-vie.json l'11/12/2026).
  Una
  zona con i dati uguali alla volta prima si salta (impronta in `proposte_zone`). Controlli fissi dopo Haiku: id del
  perché solo se esistono nel contesto con il loro genere (almeno uno vero, se no si scarta), vie solo della zona, niente
  ruoli, partiti, età (`manutenzione_notizie.problema`) o parole d'accusa (`ACCUSE`), niente doppioni dei titoli già
  proposti. Costo: Haiku sceglie solo voci di `VOCI` (14 voci del prezzario regionale delle opere pubbliche della
  Regione Lombardia 2026, LOM261, con codice e prezzo) e quantità, mai euro; la fascia la calcola il codice (basso fino
  a 5.000 euro, medio fino a 50.000, alto oltre, IVA esclusa: confermate dall'utente il 05/12/2026); per la Biblioteca delle cose niente
  costo. Le proposte non accettate stanno SOLO nella collezione Firestore chiusa `proposte_candidate`: mai nel repo, nei
  log (lo script stampa solo numeri e nomi delle zone; gli errori di Haiku non si stampano su Actions) o negli artefatti.
  Revisione sul PC: `proposte.py esporta valutazione/dati/proposte-candidate.json` (gcloud), poi
  `revisione-proposte.html` (fuori dai menu, noindex) apre quel file dal computer, senza mandarlo da nessuna parte, e
  mostra il perché con i link agli articoli dai file pubblicati; Accetta, Correggi o Scarta; «Scarica le decisioni» dà
  un .tsv; `proposte.py applica <esportato> <decisioni>` aggiorna `revisione/proposte.tsv` (id, esito ok/no/corretta,
  deciso, e i soli campi corretti: tipo, titolo, testo, vie, costo, perche_tolti, scala, idea con «-» per toglierla)
  e riscrive `data/proposte.json` (nel
  repo, solo accettate, schema `data/schemi/proposte.schema.json`), poi commit. `.gitignore` esclude
  `proposte-candidate*.json` e `decisioni-proposte*.tsv`. Prova senza Firestore: `genera <dati> --prova <cartella>
  --zone "A,B" --max-chiamate N` (contesti e risposte in file); `--solo-contesto` non chiama Haiku.
- Sicurezza: `index.html` (panoramica), `segnala.html`, `a-chi-rivolgersi.html` (prima `prossimi-passi.html`, che ora rimanda lì), `privacy.html`;
  codice in `js/sicurezza.js`, `js/segnala.js`, `js/mappa.js`, elenchi in `js/sicurezza-config.js`.
  La panoramica mostra solo le notizie, senza il selettore della fonte (`SEGNALAZIONI_ATTIVE = false` in `js/sicurezza.js`).
- Segnala (decisione dell'utente del 29/11/2026, al posto del modulo anonimo su Firestore con reCAPTCHA, il cui codice è
  nella storia di git): `js/segnala.js` compone nel browser un'email per le redazioni e la apre con `mailto:` (qualsiasi
  app di posta), Gmail o Outlook.com, più pulsanti Copia per chi usa la posta dal browser (Libero, Virgilio). Niente
  arriva al sito e niente si salva. Indirizzi pubblicati dalle testate per i lettori, verificati il 29/11/2026:
  redazione@ilbustese.it e redazione@varesenews.it (negli articoli), redazione@malpensa24.it (pagina Contatti),
  lettere@prealpina.it (rubrica delle lettere: il sito della Prealpina non si lascia leggere in automatico, un indirizzo di
  cronaca va cercato a mano). Dal 03/12/2026 (decisione dell'utente) il modulo è anche in Manutenzione
  (`segnala-manutenzione.html`, con i tipi di `js/manutenzione-tipi.js` tranne i progetti, senza ora e forze dell'ordine):
  il markup comune è `src/components/ModuloSegnala.astro`. In fondo alla pagina di Manutenzione il diario della
  segnalazione dell'utente al modulo «Segnala disservizio» del Comune (11/11/2026 inviata, 12/11 presa in carico, poi
  nessuna risposta): solo fatti datati, da aggiornare se arriva risposta.
  Le 4 segnalazioni già in Firestore restano fino ai 12 mesi; `sicurezza.yml` continua a contarle e cancellarle.
- Accessibilità (richiesta dell'utente del 29/11/2026): `js/preferenze.js`, script classico nel `<head>` di ogni pagina,
  aggiunge nell'intestazione i pulsanti A− A A+ (100/115/130/150% sulla radice: il CSS usa rem ed em) e le scorciatoie di
  un tasto (? elenco, c contenuto, / ricerca, m mappa, + e −), spegnibili dall'elenco (WCAG 2.1.4). Scelte in
  localStorage. Niente barre «tuttofare» né modalità daltonici: i colori si verificano con il validatore di dataviz.
- `studio-argomenti.html` (richiesta dell'utente del 03/12/2026, «Di cosa scrivono i giornali su Busto: sicurezza o
  manutenzione?»): conta gli articoli, non fatti e temi, che non si confrontano. Un articolo conta per la Sicurezza se
  ha almeno un fatto in data/notizie.json, per la Manutenzione se ha almeno un tema in data/manutenzione.json (o solo un
  problema segnalato, a scelta); tutti e due i file si creano alla pubblicazione, il conto si fa nel browser
  (`js/studio-argomenti.js`), sui soli mesi interi coperti da entrambi. Solo 24 mesi: per gli anni prima servirebbe
  la Manutenzione dell'archivio.
- Statistiche e studi (richieste dell'utente del 28/11/2026): `studio-tendenza.html` (fatti per mese o anno, retta dei
  minimi quadrati sui soli periodi interi, R² e valore p; `js/studio-tendenza.js`), `studio-testate.html` (fatti per
  testata, filtri tipo e anno; `js/studio-testate.js`), `studio-telecamere.html` (ancora solo l'avviso). Codice in
  comune in `js/studi.js`. Nella tendenza partono spenti insicurezza e altro (decisione dell'utente) e
  ilBustese, finché il suo recupero non è finito: contarlo solo negli ultimi mesi farebbe salire la linea per finta.
  Togliere lo spegnimento di ilBustese (`TESTATE_SPENTE`) e le frasi «in recupero» delle pagine quando è completo.
  Il 03/12/2026 finito il recupero dei 24 mesi (8825 articoli, 195 con fatti caricati in `notizie_episodi`): sulla
  mappa c'è da dicembre 2024, negli studi dal 2025 (dicembre 2024 è un mese tenuto dal file di prima). L'11/12/2026
  aggiunto il suo 2024 (4472 articoli, 83 episodi, 18 fatti; da gennaio a ottobre mesi interi). Mancano il suo 2023 (in
  corso, `valutazione/riprendi_ilbustese_anno.sh 2023`, poi il 2022) e novembre-dicembre 2024: i testi di ilBustese dal
  27/11 al 03/12/2024 non ci sono in nessun file (storico2024 finisce il 26/11, storico2026 comincia il 04/12) e la
  finestra di Firestore comincia 24 mesi prima di oggi (si sposta ogni giorno). Per chiudere il buco (16/12/2026):
  `riprendi-ilbustese.ps1 2024 -Aspetta` (storico_anno.py 2024 legge solo i giorni mancanti, dal 27/11; quelli dal 04/12
  sono già in articoli-2026-ilbustese.jsonl e si saltano), poi, a analisi finita: e2024 con `episodi_anteprima.py ...
  storico2024`, più le righe di `episodi_anteprima.py ... storico2026` uscite prima del primo giorno dell'export di
  Firestore (dopo, sono già nell'export: contarle due volte no), nello stesso file; sottotipi_storico su quel file;
  build_studi con `--aggiungi e2024:2024-01-01:<giorno prima della finestra>` più e2021, e2022 ed e2023 (2023-01-02),
  così novembre e dicembre 2024 diventano interi con tutte le testate.
- `feed.xml` (feed RSS, richiesta dell'utente del 29/11/2026): lo scrive `scripts/build_feed.py` dentro `pubblica.yml`
  da data/notizie.json, mai nel repo. Ultimi 30 fatti già controllati in revisione (una voce arrivata in un lettore non
  si ritira), link alla vista Notizie e mai agli articoli. Link in index.html (testo e `<link rel="alternate">`) e privacy.
  «Rimani aggiornato» col simbolo RSS nel footer di ogni pagina porta a `aggiornamenti.html` (tre passi per non tecnici,
  pulsante Copia in `js/aggiornamenti.js`). Il link sta nel piede comune (`src/components/Piede.astro`).
  Le voci del feed sono ordinate e datate per approvazione (cronologia git di revisione/notizie.tsv, per questo
  `fetch-depth: 0` in pubblica.yml; decisione dell'utente del 29/11/2026, per RSS by email). Ogni voce del feed porta a `ultimi-fatti.html#fatto-ID`, linguetta di Sicurezza dopo Panoramica (`js/ultimi-fatti.js`: gli stessi 30 fatti, letti da
  data/notizie.json e revisione/notizie.tsv, con i link agli articoli come nella mappa). Sul telefono il footer dice
  «Aggiornami» e «Progetto». `altro.html` (voce «Altro» del footer): servizi della città fuori dall'Osservatorio,
  per ora la Biblioteca delle cose (decisione dell'utente del 29/11/2026).
  Avvisi per email o Telegram no (decisione dell'utente del 29/11/2026): si consigliano app gratuite di terzi
  («Aggregator News - RSS Reader» su Android, Feedly, Inoreader).
- `studio-quartieri.html` (issue #21, 04/12/2026): fatti di Sicurezza e incidenti stradali ogni 1.000 residenti nei 9
  quartieri del PGT (non nelle 12 zone della Popolazione, che resta com'è; il Redentore sta dentro Beata Giuliana e la
  pagina lo dice). Conti nel browser (`js/studio-quartieri.js`) da data/notizie.json e data/incidenti.json; regole in
  `js/tassi-quartieri.js`: una via conta per il quartiere con la parte più lunga del tracciato, un luogo per il suo
  punto, un incidente con l'incrocio per il punto d'incontro delle due vie (entro 40 m). Intervallo esatto di Poisson
  al 95%, nessun tasso sotto 4 fatti (era 10, l'utente l'ha abbassata il 05/12/2026); «sopra/sotto la media» solo se tutto l'intervallo sta da quella parte.
  Residenti in `data/quartieri-residenti.json` (ISTAT 2023 per sezione di censimento, CC BY 4.0), scritto a mano da
  `scripts/residenti_quartieri.py`: rilanciarlo se cambiano i confini del PGT.
- `data/studi.json` (pubblico, nel repo; schema in `data/schemi/studi.schema.json`): solo conteggi per mese, tipo,
  sottotipo e insieme di testate, mai link, vie, giorni o id. Lo scrive `scripts/build_studi.py` dentro `pubblica.yml`,
  a ogni pubblicazione, solo nel sito pubblicato: rifà i mesi coperti per intero dall'export di Firestore e tiene gli
  altri dal file del repo. Il file del repo va quindi rifatto sul PC ogni tanto (i mesi escono dalla finestra di 24
  mesi) e quando arriva il 2024: `python -I valutazione/episodi_anteprima.py valutazione/dati <tmp>/e2024.jsonl
  storico2024`, poi `python -I valutazione/sottotipi_storico.py <tmp>/e2024.jsonl valutazione/dati
  valutazione/dati/sottotipi-storico-memoria.jsonl` (sottotipo dei vandalismi con Haiku: senza, l'abbandono di rifiuti
  non si toglie dagli studi), poi `python -I scripts/build_studi.py <export> <notizie.json pubblicato> revisione/notizie.tsv
  data/studi.json --aggiungi <tmp>/e2024.jsonl:2024-01-01:2024-11-27`, solo quando l'analisi del 2024 è finita
  (con dati a metà un mese sembrerebbe intero e non lo è). Il file `<tmp>` ha i link: mai nel repo.
  Fatto il 28/11/2026 per Malpensa24, Prealpina e VareseNews (5246 articoli, 86 fatti da gennaio a novembre 2024);
  ilBustese 2024 aggiunto l'11/12/2026 con `--aggiungi <tmp>/e2024.jsonl:2024-01-01:2024-11-26` (l'ultimo giorno
  scaricato è il 26/11), insieme a e2022 ed e2023 delle sole tre testate (`storico2022-altre`, `storico2023-altre`
  come terzo argomento di episodi_anteprima: il file di ilBustese 2023 si stava ancora scrivendo).
  Il 30/11/2026 aggiunto il 2023 delle stesse tre testate (`storico2023`, 5824 articoli, 103 fatti) con
  `--aggiungi <tmp>/e2023.jsonl:2023-01-02:2023-12-31`: Prealpina e VareseNews non arrivano al 1° gennaio, quindi
  gennaio 2023 non è intero. Ogni --aggiungi deve usare i giorni davvero coperti da tutte le testate.
  Il 01/12/2026 rifatti 2023 e 2024 con i sottotipi dei vandalismi (49 fatti, 15 abbandoni di rifiuti) per togliere
  allagamenti e rifiuti da tutti gli anni.
  Il 05/12/2026 aggiunto il 2022 delle stesse tre testate (`storico2022`, 5561 articoli, 81 fatti, coperto dal 1° gennaio
  al 31 dicembre) con `--aggiungi <tmp>/e2022.jsonl:2022-01-01:2022-12-31 --aggiungi <tmp>/e2023.jsonl:2023-01-02:2023-12-31`.
  Il 2023 va ripassato insieme: gennaio 2023 non è un mese intero, quindi build_studi non lo tiene dal file di prima
  e senza e2023 sparisce. Regola: a ogni --aggiungi ripassare anche gli anni che hanno un mese a metà.
  Il 13/12/2026 aggiunto il 2021 delle stesse tre testate (`storico2021`, 5886 articoli, 110 fatti, dal 1° gennaio al
  31 dicembre) con `--aggiungi` di e2021 (2021-01-01:2021-12-31), e2022, e2023 (2023-01-02) e e2024 (2024-01-01:2024-11-26)
  ripassati; `episodi_anteprima.py` ha le coppie storico2021 (altre e ilbustese). Nota Covid nelle pagine delle tendenze e
  delle testate (decisione dell'utente: conta solo prima della vaccinazione di massa dei non fragili, primavera 2021).
  ilBustese 2021-2023 ancora in recupero (`valutazione/riprendi_ilbustese_anno.sh`, lanciabile da
  `I:\Users\Gabriele\riprendi-ilbustese.ps1 [anno]`).
  I fatti aggiunti così non hanno segni, revisione e doppioni: `segni_da` in data/studi.json dice da quando
  ci sono i segni, e la tendenza con un segno scelto lascia fuori i mesi prima.
- Eventi sui grafici del tempo: `data/eventi.json` (gruppo `storia` = giunte, `interventi` = bandi, centrale operativa
  e altri; data vuota = non mostrato), disegnati da `js/eventi.js` sotto la mappa e nella tendenza. Date scelte
  dall'utente il 28/11/2026: centrale operativa 30/09/2024 (presentata il 5/5/2025), giunta Antonelli 2 dal 5/10/2021,
  bando agenti con scadenza 20/09/2026 (1 posto, verificato su inPA). La giunta del 2027 aspetta la data della proclamazione.
  `link`: una pagina del sito o una fonte ufficiale (solo inPA e sito del Comune, LINK_ESTERNO in js/eventi.js), per
  conferma (richiesta dell'utente); le fonti esterne si aprono in un'altra scheda.
- Le vecchie segnalazioni stanno su Firestore (progetto `osservatorio-civico-busto`, collezione `segnalazioni`).
  Dal 29/11/2026 `firestore.rules` nega tutto al sito, anche la creazione (richiesta dell'utente; pubblicate con
  `firebase deploy --only firestore:rules`): le leggono e cancellano solo gli script con l'account di servizio.
- Gli elenchi (categorie, fasce, fattori, denuncia) restano in `js/sicurezza-config.js` e `scripts/build_sicurezza.py`
  per contare le segnalazioni già salvate. Se ne cambi uno, cambia anche l'altro.
- `scripts/build_sicurezza.py` (workflow `sicurezza.yml`, ogni notte) calcola `data/sicurezza.json`:
  ultimi 90 giorni, soglia 3, soppressione dei numeri ricavabili per sottrazione, cancellazione dopo 12 mesi.
- Mappa: griglia di quadrati di circa 250 m (`rRRcCC`), disegnata da `data/mappa.json`
  (`scripts/build_mappa.py`, dati OpenStreetMap), Leaflet in `vendor/leaflet`, nessun server di mappe esterno.
- Notizie: `scripts/raccogli_notizie.py` (workflow `notizie.yml`, ogni giorno alle 4:41 UTC) scrive
  nella collezione Firestore `notizie_articoli`, chiusa al sito: solo testata, link e date. Mai nel repo, che è
  pubblico: i link contengono i titoli, con nomi di persone. Ogni elenco letto deve coprire più di un giorno.

- Eventi, «Ogni settimana» (decisione dell'utente del 03/12/2026, sopra il calendario): appuntamenti fissi in
  `data/settimanali.json`, scritti a mano (per ora Alcolisti Anonimi di Busto e lo sportello della Comunità Marco
  Riva), messi nella pagina durante la build. `settimanali.yml` il 1° del mese lancia
  `scripts/controlla_settimanali.py`: rilegge ogni fonte e cerca le frasi di `controllo.cerca`; se ci sono aggiorna
  `controllato`, se no apre la issue «Appuntamenti fissi da ricontrollare». Mai email o telefoni nel file. Non stanno
  nei file .ics.
- Popolazione: `popolazione.html`, `js/popolazione.js`, dati in `data/popolazione.json` da `scripts/build_popolazione.py`
  (elettori per sezione dai file XML dell'Ufficio elettorale, residenti dal servizio del bilancio mensile ISTAT, tutto
  scaricato a ogni esecuzione). Dati pubblici e aggregati: stanno nel repo, non su Firestore, così git ne tiene la storia.
  Dal 03/12/2026 (richiesta dell'utente) anche le famiglie al 31 dicembre dal bilancio annuale ISTAT (tavola P02,
  categoria P23): arrivano un anno dopo i residenti. Il Fotovoltaico le legge per dire che quota delle famiglie
  di Busto consuma quanto i tetti producono.
  Metodo dal foglio dell'utente (novembre 2026). Dal 01/12/2026 (issue #23, decisioni dell'utente) i quartieri sono 12:
  gli 11 di una mappa che circola in città più il Redentore, che il Comune (incontri del PUMS 2023), Agesp e
  OpenStreetMap trattano come quartiere a sé; prima erano 8 gruppi. Ogni scuola ha in `PLESSI` criterio e fonte; le due
  attribuzioni "secondo la traccia" del foglio sono superate. Scuole a cavallo: Marco Polo al Redentore, Pontida a San
  Michele, Candiani e De Amicis al Centro per indirizzo. Lo stradario elettorale (vie per sezione) non è pubblico: si
  può chiedere all'Ufficio elettorale con un accesso civico; servirebbe a dividere le sezioni a cavallo. Confini dei quartieri: dal 03/12/2026 vengono dal PGT vigente (tavola B2 del Piano dei servizi, 9 quartieri,
  `scripts/confini_quartieri.py`); non cercarli altrove. Le zone OMI dell'Agenzia
  delle Entrate sono fasce di mercato (centro, semicentro, periferia), non quartieri; quelle di immobiliare.it sono di un
  portale commerciale e non si riusano.

## Regole fisse
- Mai salvare in locale, mostrare in chat o committare segreti: chiave segreta di reCAPTCHA, account di servizio,
  chiavi API. I secret di GitHub li crea l'utente.
- Se un'azione viene bloccata (deploy Firebase, chiavi, permessi IAM, repo pubblici), non aggirarla:
  dai all'utente il comando da lanciare.
- Non pubblicare contatti, numeri o dettagli che non hai trovato in una fonte ufficiale. Se non sono verificati, scrivilo.
- I segnaposto dell'informativa (titolare, contatti, base giuridica) restano com'erano: li decide il gruppo.
- Le operazioni sui dati veri (cancellare segnalazioni, ripubblicare i conteggi) sono in `GESTIONE-SICUREZZA.md`,
  solo in locale. Prima di cancellare, elenca e mostra i documenti; dopo, verifica che non esistano più
  (una DELETE su un id inesistente risponde comunque 200).
- Niente spese (Strix, crediti, API a pagamento) senza il sì esplicito dell'utente.

## Testi e interfaccia
- Testi del sito: usa la skill antislop-copywriting. Niente formule, passivi senza soggetto, trattini lunghi,
  né dettagli senza fonte.
- Interfaccia e mappe: usa ux-heuristics; per colori e grafici dataviz, con `validate_palette.js`.
- Controlla il risultato con screenshot a 1280 px e 390 px prima di dire che è fatto.
- Se cambiano i campi di uno script `build_*`, aggiorna lo schema in `data/schemi/` e il dizionario in `dati-aperti.html`.
- Dati del sito: licenza CC BY 4.0 (`data/mappa.json` resta ODbL, da OpenStreetMap). Il codice è MIT.
- Contatti: niente email sul sito (spam). Le segnalazioni passano dalle issue di GitHub.

## Verifiche
- Regole Firestore: `firebase emulators:exec --only firestore --project demo-osservatorio "node tests/regole/regole.test.mjs firestore.rules"`
  (Java in `D:\Users\Gabriele\tools\jdk-21.0.12.1+1-jre\bin`; dipendenze con `npm install` in `tests/regole`).
  Aggiungi una prova per ogni regola nuova.
- Python: `uv run --no-project --python 3.12 python -I ...`, con `--with pacchetto` se serve.
- I file del repo hanno fine riga CRLF: quando li modifichi con uno script, conservali.

## GitHub
- Le Actions committano su main ogni notte: fai `git pull --rebase` prima di ogni push.
- Se la pubblicazione fallisce con "in progress deployment", aspetta che si sblocchi prima di rilanciare.
  A novembre 2026 GitHub registrava run e deploy un'ora avanti, e il blocco è durato un'ora.

## Lavoro delegato
- Il lavoro meccanico e ripetitivo va al sottoagente `osservatorio-helper` (Haiku): scaricare e contare i feed,
  lanciare script e prove, controllare le Actions, fare screenshot, elencare le segnalazioni in sola lettura.
- Nella sessione principale restano: progetto del codice, testi del sito, decisioni su privacy e dati,
  cancellazioni, cosa conta come segnalazione, revisione di quello che riporta il sottoagente.
- Il passaggio di consegne deve bastare da solo: comandi, percorsi, cosa non toccare, formato del rapporto.
  Per compiti brevi non serve: ogni sottoagente parte da zero.

## Segnalazioni dalle notizie (in costruzione)
Decisioni prese con l'utente a novembre 2026:
- Fonti: ilBustese, Malpensa24, Prealpina, VareseNews. Raccolta e analisi una volta al giorno.
- Analisi in due passi: filtro delle vie (`scripts/vie_busto.py`: l'articolo nomina Busto o un quartiere e almeno
  una via o un luogo dello stradario di `data/mappa.json`), poi estrazione col modello dal testo completo nello
  schema delle segnalazioni (categoria, data dell'episodio, fascia, via o luogo, fattori, seguito di un fatto già
  noto). La via può essere solo una di quelle trovate dal filtro; da lì i quadrati, senza geocoder esterni.
  Un episodio senza via o luogo sulla mappa si scarta (i quartieri sono troppo generici). Se un luogo noto si perde
  al filtro, si aggiungono i suoi sinonimi in `vie_busto.py` (es. "pronto soccorso di Busto" per l'ospedale), non un
  modello in più: la comprensione del testo la fa già il passo col modello.
- Solo episodi nel comune di Busto (la sezione di Prealpina comprende la Valle Olona), in spazi pubblici o aperti
  al pubblico, compresi i bar. Contano anche i furti in casa; il resto di quello che succede in casa no.
- Conciliazione tra fonti: stesso episodio se vicino per giorno, quadrato e tipo; si uniscono i campi e i link.
  Prima si tolgono le copie dello stesso articolo con link diversi. Nello stesso articolo, stesso tipo e stessa via a
  un giorno di distanza sono un episodio solo. Se una via ha 6 o più quadrati, due vie diverse si uniscono solo nello stesso giorno.
- Categorie: escluse truffe, violenza domestica, incidenti stradali, allarmi bomba via mail, inseguimenti senza un altro reato, crolli, suicidi, restauri e fatti dentro il carcere. Solo per le notizie:
  spaccio; insicurezza per le lamentele ricorrenti su una via senza un fatto datato. Furti ripetuti nello stesso
  posto senza date sono un episodio solo. Un processo per un fatto vecchio è un seguito. Dalla verifica dei fatti
  del 25/11/2026: esclusi ricordi di anni prima, danni lasciati da mercati ed eventi, volantini e proteste politiche,
  auto in fiamme senza dolo, elenchi di luoghi letti in consiglio; i fatti sul treno contano solo se avvenuti in
  stazione o col treno fermo a Busto (decisione dell'utente); commenti e reazioni a un fatto già raccontato sono seguiti.
  I rifiuti abbandonati restano in "Vandalismo o degrado" (decisione dell'utente del 25/11/2026), con il sottotipo
  "rifiuti". Categoria "Allagamento" solo per le notizie (sottopassi, strade o piazze allagate con pericolo o disagi);
  gli altri danni del maltempo, le buche e i guasti no. Dal 30/11/2026 (decisione dell'utente) allagamenti e
  abbandono di rifiuti non vanno sulla mappa di Sicurezza ma nella sezione Manutenzione (`build_notizie.in_manutenzione`):
  il modello continua a riconoscerli proprio per toglierli. Dal 03/12/2026 (decisione dell'utente) anche gli
  incidenti stradali che Haiku legge come «altro» vanno solo nella Manutenzione: `build_notizie.e_incidente` toglie un
  fatto «altro» se ogni suo articolo racconta anche un incidente nella stessa via o incrocio, a un giorno al massimo
  (export degli incidenti, passato a build_notizie.py e a build_studi.py `--incidenti` in pubblica.yml). Dal 04/12/2026
  (decisione dell'utente) `build_notizie.e_tema` toglie anche i fatti «altro» o «insicurezza» i cui articoli sono tutti
  temi della Manutenzione nella stessa via (edifici abbandonati; per «altro» anche segnaletica e traffico, come le auto
  contromano): export della manutenzione, passato a build_notizie.py e a build_studi.py `--manutenzione`. Il prompt di
  estrazione esclude già guida pericolosa senza incidente, edifici abbandonati senza un reato preciso e persone agitate
  accompagnate al pronto soccorso. Nel dettaglio di una via e sulle icone
  compaiono tutti i tipi, anche con un fatto solo (stessa data).
- Mappa: con le segnalazioni attive, selettore "Fonte" con due viste, una alla volta e mai sovrapposte: Segnalazioni
  con i quadrati, Notizie (`js/notizie.js`, `?vista=notizie`) con vie evidenziate e un punto per parchi e stazioni.
  Adesso c'è solo la vista Notizie. I conteggi delle due fonti non si sommano mai.
- Sottotipi (decisione dell'utente del 28/11/2026): un campo `sottotipo` accanto al tipo, mai tipi nuovi (cambierebbero
  gli id dei fatti). `furto` → `casa` (case, appartamenti, box, cantine e parti comuni dei condomini) e `negozio` (negozi,
  supermercati, centri commerciali, bar, ristoranti, farmacie, edicole, tabaccherie; aggiunto il 28/11/2026) e `pubblico`
  (scuole, asili, municipio, uffici pubblici, cimiteri, ospedali, biblioteche, musei, impianti sportivi del Comune; non
  chiese e stazioni; aggiunto il 28/11/2026); `vandalismo` → `rifiuti` (abbandono di rifiuti) e `politica` (scritte o
  simboli politici, insulti a politici, manifesti strappati, sedi di partiti e sindacati; aggiunto il 28/11/2026). Sulla
  mappa sono un secondo filtro che compare scegliendo Furto o Vandalismo.
  Elenchi in `build_notizie.SOTTOTIPI` e `js/notizie.js` (SOTTOTIPI), da tenere uguali.
  «Cosa vuol dire ogni tipo?» (`SPIEGAZIONI` in `js/notizie.js`, sotto il filtro della mappa, nella revisione e negli
  studi): parole semplici, per chi ha la quinta elementare (richiesta dell'utente). Devono dire la stessa cosa delle
  regole in `valutazione/prompt_estrazione.md`: se cambia una, cambia l'altra.
  Un sottotipo nuovo per un tipo: togliere da Firestore (`sottotipi`) e dalla memoria di riassunti_notizie.py solo le
  risposte `nessuno` di quel tipo, rifarle con Haiku, poi nel tsv svuotare `sottotipo_giusto = nessuno` solo dove Haiku
  ora dà il sottotipo nuovo: tornano da controllare solo quelli. Fatto così per `negozio` (54 domande, 25 negozi, 8
  righe del tsv riaperte) e per `pubblico` e `politica` (73 domande; le 8 righe del tsv con il sottotipo nuovo, tutte giuste
  a una lettura del riassunto, scritte direttamente in `sottotipo_giusto` invece di riaprirle).
- Segni (decisione dell'utente del 28/11/2026): `alcol` (qualcuno coinvolto aveva bevuto o il fatto è nato dal bere; non
  quando l'alcol è la merce rubata) e `gelosia` (il fatto è nato da gelosia o da una persona contesa), su tutti i fatti
  di qualsiasi tipo, anche più d'uno. Li dà Haiku in riassunti_notizie.py (campo `segni` di Firestore, una lista per
  chiave, anche vuota); sono un'informazione in più e non passano dalla revisione a mano (richiesta dell'utente).
  Sulla mappa: caselle «Solo i fatti con» sotto il filtro dei tipi e una riga nel dettaglio della via; negli studi
  le righe di data/studi.json hanno `segni`. Elenchi in `build_notizie.SEGNI` e `js/notizie.js` (SEGNI), da tenere uguali.
- Doppioni: lo stesso fatto raccontato in giorni diversi, con la via scritta in due modi o letto come due tipi da uno
  stesso articolo sfugge alla conciliazione. `scripts/doppioni_notizie.py` gira ogni giorno in `analisi.yml`, dopo i
  riassunti (dal 03/12/2026: niente più giri a mano), e salva `revisione/doppioni.tsv` nel repo. Cerca le coppie a non
  più di 21 giorni con la stessa via o quasi, un articolo in comune (solo se i tipi sono diversi) o riassunti simili, e
  quelle dello stesso tipo a non più di 3 giorni anche in vie diverse (ilBustese dà spesso un'altra via); guarda
  riassunto e nota «Dubbio», e Haiku decide. Le risposte vanno in `revisione/doppioni.tsv` (tenuto, doppione,
  esito si/no, tipo), anche le `no`, così una coppia non si richiede; build_notizie.py e build_studi.py uniscono le
  `si` prima della revisione (`unisci_doppioni`): resta l'id del fatto già controllato a mano o del più vecchio. Per
  disfare un'unione basta cambiare l'esito in `no`.
- Quartieri: `scripts/build_quartieri.py` scrive in `data/quartieri.json` i nomi da OpenStreetMap (solo punti);
  `scripts/confini_quartieri.py` aggiunge i confini dei 9 quartieri del PGT (tavola B2, adattata al confine OSM, si ferma
  se la sovrapposizione scende sotto il 98%). Decisione dell'utente del 04/12/2026: la mappa disegna i confini del PGT
  (tratteggio, senza riempimento) e i 9 nomi; le località OSM fuori dal PGT (Frati, San Giuseppe, Redentore) solo da
  vicino e in corsivo. Icone dei tipi: Lucide (ISC), nel filtro, nelle tabelle e
  sulla mappa (una per tipo, affiancate sulla stessa via; quelle che si accavallano si nascondono, prima le vie con più fatti).
- Zone delle vie e servizi del PGT (issue #34, Proposte per quartiere, 05/12/2026): `scripts/zone_vie.py` scrive
  `data/zone-vie.json` (zona di ogni via e luogo di data/mappa.json fra le 12 della Popolazione, nomi con l'apostrofo
  tipografico). Regola dei 9 quartieri PGT identica a js/tassi-quartieri.js (verificato: 1.040 su 1.040 uguali); San
  Giovanni si divide in Centro/Frati/San Giuseppe e Beata Giuliana in Beata Giuliana/Redentore col punto OSM più vicino
  (Centro = punto «San Giovanni», come ALIAS_ZONE in js/mappa.js). Queste vie stanno in `da_controllare` finché l'utente
  non le controlla in `revisione/zone-vie.tsv` (cambia `zona`, oppure `si` in `controllata`; la riga controllata vince
  e lo script la conserva); `revisione/zone-vie.svg` è la mappa di controllo. Rilanciare dopo ogni cambio di mappa,
  confini o tsv, poi `scripts/servizi_pgt.py <B2.pdf>`, che scrive `data/servizi-pgt.json` dalle etichette della tavola
  B2 (tipo e quartiere dal codice, 8Ib3; via = la più vicina, non l'indirizzo; nome solo per parchi, stazioni e
  ospedale di mappa.json). La tavola è del 2018 con servizi censiti nel 2012. Licenza dei due file: ODbL (nomi OSM).
  Il server Nextcloud del PGT ha robots.txt `Disallow: /`: servizi_pgt.py non scarica, il PDF si prende a mano dalla
  pagina del PGT; anche `confini_quartieri.py` accetta il PDF locale come terzo argomento. Nomi e indirizzi dei servizi
  sono nelle schede B1 (86 MB), vincoli nella tavola A13 del Documento di piano: non letti.
- Dati della vista: `scripts/conciliazione.py` unisce gli episodi, `scripts/build_notizie.py` scrive i fatti
  (via, giorno, tipo, link) degli ultimi 24 mesi, quanti ne tiene la raccolta (CONSERVAZIONE_GIORNI in raccogli_notizie.py). Il navigatore del periodo sotto la
  mappa (1 mese, 3 mesi, 6 mesi, Tutto, o maniglie trascinabili) conta le vie nel browser. Che i singoli fatti
  siano leggibili nel file, sotto la soglia, va bene (decisione dell'utente del 25/11/2026). `data/notizie.json` non va mai nel
  repo: si genera durante la pubblicazione del sito (decisione del 24/11/2026), così i link spariscono davvero
  quando scadono. Pubblicazione: `.github/workflows/pubblica.yml` (GitHub Pages da Actions, non più dal ramo) legge gli
  episodi dalla collezione Firestore `notizie_episodi` (solo gli articoli con almeno un episodio, circa 500 letture) e
  costruisce il file. Gli episodi li carica dal PC `scripts/episodi_notizie.py carica`, perché l'analisi gira sul PC.
  Dal 02/12/2026 (issue #13, decisioni dell'utente) gli articoli nuovi li analizza `.github/workflows/analisi.yml`,
  ogni giorno alle 5:23 UTC, fra la raccolta e la pubblicazione: `scripts/analisi_giornaliera.py` sceglie gli
  articoli usciti e raccolti negli ultimi giorni con una lettura ancora da fare (memoria nella collezione chiusa
  `notizie_analizzate`: giorno della raccolta e letture fatte, `sicurezza` e `manutenzione`, 30 giorni) e ne scarica
  i testi una volta nella cartella temporanea del runner, cancellata alla fine; Haiku con l'abbonamento (segreto
  `CLAUDE_CODE_OAUTH_TOKEN`, solo nei passi che lo chiamano) trova i fatti con `valutazione/prova_claude.py`, temi e
  incidenti con `prova_manutenzione.py` e `prova_incidenti.py` (un giro solo, `GIRI=1`) e ne riscrive i riassunti;
  poi `carica` e `scripts/riassunti_notizie.py`. Il log è pubblico: solo numeri e testate, e su Actions gli errori di
  Haiku non si stampano. Fase 2 (Manutenzione e incidenti su Actions, decisione dell'utente del 02/12/2026): Actions
  aggiunge a `manutenzione_mesi` solo gli articoli che non ci sono; `manutenzione_notizie.py carica` sul PC unisce e
  non sostituisce più (vale per gli articoli che il PC ha letto, tiene gli altri). Il PC serve ancora per l'archivio
  (recuperi di ilBustese).
- Id dei fatti: dal primo articolo per link; un fatto già pubblicato o già nella revisione tiene il suo id anche se
  arriva un articolo che viene prima (per esempio dal recupero di ilBustese). Per questo `pubblica.yml` scarica il
  `data/notizie.json` pubblicato prima di costruire il nuovo e si ferma se non ci riesce (`build_notizie.primo_episodio`).
- Storico: ilBustese rallenta di proposito le richieste in blocco (circa 30 secondi per pagina degli articoli e
  dell'archivio; feed e mappa del sito no). Non fingersi un browser: si scarica da solo, a parte e con calma.
  Prealpina: le mappe del sito più vecchie non hanno date, si leggono dalla pagina dell'articolo.
- Revisione umana a posteriori (decisione dell'utente del 27/11/2026): i fatti vanno sul sito subito. `pubblica.yml`
  apre una issue "Fatti dalle notizie da controllare" (un commento quando ne arrivano di nuovi, si chiude quando sono
  tutti visti). `revisione.html` (fuori dai menu, noindex) mostra i fatti non ancora in `revisione/notizie.tsv`, con
  riassunto e link; per ogni fatto l'utente sceglie Giusto, Togli o Cambia tipo (nessuna scelta preimpostata, la riga
  sparisce). Per furti e vandalismi il menu ha tipo e sottotipo insieme e "Giusto" conferma anche il sottotipo; quelli
  inviati prima dei sottotipi tornano da decidere per guardare solo quello (`build_notizie.da_controllare`, stessa
  regola in `js/revisione.js`). "Invia" apre una issue già scritta con i soli fatti decisi, anche a lotti (decisione dell'utente del
  28/11/2026). Quando la crea il proprietario del repo, `revisione.yml` aggiorna il tsv su main (`scripts/applica_revisione.py`) e ripubblica.
  Il tsv ha solo id, esito, giorno, tipo, via, tipo_giusto e sottotipo_giusto, mai i link; `esito = no` toglie il fatto
  dalla mappa, `tipo_giusto` ne cambia il tipo, `sottotipo_giusto` il sottotipo (`nessuno` = senza) (build_notizie.py,
  funzione `applica`).
- Riassunti e sottotipi: 2 o 3 frasi per fatto e, per furti e vandalismi, il sottotipo, scritti da Haiku sul PC con
  `scripts/riassunti_notizie.py` dopo `episodi_notizie.py carica`. Stanno nei campi `riassunti` e `sottotipi` dei
  documenti di `notizie_episodi` e finiscono in data/notizie.json; i riassunti sono pubblici, quindi mai nomi, età, nazionalità o targhe, e niente frasi copiate dall'articolo.
  Dal 04/12/2026 (decisione dell'utente) Haiku dà riassunto e dubbio in due campi: il riassunto c'è sempre quando
  l'articolo racconta il fatto, anche con il giorno, la via o il tipo che non tornano; il dubbio si salva dopo, come
  «Dubbio: …», e va solo in revisione. Resta solo il dubbio quando l'articolo non racconta un episodio preciso.
  `--rifai-dubbi` richiede i riassunti scritti prima, che erano tutti un dubbio.
- Dati personali: mai nomi o età, solo i campi dello schema e il link. Articoli e link si cancellano 24 mesi dopo l'uscita
  (decisione dell'utente del 26/11/2026, scritta in privacy.html; le segnalazioni restano a 12 mesi).
  Link agli articoli solo nel dettaglio della singola via. Soglia 2 per le notizie (decisione dell'utente del
  24/11/2026: fatti pochi e sparsi), 3 per le segnalazioni dei cittadini.
- Diritto d'autore: il testo serve solo a estrarre i fatti, non si ripubblica né si conserva.
- Prima del via: due settimane di articoli, circa 100 classificati a mano con l'utente, e misura di episodi
  trovati e inventati. Sullo stesso campione si confrontano due strade, tutte e due sul PC dell'utente:
  Gemma 4 12B in locale (`C:\Users\GabrieleRig\.android\models\gemma-4-12b`) e Claude da Claude Code
  (`claude -p --json-schema`, con l'abbonamento). L'API a pagamento è esclusa.
- Quote finite (`scripts/quota.py`, dal 09/12/2026): chi chiama `claude -p` passa il testo dell'errore a
  `quota.controlla_claude()`, e gli script che usano Firestore importano `quota`. Una quota finita (piano Claude o
  piano gratuito di Firestore) diventa una riga `::error::` con titolo chiaro nel riepilogo del workflow. Un nuovo
  script che chiama Claude o Firestore deve fare lo stesso.
- Storico per la prova: `scripts/storico_notizie.py` recupera a mano gli ultimi N giorni dagli archivi delle testate
  nella stessa collezione della raccolta (994 articoli per i 30 giorni fino al 13/11/2026). Copia locale per le
  prove: `python scripts/raccogli_notizie.py --esporta valutazione/dati/articoli.jsonl`.
  Gli ultimi 24 mesi, quanti ne mostra la mappa (dal 26/11/2026; prima solo il 2026, da qui i nomi dei file):
  `bash valutazione/recupero_veloci.sh` per Malpensa24, Prealpina e VareseNews;
  `bash valutazione/riprendi_ilbustese.sh` per ilBustese, che richiede più giorni: si ferma quando si vuole e riparte
  da dove era. Anteprima locale: `valutazione/episodi_anteprima.py`, poi `scripts/build_notizie.py`.
  Gli anni interi fino al 2024, per gli studi statistici (richiesta dell'utente del 28/11/2026):
  `bash valutazione/riprendi_anno.sh <anno>` per le tre testate veloci e `bash valutazione/riprendi_ilbustese_anno.sh
  <anno>` per ilBustese (mai insieme a un altro download da ilBustese), entrambi con `valutazione/storico_anno.py`, solo
  in locale in `valutazione/dati`, mai in Firestore, perché la raccolta cancella gli articoli oltre i 24 mesi.
  storico_2024.py e riprendi_2024.sh non ci sono più (16/12/2026): la loro fine fissa al 26/11/2024 e l'inizio mobile
  di storico_2026.py (ora fisso) avevano lasciato il buco di ilBustese dal 27/11 al 03/12/2024.
- Firestore è sul piano gratuito: 50.000 letture e 20.000 scritture al giorno, azzerate alle 9 italiane, condivise con
  la raccolta delle 14:28. Il 26/11/2026 il recupero le ha finite e la raccolta è fallita (429 Quota exceeded).
  Un'esportazione completa legge tutta la collezione (oltre 10.000 documenti): farne poche, meglio di una testata sola
  (`storico_2026.py esporta <file> <fonte>`). Il recupero di ilBustese legge al massimo 100 giorni per giro.
- La nuova fonte è spiegata in "Come funziona e privacy" (26/11/2026): se cambia qualcosa, aggiorna anche quel testo.
