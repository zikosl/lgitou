# Engine · package-v1 · ecrans ta3 recherche (task 12)

2026-11-30. Build local, ma zal ma tnecherch. Téléphone 360x740. Données SYNTHETIQUES (taswira wahda l kol offres, smiyat "SYNTHETIC").

Screenshots (chouf b Read): `web/test-results/screens/`
`home-ar.png` · `crop-ar.png` · `results-ar.png` · `close-ar.png` · `empty-ar.png` · `error-ar.png` · `results-fr.png` · `results-en.png`
Textes kamlin: `web/lib/i18n.ts`.

## Parcours
1. **Accueil** (`/ar`): logo لقيتو, liens Français/English. عنوان «صوّرها… لقيتو», sharh, «📞 نيمرو الجملاجي (ولا التيليغرام تاعو) باطل في كل عرض.», zr kbir «صوّر ولا اختار من الغاليري», «التصويرة اللي تقلب بيها ما تتحفظش.», khana «ولا اكتب سمية المنتج» + zr «قلّب». Lta7t: تنبيه (ما نبيعوش وما نضمنوش، ما تخلص حتى عربون). Page lowla 82 KB (mqayssa local).
2. **Crop**: taswira + mourabba3 b 4 qrani (yetjerr b sba3), «قص المنتج برك باش النتيجة تكون أدق», zr «قلّب على هذا», zr «رجوع». Ghir l'jz2 l mqsous yetba3at (<= 60 KB).
3. **Loading**: «راهو يقلّب…» (bla screenshot).
4. **Nata2ij**: «لقيناه عند 4 جملاجية», «الأرخص في الأول», kol carte: taswira, prix + wa7da, prix ta3 l7ba ila t7seb, smiya, «الأقل: N», wilaya, 3mr l'offre, maqasat/alwan ila mktoubin, @qanat, zr «عيّط 0550…», zr «Telegram», «شوف البوست». 3 offres lowel w «شوف العروض الكل (4)». Prix na9es: «السعر ما مكتوبش». Cartona bla 3adad: «بالكرطونة (العدد ما مكتوبش)». Offre fat 30 j (ghir ila ma kach jdid): «عرض قديم (قبل X يوم)، تأكد مع الجملاجي قبل ما تخلص». Mba3d: «موديل قريب» / «منتجات مشابهة» / «نفس الفئة».
5. **Machi nafs l produit**: «ما لقيناش نفس المنتج اليوم.» fou9, mba3d «موديل قريب».
6. **Walou**: «ما لقيناهوش اليوم.» + «جرب تقص المنتج مليح، ولا اكتب سميتو.» (recherche smiya: «جرب سمية أخرى، بالعربية ولا بالفرنسية.»).
7. **Ghalta**: «ما كاش كونيكسيون، ولا الموقع ما جاوبش. عاود.» + zr «عاود»; taswira ma tetqrach; recherche taswira ma tekhdemch → «قلّب بالسمية».

## Ma kaynch f had l version (qasd)
Compte, 3addad ta3 recherches, 7odoud/plans (kol offres ybanou daba), zr «بلّغ», «نبهني كي يوصل», «اقترح قناة», page «وصل اليوم», filtres f l'écran (API fihom wilaya/prix/jours), service worker.

## Ma tqderch t7kem 3lih
Daqqat l recherche (ma kach data wla modèle 7a9i9iyin), sor3a f téléphone 7a9i9i w 4G, taghtiya.
