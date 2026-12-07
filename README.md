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

## Backend iniziale

È presente uno starter API FastAPI in `backend/`, con catalogo SQLite iniziale e paginato, controlli sulle offerte, revisione manuale autenticata dei negozi, connettore di importazione Awin CSV e test automatici. L'importazione mantiene i negozi in stato PENDING: nessuna verifica automatica. Le raccomandazioni restano `insufficient_data` finché non esistono offerte ammissibili.

Per avviare l'API in locale con Docker Compose: copia `.env.example` in `.env`, inserisci una chiave amministrativa lunga e casuale, poi esegui `docker compose up --build`. Dopo aver pubblicato il backend, configura l'URL HTTPS in `api-config.js` per collegare il frontend. Istruzioni e dipendenze in `backend/README.md`.

Il frontend include ora `api-bridge.js` e `api-config.js` per collegarsi al backend. Il campo URL API è intenzionalmente vuoto: il backend non è ancora pubblicato, quindi la connessione effettiva si attiverà solo dopo il deploy HTTPS e la configurazione CORS.

Demo statica ospitata con GitHub Pages.
