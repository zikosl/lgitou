# web (Next.js PWA)

Ghir f l machine (127.0.0.1). Ma tetnecherch: ma kach compte, quota wela pages légales.

```powershell
cd web
npm ci
npm run dev          # http://127.0.0.1:3000 (l API lazem tkoun mtchghla: make api)
npm test             # fonctions (format, contact, crop, textes)
npm run typecheck
npm run build
npx playwright install chromium   # marra wahda
npm run e2e          # ecrans 360x740, API mockee; screenshots f test-results/screens
```

- Test API + web m3a ba3d bla mock (mba3d `npm run build`, men la racine): `python -S scripts/smoke.py`.
- `/api/*` yetba3at l FastAPI (`API_URL`, par défaut `http://127.0.0.1:8000`).
- Textes kamlin f `lib/i18n.ts` (Darija, français, english).
- Next.js yeb3at télémétrie anonyme. Bach tfermiha: `npx next telemetry disable`.

## Na9es
- Page "wsel lyoum": mba3d Gate 1 (docs/decisions/0005).
- Compte, 3addad, 7odoud, zr "bellegh", "nebbehni", "9tareh qanat": tasks 14-22.
- Service worker (offline): ma kach. Manifest w icônes kaynin (icône provisoire: `scripts/make_icons.py`).
- 9yas f téléphone 7a9i9i (Galaxy A15, slow 4G): ma tdarsh.
