# TRUEPRICE API — starter

API FastAPI iniziale per il catalogo smartphone e il profilo SMART BUY.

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
- `POST /api/v1/recommendations` (risposta `insufficient_data` finché non esistono fonti collegate)

Il database SQLite viene creato automaticamente al primo avvio. Il catalogo iniziale contiene gli otto modelli Apple della demo.

## Stato e limiti

Questo è uno starter backend eseguibile in locale, non un servizio pubblico già distribuito. Le raccomandazioni restituiscono intenzionalmente `insufficient_data`: non sono collegati feed, API commerciali o negozi verificati. Non vengono inventati prezzi, offerte o punteggi.

Prima della produzione servono database gestito, autenticazione amministrativa, controlli di sicurezza, test automatizzati, logging, backup, gestione delle fonti e deploy su un hosting backend. Configurare `TRUEPRICE_ALLOWED_ORIGINS` con i soli domini frontend autorizzati.
