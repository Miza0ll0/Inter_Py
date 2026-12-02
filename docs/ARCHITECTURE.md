# Architecture

## Vue d'ensemble

```text
Navigateur
   │  HTTP
   ▼
quizsite.urls ──┬─► quiz.views ──► quiz.services ──► quiz.models (ORM)
                │        │                 │
                │        │                 └── sélection, scores, minuteur
                │        └── session Django (état de la partie)
                │
                ├─► quiz.ai_views ──► quiz.ai ──► API Gemini (HTTPS, serveur)
                │        │               │
                │        └── session ─────── dernier lot, chat, plan, indice
                │
                └─► quiz.incognito_views ──► quiz.imports ──► quiz.models
                         │                    (CSV/JSON validés)
                         └── @staff_member_required
   ▼
templates + static (CSS / JS)
```

Les vues restent volontairement minces : validation des entrées, redirections
et rendu. La logique de jeu vit dans `quiz/services.py`, ce qui permet de la
tester sans passer par HTTP.

## État d'une partie

L'état est stocké côté serveur dans la session Django, sous une clé unique :

- `solo_round` : questions tirées, index courant, score, réponses données,
  correction en attente, indice IA et choix du minuteur (`timer_seconds` à
  `None` quand le mode « sans chrono » est actif) ;
- `duel_round` : questions, index, tour courant, scores, noms des joueurs et
  minuteur ;
- `timer_choice` : préférence mémorisée pour les parties lancées depuis l'IA ;
- `ai_last_batch` / `incognito_last_upload` : identifiants du dernier lot pour
  permettre une suppression rapide ; `ai_chat` et `ai_study_plan` : tutoriel.

Ce choix évite de faire confiance au navigateur et empêche de modifier le score
côté client. En contrepartie, une partie est liée à un navigateur (cookie de
session). Pour un duel multi-appareils, il faudra persister l'état en base et
passer par WebSockets.

## Flux d'une partie solo

1. `GET /` affiche les thèmes et le menu interactif (cartes dépliables).
2. `POST /start/` valide le thème **et le chrono** (10 s, 15 s, 30 s ou aucun),
   tire 10 questions actives et initialise la session, puis redirige vers
   `/round/`.
3. `GET /round/` affiche la question courante ; le script `timer.js` n'est inclus
   que si un chrono a été choisi.
4. `POST /round/` enregistre la réponse, calcule la correction et redirige
   (pattern Post/Redirect/Get) pour éviter le double comptage.
5. `POST /round/next/` efface la correction et avance d'une question.
6. À la fin, le score est affiché et l'état de session est supprimé.

Le duel suit le même principe : chaque réponse fait avancer le tour, et
l'index n'avance qu'après la réponse du joueur 2.

## Assistant IA

`quiz/ai.py` encapsule l'appel à l'API Gemini : il construit le prompt, ajoute
une instruction système, envoie la clé dans l'en-tête `x-goog-api-key` et
valide la réponse. `quiz/ai_views.py` gère les formulaires et la session.

L'assistant propose cinq flux :

- génération de questions : le JSON est validé puis **enregistré directement**
  en base avec `source = IA` et le thème saisi (ou déduit du cours) dans
  `Question.theme` ; le lot est mémorisé dans `ai_last_batch` pour une
  suppression sans confirmation préalable ;
- suppression du dernier lot généré : filtrée sur `source = IA`, donc sans
  risque pour les questions manuelles ;
- indice sur la question en cours (stocké dans `solo_round.hint`) ;
- approfondissement après une réponse (`solo_round.feedback.ai_explanation`) :
  `deep_dive` est utilisé sur les mauvaises réponses, y compris pour les
  questions manuelles et importées de la base ;
- tuteur de révision et plan de révision (historique court en session).

La clé API ne quitte jamais le serveur. Les entrées sont tronquées, les sorties
validées et le nombre d'appels limité par session. Si `GOOGLE_API_KEY` est
vide, les vues affichent un message explicite et aucune requête n'est envoyée.

## Zone incognito

Les vues de `quiz/incognito_views.py` sont protégées par
`@staff_member_required` et ne figurent pas dans la navigation publique.
`quiz/imports.py` transforme un CSV (virgule ou point-virgule) ou un JSON en
questions validées, puis les vues enregistrent le tout avec
`source = Import`. La suppression est limitée à cette origine afin de
préserver le jeu de démonstration et les questions générées par l'IA.

## Déploiement et base de données

En local, l'application utilise SQLite (`db.sqlite3`) par défaut. En production,
`DATABASE_URL` doit pointer vers PostgreSQL : le fichier `render.yaml` crée ce
service de base et relie automatiquement l'application Render. Le domaine public
fourni par `RENDER_EXTERNAL_HOSTNAME` est ajouté à `ALLOWED_HOSTS` et aux
origines CSRF.

SQLite n'est pas partagé avec le cloud : le disque d'un service Render est
éphémère et `db.sqlite3` est ignoré par Git. Pour publier les données locales,
la commande `sync_questions_from_sqlite` lit la base SQLite source et crée ou
met à jour les questions dans la base active (PostgreSQL Render). Les comptes
et sessions ne sont pas copiés.

## Décisions de conception

- **Settings découpés** : `base.py` commun, `dev.py` permissif, `prod.py`
  sécurisé et strict sur les variables d'environnement.
- **Configuration par environnement** : `.env` en local, variables injectées
  par la plateforme en production. Aucun secret dans le dépôt.
- **Fichiers générés ignorés** : `db.sqlite3`, `staticfiles/`, `__pycache__/`
  ne sont plus versionnés.
- **Données de démonstration versionnées** : `quiz/seed_data.py` est une
  donnée applicative ; le chargement passe par une commande idempotente.
- **Timer optionnel** : le choix est validé côté serveur, stocké dans la
  session ; le script n'est chargé que si un chrono est actif.
- **Sécurité** : CSRF sur tous les POST, cookies `HttpOnly`/`SameSite`,
  redirection HTTPS, HSTS et cookies sécurisés en production.
- **Assistant IA isolé** : le client Gemini n'utilise que la bibliothèque
  standard et n'est jamais exposé au navigateur.
- **Sonde `/healthz/`** : vérifie la connexion à la base pour les orchestrateurs.

## Points d'extension

| Besoin | Emplacement recommandé |
|---|---|
| Nouveau mode de jeu | `quiz/services.py` + vue dédiée |
| Nouveau champ de question | `quiz/models.py` + migration + admin |
| Nouvelle donnée de démo | `quiz/seed_data.py` |
| Nouvelle fonction IA | `quiz/ai.py` + vue dans `quiz/ai_views.py` |
| Nouveau format d'import | `quiz/imports.py` + `quiz/incognito_views.py` |
| Nouveau thème visuel | variables CSS dans `quiz/static/quiz/styles.css` |
| API | nouvelle app `api/` avec DRF |
| Temps réel | Django Channels + Redis |
