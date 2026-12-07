# TRUEPRICE — specifica di prodotto e implementazione

Stato: specifica di progetto per il prototipo. Non descrive funzioni già collegate o operative.

## 1. Prodotto e perimetro

TRUEPRICE parte dagli smartphone venduti in Italia. Il servizio deve aiutare a scegliere il dispositivo e l'offerta con il miglior valore complessivo, non semplicemente il prezzo nominale più basso.

Principi non negoziabili:
- ranking indipendente da commissioni e sponsorizzazioni;
- eventuali contenuti pubblicitari separati e chiaramente etichettati;
- pubblicazione delle offerte solo da negozi che superano i controlli;
- distinzione fra dati verificati, dati dichiarati dal venditore e dati mancanti;
- nessun punteggio se le prove disponibili non sono sufficienti;
- nuovo, ricondizionato e usato sono condizioni distinte e non vanno mescolate nella stessa classifica.

## 2. Esperienza utente

### SMART BUY
1. Budget.
2. Utilizzo principale.
3. Priorità (prestazioni, fotocamera, autonomia, equilibrio).
4. Condizione (nuovo, ricondizionato, entrambi).
5. Marca preferita o tutte.
6. Importanza della fotocamera.

Il profilo viene utilizzato per ordinare i dispositivi e suggerire alternative. La preferenza non deve trasformarsi in un vincolo rigido se l'utente ha scelto di essere aperto alle alternative.

### SMART ALTERNATIVE
Per ogni dispositivo selezionato, il motore può proporre:
- risparmio: dispositivo comparabile che costa meno;
- miglior valore: alternativa di un'altra marca con rapporto qualità/prezzo migliore;
- upgrade sensato: modello superiore solo se il vantaggio giustifica il sovrapprezzo.

Ogni alternativa deve spiegare in modo comprensibile il motivo del suggerimento e i compromessi.

## 3. Modello dati

### Product
- id, brand, family, model_name
- launch_year
- normalized_specs: display, chipset, memory_options, camera, battery, connectivity, dimensions
- source_refs[] e last_verified_at

### Variant
- id, product_id
- storage_gb, color, region_code
- condition: NEW | REFURBISHED | USED
- grade (obbligatorio per ricondizionato/usato quando fornito)
- warranty_terms

### Merchant
- id, legal_name, vat_number, country, website_domain
- verification_status: PENDING | VERIFIED | REJECTED | SUSPENDED
- verification_evidence[], verified_at, reviewed_at
- support_contact, return_policy_url, warranty_policy_url

### Offer
- id, variant_id, merchant_id
- item_price, shipping_price, mandatory_fees, total_price, currency
- availability: IN_STOCK | LIMITED | PREORDER | OUT_OF_STOCK | UNKNOWN
- offer_url, source_type, source_ref
- observed_at, expires_at
- condition, warranty_months, return_window_days
- evidence_status e confidence_score

Il prezzo totale è item_price + shipping_price + mandatory_fees. Costi sconosciuti non devono essere trattati come zero.

### Evidence
Ogni dato importante deve avere fonte, data di osservazione, metodo di raccolta, stato di verifica e riferimento recuperabile. La scadenza della fonte rende il dato obsoleto e ne abbassa la confidenza.

## 4. Verifica dei negozi

Stati:
- PENDING: controlli non conclusi, non pubblicabile;
- VERIFIED: controlli superati, pubblicabile;
- REJECTED: controlli falliti;
- SUSPENDED: verifica revocata o temporaneamente sospesa.

Controlli minimi prima della pubblicazione:
1. identità legale e partita IVA;
2. dominio e identità del soggetto che vende realmente;
3. condizioni di garanzia applicabili in Italia/UE;
4. diritto di recesso e procedura di reso;
5. contatti e assistenza;
6. coerenza tra venditore indicato, pagina prodotto e checkout.

Le recensioni sono un indicatore aggiuntivo, non sostituiscono i controlli legali. Un marketplace deve distinguere piattaforma e venditore effettivo.

## 5. Punteggi

Tenere separati tre risultati.

### SMART SCORE prodotto
Valuta il dispositivo in funzione del profilo: prestazioni, fotocamera, autonomia, display, supporto software e qualità generale. I pesi cambiano in modo controllato in base alle priorità SMART BUY. Le specifiche devono essere normalizzate e documentate.

### TRUEPRICE SCORE offerta
Pesi iniziali di progetto, da validare:
- prezzo totale: 35%;
- affidabilità del venditore: 25%;
- garanzia e resi: 20%;
- consegna: 10%;
- trasparenza dell'offerta: 10%.

I controlli obbligatori del negozio sono un cancello di ammissibilità: non possono essere compensati da un prezzo basso o da recensioni positive.

### Confidence score
Misura completezza, freschezza e qualità delle prove. Non va confuso con il punteggio dell'offerta. Se mancano dati essenziali, l'offerta non riceve un punteggio pubblicabile.

Verdetti previsti: OCCASIONE, COMPRA ORA, ASPETTA, NON CONVIENE. Se le evidenze non bastano: DATI INSUFFICIENTI. Soglie e regole finali devono essere definite con test su dati reali, non inventate.

## 6. Architettura proposta

- Frontend: Next.js/React, interfaccia responsive.
- API: backend Python/FastAPI oppure TypeScript, con contratti versionati.
- Database: PostgreSQL per catalogo, varianti, merchant, offerte, evidenze e audit.
- Ingestion: worker schedulati per feed/API autorizzati, normalizzazione e deduplicazione.
- Admin: pannello interno per revisione negozi, prove e anomalie.
- Osservabilità: log, metriche, alert su feed non aggiornati e variazioni anomale.
- Sicurezza: segreti solo lato server, rate limiting, validazione input, audit trail e backup.

Il repository contiene una pagina statica GitHub Pages e uno starter backend FastAPI con database SQLite locale. Il backend non è pubblicato né collegato al frontend; non sono presenti autenticazione, worker di acquisizione o pannello admin.

## 7. Contratti API proposti

- GET /api/v1/products?query=&brand=&page=&page_size= (implementato nello starter con paginazione limitata)
- GET /api/v1/products/{product_id}
- GET /api/v1/products/{product_id}/variants
- POST /api/v1/smart-buy/profile
- POST /api/v1/recommendations
- GET /api/v1/offers?variant_id=&condition=
- GET /api/v1/merchants/{merchant_id}/verification
- POST /api/v1/admin/merchants/{merchant_id}/review (solo admin autenticato)

Lo starter espone catalogo paginato, dettaglio prodotto, varianti, offerte ammissibili e stato di verifica negozio. Le risposte delle offerte includono observed_at, total_price, availability e offer_url; evidenze strutturate e confidence score restano da implementare. Le risposte delle offerte non espongono merchant PENDING, REJECTED o SUSPENDED. Nessuna API deve esporre un'offerta PENDING, REJECTED o SUSPENDED.

## 8. Fonti e integrazioni

Possibili modalità da valutare e autorizzare:
- feed/API ufficiali dei rivenditori;
- network di affiliazione con accesso ai feed;
- accordi diretti con i negozi;
- inserimento manuale controllato per il test iniziale.

Non effettuare scraping contrario ai termini dei siti. Prima di attivare una fonte occorrono autorizzazioni, documentazione tecnica, frequenza di aggiornamento e regole di attribuzione.

## 9. Criteri di accettazione prima del lancio

- nessuna offerta senza merchant VERIFIED;
- totale comprensivo dei costi obbligatori;
- data/ora dell'ultimo aggiornamento visibile;
- deduplicazione delle offerte e gestione delle varianti;
- nessun prezzo mancante convertito in zero;
- nessun punteggio quando le evidenze sono insufficienti;
- test automatici per filtri, ordinamento, pesi e casi limite;
- test mobile, accessibilità da tastiera e contrasto;
- log delle modifiche a merchant, offerte e pesi dell'algoritmo;
- informativa privacy, cookie e condizioni legali prima della raccolta di dati personali.

## 10. Dipendenze ancora necessarie

Per passare dalla demo a un servizio con offerte reali servono: accesso a una fonte dati autorizzata, credenziali API/feed, ambiente backend, database, dominio/hosting backend e revisione legale dei criteri di verifica. Nessuna di queste dipendenze è simulata in questo repository.
