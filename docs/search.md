# Search design

## Text (name / keywords): 4 engines + RRF
1. Normalization (same on stored text and queries): remove tashkeel and tatweel; أ إ آ→ا، ة→ه، ى→ي، ؤ→و، ئ→ي; lowercase + unaccent for French/Latin; Arabic digits → Latin; strip "دج/DA".
2. Phonetic key: Arabic and Latin to one skeleton (ش/ch/sh→sh, ق/9/q→q, ع/3 dropped, vowels dropped). شنطة / chanta / shanta → shnt. Indexed with pg_trgm.
3. Synonyms table (groups): حقيبة = شنطة، صاك، sac، sacoche، chanta · حذاء رياضي = سبرديلة، basket، sneakers · شاحن = شارجور، chargeur · خلاط = mixeur، blender · صوفية = تريكو، pull. Start with ~300 groups, reviewed by hand, grown from zero-result logs.
4. Engines: full-text (simple config after normalization) · trigram on title_norm/phonetic_key (start 0.3) · bge-m3 on text_emb · multilingual CLIP text→image (many posts are photo + price only).
5. Merge with Reciprocal Rank Fusion: Σ 1/(60 + rank). Boosts: posted < 7 days, has price, verified wholesaler. Filters: wilaya, category, price range, 7/30 days. Results grouped by product (cheapest first, # wholesalers, last seen).

## Photo
- Ingest: pHash + CLIP (later a 2nd embedding after background/text removal).
- Query: user crops the product (crucial for ad screenshots) → pHash exact check → CLIP top-50 via HNSW on active offers → group by product (max similarity) → merge with text via RRF if words were typed → tiers.
- Model: start OpenCLIP ViT-B/32 (CPU), test SigLIP. Decide on numbers: 200 real screenshots, recall@5.

## Never an empty page: 5 tiers (thresholds are starting points, calibrate)
| Tier | Condition | Shown as |
|---|---|---|
| 1 Same product | pHash match or sim ≥ 0.90 | "لقيناه عند N جملة", cheapest first |
| 2 Very close | 0.80-0.90 | "موديل قريب" |
| 3 Similar | 0.70-0.80 or text match in same category | "منتجات مشابهة" |
| 4 Same category | nothing ≥ 0.70 | latest offers in the category + keywords used (CLIP zero-shot category; vision caption only here) |
| 5 Not found | category unknown | "نبهني كي يوصل" + suggest a channel |

Zero-result searches logged (best_tier = 5) → weekly top-20 → add channels; later sold as demand insight to wholesalers.
Alerts: store only the embedding (with consent), match every new offer, notify at tier ≥ 2.
