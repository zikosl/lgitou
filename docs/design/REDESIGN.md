# Redesign de l'accueil Lguitou

Source de verite visuelle: `home-prototype.html` (meme dossier). Ouvrir dans un navigateur pour voir le mouvement.

## Direction
- Monde: enseigne de souk, bleu outremer + jaune soufre + corail, ivoire pour les zones de lecture.
- Un seul moment fort: le hero 3D (cartes produits en orbite). Le reste reste sobre.
- Titres Lalezar, texte Readex Pro, chiffres DM Mono. Prix toujours en DA, isoles en LTR dans le texte RTL (isolate unicode).
- Mouvement: transform/opacity seulement, pas de contenu cache en attendant un scroll. `prefers-reduced-motion` coupe tout.

## Regles
- Ne pas copier le modele a l'identique: le porter en composants Next.js (ar/fr/en).
- Les noms, prix et resultats du modele sont des exemples, a remplacer par de vraies donnees ou a marquer "exemple".
- Garder les limites hebdo/mensuelles, le paiement RIP/CCP (activation 5-45 min, 08:00-24:00), et la logique des comptes.
- three.js: import dynamique, accueil seulement.
