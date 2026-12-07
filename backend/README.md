# TRUEPRICE API — starter

API FastAPI iniziale per il catalogo smartphone e il profilo SMART BUY. La suite viene verificata in CI su ogni modifica backend.

## Avvio locale

Da questa cartella:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Su Windows PowerShell, attivare l'ambiente con `.venv\\Scripts\\Activate.ps1`.

Documentazione interattiva: http://127.0.0.1:8000/docs

## Endpoint

- `GET /api/v1/health`
- `GET /api/v1/products?query=17&brand=Apple&page=1&page_size=20` (paginazione: massimo 100 risultati per pagina)
- `GET /api/v1/products/{product_id}`
- `GET /api/v1/products/{product_id}/variants`
- `GET /api/v1/offers?variant_id=...` (restituisce solo offerte di negozi `VERIFIED`, con costi noti e osservate nelle ultime 24 ore)
- `GET /api/v1/merchants/{merchant_id}/verification`
- `POST /api/v1/admin/merchants/{merchant_id}/review` (richiede `X-Admin-Key` e revisione manuale)
- `POST /api/v1/recommendations` (risposta `insufficient_data` finché non esistono fonti collegate)

Il database SQLite viene creato automaticamente al primo avvio. Il catalogo iniziale contiene gli otto modelli Apple della demo.

## Stato e limiti

Questo è uno starter backend eseguibile in locale, non un servizio pubblico già distribuito. Le raccomandazioni restituiscono intenzionalmente `insufficient_data`: non sono collegati feed, API commerciali o negozi verificati. Non vengono inventati prezzi, offerte o punteggi.

Prima della produzione servono database gestito, autenticazione amministrativa, controlli di sicurezza, test automatizzati, logging, backup, gestione delle fonti e deploy su un hosting backend. Configurare `TRUEPRICE_ALLOWED_ORIGINS` con i soli domini frontend autorizzati.

## Importazione feed Awin (CSV autorizzato)

Il connettore iniziale importa un CSV scaricato dall'account Awin del publisher. Per accedere ai feed occorrono un Publisher ID e la specifica data feed key Awin; la Publisher API key è una credenziale diversa. Non inserire chiavi o URL privati nel repository.

1. Accedi ad Awin e crea/scarica un feed CSV per un inserzionista a cui hai accesso.
2. Salva il file CSV localmente, fuori dal repository.
3. Dalla cartella `backend/` esegui:

```bash
python scripts/import_awin_feed.py /percorso/privato/feed.csv
```

Il connettore riconosce i modelli Apple presenti nel catalogo iniziale e crea le varianti quando riesce a ricavare memoria e condizione. Richiede prezzo in EUR, condizione esplicita, link HTTPS e identificazione del venditore; righe non riconoscibili o in altra valuta vengono saltate. Se spedizione, costi obbligatori o disponibilità non sono noti, i campi restano incompleti e l'offerta non viene pubblicata. Ogni nuovo inserzionista viene registrato come `PENDING`: l'importazione non verifica mai automaticamente un negozio.

## Revisione manuale dei negozi

Imposta `TRUEPRICE_ADMIN_API_KEY` come variabile d'ambiente segreta sul server. L'endpoint amministrativo è:

`POST /api/v1/admin/merchants/{merchant_id}/review`

Richiede header `X-Admin-Key`. Per impostare `VERIFIED` sono obbligatori partita IVA, URL HTTPS delle condizioni di reso e garanzia, contatto assistenza e conferma esplicita dei controlli manuali. Ogni decisione viene registrata nella tabella evidence. La conferma è una dichiarazione dell'operatore: non sostituisce la verifica reale dei documenti e dell'identità del venditore.

## Collegamento frontend

Dopo aver pubblicato il backend su un hosting HTTPS, inserisci l'URL base in `api-config.js` come valore di `window.TRUEPRICE_API_BASE`. Configura `TRUEPRICE_ALLOWED_ORIGINS` includendo esattamente l'origine GitHub Pages del frontend. Finché l'URL resta vuoto, la demo continua a usare il catalogo statico e segnala che l'API non è collegata.

Non sono presenti credenziali Awin, feed commerciali, URL backend o negozi verificati nel repository.
