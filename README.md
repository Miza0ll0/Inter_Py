# Quiz interactif — Django

Application de quiz en français avec deux modes de jeu : **solo** et **duel**.
Chaque question est chronométrée et corrigée avec une explication.

## Fonctionnalités

- **Mode solo** : 10 questions aléatoires, correction immédiate, score final.
- **Mode duel** : deux joueurs répondent à tour de rôle sur les mêmes questions.
- **Minuteur** : 15 secondes par question, soumission automatique.
- **Thèmes et difficultés** : filtrage par thème, niveaux facile / moyen / difficile.
- **Administration** : gestion des questions via Django Admin.
- **Jeu de démonstration** : 36 questions réparties sur 7 thèmes, chargées par commande.
- **Interface responsive** : thème sombre, utilisable sur mobile.

## Stack technique

| Élément | Choix |
|---|---|
| Langage | Python 3.11+ |
| Framework | Django 5.2 LTS |
| Base de données | SQLite en local, PostgreSQL en production |
| Fichiers statiques | WhiteNoise |
| Serveur d'application | Gunicorn (WSGI) |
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
| `SECURE_SSL_REDIRECT` | Redirection HTTPS | `True` en prod |
| `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` | Cookies HTTPS uniquement | `True` en prod |

En production, `SECRET_KEY` et `ALLOWED_HOSTS` sont **obligatoires** : le
démarrage échoue explicitement s'ils manquent.

## Commandes utiles

```bash
# Charger / mettre à jour les questions de démonstration
python manage.py seed_questions
python manage.py seed_questions --update   # met à jour les questions existantes
python manage.py seed_questions --flush    # repart de zéro

# Base de données
python manage.py migrate
python manage.py makemigrations --check --dry-run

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
├── Procfile                      # Heroku / Render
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
│   ├── views.py                  # sonde /healthz/
│   ├── wsgi.py
│   └── asgi.py
│
├── quiz/                         # application métier
│   ├── models.py                 # Question
│   ├── forms.py                  # formulaires de démarrage
│   ├── services.py               # logique des parties (solo / duel)
│   ├── constants.py              # taille de partie, durée du timer
│   ├── views.py                  # vues HTTP fines
│   ├── urls.py
│   ├── admin.py
│   ├── seed_data.py              # 36 questions de démonstration
│   ├── management/commands/
│   │   └── seed_questions.py
│   ├── migrations/
│   ├── static/quiz/
│   │   ├── styles.css
│   │   └── timer.js
│   ├── templates/quiz/
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── round.html
│   │   ├── duel.html
│   │   └── partials/
│   └── tests/                    # 47 tests
│
├── templates/                    # pages d'erreur 403 / 404 / 500
├── docs/ARCHITECTURE.md
├── db.sqlite3                    # local, ignoré par Git
└── staticfiles/                  # généré, ignoré par Git
```

## Tests et qualité

```bash
pytest                 # 47 tests (modèles, formulaires, services, vues, commande)
ruff check .           # lint
pre-commit install     # hooks avant chaque commit
```

La CI GitHub Actions exécute le lint, vérifie les migrations, contrôle la
configuration de production puis lance les tests sur Python 3.13.

## Déploiement

### PaaS (Heroku, Render, Railway…)

Le `Procfile` contient :

```text
release: python manage.py migrate --noinput --settings=quizsite.settings.prod
web: gunicorn quizsite.wsgi --log-file -
```

Variables minimales à configurer : `SECRET_KEY`, `ALLOWED_HOSTS`,
`DATABASE_URL`, `CSRF_TRUSTED_ORIGINS`. La sonde de disponibilité est
`/healthz/`.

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
- [ ] `/healthz/` supervisé.

## Améliorations proposées (roadmap)

1. **Persister les parties** : modèles `Game`, `GameQuestion` et `Answer` pour
   un historique et un classement global.
2. **Comptes joueurs** : profils, avatars et statistiques personnelles.
3. **Duel en ligne réel** : Django Channels + Redis pour deux navigateurs
   distincts (le duel actuel se joue sur le même écran).
4. **API REST** : Django REST Framework pour une application mobile.
5. **Mode entraînement** : révision par thème et répétition espacée.
6. **Accessibilité** : audit WCAG, navigation clavier, contrastes.
7. **Observabilité** : Sentry, logs structurés, métriques.
8. **Sécurité** : limitation de débit, CSP, rotation des secrets.
9. **Performance** : cache Redis, index complémentaires, pagination admin.
10. **Internationalisation** : anglais, puis autres langues.

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) : flux d'une partie et
  décisions de conception.
- [`TUTORIEL.md`](TUTORIEL.md) : guide pédagogique Django.
- [`GUIDE_RAPIDE.md`](GUIDE_RAPIDE.md) : aide-mémoire.

## Licence

Projet à vocation éducative.
