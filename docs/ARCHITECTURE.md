# Architecture

## Vue d'ensemble

```text
Navigateur
   │  HTTP
   ▼
quizsite.urls ──► quiz.views ──► quiz.services ──► quiz.models (ORM)
   │                 │                 │
   │                 │                 └── sélection aléatoire, calcul des scores
   │                 └── session Django (état de la partie)
   ▼
templates + static (CSS / JS)
```

Les vues restent volontairement minces : validation des entrées, redirections
et rendu. La logique de jeu vit dans `quiz/services.py`, ce qui permet de la
tester sans passer par HTTP.

## État d'une partie

L'état est stocké côté serveur dans la session Django, sous une clé unique :

- `solo_round` : questions tirées, index courant, score, réponses données,
  correction en attente ;
- `duel_round` : questions, index, tour courant, scores et noms des joueurs.

Ce choix évite de faire confiance au navigateur et empêche de modifier le score
côté client. En contrepartie, une partie est liée à un navigateur (cookie de
session). Pour un duel multi-appareils, il faudra persister l'état en base et
passer par WebSockets.

## Flux d'une partie solo

1. `GET /` affiche les thèmes disponibles.
2. `POST /start/` valide le thème, tire 10 questions actives et initialise la
   session, puis redirige vers `/round/`.
3. `GET /round/` affiche la question courante et démarre le minuteur.
4. `POST /round/` enregistre la réponse, calcule la correction et redirige
   (pattern Post/Redirect/Get) pour éviter le double comptage.
5. `POST /round/next/` efface la correction et avance d'une question.
6. À la fin, le score est affiché et l'état de session est supprimé.

Le duel suit le même principe : chaque réponse fait avancer le tour, et
l'index n'avance qu'après la réponse du joueur 2.

## Décisions de conception

- **Settings découpés** : `base.py` commun, `dev.py` permissif, `prod.py`
  sécurisé et strict sur les variables d'environnement.
- **Configuration par environnement** : `.env` en local, variables injectées
  par la plateforme en production. Aucun secret dans le dépôt.
- **Fichiers générés ignorés** : `db.sqlite3`, `staticfiles/`, `__pycache__/`
  ne sont plus versionnés.
- **Données de démonstration versionnées** : `quiz/seed_data.py` est une
  donnée applicative ; le chargement passe par une commande idempotente.
- **Timer en JavaScript séparé** : le code est partagé par les modes solo et
  duel, et le HTML reste lisible.
- **Sécurité** : CSRF sur tous les POST, cookies `HttpOnly`/`SameSite`,
  redirection HTTPS, HSTS et cookies sécurisés en production.
- **Sonde `/healthz/`** : vérifie la connexion à la base pour les orchestrateurs.

## Points d'extension

| Besoin | Emplacement recommandé |
|---|---|
| Nouveau mode de jeu | `quiz/services.py` + vue dédiée |
| Nouveau champ de question | `quiz/models.py` + migration + admin |
| Nouvelle donnée de démo | `quiz/seed_data.py` |
| Nouveau thème visuel | variables CSS dans `quiz/static/quiz/styles.css` |
| API | nouvelle app `api/` avec DRF |
| Temps réel | Django Channels + Redis |
