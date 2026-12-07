# TRUEPRICE — demo

Prototipo web statico per il percorso SMART BUY e il catalogo iniziale smartphone.

## Funzioni presenti
- Percorso SMART BUY in sei passaggi con profilo preferenze.
- Catalogo iniziale Apple con ricerca per nome modello.
- Scheda dimostrativa del prodotto con stato esplicito dei dati mancanti.
- Schede interattive Offerta / Punteggio / Profilo.
- Interfaccia aggiornata in palette grafite e giallo, senza superfici bianche nell'interfaccia principale.
- Specifica prodotto e tecnica in `docs/IMPLEMENTATION_SPEC.md`.
- Nessun prezzo, venditore verificato o punteggio TRUEPRICE viene simulato come dato reale.

## Limiti attuali
La demo non è ancora collegata a feed commerciali, API di prezzo, disponibilità, recensioni o sistemi di verifica dei negozi. Per questo motivo non mostra offerte acquistabili e non calcola un punteggio di offerta.

## Prossime attività tecniche
1. Definire il modello dati prodotto/variante (memoria, colore, condizione).
2. Collegare fonti autorizzate per prezzi e disponibilità.
3. Implementare il registro dei negozi verificati e le verifiche di garanzia/resi.
4. Calcolare separatamente SMART SCORE del prodotto, TRUEPRICE SCORE dell'offerta e livello di confidenza.
5. Aggiungere backend, database e pannello di controllo.

Demo statica ospitata con GitHub Pages.
