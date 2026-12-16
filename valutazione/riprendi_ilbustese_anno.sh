#!/usr/bin/env bash
# Recupero di ilBustese per un anno intero fino al 2024 (le altre testate le fa riprendi_anno.sh), per gli studi
# statistici: elenco giorno per giorno, testi e analisi con Haiku, tutto in locale (valutazione/dati, esclusa da git).
# ilBustese rallenta le richieste in blocco: mai mentre un altro script scarica
# da ilBustese. Si può fermare quando si vuole (Ctrl+C o spegnendo il PC): rilanciato, riparte da dove era.
# Uso, da Git Bash nella cartella del repo: bash valutazione/riprendi_ilbustese_anno.sh 2023
# L'avanzamento finisce anche in valutazione/dati/storico-<anno>-ilbustese.log
set -u
ANNO=${1:?anno, per esempio 2023}
cd "$(dirname "$0")/.."
D=valutazione/dati
mkdir -p "$D"
export PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1
py() { uv run --no-project --python 3.12 "$@" 2>&1 | grep --line-buffered -v -i "socks\|warnings.warn"; }
passo() { echo "== $(date '+%d/%m %H:%M') $*"; }
analisi() {
  [ -s "$D/testi-storico$ANNO-ilbustese.jsonl" ] || return 0
  py python -I valutazione/prova_claude.py "$D/testi-storico$ANNO-ilbustese.jsonl" \
    "$D/risposte-vie-haiku-storico$ANNO-ilbustese.jsonl" --modello haiku --paralleli 2 | grep --line-buffered -vE "filtrato|episodi="
}

{
passo "1. elenco $ANNO di ilBustese, due giri per i giorni rimasti con un errore"
py python -I valutazione/storico_anno.py "$ANNO" ilbustese
py python -I valutazione/storico_anno.py "$ANNO" ilbustese

passo "2. testi $ANNO di ilBustese, dai più recenti; un secondo giro per quelli senza risposta"
( py --with trafilatura python -I valutazione/prepara_campione.py "$D/articoli-$ANNO.jsonl" "storico$ANNO" ilbustese
  py --with trafilatura python -I valutazione/prepara_campione.py "$D/articoli-$ANNO.jsonl" "storico$ANNO" ilbustese ) &
TESTI=$!
while kill -0 $TESTI 2>/dev/null; do
  for _ in $(seq 60); do kill -0 $TESTI 2>/dev/null || break; sleep 60; done
  passo "analisi dei testi del $ANNO scaricati finora"
  analisi
done

passo "3. analisi finale"
analisi
passo "fine"
} 2>&1 | tee -a "$D/storico-$ANNO-ilbustese.log"
