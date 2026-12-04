"""Conteggi per gli studi statistici (studi.html): fatti dalle notizie per mese, tipo, sottotipo e testate che li
raccontano. Solo numeri: data/studi.json è pubblico e sta nel repo, quindi niente link, vie, giorni o id.

Uso: python scripts/build_studi.py episodi.jsonl data/notizie.json revisione/notizie.tsv data/studi.json \\
         [--aggiungi altri.jsonl:2024-01-01:2024-11-27 ...] [--incidenti incidenti.jsonl] [--manutenzione manutenzione.jsonl]

- episodi.jsonl: l'export di Firestore (scripts/episodi_notizie.py esporta), cioè la finestra della raccolta.
- data/notizie.json: i fatti appena costruiti da build_notizie.py. Servono i loro id: la revisione vale per id, e un
  fatto che con gli episodi più vecchi avrebbe un altro primo articolo deve tenere l'id pubblicato.
- --aggiungi: episodi recuperati sul PC (valutazione/episodi_anteprima.py, per esempio il 2024) con i giorni che
  coprono per intero, passati prima da valutazione/sottotipi_storico.py (serve il sottotipo per togliere l'abbandono
  di rifiuti). Solo in locale: in GitHub Actions questi file non ci sono.
- Allagamenti e abbandono di rifiuti non ci sono: stanno nella sezione Manutenzione (build_notizie.in_manutenzione).
  Nemmeno gli incidenti stradali letti come «altro», se si passa --incidenti (build_notizie.e_incidente), e i fatti
  che sono temi della Manutenzione, se si passa --manutenzione (build_notizie.e_tema).
- data/studi.json si legge prima e si riscrive. I mesi coperti per intero dai dati di questo giro si ricalcolano; gli
  altri restano come erano, perché la finestra di Firestore va avanti e lascia indietro i mesi più vecchi.

Ogni riga conta i fatti di un mese con lo stesso tipo, sottotipo, segni e insieme di testate: così una pagina può
contare i fatti una volta sola (andamento nel tempo) o una volta per testata (quale testata ne racconta di più). I
doppioni di revisione/doppioni.tsv si uniscono come in build_notizie.py.
"""
import json
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_notizie import (FINESTRA_GIORNI, applica, costruisci, doppioni, e_incidente, e_tema,  # noqa: E402
                           in_manutenzione, incidenti_stradali, noti, revisione, temi_manutenzione, unisci_doppioni)
from conciliazione import carica_mappa  # noqa: E402


def leggi(percorso):
    with open(percorso, encoding='utf-8') as f:
        return [json.loads(r) for r in f if r.strip()]


def unisci(intervalli):
    """Intervalli di giorni [da, a] uniti dove si toccano o si sovrappongono."""
    out = []
    for da, a in sorted(intervalli):
        if out and da <= out[-1][1] + timedelta(days=1):
            out[-1][1] = max(out[-1][1], a)
        else:
            out.append([da, a])
    return out


def mesi_interi(intervalli):
    """Mesi (AAAA-MM) che stanno per intero dentro gli intervalli."""
    out = set()
    for da, a in unisci(intervalli):
        m = date(da.year, da.month, 1)
        while m <= a:
            fine = (m.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            if da <= m and fine <= a:
                out.add(m.strftime('%Y-%m'))
            m = fine + timedelta(days=1)
    return out


def conta(fatti):
    c = Counter((f['data'][:7], f['tipo'], f.get('sottotipo', ''), '+'.join(f.get('segni', [])),
                 '+'.join(sorted({a['fonte'] for a in f['articoli']}))) for f in fatti)
    return [{'mese': m, 'tipo': t, 'sottotipo': s or None, 'segni': sg.split('+') if sg else [], 'testate': ts.split('+'),
             'fatti': n} for (m, t, s, sg, ts), n in sorted(c.items())]


def main(argv):
    aggiunte = []
    while '--aggiungi' in argv:
        i = argv.index('--aggiungi')
        percorso, da, a = argv[i + 1].rsplit(':', 2)
        aggiunte.append((percorso, date.fromisoformat(da), date.fromisoformat(a)))
        del argv[i:i + 2]
    incidenti = {}
    if '--incidenti' in argv:
        i = argv.index('--incidenti')
        incidenti = incidenti_stradali(argv[i + 1])
        del argv[i:i + 2]
    temi = {}
    if '--manutenzione' in argv:
        i = argv.index('--manutenzione')
        temi = temi_manutenzione(argv[i + 1])
        del argv[i:i + 2]
    if len(argv) != 4:
        sys.exit(__doc__)
    episodi, notizie, tsv, uscita = argv
    adesso = datetime.now(timezone.utc)
    oggi = adesso.date()

    righe = leggi(episodi)
    # La finestra di Firestore: dal primo articolo analizzato (la riga vuota che segna l'inizio dell'analisi) a oggi
    pubblicati = [(r.get('pubblicato') or r.get('visto') or '')[:10] for r in righe]
    primo = max(date.fromisoformat(min(p for p in pubblicati if p)), oggi - timedelta(days=FINESTRA_GIORNI))
    coperti = [(primo, oggi)]
    for percorso, da, a in aggiunte:
        righe += leggi(percorso)
        coperti.append((da, a))
    inizio = min(da for da, _ in coperti)

    esiti = revisione(tsv)
    dati = costruisci(righe, carica_mappa(), adesso, noti(notizie, esiti), inizio=inizio)
    fatti, _ = unisci_doppioni(dati['fatti'], doppioni(Path(tsv).with_name('doppioni.tsv')))
    fatti, _, _ = applica(fatti, esiti)
    # Allagamenti e abbandono di rifiuti stanno nella sezione Manutenzione, anche negli studi (decisione dell'utente
    # del 01/12/2026). Gli episodi aggiunti con --aggiungi hanno il sottotipo da valutazione/sottotipi_storico.py
    fatti = [f for f in fatti if not in_manutenzione(f) and not e_incidente(f, incidenti) and not e_tema(f, temi)]
    nuove = conta(fatti)

    # Mesi: quelli coperti per intero adesso si rifanno; gli altri restano dal file di prima se là erano interi
    prima = json.load(open(uscita, encoding='utf-8')) if Path(uscita).exists() else {'copertura': [], 'righe': []}
    # Le righe scritte prima dei segni non li hanno; quelle di allagamenti e abbandono di rifiuti scritte prima del
    # 01/12/2026 si tolgono anche dai mesi tenuti
    prima['righe'] = [{'mese': r['mese'], 'tipo': r['tipo'], 'sottotipo': r['sottotipo'], 'segni': r.get('segni', []),
                       'testate': r['testate'], 'fatti': r['fatti']} for r in prima['righe'] if not in_manutenzione(r)]
    coperti_prima = [(date.fromisoformat(da), date.fromisoformat(a)) for da, a in prima['copertura']]
    interi_ora, interi_prima = mesi_interi(coperti), mesi_interi(coperti_prima)
    tenuti = {m for m in {r['mese'] for r in prima['righe']} if m in interi_prima and m not in interi_ora}
    righe_out = sorted([r for r in prima['righe'] if r['mese'] in tenuti] + [r for r in nuove if r['mese'] not in tenuti],
                       key=lambda r: (r['mese'], r['tipo'], r['sottotipo'] or '', r['segni'], r['testate']))
    copertura = unisci(coperti + coperti_prima)
    out = {
        'generato': adesso.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'nota': 'Fatti dalle notizie locali, contati una volta per mese, tipo, sottotipo, segni (alcol, gelosia) e insieme '
                'di testate che li raccontano. Copertura: i giorni di cui ci sono tutti gli articoli analizzati.',
        'copertura': [[da.isoformat(), a.isoformat()] for da, a in copertura],
        # I segni li dà Haiku solo ai fatti di Firestore: gli episodi aggiunti con --aggiungi non li hanno (i sottotipi
        # dei vandalismi sì, da valutazione/sottotipi_storico.py). Da qui in poi ci sono
        'segni_da': min(prima.get('segni_da', primo.isoformat()), primo.isoformat()),
        'righe': righe_out,
    }
    with open(uscita, 'w', encoding='utf-8', newline='\n') as f:
        # Una riga del file per conteggio: si legge e i diff restano piccoli
        testa = json.dumps({k: v for k, v in out.items() if k != 'righe'}, ensure_ascii=False)[:-1]
        f.write(testa + ',\n "righe": [\n' + ',\n'.join('  ' + json.dumps(r, ensure_ascii=False) for r in righe_out)
                + '\n ]\n}\n')
    print(f"Scritto {uscita}: {sum(r['fatti'] for r in righe_out)} fatti in {len({r['mese'] for r in righe_out})} mesi, "
          f"{len(tenuti)} mesi tenuti dal file di prima; copertura {', '.join(f'{a}–{b}' for a, b in out['copertura'])}")


if __name__ == '__main__':
    main(sys.argv[1:])
