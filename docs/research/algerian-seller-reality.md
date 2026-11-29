# The Algerian online seller, as the sources describe him (research base for `algerian-seller-tester`)

- Compiled: 2026-11-29. All pages accessed 2026-11-29.
- Method: about 25 web searches and 30 page fetches. Each bullet gives the source and the source's own date. When a figure comes from a vendor blog or isn't sourced inside the article, it's tagged **[unsourced claim]**. Treat those as industry talk, not measurement.
- Use: every persona detail in `.claude/agents/algerian-seller-tester.md` points back to a section here (R1, R2...).

---

## R1. Digital landscape (users, platforms, phones, speed)

**Users and platforms**
- 47.6 M people, 37.8 M internet users (79.5%), 27.5 M social media "user identities" (57.7%), 55.6 M mobile connections (117% of population). Source: DataReportal, *Digital 2026: Algeria*, published 2025-11-08. https://datareportal.com/reports/digital-2026-algeria
- Ad reach, late 2025 (ad audiences, not monthly active users): Facebook 27.5 M, YouTube 25.4 M, TikTok 24.8 M (18+), Messenger 16.2 M, Instagram 13.5 M, Snapchat 9.78 M. Same source.
- NapoleonCat, October 2026, using a different method that counts higher: Facebook 35.1 M (55.8% men / 44.2% women), Instagram 15.8 M (52.3% / 47.7%), Messenger 29.0 M. The biggest age group on all three is 25-34 (Facebook 12.4 M). https://napoleoncat.com/stats/social-media-users-in-algeria/2025
  - Note: the two sources don't agree on totals. Quote a range, not one number.
- Telegram is the #2 communication app by downloads in Q4 2025, behind WhatsApp and ahead of Messenger. Weekly downloads fell from about 165K to 71K over the quarter, against WhatsApp's 216K to 122K. Source: Sensor Tower, Q4 2025 top 5 communication apps, Algeria. https://sensortower.com/blog/2025-q4-unified-top-5-communication-apps-units-dz-6070aae1241bc16eb81f5bab
  - Sensor Tower counts downloads, not users. We found no Telegram user count for Algeria (see "Not verified").

**Phones**
- Mobile OS share, October 2026: Android 84.17%, iOS 15.82%. Source: StatCounter. https://gs.statcounter.com/os-market-share/mobile/algeria
- Brand share, October 2026: Samsung 24.14%, Apple 15.82%, Xiaomi 15.17%, Oppo 12.71%, Realme 8.18%, Infinix 7.75%. Source: StatCounter. https://gs.statcounter.com/vendor-market-share/mobile/algeria
- Street prices in DZD (Mobolist Algeria, page undated, © 2026): Galaxy A05 4/64 22,000 · Galaxy A15 4/128 33,000 · Galaxy A16 4/128 33,000 · Galaxy A25 6/128 46,000 · Redmi Note 13 4G 6/128 34,000 · Redmi 14C 4/128 25,000 · Realme C61 4/128 24,000 · Infinix Hot 50i 6/128 23,000 · Infinix Smart 9 3/64 18,000. https://www.mobolist.net/fr/prices-list/algeria
  - Reading: a "normal" seller phone is a 4 GB RAM Android at 22,000-46,000 DA. That's the device to test on.

**Speed and data cost**
- Ookla median national speeds: mobile download 41.21 Mbps, fixed 37.86 Mbps. Source: DataReportal Digital 2026 (above).
- Algiers mobile speeds are above 100 Mbps since the 5G rollout, per an Ookla report cited by APS on 2026-04-24. The article gives no figures for other wilayas. https://www.aps.dz/en/algeria/education-technology/mod1cfhf-5g-rollout-delivers-marked-gains-for-national-mobile-network
- Algiers made the global top 50 for mobile speed, and a 2nd wilaya followed. Source: Horizons, May 2026, and the Algerie360 headline. https://www.horizons.dz/language/en/2026/05/algiers-jumps-into-global-top-50-for-mobile-internet-speed/
  - Reading: the median user outside Algiers doesn't get Algiers speeds. Test on "average 4G", not 5G.
- Mobilis data top-ups, official page: 1,000 DA = 10 GB/30 days, 2,000 DA = 25 GB/30 days, 6,000 DA = 80 GB/3 months. https://mobilis.dz/naviguiinternet
- Djezzy runs 24-hour flash offers such as 2 GB for 100 DA. Source: blog, 2026-02-18 **[weak source]**. https://allbestoffersnow.blogspot.com/2026/02/algeria-mobile-phone-offers.html
  - Reading: data is metered. A page that loads heavy images or autoplay video costs the user real money and patience.

**Exam-time blocking**
- During the baccalaureate (9-13 June 2024), ISPs blocked social media and messaging on exam days. WhatsApp anomalies were measured, and Algeria has had 16 such shutdown events since 2019. Source: Internet Society Pulse. https://pulse.internetsociety.org/en/shutdowns/internet-suspended-in-algeria-9-june-2024/ ; Dig.watch report. https://dig.watch/updates/algeria-resumes-annual-internet-shutdown-to-curb-exam-cheating
  - Reading: a service that depends on Telegram ingestion or on WhatsApp payment can stall for days each June.

---

## R2. Selling online: COD, returns, delivery, sourcing, margins, ads

**Cash on delivery and the market**
- About 90% of online transactions are settled cash on delivery. Online payments for goods are 0.8% of total transactions. B2C e-commerce was about 0.8% of GDP in 2023, and registered e-commerce businesses have grown about 92% a year since 2020. Source: UNCTAD, *Algeria eTrade Readiness Assessment* (2025, data to end-2024). https://unctad.org/publication/algeria-etrade-readiness-assessment
- Other COD shares in circulation: 95% (AlgeriaTech, 2026-05-23, **[unsourced claim]**) https://algeriatech.news/algeria-ecommerce-cod-digital-payment-shift-25-percent-growth-2026/ and "over 85%" (AlgeriaTech citing EcommMaps, 2026-05-23). https://algeriatech.news/algeria-digital-economy-social-commerce-facebook-tax-formalization-2026/
- Market size about $1.9 B in 2023 (UNCTAD estimate quoted by GAAN), and more than 42 M parcels a year. Sources: Algerie360, 2025-09-26 https://www.algerie360.com/le-e-commerce-en-algerie-franchit-le-cap-des-19-milliard-de-dollars/ and 2025-12-10 https://www.algerie360.com/e-commerce-letat-veut-mettre-de-lordre-dans-un-marche-chaotique/
- Two frequent buyer-side scams: receiving a different product with no recourse, and paying a deposit for an order that never ships. Source: TSA, 2025-03-07. https://www.tsa-algerie.com/e-commerce-en-algerie-mefiez-vous-de-ces-2-arnaques-frequentes/

**Returns and confirmation** (no measured data found; all of this is vendor talk)
- "Industry average return rate 25-35%, best stores 8-15%". Confirmation calls cut refusals 25-35%. Unfitted clothing returns 35-50%. Return reasons: impulse orders 40%, found cheaper 20%. Source: DZBuild blog, 2026-05-27 **[unsourced claim]**. https://dzbuild.com/blog/reduce-cod-return-rate-algeria
- "Refused COD deliveries 20-30% in high-return categories". Source: AlgeriaTech, 2026-05-23 **[unsourced claim]**.

**Delivery companies** (DZBuild table, 2026-05-19, "prices change, verify")
- Yalidine: Algiers ~400-500 DA, other wilayas ~500-700, stop-desk ~300-400, 58 wilayas.
- ZR Express: ~400-600 / ~500-750 / ~300-450, weaker in the south.
- Maystro: like Yalidine, 58 wilayas. Procolis: ~450-600 / ~550-800 / ~350-450.
- Merchant remittance takes 3-14 days, and Yalidine and Maystro usually pay weekly. https://dzbuild.com/blog/shipping-companies-algeria

**How sellers find products and wholesalers**
- El Eulma (Sétif) is "Algeria's largest wholesale market, over 20,000 shops", and "many El Eulma wholesalers already work with online sellers". Sellers search Facebook groups with "grossiste [produit] Algérie". Single-category groups with 10,000+ members are called the best sources. Local dropshipping platforms: Shipper, Kimland.dz, UltimateDZ, DropDZ. Source: DZBuild, 2026-05-26. https://dzbuild.com/blog/local-dropshipping-algeria
- El Hamiz (Algiers) is named for electronics, clothing and accessories, plus the Ghardaïa wholesale market and industrial zones. Source: YouTube video summary "Top 10 marchés de gros en Algérie", 2024-12-27. https://chaindesk.ai/tools/youtube-summarizer/afdl-10-aswaq-wmsadr-aljmlt-fy-aljzayr-top-10-marches-de-gros-en-algerie-pour-ecommerce-FYQ5OUbFv7I
- Hnaya says it indexes "أكثر من 460,000 منتج عند أكثر من 830 تاجر جملة", taken from Telegram channels and updated daily. That supports the premise that Telegram is a main channel for wholesale offers. Source: hnaya.me, accessed 2026-11-29. https://hnaya.me

**Margins and ad spend** (author estimates, not measured)
- Supplier cost is 40-60% of the selling price, delivery 450-600 DA, return fee 200-300 DA, ads 10-20% of price, target net 20-30%. Example: buy at 1,000 DA, sell at 2,500 DA. Source: DZBuild, 2026-05-26 **[unsourced claim]**.
- Meta "benchmarks for Algeria 2026": CPM 100-200 DZD, CPC 5-10 DZD, cost per purchase 500-1,500 DZD. Testing budget 5,000-10,000 DZD/day and scaling 20,000-50,000 DZD/day. Peak hours 20h-23h, after iftar in Ramadan. Ramadan budgets run +50-100%, and the rentrée targets parents aged 30-45. Source: DZBuild, 2026-05-05 **[unsourced claim; vendor blog]**. https://dzbuild.com/blog/meta-ads-algeria-guide

---

## R3. Payments: CCP, BaridiMob, Edahabia, trust

**Scale**
- End-2024 card counts: 15,605,882 Edahabia (+25%) and 4,239,021 CIB. Online there were 582 web merchants and 19.6 M card transactions. Mobile payments came to 58.5 M transactions, and P2P transfers to 36.2 M (+103%) worth 503.7 billion DZD. Source: GIE Monétique 2024 report via Algérie Eco, 2025-03-16. https://www.algerie-eco.com/2025/03/16/paiement-electronique-et-paiement-mobile-en-algerie-les-chiffres-de-2024/
  - Reading: sending money person-to-person by app is now a mass habit, and P2P doubled in one year. Paying a subscription by BaridiMob transfer is a familiar gesture. Paying a *business* by card is not (582 web merchants).
- BaridiMob has "more than six million registered subscribers". In November 2026 the app was "running slow for several days", Algérie Poste blamed peak load, and gave no fix date. Source: Algerie360, 2026-11-19. https://www.algerie360.com/baridimob-panne-algerie-poste-six-millions-abonnes/
- BaridiMob on Google Play: 3.2 stars, ~95.7k reviews, 10M+ downloads. Recent reviews: "Depuis quelques mois j'ai du mal à l'ouvrir et à accéder à mon compte" (2026-07-27), "Difficultés d'accès, déconnexions inopinées et répétées, lenteur d'exécution, non-envoi de SMS…" (2026-09-14). https://play.google.com/store/apps/details?id=ru.bpc.mobilebank.bpc
  - Reading: "pay by BaridiMob and send the receipt" can fail on the payment side through no fault of Lguitou, and the seller will still blame the service that asked for it.
- How Hnaya takes payment: "BaridiMob, then send the receipt by WhatsApp, and the subscription is activated". hnaya.me, accessed 2026-11-29.

**Fraud and distrust**
- In 2025 the DGSN recorded 13,204 cybercrime cases involving 7,815 people. Over 65% of victims are 18-35, only ~15% file a complaint, and the article names "fake listings... especially for wholesale goods or cheap smartphones". Source: Algerie360, 2026-04-11. https://www.algerie360.com/arnaques-en-ligne-en-algerie-une-hausse-inquietante-des-cas-signales/
- Algérie Poste warns that fraudsters pose as its agents to get card codes and OTPs. Source: Algerie360, 2026-06-27. https://www.algerie360.com/algerie-poste-met-en-garde-contre-une-nouvelle-vague-darnaques-visant-les-clients-de-baridimob/
- The gendarmerie handled 210 BaridiMob-related fraud cases from Jan to Sept 2024, with victims sending 10,000-100,000 DA. Source: Algerie360, 2024-09-25. https://www.algerie360.com/la-fraude-numerique-explose-plus-de-300m-de-centimes-detournees-via-lapplication-baridimob/
- Prepay scams on Facebook: the buyer pays and sends the receipt, gets back a "stamped" copy, and the goods never come. Quote: "Ils arnaquent les gens sur Facebook, vous leur versez de l'argent", and "tout avait l'air réglo, il n'y avait rien qui pouvait semer le doute". Source: Algerie360, 2022-02-09 (older, but it describes the exact pay-then-receipt pattern Lguitou uses). https://www.algerie360.com/vente-en-ligne-en-algerie-les-arnaques-se-multiplient
- Paying for a digital service, in practice: Facebook pages sold Paysera Visa cards (used for online payments such as ads) for 3,500-3,700 DA paid into a CCP account, and many buyers never got the card. Source: Maghreb Émergent, 2021-09-21. https://maghrebemergent.news/fr/vente-de-cartes-bancaires-paysera-sur-facebook-halte-aux-arnaques/
  - Reading: the target user has probably already paid a stranger by CCP for a digital thing and been burned, or knows someone who was.
- Fake social media profiles, too-good prices, and phishing for Edahabia details are the main scam types, mostly on Facebook and Instagram. Source: Algerie360, 2024-06-18. https://www.algerie360.com/e-commerce-en-algerie-face-a-la-vague-des-arnaques-comment-se-proteger/

---

## R4. Language and reading habits

- Algerian user comments are written in both Arabic script and Latin script, often code-switched. A research corpus had to annotate the same comments in Latin, Arabic and code-switched layers. Source: Touileb & Barnes, arXiv 2105.07400, 2021. https://arxiv.org/abs/2105.07400
- A 2025 dataset of 45,000 YouTube comments in Algerian dialect from 30+ media channels shows Darija is the default for public commenting. Source: Benmounah & Boulesnane, arXiv 2512.19543, 2025-12-22. https://arxiv.org/abs/2512.19543v1
- Hnaya's main interface is Arabic, with French and English descriptions, and it accepts searches "in Arabic, Darija, or French". hnaya.me, accessed 2026-11-29.
- Real user reviews of Algerian apps (R5) are written mostly in French, with weak spelling ("J aime pasl application", "application sa marche pas"). People write fast and loose. Long text won't be read.
- "80% prefer Arabic ads" **[unsourced claim]**. Source: DZBuild, 2026-05-05.

---

## R5. What Algerians say about local apps and platforms

- **Ouedkniss** (Google Play: 3.8 stars, 21.6k reviews, 1M+ downloads): "depuis la nouvelle mise à jour le 25/10/2026 application sa marche pas" (2026-10-27). "L'interface de l'application doit être plus conviviale" (2026-11-13). "Application populaire mais toujours sous un design très classique et sans mise à niveau" (2022-10-23). https://play.google.com/store/apps/details?id=com.ouedkniss.ouedkniss
- **Ouedkniss on Trustpilot** (1.9/5, 18 reviews, small sample): "Des annonces vieilles jamais effacées" (2025-03-09). "Fausses annonces, faux mails, faux téléphone" (2025-01-29). An ad was removed "sans la moindre explication" and the user got "aucune réponse" (2025-12-16). "C'est vraiment l'anarchie" (2026-04-07). https://ch.trustpilot.com/review/ouedkniss.com
  - Directly relevant: stale offers and fake phone numbers are the two things a wholesale aggregator can get wrong.
- **Yassir** (Google Play: 4.1 stars, ~217k reviews, 10M+): "ça prend un peu trop de temps" (2026-08-19), "Je déconseille donc fortement cette app" (2026-07-05), "un réel manque de coordination" (2026-07-19). https://play.google.com/store/apps/details?id=com.yatechnologies.yassir_rider
- **BaridiMob**: see R3. Recurring complaints are slowness, disconnections, and SMS/OTP not arriving.
- Patterns across these reviews:
  1. An update that breaks the app gets 1 star the same week.
  2. Old or fake listings destroy trust in the whole platform.
  3. Silence from support ("aucune réponse") is a reason to leave.
  4. Slowness is mentioned even by users who like the app.

---

## R6. Competitor: hnaya.me (from its own page, accessed 2026-11-29)

- "Hnaya Source": wholesale offers gathered from Telegram, "460,000+ products at 830+ wholesalers", updated daily.
- Search by product photo, by **screenshot of a Facebook/Instagram ad**, or by name in Arabic, Darija or French. Results show each wholesaler's price and post date, sortable from cheapest. It doesn't sell or deliver. It connects you to the wholesaler on WhatsApp or Telegram.
- Plans:
  - Free: all offers and prices, 20 photo searches/day, **no wholesaler contact**.
  - Starter: 1,000 DA/month, adds phone and channel.
  - Pro: 2,900 DA/month, contacts plus 200 photo searches/day.
- Payment: BaridiMob, then the receipt over WhatsApp, then manual activation.
- No testimonials, no user count, and no third-party reviews found (see "Not verified").

---

## R7. Legal and formalization (what a seller may worry about)

- The 2018 e-commerce law requires online sellers to register with the CNRC and online markets to host in Algeria. It also bans online purchases from abroad by citizens. Source: US Trade.gov Country Commercial Guide, published 2023-01-31, changed 2025-04-10. https://trade.gov/country-commercial-guides/algeria-ecommerce
- In December 2025 the Minister of Trade announced a new dedicated e-commerce law to prevent a "marché virtuel chaotique" and bring informal sellers into the formal circuit. Source: Algerie360, 2025-12-10 (link in R2).
- Draft Finance Bill 2027 (PLF, Art. 17): platforms that connect sellers and buyers would have to declare sellers' identities, transaction counts and amounts to the DGI each year, under a 1,000,000 DA fine. It's a proposal, not adopted as of 2026-10-13, and it's unclear whether social media sales are in scope. Source: Algerie360, 2026-10-13. https://www.algerie360.com/vente-en-ligne-algerie-plf-2027-amende-1-million-da/
  - Reading: a mostly informal seller who hears "this platform shares data with the tax office" may refuse to sign up. If Lguitou ever falls under this rule, that's a real trust and adoption question.
- The auto-entrepreneur status covers digital services, not physical-goods resellers. Source: AlgeriaTech, 2026-05-23 (link in R2). Most COD resellers can't use it, so many stay informal.

---

## Not verified (don't treat these as facts)

1. **Confirmation rate** for Algerian COD orders: no measured figure found. The only numbers are vendor-blog guesses.
2. **Real return/refusal rates**: only unsourced ranges (20-35%). No survey or carrier data.
3. **Telegram user count** in Algeria: Statista page blocked. Only download ranks are known (R1).
4. **Shares of Arabic-script vs Latin "arabizi" vs French** in seller conversations: no study with percentages found.
5. **Literacy**: one aggregator (theglobaleconomy.com, citing UNESCO) gives youth literacy at 74.03% for 2019. That conflicts with other commonly cited figures, and we couldn't open the UNESCO source to settle it. Don't use it.
6. **Reviews or complaints about hnaya.me**: none found on the web (Play Store, Trustpilot, forums). Hnaya's own user count, conversion and churn are unknown.
7. **Facebook group names and member counts** for wholesalers: only the generic claim "10,000+ member groups" (DZBuild).
8. **How sellers pay for Meta ads today** (agency accounts, dollar cards, exchange rate): no 2025-2026 source. Only the 2021 Paysera scam article.
9. **Using flexy (airtime) to pay for subscriptions**: no source found.
10. **Ramadan/Eid uplift** in Algerian e-commerce: no Algerian figure. Morocco/UAE/Saudi data exist but don't transfer.
11. **Speeds outside Algiers by wilaya**: only the national median and the Algiers figure.
12. **Whether 2025 and 2026 bac exams also had social media blocks**: not confirmed in this session. 2024 is confirmed.
13. **Number of online sellers in Algeria**: AlgeriaTech says "about 200,000 outside formal payment infrastructure" **[unsourced claim]**. There's no official CNRC count of e-merchants in the sources we read.
14. **Typical orders/day and ad budget for a mid seller**: no survey. The persona values are assumptions inside the DZBuild ranges and are labelled as such in the agent file.

## How to update
- Replace any [unsourced claim] with a real number as soon as one exists: Lguitou beta interviews, carrier data, or a survey of the first 100 sign-ups.
- Real seller interviews in `docs/research/` always beat this file and the simulated tester.
