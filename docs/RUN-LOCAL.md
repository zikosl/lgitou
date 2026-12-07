# Tchghil Lguitou f l PC (test, ghir f 127.0.0.1)

Kol commande f PowerShell, f racine ta3 l projet:

```powershell
cd C:\Users\Informatics\Documents\lguitou-team
```

## 0. Li lazem
- Docker Desktop meftou7 (icône khadra).
- Python 3.12: `py -3.12 --version`
- Node 22.18 wela akthar: `node --version`
- Disque: khalli 2 GB fra4in 3la l a9al. RAM: sedd les programmes tqal (machine fiha 7.4 GB).

## Mise à jour (ila 3andek l projet men qbel)
```powershell
docker compose up -d --wait
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt   # librairie jdida: redis
.venv\Scripts\python.exe -m lguitou_api.db.migrate
npm --prefix web run build
```
W zid f `.env` stour ta3 "Comptes" li ta7t, sinon l API ma tebdach.

## 1. Awel marra bark
Ila `.env` kayen men qbel, ma t3awedch l khtwa hadi (fih les mots de passe).

```powershell
Copy-Item .env.example .env
py -3.12 -c "import secrets; print(secrets.token_hex(24))"   # mrtin: POSTGRES_PASSWORD w REDIS_PASSWORD
notepad .env
```

### Comptes (0009), lazem f `.env` (ila `.env` l9dim, zid had les stour)

```
APP_ENV=local
ACCOUNTS=on
OTP_DEV_PRINT=1
AUTH_HMAC_KEY=<py -3.12 -c "import secrets; print(secrets.token_hex(32))">
```
- `ACCOUNTS=on`: recherche tlzem compte. Tekteb email (ay wa7ed), l code (6 arqam) yban **f l terminal ta3 l API** (ma kach SMTP).
- Bghit tjerreb bla login wela 7doud: `ACCOUNTS=off` (w `APP_ENV=local`).
- **Web ta3 T16 kaml (2026-12-02):** b `ACCOUNTS=on` tchouf f `/account` l'plan w 3addad (semana / 30 youm), zr «احفظ» + `/saved`, w ila kmlt l'7ed tban rissala b wa9t ryja3. Zr WhatsApp yban ghir ila `WHATSAPP_NUMBER` f `.env` w `NEXT_PUBLIC_PAYEE_NAME` f `web/.env.production.local` (bla bihom: «زر واتساب ما راهوش باين»). `NEXT_PUBLIC_CCP_NUMBER` / `NEXT_PUBLIC_RIP_NUMBER` (nafs l-fichier) ybanou ghir ila 3amrin; mor ay tabdil: `npm run build`.
- **Pixel:** bla `NEXT_PUBLIC_META_PIXEL_ID` (f build ta3 web) = walou, 7atta bannière. B ID: bannière «نقبل / نرفض», script ma yet7mmelch qbel accord.
- Ma 7attit walou: l API **ma tebdach** w tqollek 3lach (défaut = production, comptes on).
- Redis lazem ykoun mchghoul (docker) bach yetbe3tou les codes.

Mba3d l'installation:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm --prefix web ci
npm --prefix web run build
```

Base de données:

```powershell
docker compose up -d --wait
.venv\Scripts\python.exe -m lguitou_api.db.migrate
.venv\Scripts\python.exe -m lguitou_api.db.seed
```

Recherche b taswira (ikhtiyari). Bla poids, recherche b smiya tmchi w taswira terja3 "ma kaynach".
- F had l PC: deja m7adrin (`data\models\`, w `.env` m3ammer).
- F PC jdid: nezzel b yed `open_clip_model.safetensors` men Hugging Face `laion/CLIP-ViT-B-32-laion2B-s34B-b79K` (revision `1a25a446`, MIT, ~600 MB), 7ottou f `data\models\`, w f `.env`:
  ```
  CLIP_WEIGHTS=<chemin kamel ta3 l fichier>
  CLIP_WEIGHTS_SHA256=ac4f8c4b88af6d963118cbf40ad93176d092abbedfcb752601ae1866352656e6
  ```
  Verifier: `Get-FileHash -Algorithm SHA256 CHEMIN`.

Awel données (9anawat publiques, bla compte Telegram):

```powershell
.venv\Scripts\python.exe -m lguitou_ingest --add --channel alanika04 --channel almgalaxy --channel babergros --channel cosmetiquee1007 --channel titosmenages --backfill-pages 2
.venv\Scripts\python.exe -m lguitou_ingest.service --once
```

L'awel cycle y9ra 60 youm: yta3tel (3achrat d9aye9 wela akthar, estimation).

## 2. Kol youm (2 wela 3 terminals)

Commande wa7da (Docker, migrate, API 8010, web 3100, collector bla doublon):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-local.ps1            # -Build mor tabdil f web\
powershell -ExecutionPolicy Bypass -File scripts\start-local.ps1 -CheckOnly # wach khedam
```
Web 3100 yhder m3a API 8010 b `API_URL` f `web\.env.production.local`. Wela b l-yed:

Terminal 1, API:
```powershell
docker compose up -d --wait
.venv\Scripts\python.exe -m uvicorn lguitou_api.main:app --host 127.0.0.1 --port 8000
```

Terminal 2, web (mba3d kol tbeddil f `web\`, 3awed `npm --prefix web run build`):
```powershell
npm --prefix web run start
```

Terminal 3, collecteur (kol 3 swaye3, w ymsse7 li fat 60 youm):
```powershell
.venv\Scripts\python.exe -m lguitou_ingest.service
```

## 3. URL
| Wach | URL |
|---|---|
| Site (3arbi) | http://127.0.0.1:3000/ar |
| Wsel lyoum | http://127.0.0.1:3000/ar/today |
| Français | http://127.0.0.1:3000/fr |
| English | http://127.0.0.1:3000/en |
| API vivante | http://127.0.0.1:8000/health |
| Docs API | http://127.0.0.1:8000/docs |

## 4. Test sri3
1. F site, kteb smiya ta3 produit (3arbi, français wela darija latinie). Lazem yban offres b prix, wilaya, date, source w contact.
2. Doz taswira (screenshot ta3 pub), 9ess 3la l produit, 9alleb.
3. Collecteur: `data\logs\service.log` fih a3dad kol cycle. `cycle ends, ... =0` ya3ni kolchi mli7.

Signalements (zr «بلّغ»): ma yekhbiw walou wa7dhom, nta tqrahom w tqarrar.
```powershell
.venv\Scripts\python.exe -m lguitou_api.reports                 # li meftou7in
.venv\Scripts\python.exe -m lguitou_api.reports --handled 3     # sekker mba3d ma derrt li lazem
.venv\Scripts\python.exe -m lguitou_api.reports --dismissed 4   # sekker bla ma dir walou
```

Comptes (`ACCOUNTS=on`):
```powershell
.venv\Scripts\python.exe -m lguitou_api.accounts.admin show EMAIL
.venv\Scripts\python.exe -m lguitou_api.accounts.admin grant EMAIL pro 30     # debutant | pro | business, 30 | 90, bla flous
.venv\Scripts\python.exe -m lguitou_api.accounts.admin reset-devices EMAIL
```
- Free: jihaz wa7ed. Tbeddel marra f semana (ex: cookie mamsou7a). Tanya = refus b tarikh.
- Jihaz wa7ed yhez 2 comptes. Essai 7 youm marra l kol jihaz w l kol email.

## 5. Collecteur
- Marra wa7da: `.venv\Scripts\python.exe -m lguitou_ingest.service --once`
- Kol 6 swaye3: `... lguitou_ingest.service --every-hours 6`
- Bla Telegram (ghir lecture w index): `... --once --no-collect`
- Disque fih 9el men 1 GB: l collect yetzgel (retention tb9a tkhdem).
- `FLOOD` f log: Telegram tleb nestennaw. Ma tmsse7ch `data\collector_cooldown`, l cycle li mba3d y3awed.
- Retention bla ma tmsse7: `.venv\Scripts\python.exe -m lguitou_ingest.retention --dry-run`
- Automatique mba3d kol redémarrage (ikhtiyari, nta li tdirha): Task Scheduler t3ayet l cycle wa7ed kol 3 swaye3.
  ```powershell
  schtasks /Create /TN "Lguitou collector" /SC HOURLY /MO 3 /TR "'C:\Users\Informatics\Documents\lguitou-team\.venv\Scripts\python.exe' -m lguitou_ingest.service --once"
  ```
  N7iha: `schtasks /Delete /TN "Lguitou collector" /F`. Docker lazem ykoun mchghoul. Ila sta3malt hadi, ma tlanciwch l terminal 3.

## 6. Tests
RAM sghira: ma tlanciwch `pytest` kamel f process wa7ed. B groupes:

```powershell
$env:REQUIRE_DB="1"
.venv\Scripts\python.exe -m pytest -q ingest/tests
.venv\Scripts\python.exe -m pytest -q api/tests
Remove-Item Env:REQUIRE_DB
npm --prefix web test
npm --prefix web run e2e     # awel marra: npx --prefix web playwright install chromium
```

## 7. Tfi
- `Ctrl+C` f kol terminal.
- `docker compose down` (les données tb9a). **Abadan** `down -v`: ymsse7 kolchi.

## 8. Ila ma mchatch
| Mochkil | 7el |
|---|---|
| `POSTGRES_PASSWORD is not set` | `.env` na9es (khtwa 1) |
| port 5432 / 6379 mchghoul | beddel `POSTGRES_PORT` / `REDIS_PORT` f `.env` |
| port 8000 / 3000 mchghoul | sedd l programme li chaddou |
| recherche taswira `photo_search_unavailable` | `CLIP_WEIGHTS` / SHA-256 f `.env` |
| site yban bla résultats | API mtfiya, wela mazal ma dertch cycle ta3 collecte |
| Docker restarta / process y7bes bla message | RAM kmlt: sedd programmes, lanci b groupes |
