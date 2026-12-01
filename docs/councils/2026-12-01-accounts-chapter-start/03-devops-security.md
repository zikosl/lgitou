**DevOps/Security**

- P1 yes b chorout: OTP 6 arqam, 10 min, 5 essais (atomique, Postgres), 3 codes/h l email + cap global, HMAC (clé f env). Session 256 bit, expiry, rotation, logout. CSRF: Lax + check `Origin` f kol POST. `OTP_DEV_PRINT` default off, mamnou3 f production.
- P2 yes: cookie yetmse7, machi anti-farming kafi; 7edd comptes Free l device.
- P3 yes: valeur ghalta = on; off f production = boot yfchel.
- P4 yes: reserve atomique qbel recherche, refund ila bla offre jdida. Redis mtfi: fail-open + limiter memoire + alerte; OTP ma y3tamedch 3lih.
- P5 yes.
- P6 tbeddil: référence, bla snapshot contact (removal jomladji). WhatsApp men env.
- P7 yes: URL bla kalimat recherche, token CAPI ghir f serveur.

Akbar khatar: OTP brute force. Zid: proxy Next y5elli IP = 127.0.0.1; `X-Forwarded-For` ta3 client ma ntiqouch fih.

Test: 50 vérifications OTP ghalta f nafs l we9t, ghir 5 yetqeyymou.

Sout: mwafe9 b chorout.
