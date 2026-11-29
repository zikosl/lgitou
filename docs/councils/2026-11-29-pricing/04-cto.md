## CTO — رأيي

Main point: each search costs ~nothing; limits protect value and stop abuse, not cost. Owner's free tier (3+5/month) saves no money and loses users to Hnaya (20 image/day). Gate contacts, not searches.

| | Free | Starter 990 | Pro 1490 | Business 3900 |
|---|---|---|---|---|
| Photo | 10/day | 40/day | 150/day | 300/day pooled |
| Text | 20/day | 150/day | fair use 500/day | fair use |
| Contact reveals (unique wholesaler) | 0 (blurred) | 15/day | 60/day | 200/day |
| Alerts | 0 | 3 | 20 | 100 |
| Comparison/history | lowest price only | yes/30d | yes/90d | full + CSV |
| Devices/sessions | 1/1 | 1/1 | 2/1 | 3 seats × 2 devices |

Vote: YES 1490 as main Pro plan, not entry. Reasons: cost < ~20 DA/month even heavy Pro user; per-day quotas beat per-month (cap scraping bursts, matches Hnaya framing); contacts are scarce asset; comparison + alerts justify 1490 vs Hnaya 1000; sell quarterly packs (manual check ~5 min/payment → ~80 h/month at 1000 subs).

Cost per action (estimates; netcup RS 2000 €40.70/mo; €1 ≈ 283 DA):
- Photo search ~0.002 DA; text search ~0.002 DA; tier-4 caption Haiku 5.5 ~0.04 DA (Haiku 4.5 0.37 / Sonnet 5.5 0.74); alert ~0 (Telegram bot / web push, not paid WhatsApp API); extraction ~$9/month at 1000 posts/day (scales with channels).
- Fixed infra: MVP ≈ $70 ≈ 17k DA/month (break-even ~12 subs); 1000 subs ≈ $180 ≈ 44k DA; 5000 subs ≈ $370 ≈ 90k DA.
- 2nd server at RAM >75% or p95 photo >800 ms or ingest backlog >10 min (~500-1500 paying users or >2M vectors). No GPU before ~20 searches/s.

Gating effort ≈ 8 days (entitlements + require() 2d, admin panel 2d, device caps 1.5d, reveals/alerts/history gating 1.5d, CSV 1d). Postpone API access and team seats.
Risks: free farming with throwaway Gmail (Telegram Login + device ID); account sharing (1 concurrent session, device swap 1/week, ASN alerts); competitor scraping contacts (reveal caps, no deep paging, signed URLs, canary records); mobile NAT (IP not identity); single server (nightly pg_dump + WAL to R2).
Sources: platform.claude.com pricing, netcup root-server, Hetzner, Cloudflare R2.
