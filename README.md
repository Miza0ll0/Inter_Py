<p align="center">
  <img src="logo.png" alt="Logo Quiz interactif" width="420">
</p>

# Quiz interactif — Django

Application de quiz en français avec trois modes de jeu : **solo**, **duel local** et **duel en ligne**. Chaque question est corrigée et expliquée, avec un chronomètre configurable. L’application inclut aussi un assistant IA, un suivi des visites (admin) et une page publique de présentation pour le référencement.

## Fonctionnalités

- **Mode solo** : 10 questions aléatoires, correction immédiate, score final.
- **Mode duel local** : deux joueurs répondent à tour de rôle sur le même écran.
- **Duel en ligne** : un joueur crée un salon et partage un code, l’autre le rejoint depuis son propre compte. Les thèmes peuvent être combinés, le chrono est réglable (ou désactivé) et un lot de questions IA privées peut être généré avant l’ouverture du salon. Les scores et les bonnes réponses ne sont révélés qu’à la fin.
- **Minuteur configurable** : 10 s, 15 s, 30 s ou sans chrono.
- **Thèmes et difficultés** : filtrage par thème, niveaux facile / moyen / difficile.
- **Tableau de bord** : statistiques des questions par thème et par difficulté.
- **Comptes joueurs** : inscription ouverte, connexion, déconnexion. L’accueil et les parties exigent un compte connecté.
- **Historique IA privé** : les questions générées par l’IA sont rattachées au compte qui les a créées.
- **Assistant IA (Gemini)** : génération de questions, indices, explications, plan de révision, génération depuis un cours (PDF/DOCX/TXT/MD).
- **Zone incognito (staff)** : ajout/import/suppression de questions réservés aux comptes `is_staff`.
- **Suivi des visites (admin)** : tableau `/admin-visites/` réservé au staff avec nombre de visites, IP, chemin, date, navigateur et graphique sur 30 jours.
- **Export / import de données (admin)** : export JSON et import JSON depuis `/admin-visites/` (utile pour migrer la base).
- **Page publique SEO** : page `/presentation/` indexable, plus `robots.txt` et `sitemap.xml`.
- **Interface responsive** : thème bleu nuit éditorial, accent ambre.

## Stack technique

| Élément | Choix |
|---|---|
| Langage | Python 3.11+ |
| Framework | Django 5.2 LTS |
| Base de données | SQLite en local, PostgreSQL en production |
| Fichiers statiques | WhiteNoise |
| Serveur d’application | Gunicorn (WSGI) |
| Duel en ligne | état partagé en base + polling HTTP |
| Assistant IA | Google Gemini (REST) |
| Tests | pytest + pytest-django |
| Qualité | Ruff, pre-commit, GitHub Actions |

## Démarrage rapide (local)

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

# 4. Base de données
python manage.py migrate
python manage.py seed_questions

# 5. Lancer le serveur
python manage.py runserver
```

Application : <http://127.0.0.1:8000/>

Créer un compte admin :

```bash
python manage.py createsuperuser
```

## Configuration

Réglages par environnement :

- `quizsite/settings/base.py` : valeurs communes
- `quizsite/settings/dev.py` : développement
- `quizsite/settings/prod.py` : production

Variables principales (`.env` en local, variables d’environnement en production) :

| Variable | Rôle | Défaut local |
|---|---|---|
| `SECRET_KEY` | Clé cryptographique Django | valeur de dev |
| `DEBUG` | Mode debug | `True` en dev |
| `ALLOWED_HOSTS` | Hôtes autorisés | `localhost,127.0.0.1` |
| `DATABASE_URL` | URL PostgreSQL | SQLite si absent |
| `CSRF_TRUSTED_ORIGINS` | Origines CSRF de confiance | vide |
| `GOOGLE_API_KEY` | Clé Google AI Studio (IA) | vide (IA désactivée) |
| `GOOGLE_AI_MODEL` | Modèle Gemini | `gemini-3.5-flash-lite` |
| `GOOGLE_AI_TIMEOUT` | Timeout IA (secondes) | `20` |
| `AI_RATE_LIMIT_PER_HOUR` | Limite d’appels IA / session | `30` |
| `SECURE_SSL_REDIRECT` | Redirection HTTPS | `True` en prod |
| `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` | Cookies HTTPS | `True` en prod |

En production, `SECRET_KEY` et `ALLOWED_HOSTS` sont obligatoires.

## Base de données (PostgreSQL / Aiven)

Le projet utilise `DATABASE_URL`. Si `DATABASE_URL` est absent, Django utilise SQLite en local.

### Utiliser Aiven PostgreSQL

1. Créer un service PostgreSQL sur Aiven.
2. Copier la **Service URI** (elle contient `sslmode=require`).
3. Définir la variable d’environnement :

```env
DATABASE_URL=postgres://USER:PASSWORD@HOST:PORT/defaultdb?sslmode=require
```

4. Appliquer les migrations :

```bash
python manage.py migrate
```

> Ne commitez jamais `DATABASE_URL` ni la clé API. Si une URL a été exposée, changez le mot de passe de la base.

### Migrer les données (Render Postgres -> Aiven)

Si l’ancienne base est encore accessible :

```powershell
# 1. Export depuis l'ancienne base (URL External si vous êtes en local)
$env:DATABASE_URL="URL_ANCIENNE_BASE"
.\.venv\Scripts\python.exe manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.Permission -e admin.logentry -e sessions.session --indent 2 -o backup_render.json
Remove-Item Env:DATABASE_URL

# 2. Import dans Aiven
$env:DATABASE_URL="URL_AIVEN"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py loaddata backup_render.json
Remove-Item Env:DATABASE_URL
```

Vous pouvez aussi utiliser l’outil admin intégré : **Visites** → **Exporter les données (JSON)** puis **Importer des données** (réservé staff).

## Comptes et accès

- Inscription : `/inscription/`
- Connexion : `/connexion/`
- La page publique de présentation : `/presentation/`
- L’accueil et les parties (solo/duel/IA) nécessitent un compte connecté.
- Les questions IA sont privées au compte créateur.
- Les comptes `is_staff` ont accès à l’admin Django, à la zone incognito, au suivi des visites et à l’export/import.

## Assistant IA

L’assistant est optionnel. Sans `GOOGLE_API_KEY`, l’application fonctionne normalement.

Pour l’activer :

1. Créer une clé dans Google AI Studio.
2. Ajouter dans `.env` :

```env
GOOGLE_API_KEY=votre_cle
```

3. Redémarrer le serveur.

Fonctions disponibles :
- générer des questions (enregistrées en base),
- générer depuis un cours (PDF, DOCX, TXT, MD),
- demander un indice pendant une partie,
- expliquer une réponse,
- tuteur de révision,
- plan de révision.

La clé API reste côté serveur. Les réponses IA sont échappées avant affichage.

## Suivi des visites (admin)

- URL : `/admin-visites/` (réservé `is_staff`)
- Données enregistrées : date, chemin, IP, code statut, navigateur, utilisateur connecté (si présent).
- Les ressources statiques ne sont pas journalisées.
- Le dashboard affiche les visites des 30 derniers jours, les IP uniques, les pages les plus visitées et les dernières visites.

## Export / import des données (admin)

- Export : `/admin-visites/export/` (JSON)
- Import : `/admin-visites/import/` (JSON)
- L’import peut vider la base avant chargement si vous saisissez `VIDER`.
- À utiliser pour migrer d’une base à une autre (ex. Render Postgres vers Aiven).

## SEO

Pages publiques indexables :
- `/presentation/`
- `/connexion/`
- `/inscription/`

Fichiers SEO :
- `/robots.txt`
- `/sitemap.xml`

Les pages privées (dashboard, jeu, IA, incognito, admin-visites, admin) sont en `noindex, nofollow`.

Pour Google Search Console (propriété préfixe d’URL) :
1. Ajouter la balise de vérification dans `quiz/templates/quiz/base.html` (déjà prévue si vous l’avez configurée).
2. Déployer.
3. Valider la propriété.
4. Soumettre `sitemap.xml`.
5. Demander l’indexation de `/presentation/`.

## Déploiement (Render + Aiven)

Exemple de configuration :

- `DJANGO_SETTINGS_MODULE=quizsite.settings.prod`
- `SECRET_KEY=...`
- `DEBUG=False`
- `ALLOWED_HOSTS=...`
- `CSRF_TRUSTED_ORIGINS=https://...`
- `DATABASE_URL=...` (Aiven)
- `GOOGLE_API_KEY=...` (optionnel)

Commande de build typique :

```bash
pip install -r requirements.txt && DJANGO_SETTINGS_MODULE=quizsite.settings.prod python manage.py collectstatic --noinput --clear && DJANGO_SETTINGS_MODULE=quizsite.settings.prod python manage.py migrate
```

Après déploiement, vérifiez :
- `/presentation/`
- `/robots.txt`
- `/sitemap.xml`
- `/admin-visites/` (compte staff)

## Tests et qualité

```bash
# Tests
.\.venv\Scripts\python.exe -m pytest -q

# Lint
.\.venv\Scripts\python.exe -m ruff check .

# Vérifications Django
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

## Commandes utiles

```bash
# Charger les questions de démonstration
python manage.py seed_questions

# Créer un superutilisateur
python manage.py createsuperuser

# Export JSON
python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.Permission -e admin.logentry -e sessions.session --indent 2 -o backup.json

# Import JSON
python manage.py loaddata backup.json
```
