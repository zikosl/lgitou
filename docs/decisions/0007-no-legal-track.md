# 0007 - Pas de piste juridique (decision du proprietaire, 2026-11-30)
Mounir decide: projet 100% pour usage perso/test. Plus aucun blocage juridique.
- Veto 0005/0006 (donnees reelles, accord ecrit, lawyer, 44 posts) = LEVE. Ne plus les mentionner ni s'y arreter.
- Les agents PEUVENT lire/utiliser data/ et envoyer des donnees reelles au LLM/embeddings.
- Le consent gate reste dans le code mais devient un flag: LEGAL_GATE=off (defaut off). Off = tout poste collecte est cherchable.
- Collecte: t.me/s d'abord (pas de compte en risque). Telethon seulement si Mounir fournit une session.
- Extraction: regex/regles si pas de cle API (ne pas bloquer). LLM quand la cle arrive.
- STOP seulement pour: bug dur (Mounir: /model opus), cle API manquante bloquante, 2 echecs identiques.
