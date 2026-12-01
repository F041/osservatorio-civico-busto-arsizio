# Osservatorio civico Busto Arsizio

Dati pubblici su Busto Arsizio, spiegati in modo che si leggano in fretta.

**Sito: https://f041.github.io/osservatorio-civico-busto-arsizio/**

## Cosa c'è

- **Sicurezza.** I fatti di cronaca raccontati da ilBustese, Malpensa24, Prealpina e VareseNews, su una mappa delle vie.
  Gli ultimi 30 fatti controllati arrivano anche come feed RSS o per email. La pagina Segnala prepara un'email per i giornali.
- **Pagamenti.** Cosa ha pagato il Comune e a chi, dal 2017: ricerca, cruscotto per categoria e file da scaricare.
- **Manutenzione.** Buche, marciapiedi, lampioni, verde, allagamenti e rifiuti abbandonati raccontati dagli stessi
  giornali, via per via; i lavori fatti e annunciati, con le promesse; le vie dove un problema torna e ci sono incidenti.
  Gli incidenti stradali hanno una scheda in Sicurezza.
- **Popolazione.** Residenti stimati per gruppo di quartieri.
- **Statistiche e studi.** Domande sulla città con la risposta nei dati, per esempio se i fatti di cronaca aumentano.

## Come funziona

1. Ogni giorno un programma raccoglie l'elenco degli articoli delle quattro testate.
2. Claude, un modello linguistico, legge quelli su Busto e ne ricava tipo di fatto, giorno, via e un riassunto senza nomi.
3. Una persona controlla i fatti e toglie quelli sbagliati.
4. GitHub Actions costruisce il sito e lo pubblica su GitHub Pages.

Non usiamo cookie di profilazione né statistiche sui visitatori. I dettagli sono nella pagina
[Come funziona e privacy](https://f041.github.io/osservatorio-civico-busto-arsizio/privacy.html).

## Dati aperti

I file sono nella pagina [Dati aperti](https://f041.github.io/osservatorio-civico-busto-arsizio/dati-aperti.html),
con il significato di ogni campo. Licenza dei dati: CC BY 4.0. Licenza del codice: MIT.

## Provarlo sul tuo computer

Serve Node.js 24 o più recente.

```
npm install
npm run dev
```

Le pagine sono in `src/pages`, testata e piede in `src/components`. I dati li scrivono gli script Python in `scripts/`.

## Hai trovato un errore?

Apri una [issue](https://github.com/F041/osservatorio-civico-busto-arsizio/issues): un fatto sbagliato, un numero che
non torna, una pagina che non si legge bene.
