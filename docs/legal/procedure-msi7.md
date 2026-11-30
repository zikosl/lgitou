# Procédure msi7 b yed: data li tjem3at bla accord (0006 T3)

**Ma tjerrbetch.** Ktebha l agent men l code w migrations, bla run. Irreversible. Mounir bark ylanciha, mba3d ma yqarrer (STOP 2 f 0006). Agent ma ylancihach.

Date: 2026-11-30. Contexte: 44 post, 3 qanawat, 0 accord (log 11-30). Sample 30 post (5 qanawat).

## Wech yetmsa7
| Blassa | Fiha |
|---|---|
| DB `raw_posts` (cascade: `offers`, `offer_images`) | texte ta3 posts, offres, lignes tsawer, hash, embeddings |
| DB `products` bla offre | groupes li yeb9aw fergha |
| `data\images\` | fichiers tsawer |
| `data\sample\` | `posts.jsonl` (30 post) |
| `data\**\*.html` | pages mkhezna |
| `data\verify\` | metadata ta3 qanawat: juriste mazal ma qarrarch (chouf l'akher) |

Yeb9aw: `channels` (username, status, point ta3 reprise), `categories`, `synonyms`, plans, `data\collector_cooldown` (wa9t bark).

## Qbel
1. Ma tlanci la collector, la index, la API.
2. Mel dossier ta3 projet, `docker compose ps`: postgres lazem healthy.
3. Ila 3andek copie okhra (backup ta3 PC, sync ta3 Documents, zip), msa7ha b yed. Had l procédure ma toslhach.

## 1. DB
```powershell
docker compose exec postgres psql -U lguitou -d lguitou
```
(Bdel `lguitou` ila `.env` ykhalef.) F `psql`, lsa9 had l bloc. Yban ghir a3dad.

```sql
BEGIN;

CREATE TEMP VIEW compteurs AS
          SELECT 'raw_posts' AS blassa, count(*) AS n FROM raw_posts
UNION ALL SELECT 'offers', count(*) FROM offers
UNION ALL SELECT 'offer_images', count(*) FROM offer_images
UNION ALL SELECT 'products', count(*) FROM products
UNION ALL SELECT 'wholesalers', count(*) FROM wholesalers
UNION ALL SELECT 'channels_avec_accord', count(*) FROM channels WHERE ai_consent_at IS NOT NULL;

SELECT * FROM compteurs;
```
Kteb a3dad ta3 "qbel". **7bes (`ROLLBACK;`) ila `channels_avec_accord` > 0** (procédure mktouba l 7ala ta3 0 accord) wela ila `wholesalers` > 0 (code ta3 collector ma y3amrouch: chouf 9bel ma tkemmel).

```sql
DELETE FROM raw_posts;
DELETE FROM products p WHERE NOT EXISTS (SELECT 1 FROM offers o WHERE o.product_id = p.id);
SELECT * FROM compteurs;
```
Lazem kolchi `0`. Ila na3am:
```sql
COMMIT;
VACUUM FULL raw_posts, offers, offer_images, products;
\q
```
Ila la: `ROLLBACK;` w ma tmsa7 7atta fichier.

## 2. Fichiers
Compteurs qbel (PowerShell, mel dossier ta3 projet):
```powershell
$cibles = @('data\images', 'data\sample') | Where-Object { Test-Path $_ }
(@($cibles | ForEach-Object { Get-ChildItem $_ -Recurse -File -Force }) | Measure-Object).Count
(@(Get-ChildItem data -Recurse -File -Force -Include *.html, *.htm) | Measure-Object).Count
```
Msi7 (`Remove-Item` ma yfoutch 3la la corbeille):
```powershell
$cibles | ForEach-Object { Remove-Item $_ -Recurse -Force }
Get-ChildItem data -Recurse -File -Force -Include *.html, *.htm | Remove-Item -Force
```
Mba3d: 3awed lanci l bloc ta3 compteurs. Lazem `0` w `0`.

## 3. Sajjel
F `docs/autopilot/log.md`, ster wa7ed: date, a3dad qbel, a3dad mba3d. Bla smiyat, bla numéros, bla texte.

## data\verify
Chouf smiyat ta3 fichiers (`Get-ChildItem data\verify -Recurse -Force`) w s2el juriste wach fiha texte ta3 post, tel wela smiya. 7ta yjaweb, ma tet-partagach.

## HTML: 7 yam
Purge auto tdour ghir ki collector yetchaghel, w l collector mamnou3 (0006). Donc ila qarrart tkhalli l data, pages HTML lazem tetmsa7 b yed ~2026-12-06 / 12-07 (bloc ta3 section 2, ster ta3 `*.html` bark).
