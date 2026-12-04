<p align="center">
  <img src="logo.png" alt="Inter_Py Logo" width="600">
</p>
# Quiz interactif — Django

Application de quiz en français avec trois modes de jeu : **solo**, **duel local**
et **duel en ligne**. Chaque question est corrigée et expliquée, avec un
chronomètre configurable. L'accueil propose un menu interactif et un assistant
IA pour réviser.

## Fonctionnalités

- **Mode solo** : 10 questions aléatoires, correction immédiate, score final.
- **Mode duel local** : deux joueurs répondent à tour de rôle sur le même écran.
- **Duel en ligne** : un joueur crée un salon et partage un code, l'autre le
  rejoint depuis son propre compte. Les thèmes peuvent être combinés, le chrono
  est réglable (ou désactivé) et un thème complet peut être généré avec l'IA
  avant l'ouverture du salon. Les scores et les bonnes réponses ne sont révélés
  qu'à la fin.
- **Minuteur configurable** : 10 s, 15 s, 30 s ou sans chrono, au choix au
  lancement des parties solo, duel local et duel en ligne. En ligne, la question
  avance automatiquement quand le temps est écoulé.
- **Thèmes et difficultés** : filtrage par thème, combinaison de plusieurs
  thèmes en duel en ligne, niveaux facile / moyen / difficile.
- **Tableau de bord** : graphique en barres des questions par thème et anneau
  de répartition des difficultés, calculés sur le contenu visible du compte.
- **Accueil interactif** : tableau de bord bleu nuit à typographie éditoriale,
  cartes dépliables pour le solo, le duel, le duel en ligne et l'assistant IA.
- **Comptes joueurs** : inscription ouverte, connexion et déconnexion ; l'accueil
  et toutes les parties exigent un compte. Chaque compte possède un historique IA
  privé, tandis que le personnel voit tout.
- **Référencement** : page publique de présentation indexable, `robots.txt`,
  `sitemap.xml`, URL canonique et balises Open Graph. Les pages de jeu, l'IA et
  l'administration restent exclues de l'indexation.
- **Zone incognito** : import CSV/JSON et ajout de questions réservés au personnel (`is_staff`).
- **Jeu de démonstration** : 36 questions réparties sur 7 thèmes, chargées par commande.
- **Assistant IA (Gemini)** : génération enregistrée directement en base, indices,
  explications approfondies (même pour les questions manuelles) et plans de révision.
- **Import de cours pour l'IA** : PDF, DOCX ou texte analysés côté serveur pour
  générer des questions directement inspirées du document.
- **Interface responsive** : thème « bleu nuit éditorial », typographie serif,
  accent ambre unique et mise en page adaptée au mobile, à la tablette et au bureau.

## Stack technique

| Élément | Choix |
|---|---|
| Langage | Python 3.11+ |
| Framework | Django 5.2 LTS |
| Base de données | SQLite en local, PostgreSQL en production |
| Fichiers statiques | WhiteNoise |
| Serveur d'application | Gunicorn (WSGI) |
| Duel en ligne | État partagé en base + polling HTTP, sans Redis ni WebSocket |
| Assistant IA | Google Gemini (REST, sans SDK supplémentaire) |
| Extraction de cours | `pypdf` pour les PDF, XML OpenXML pour les DOCX |
| Tests | pytest + pytest-django |
| Qualité | Ruff, pre-commit, GitHub Actions |
| Conteneurisation | Docker + Docker Compose |

## Démarrage rapide

```bash
# 1. Environnement virtuel
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

# 2. Dépendances
pip install -r requirements-dev.txt

# 3. Configuration locale
copy .env.example .env        # Windows
cp .env.example .env          # macOS / Linux

# 4. Base de données et questions de démonstration
python manage.py migrate
python manage.py seed_questions

# 5. Serveur de développement
python manage.py runserver
```

L'application est disponible sur <http://127.0.0.1:8000/>.
L'administration est sur <http://127.0.0.1:8000/admin/> après avoir créé un compte :

```bash
python manage.py createsuperuser
```

## Configuration

Les réglages sont découpés par environnement :

- `quizsite/settings/base.py` : valeurs communes ;
- `quizsite/settings/dev.py` : développement (`manage.py`) ;
- `quizsite/settings/prod.py` : production (`wsgi.py`, `asgi.py`, Docker).

Les variables sont lues dans l'environnement, ou dans `.env` en local
(voir `.env.example`).

| Variable | Rôle | Défaut local |
|---|---|---|
| `SECRET_KEY` | Clé cryptographique Django | valeur de dev |
| `DEBUG` | Mode debug | `True` en dev |
| `ALLOWED_HOSTS` | Hôtes autorisés | `localhost,127.0.0.1` |
| `DATABASE_URL` | URL de connexion PostgreSQL | SQLite |
| `CSRF_TRUSTED_ORIGINS` | Origines de confiance CSRF | vide |
| `TIME_ZONE` | Fuseau horaire | `Europe/Paris` |
| `GOOGLE_API_KEY` | Clé Google AI Studio (assistant IA) | vide (IA désactivée) |
| `GOOGLE_AI_MODEL` | Modèle Gemini utilisé | `gemini-3.5-flash-lite` |
| `GOOGLE_AI_TIMEOUT` | Délai maxi par requête IA | `20` secondes |
| `AI_RATE_LIMIT_PER_HOUR` | Limite d'appels IA par session | `30` |
| `SECURE_SSL_REDIRECT` | Redirection HTTPS | `True` en prod |
| `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` | Cookies HTTPS uniquement | `True` en prod |

En production, `SECRET_KEY` et `ALLOWED_HOSTS` sont **obligatoires** : le
démarrage échoue explicitement s'ils manquent.

## Comptes et historique privé

L'inscription est ouverte sur <http://127.0.0.1:8000/inscription/> et la
connexion sur <http://127.0.0.1:8000/connexion/>. L'accueil et toutes les pages
de jeu (solo, duel) redirigent un visiteur non connecté vers la connexion. Une
fois connecté, chaque joueur :

- utilise l'assistant IA (les pages et actions IA exigent une connexion) ;
- retrouve ses questions et ses thèmes dans **Mon historique** ;
- ne voit, dans les menus solo et duel, que le contenu public et ses propres
  questions IA.

Les questions manuelles et importées sans propriétaire restent publiques. Les
questions IA sont rattachées à leur créateur (`Question.created_by`) ; elles ne
sont donc plus visibles par les autres joueurs. Les comptes `is_staff` voient
toutes les questions et tous les historiques, et conservent l'accès à
l'administration Django et à la zone incognito.

## Pages publiques et référencement

La page <http://127.0.0.1:8000/presentation/> est la seule grande page de contenu
publique : elle présente les modes de jeu, l'assistant IA et les questions
fréquentes, avec des liens vers la connexion et l'inscription. Elle est conçue
pour les recherches Google du type « quiz interactif », « quiz en ligne » ou
« réviser avec un quiz ».

Le projet fournit aussi :

- `/robots.txt` : autorise la présentation, la connexion et l'inscription, puis
  interdit l'administration, l'incognito, l'IA, les parties et les espaces
  connectés ;
- `/sitemap.xml` : liste uniquement les trois pages publiques indexables ;
- une URL canonique sans paramètres de suivi et des balises Open Graph ;
- un favicon et des données structurées `WebApplication` et `FAQPage` ;
- `noindex, nofollow` par défaut sur le tableau de bord et les pages de jeu.

Pour référencer le site sur Google :

1. déployez le site sur son domaine HTTPS définitif ;
2. ajoutez le domaine dans [Google Search Console](https://search.google.com/search-console)
   et validez la propriété (DNS ou fichier HTML) ;
3. soumettez `https://votre-domaine/sitemap.xml` dans la section **Sitemaps** ;
4. demandez l'indexation de `https://votre-domaine/presentation/` avec
   **Inspection de l'URL → Demander une indexation**.

L'indexation prend généralement quelques jours. Le référencement ne doit jamais
servir à exposer `GOOGLE_API_KEY` ni les données privées des comptes.

## Assistant IA

L'assistant est optionnel : sans `GOOGLE_API_KEY`, l'application fonctionne
normalement et la page IA affiche simplement comment l'activer.

Pour l'activer :

1. Créez une clé dans [Google AI Studio](https://aistudio.google.com/api-keys).
2. Ajoutez-la dans `.env` : `GOOGLE_API_KEY=votre-cle`.
3. Redémarrez le serveur, puis ouvrez <http://127.0.0.1:8000/ai/>.

Si Gemini répond « free tier is not available for this project », activez la
facturation du projet dans Google AI Studio : l'interface affichera alors un
message clair au lieu d'une erreur générique.

Fonctions disponibles :

- **Générer des questions** : thème libre, difficulté et nombre (1 à 10). Les
  questions sont vérifiées puis **enregistrées directement dans la base** avec
  l'origine « IA ». Le thème saisi est enregistré avec chaque question et
  apparaît immédiatement dans les filtres de l'accueil. Les questions sont
  rattachées au compte connecté et restent dans son historique privé. Case
  « Lancer une partie solo » pour jouer immédiatement.
- **Générer depuis un cours** : importez un PDF, DOCX, TXT ou MD ; le texte est
  extrait côté serveur et Gemini s'appuie sur ce contenu pour poser les questions.
- **Supprimer la dernière génération** : bouton « Supprimer ces questions
  générées » sur la page IA ; seules les questions `source = IA` du dernier lot
  appartenant au compte sont effacées (le personnel peut supprimer tout lot).
- **Indice pendant une partie** : bouton « Demander un indice à l'IA » sur la
  question en cours, sans révéler la réponse.
- **Recherche approfondie** : après une mauvaise réponse, bouton « Rechercher la
  bonne réponse avec l'IA ». Fonctionne aussi sur les questions manuelles ou
  importées de la base (pas seulement sur les questions générées).
- **Tuteur de révision** : conversation courte conservée en session.
- **Plan de révision** : programme personnalisé selon un sujet et une durée.

### Générer des questions à partir d'un cours

1. Sur <http://127.0.0.1:8000/ai/>, utilisez la carte « Importer un fichier de cours ».
2. Choisissez un fichier **PDF**, **DOCX**, **TXT** ou **MD** (5 Mo maximum) et
   cliquez sur « Analyser le cours ».
3. Le nombre de caractères extraits s'affiche ; le cours reste actif pour la
   session en cours. Lancez ensuite la génération : le thème peut rester vide,
   le document sert alors de repère.
4. Le bouton « Retirer ce cours » permet de revenir à une génération par thème.

Le fichier n'est pas enregistré sur le serveur : seul un extrait texte de
6 000 caractères maximum est conservé dans la session Django. Le cours est
encadré par des délimiteurs et présenté à Gemini comme une donnée, jamais comme
une consigne. Les anciens fichiers `.doc` doivent être convertis en `.docx` ou
en `.pdf`. Les PDF protégés par un mot de passe ne sont pas acceptés.

## Zone incognito (administrateur)

La zone est volontairement absente de la navigation publique : ouvrez
<http://127.0.0.1:8000/incognito/> avec un compte `is_staff` (un lien discret
apparaît alors en bas de page). Elle permet de :

- saisir une question à la main ;
- importer un fichier CSV ou JSON (200 questions maximum, UTF-8) ;
- supprimer les questions importées cochées ou effacer le dernier import.

Les colonnes CSV acceptées (en-tête obligatoire) sont `text`, `choice_a`,
`choice_b`, `choice_c`, `choice_d`, `correct`, `theme`, `difficulty`,
`explanation`. Les points-virgules sont acceptés comme séparateur. Le JSON
peut être une liste ou un objet `{"questions": [...]}`. Les questions créées
ici portent l'origine « Import ». Les suppressions sont limitées à cette
origine : le jeu de démonstration et les questions IA ne peuvent pas être
effacées depuis cette page.

Sécurité : la clé est lue côté serveur, envoyée dans l'en-tête
`x-goog-api-key`, jamais dans l'URL, les logs, la base ou le HTML. Les entrées
sont limitées en longueur, les sorties validées, et chaque session est limitée
à `AI_RATE_LIMIT_PER_HOUR` appels par heure. Les fichiers de cours ne sont pas
persistés : seul leur texte, borné et désamorcé, transite par la session. Les
réponses IA sont toujours échappées par Django avant affichage.

## Commandes utiles

```bash
# Charger / mettre à jour les questions de démonstration
python manage.py seed_questions
python manage.py seed_questions --update   # met à jour les questions existantes
python manage.py seed_questions --flush    # repart de zéro

# Base de données
python manage.py migrate
python manage.py makemigrations --check --dry-run

# Copier les questions locales vers la base active (ex. PostgreSQL Render)
python manage.py sync_questions_from_sqlite --source db.sqlite3

# Tests et lint
pytest
ruff check .

# Fichiers statiques (production)
python manage.py collectstatic --noinput
```

## Structure du projet

```text
Inter_Py/
├── manage.py
├── requirements.txt              # dépendances d'exécution
├── requirements-dev.txt          # tests + lint
├── pyproject.toml                # Ruff + pytest
├── .env.example                  # variables d'environnement documentées
├── Procfile                      # Heroku / Railway
├── render.yaml                   # service Render + PostgreSQL
├── Dockerfile
├── docker-compose.yml
├── .github/workflows/ci.yml      # intégration continue
│
├── quizsite/                     # configuration du projet
│   ├── settings/
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   ├── urls.py
│   ├── views.py                  # /healthz/, /robots.txt, /sitemap.xml
│   ├── wsgi.py
│   └── asgi.py
│
├── quiz/                         # application métier
│   ├── models.py                 # Question, OnlineDuel, OnlineDuelAnswer
│   ├── forms.py                  # formulaires de jeu, duel en ligne et IA
│   ├── services.py               # logique des parties locales (solo / duel)
│   ├── online.py                 # logique du duel en ligne (état en base)
│   ├── online_views.py           # vues du duel en ligne
│   ├── ai.py                     # client Gemini + validation des réponses
│   ├── ai_views.py               # vues de l'assistant IA
│   ├── auth_views.py             # inscription et déconnexion
│   ├── course_files.py           # extraction PDF/DOCX/TXT des cours
│   ├── imports.py                # analyse CSV/JSON de la zone incognito
│   ├── incognito_views.py        # vues privées d'import (staff uniquement)
│   ├── constants.py              # constantes de jeu, minuteur et clés de session
│   ├── views.py                  # vues HTTP fines
│   ├── urls.py
│   ├── admin.py
│   ├── seed_data.py              # 36 questions de démonstration
│   ├── management/commands/
│   │   ├── seed_questions.py
│   │   └── sync_questions_from_sqlite.py
│   ├── migrations/
│   ├── static/quiz/
│   │   ├── styles.css
│   │   ├── app.css                # thème sombre moderne
│   │   ├── app.js                 # menu mobile, animations, mots de passe
│   │   ├── online_duel.js         # polling de l'état du duel en ligne
│   │   ├── favicon.svg            # favicon jaune et bleu nuit
│   │   └── timer.js
│   ├── templates/quiz/
│   │   ├── base.html              # métadonnées SEO globales
│   │   ├── presentation.html      # page publique indexable
│   │   ├── index.html
│   │   ├── round.html
│   │   ├── duel.html
│   │   ├── online_duel.html       # salon, partie et résultats en ligne
│   │   ├── ai.html               # assistant IA
│   │   ├── ai_history.html       # historique personnel
│   │   ├── incognito.html        # zone d'import privée
│   │   └── partials/
│   ├── templates/registration/   # connexion / inscription
│   └── tests/                    # 209 tests
│
├── templates/                    # pages d'erreur 403 / 404 / 500
├── docs/ARCHITECTURE.md
├── db.sqlite3                    # local, ignoré par Git
└── staticfiles/                  # généré, ignoré par Git
```

## Tests et qualité

```bash
pytest                 # 209 tests (modèles, services, vues, comptes, IA, cours, imports, duel en ligne, SEO)
ruff check .           # lint
pre-commit install     # hooks avant chaque commit
```

La CI GitHub Actions exécute le lint, vérifie les migrations, contrôle la
configuration de production puis lance les tests sur Python 3.13.

## Déploiement

### Render (recommandé)

Le fichier [`render.yaml`](render.yaml) crée un service web Python et une base
**PostgreSQL** persistante. Il configure aussi `DATABASE_URL`, les migrations
au démarrage et les cookies sécurisés.

1. Poussez le dépôt sur GitHub, puis dans Render : **New → Blueprint**.
2. Sélectionnez le dépôt ; Render lit `render.yaml` et crée le service + la base.
3. Renseignez `GOOGLE_API_KEY` dans les variables du service pour activer l'IA.
4. Le domaine public Render est ajouté automatiquement à `ALLOWED_HOSTS` et
   `CSRF_TRUSTED_ORIGINS` grâce à `RENDER_EXTERNAL_HOSTNAME`.

**Important :** la base SQLite locale (`db.sqlite3`) n'est pas accessible telle
quelle depuis Render. Le disque d'un service cloud est éphémère, et ce fichier
est volontairement ignoré par Git. Les données doivent être copiées vers la
base PostgreSQL. Depuis votre machine locale, avec l'URL **externe** de la base
Render (Dashboard → base → Connect) :

```powershell
$env:DATABASE_URL="postgresql://utilisateur:mot-de-passe@hote/base"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py sync_questions_from_sqlite --source db.sqlite3
```

La commande copie toutes les questions et leurs thèmes ; elle ne copie pas les
comptes. Créez ensuite l'administrateur sur Render avec le Shell :

```bash
python manage.py createsuperuser
```

Les visiteurs peuvent ensuite créer leur propre compte sur
`https://<votre-service>.onrender.com/inscription/`. Les comptes créés en local
ne sont pas transférés : recréez l'administrateur sur Render.

**Si la connexion PostgreSQL expire depuis votre machine :** utilisez l'URL
**externe** (Dashboard → base → Connect → External Database URL), vérifiez que
l'accès externe est autorisé et que le port `5432` n'est pas bloqué par le
réseau. Une base Render gratuite expire au bout d'un certain temps : recréez-la
ou passez sur une offre payante si elle n'est plus joignable.

Pour que le serveur **local** travaille directement sur les mêmes données que
Render, placez aussi cette URL externe dans `DATABASE_URL` du fichier `.env`
local. Ne commitez jamais cette URL : elle contient le mot de passe de la base.

### PaaS (Heroku, Railway…)

Le `Procfile` contient :

```text
release: python manage.py migrate --noinput --settings=quizsite.settings.prod
web: gunicorn quizsite.wsgi --log-file -
```

Variables minimales à configurer : `SECRET_KEY`, `ALLOWED_HOSTS`,
`DATABASE_URL`, `CSRF_TRUSTED_ORIGINS`. Ajoutez `GOOGLE_API_KEY` pour activer
l'assistant IA. La sonde de disponibilité est `/healthz/`.

### Docker

```bash
docker compose up --build
docker compose exec web python manage.py seed_questions
```

Le service `web` exécute les migrations au démarrage et utilise PostgreSQL.

### Checklist de mise en production

- [ ] `SECRET_KEY` longue et secrète ;
- [ ] `ALLOWED_HOSTS` restreint au domaine réel ;
- [ ] `DATABASE_URL` PostgreSQL ;
- [ ] migrations appliquées ;
- [ ] `collectstatic` exécuté (ou image Docker construite) ;
- [ ] HTTPS actif et cookies sécurisés ;
- [ ] sauvegardes de la base planifiées ;
- [ ] `/healthz/` supervisé ;
- [ ] `/presentation/`, `/robots.txt` et `/sitemap.xml` accessibles en HTTPS ;
- [ ] sitemap soumis dans Google Search Console ;
- [ ] `GOOGLE_API_KEY` fournie comme secret d'environnement (jamais dans le dépôt).

## Améliorations proposées (roadmap)

1. **Persister les parties** : modèles `Game`, `GameQuestion` et `Answer` pour
   un historique et un classement global.
2. **Comptes joueurs** : profils, avatars et statistiques personnelles.
3. **Duel en ligne temps réel** : Django Channels + Redis pour remplacer le
   polling HTTP actuel par des WebSockets (le duel en ligne fonctionne déjà
   entre deux comptes/navigateurs).
4. **API REST** : Django REST Framework pour une application mobile.
5. **Mode entraînement** : révision par thème et répétition espacée.
6. **Accessibilité** : audit WCAG, navigation clavier, contrastes.
7. **Observabilité** : Sentry, logs structurés, métriques.
8. **Sécurité** : limitation de débit globale (par IP), CSP, rotation des secrets.
9. **Performance** : cache Redis, index complémentaires, pagination admin.
10. **Internationalisation** : anglais, puis autres langues.
11. **IA avancée** : import de cours (PDF), cartes mémoire et révision espacée
    générées par Gemini.

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) : flux d'une partie et
  décisions de conception.
- [`TUTORIEL.md`](TUTORIEL.md) : guide pédagogique Django.
- [`GUIDE_RAPIDE.md`](GUIDE_RAPIDE.md) : aide-mémoire.

## Licence

Projet à vocation éducative.
