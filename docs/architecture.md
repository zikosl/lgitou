# Architecture (MVP)

One server is enough at launch. Python for ingestion, processing and search; PostgreSQL + pgvector for offers and embeddings; Next.js for the front. No GPU at launch.

## Flow
1. Public Telegram channels (curated list + seller suggestions)
2. Collector: Python + Telethon, dedicated account, polls new posts every ~10 min, resumes from last_message_id. Fallback: t.me/s/<channel>.
3. Queue: Redis + arq (or Celery). One post = one job, retries on failure.
4. Worker:
   - Text: small LLM (Claude Haiku-class) → JSON {title, price_dzd, price_unit, min_qty, variants, wilaya, phone, category}. NULL price = "السعر في الخاص".
   - Images: download, resize to 1024 px, WebP to R2/S3; pHash (64 bit); OpenCLIP ViT-B/32 embedding (512 dims).
   - Clustering: same pHash (≤ 8 bits) → same product; else nearest product centroid ≥ 0.92 → join; else new product.
5. PostgreSQL 16 + pgvector (HNSW) + pg_trgm + unaccent.
6. API: FastAPI (auth, quotas, search, alerts, admin).
7. Front: Next.js PWA, RTL, ar/fr/en.
8. Alerts: each new offer compared with active saved searches (HNSW on query_emb) → Telegram bot / web push / email.
9. Tracking: Meta Pixel + Conversions API (PageView, Search without words, CompleteRegistration, InitiateCheckout, WhatsApp click, Purchase with amount/plan/discount code).

## Stack
| Part | Tool |
|---|---|
| Collection | Python + Telethon |
| Queue | Redis + arq / Celery |
| Extraction | small LLM, strict JSON |
| Images | Pillow + imagehash + OpenCLIP |
| Text embeddings | bge-m3 or multilingual-e5 |
| DB | PostgreSQL 16 + pgvector + pg_trgm + unaccent |
| Storage | S3-compatible (Cloudflare R2) |
| API | FastAPI |
| Web | Next.js PWA |
| Auth | Google + email OTP (+ Telegram Login to fight free-tier farming); Apple with iOS app |
| Hosting | 1 VPS 8 vCPU / 16 GB (netcup RS 2000 or Hetzner) |

## Core tables
categories, wholesalers, channels, raw_posts (unique channel_id + tg_message_id), products (centroid vector(512)), offers (title, title_norm, phonetic_key, price_dzd, price_unit, min_qty, variants jsonb, wilaya, status, posted_at, expires_at, search_tsv, text_emb vector(1024)), offer_images (phash bit(64), clip_emb vector(512)), price_history, synonyms.
Users side: users, devices, searches (photo never stored), saved_searches, saved_offers, plans, plan_entitlements, subscriptions, payments, usage_counters, contact_reveals, entitlement_overrides, admin_audit_log, channel_suggestions, reports, removal_requests, events.
Indexes: GIN on search_tsv, GIN trigram on title_norm and phonetic_key, HNSW cosine on text_emb, clip_emb, centroid; btree (status, posted_at desc).

## Scale thresholds (estimates)
Add a DB server when RAM > 75%, p95 photo search > 800 ms, or ingest backlog > 10 min (≈ 500-1500 paying users or > 2M image vectors). GPU only above ~20 searches/s sustained.
