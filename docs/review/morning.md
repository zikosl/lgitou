# Sbah el khir · 2026-12-07

Ma tnchr walou, ma tdfe3 walou, ma kach push. Gate 3 w lancement ma messithomch.

## Wech dar (0017)
- Q1: 403 `/events` tsalla7 (3100 f les origines locales). API lazem restart bach tched l-code.
- Q2: benchmark images, R@1: CLIP 0.88 · SigLIP 0.905 · DINOv2 0.97 (crops synthétiques, machi Gate 1). Model ma tbeddelch. `docs/review/g7.md`
- Q3: Gemini 50 posts: 47 valid, prix 28/33 (0 ghalet), min_qty 5/5, contact 34/34, 0.016 USD. `docs/review/extraction.md`
- Q5: 2 jawlat review. Daba 0 Blocker · 2 Major · 1 Minor mazal. unit 33/33, e2e 49 pass 3 skip.
- Tbeddel f pricing: «تقريبا ... في النهار» daba tetnhseb mel chhar (Pro taswira: 66, kanet 100). Les limites w les prix ma tbeddlouch.

## Wech mazal
- Q4 `scripts/start-local.ps1`: maktoub, ma tjerrebch.
- Minor: paragraphe twil fo9 les prix.
- Backfill 60 jours: khallitou kima qolt.

## Lazem mennek
1. Restart API, mba3d `npm --prefix web run build` w 3awed lanci web 3100.
2. Khalas: `WHATSAPP_NUMBER` f `.env` (f akher check kan fergh: ma kach zr khalas). `NEXT_PUBLIC_PAYEE_NAME`, CCP kamel w RIP f `web/.env.production.local`, mba3d build. (Major: bla RIP, BaridiMob ma yemchich)
3. A3tini smiya, wilaya w contact li ybanou f site. (Major: thiqa)
4. Akked: activation «5 حتى 45 دقيقة، 08:00 حتى 24:00» s7i7a? Rahi maktouba f l'accueil w f pricing.
5. Jerreb `start-local.ps1 -CheckOnly`, mba3d bla.
6. pHash: seuil 8 yjma3 produits mokhtalfin (20 men 38), tawsiya 4. Qrar mennek.
7. Test Telegram f telephone ta3k.
8. Qrar Gate 3, mba3d lancement. L-lancement ma ykoun bla les points 2 w 3.
