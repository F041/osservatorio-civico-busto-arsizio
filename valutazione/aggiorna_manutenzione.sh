#!/usr/bin/env bash
# Sezione Manutenzione, sul PC: temi di manutenzione e incidenti stradali dagli articoli già scaricati
# (valutazione/dati/testi-*.jsonl, gli stessi delle notizie di Sicurezza), riassunti riscritti senza nomi, ruoli o
# partiti, e caricamento su Firestore (collezione manutenzione_mesi). La pubblicazione del sito, ogni giorno alle 7:17
# UTC e a ogni push, li porta sul sito (pubblica.yml). Va lanciato dopo aver scaricato i testi nuovi, come l'analisi
# delle notizie. Riprende da dove era: gli articoli già letti si saltano e i riassunti già riscritti si tengono.
# Usa Haiku con l'abbonamento (`claude -p`), niente API a pagamento.
# Uso, da Git Bash nella cartella del repo: bash valutazione/aggiorna_manutenzione.sh
# Con i dati in un'altra cartella: DATI=/percorso/valutazione/dati bash valutazione/aggiorna_manutenzione.sh
set -eu
cd "$(dirname "$0")/.."
D=${DATI:-valutazione/dati}
export PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1
FS="--with google-cloud-firestore==2.34.1"
py() { uv run --no-project --python 3.12 "$@"; }
passo() { echo "== $(date '+%d/%m %H:%M') $*"; }

MESE=$(date +%Y-%m)
# I temi partono da novembre 2025, il primo mese estratto (29-30/11/2026); allargare vuol dire migliaia di articoli
# in più per Haiku. Gli incidenti coprono quanto la raccolta tiene gli articoli, 24 mesi
DA_MANUTENZIONE=2025-11
DA_INCIDENTI=$(date -d "$(date +%Y-%m-01) -23 months" +%Y-%m)
TESTI=("$D"/testi-*.jsonl)

passo "1. temi di manutenzione, $DA_MANUTENZIONE - $MESE"
py python -I valutazione/prova_manutenzione.py "$D/manutenzione-haiku-v3.jsonl" "$DA_MANUTENZIONE:$MESE" "${TESTI[@]}"
passo "2. incidenti stradali, $DA_INCIDENTI - $MESE"
py python -I valutazione/prova_incidenti.py "$D/incidenti-haiku.jsonl" "$DA_INCIDENTI:$MESE" "${TESTI[@]}"
passo "3. riassunti riscritti senza nomi, ruoli o partiti"
py python -I scripts/manutenzione_notizie.py riscrivi "$D/manutenzione-haiku-v3.jsonl" "$D/incidenti-haiku.jsonl" \
  "$D/riassunti-manutenzione-memoria.jsonl"
passo "4. caricamento su Firestore"
py $FS python -I scripts/manutenzione_notizie.py carica "$D/manutenzione-haiku-v3.jsonl" "$D/incidenti-haiku.jsonl" \
  "$D/riassunti-manutenzione-memoria.jsonl"
passo "fine"
