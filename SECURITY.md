# Segnalare un problema di sicurezza

Se trovi una vulnerabilità nel sito o nel codice, non aprire una issue pubblica.
Usa la segnalazione privata di GitHub:
[Security → Report a vulnerability](https://github.com/F041/osservatorio-civico-busto-arsizio/security/advisories/new).
La vede solo chi gestisce il progetto.

Scrivi cosa hai trovato, in quale pagina o file, e come riprodurlo.

## Cosa c'è da proteggere

- Il sito è statico: non ha account, password o moduli che salvano dati.
- I dati che non devono diventare pubblici stanno su Firestore, chiuso al sito dalle regole in `firestore.rules`.
  Sono le vecchie segnalazioni anonime e l'elenco degli articoli con i link.
- Le chiavi dei servizi stanno nei segreti di GitHub Actions, mai nel repo. La configurazione web di Firebase in
  `js/sicurezza-config.js` non è un segreto: Firebase la vuole pubblica, e a proteggere i dati sono le regole.

Interessano soprattutto: un modo per leggere o scrivere su Firestore dal sito, una chiave finita nel repo o nel sito
pubblicato, uno script delle pagine che si può far eseguire con un link (XSS).
