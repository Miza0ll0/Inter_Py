# 🚀 Guide rapide — Quiz interactif

> Une explication simple et visuelle du projet, avec toutes les fonctionnalités actuelles.

## Ce que voit l'utilisateur

### Page publique de présentation

La page `/presentation/` est accessible sans compte. Elle explique les modes de
jeu, l'assistant IA et répond aux questions fréquentes. C'est elle que Google
peut afficher dans ses résultats.

```text
/présentation/  (publique, indexable)
      │
      ├── [ Créer un compte gratuit ] ──> /inscription/
      └── [ Se connecter ] ─────────────> /connexion/
```

- Le logo et le lien « Présentation » sont visibles pour les visiteurs.
- Les boutons adaptent leur texte si la personne est déjà connectée.
- Le tableau de bord, les parties et l'historique restent privés.

### 1. Connexion / inscription

L'accès au jeu est réservé aux comptes connectés.

```text
┌──────────────────────────────────────────┐
│  Quiz INTERACTIF                         │
├──────────────────────────────────────────┤
│  Connexion                               │
│  [ Nom d'utilisateur ]                   │
│  [ Mot de passe      ]                   │
│  [ Se connecter ]                        │
│                                          │
│  Pas de compte ? [ S'inscrire ]          │
└──────────────────────────────────────────┘
```

- Inscription ouverte.
- La page de présentation reste accessible sans compte.
- Après connexion, redirection vers l'accueil.
- Les pages de jeu, l'IA et l'historique demandent un compte.

### 2. Tableau de bord (accueil)

```text
┌──────────────────────────────────────────────────────────────┐
│ Bonjour, Alice.                         [Grand logo jaune]  │
│ 7 thèmes · chrono 15 s                    Quiz Interactif    │
├──────────────┬──────────────┬──────────────┬────────────────┤
│ 36 questions │ 7 thèmes     │ 2 questions  │ 10 / manche    │
│ visibles     │ actifs       │ IA privées   │                │
├──────────────────────────────┬───────────────────────────────┤
│ Questions par thème          │ Difficulté                    │
│ Géographie ███████ 7         │      [donut]                  │
│ Histoire   ██████  6         │   Facile  12                  │
│ Science    ██████  6         │   Moyen   18                  │
│ ...                          │   Difficile 6                 │
├──────────────────────────────┴───────────────────────────────┤
│ 01 Mode solo   02 Mode duel   03 Duel en ligne   04 IA       │
└──────────────────────────────────────────────────────────────┘
```

- Design sombre moderne « bleu nuit éditorial ».
- Logo header jaune sur fond transparent.
- Graphiques calculés sur les questions visibles par l'utilisateur.
- Cartes dépliables pour lancer un mode.

### 3. Mode solo

```text
Question 3 / 10                 ⏱ 12 s
████████░░░░░░░░░░░░

Quelle est la capitale de la France ?
○ Paris
○ Lyon
○ Marseille
○ Nice

[ Valider ]    [ Demander un indice à l'IA ]
```

- 10 questions par manche.
- Correction immédiate + explication.
- Chrono configurable : 10 s, 15 s, 30 s ou sans chrono.
- Indice IA possible pendant la partie.

### 4. Mode duel local

```text
Alice vs Bob
Question 2 / 10      Tour : Alice

Quelle planète est la plus proche du Soleil ?
○ Vénus
○ Mercure
○ Mars
○ Terre

[ Valider ]
```

- Deux joueurs sur le même écran.
- Même plateau de questions.
- Réponse à tour de rôle.
- Score final affiché à la fin.

### 5. Duel en ligne

```text
Créateur                              Adversaire
┌────────────────────────────┐      ┌──────────────────────────┐
│ Créer un salon             │      │ Rejoindre avec un code   │
│ Thèmes: [Science, Histoire]│      │ Code: [ P3PXE8 ]         │
│ Chrono: [10 secondes]      │      │ [ Rejoindre le duel ]    │
│ [ ] Utiliser mes questions │      └──────────────────────────┘
│     IA privées             │
│ [Créer le salon]           │
│                            │
│ Créer un thème avec l'IA   │
│ Thème: Réseaux             │
│ Difficulté: Moyen          │
│ [Générer et créer salon]   │
└────────────────────────────┘

Salon P3PXE8
Alice ✓ répondu      Bob ⏳ en attente

Question 4 / 10      Thème : Science + Histoire      ⏱ 8 s
```

- Le joueur A crée un salon et partage le code.
- Le joueur B rejoint avec le code.
- Les deux répondent à la **même question courante**, chacun sur son navigateur.
- Quand les deux ont répondu, la partie passe à la question suivante.
- Les scores et bonnes réponses sont **cachés jusqu'à la fin**.
- **Thèmes combinés** : plusieurs thèmes dans la même partie.
- **Chrono personnalisable** : 10 s, 15 s, 30 s ou sans chrono.
- **Timeout** : si le temps expire, les réponses manquantes sont enregistrées comme non-réponses et la question passe.
- **Création IA** : génère un thème de questions, les enregistre dans l'historique privé du créateur, puis ouvre le salon.
- **Questions IA privées** : le créateur peut choisir d'inclure ses propres questions IA.

### 6. Résultats du duel en ligne

```text
Duel terminé

Alice  7/10   70%        Bob  6/10   60%
          Alice gagne !

Correction
1. Question...
   Bonne réponse : ...
   Alice : ✓ Paris
   Bob   : ✗ Lyon
```

- Scores, pourcentages et gagnant révélés à la fin.
- Correction complète avec réponse de chaque joueur.

## Assistant IA

```text
┌──────────────────────────────────────────┐
│ Assistant IA                             │
├──────────────────────────────────────────┤
│ Importer un cours (PDF/DOCX/TXT/MD)      │
│ [ Choisir un fichier ] [ Analyser ]      │
│                                          │
│ Générer des questions                    │
│ Thème: Réseaux   Difficulté: Moyen       │
│ Nombre: 5        [ Générer ]             │
│                                          │
│ Tuteur de révision                       │
│ Vous: Explique-moi TCP/IP...             │
│ IA: ...                                  │
└──────────────────────────────────────────┘
```

- Nécessite `GOOGLE_API_KEY` côté serveur.
- Génération de questions enregistrées directement en base.
- Questions IA rattachées au compte créateur (historique privé).
- Indice pendant une partie solo.
- Explication / recherche approfondie après une réponse.
- Plan de révision.
- Import de cours : texte extrait côté serveur, jamais stocké sur disque.

## Zone incognito (staff)

- Réservée aux comptes `is_staff`.
- Import CSV/JSON.
- Ajout manuel de questions.
- Suppression des questions importées.
- Le personnel garde accès à l'administration Django.

## Référencement Google

Le site possède une vitrine publique et des fichiers dédiés aux moteurs de
recherche :

```text
Googlebot
   │
   ├── /robots.txt ──────> autorise la présentation, la connexion, l'inscription
   │                        interdit admin, IA, parties, incognito
   ├── /sitemap.xml ─────> /presentation/ + /connexion/ + /inscription/
   └── /presentation/ ───> index, follow
                            ├── /connexion/
                            └── /inscription/

Tableau de bord, jeu, IA, historique ──> noindex, nofollow
```

- `robots.txt` et `sitemap.xml` utilisent automatiquement le domaine réel.
- Chaque page publique a un titre, une description, une URL canonique et des
  balises Open Graph.
- Les paramètres de suivi (`?utm_source=...`) ne changent pas l'URL canonique.
- Un favicon et des données structurées `WebApplication` / `FAQPage` sont inclus.
- Aucune clé `GOOGLE_API_KEY` n'est présente dans le HTML ou le JavaScript.

Pour que Google trouve le site :

1. déployer sur le domaine HTTPS définitif ;
2. valider le domaine dans
   [Google Search Console](https://search.google.com/search-console) ;
3. soumettre `https://votre-domaine/sitemap.xml` dans **Sitemaps** ;
4. ouvrir **Inspection de l'URL**, saisir
   `https://votre-domaine/presentation/`, puis demander l'indexation.

L'indexation peut prendre plusieurs jours. Les pages privées ne doivent jamais
être forcées dans le sitemap.

## 🧠 Explications ultra-simples

### Le serveur Django, c'est comme un serveur de restaurant

```text
Toi (navigateur)              Django (serveur)
      │                              │
      │ "Je veux la question 3"      │
      │─────────────────────────────>│
      │                              │ cherche dans la base
      │                              │ Question 3 : "Quelle capitale ?"
      │                              │ construit la page HTML
      │<─────────────────────────────│
      │ "Voilà ta question"          │
      │                              │
      │ réponse : Paris              │
      │─────────────────────────────>│
      │                              │ vérifie : Paris = correct ✓
      │                              │ met à jour le score
      │<─────────────────────────────│
      │ "Bravo ! Bonne réponse"      │
```

### Django = 3 parties

```text
1. Models (base de données)   2. Views (logique)        3. Templates (HTML)
┌────────────────────────┐   ┌──────────────────────┐   ┌────────────────────┐
│ Question               │   │ quiz_round()         │   │ <h1>Question</h1>  │
│ OnlineDuel             │   │ create_duel()        │   │ <form>...</form>   │
│ OnlineDuelAnswer       │   │ state_for()          │   │ {% for %}...       │
└────────────────────────┘   │ ai_generate()        │   └────────────────────┘
           │                 │ rend le template     │            │
           ▼                 └──────────────────────┘            ▼
   Table SQL                      Python                 Page HTML finale
```

### 🔄 Cycle d'une réponse en solo

```text
1. L'utilisateur clique sur "Valider"
2. Le navigateur envoie une requête POST avec la réponse
3. Django vérifie le token CSRF
4. La vue récupère la question : Question.objects.get(pk=...)
5. Elle compare : chosen == question.correct
6. Si correct : score += 1
7. La session est mise à jour
8. Le template affiche le feedback et le bouton "Question suivante"
```

### 🎲 Sélection aléatoire

```python
# questions disponibles : [1, 2, 3, ..., 36]
selected = sample(ids, 10)
# résultat possible : [7, 2, 34, 9, 15, 3, 28, 11, 5, 22]
```

- Chaque manche est différente.
- Avec plusieurs thèmes en duel en ligne, les questions sont tirées dans l'union des thèmes sélectionnés.
- Les questions IA d'un autre compte ne sont jamais incluses par défaut.

### ⏱️ Deux façons de gérer le temps

```text
Solo / duel local                    Duel en ligne
─────────────────                    ──────────────
JS décrémente chaque seconde         Serveur calcule l'échéance
Cercle SVG mis à jour                question_started_at + timer
Bouton désactivé à 0                 réponse tardive refusée
Formulaire envoyé auto               non-réponse enregistrée
                                     question suivante automatique
```

- Sans chrono, aucun délai : le joueur avance à son rythme.
- Le chrono choisi est mémorisé pour les parties locales.
- En ligne, le choix du chrono est stocké dans `OnlineDuel.timer_choice`.

### 🔐 Sécurité CSRF

```django
<form method="post">
  {% csrf_token %}  <!-- token caché -->
  <input type="radio" name="choice" value="a">
  <button>Valider</button>
</form>
```

Sans ce token, un site tiers pourrait envoyer une requête au nom de l'utilisateur.

### 🎓 Résumé en image

```text
┌────────────────────────────────────────────────┐
│             NAVIGATEUR (client)                │
│  pages HTML, CSS, timer JS, boutons            │
└───────────────────────┬────────────────────────┘
                        │ GET / POST
┌───────────────────────▼────────────────────────┐
│              DJANGO (serveur)                  │
│  vues, formulaires, sessions, logique métier   │
└───────────────────────┬────────────────────────┘
                        │ ORM
┌───────────────────────▼────────────────────────┐
│              BASE DE DONNÉES                   │
│  Question, OnlineDuel, OnlineDuelAnswer        │
└────────────────────────────────────────────────┘
```

## Comment ça marche côté serveur

```text
Navigateur (client)                    Django (serveur)
      │                                      │
      │  GET /                               │
      │─────────────────────────────────────>│
      │                                      │ vérifie @login_required
      │                                      │ calcule stats dashboard
      │                                      │ rend index.html
      │<─────────────────────────────────────│
      │                                      │
      │  POST /duel/online/create/           │
      │─────────────────────────────────────>│
      │                                      │ valide formulaire
      │                                      │ tire les questions
      │                                      │ crée OnlineDuel en base
      │<──────────────────────── redirect ───│
      │                                      │
      │  GET /duel/online/ABC123/state/      │
      │─────────────────────────────────────>│ polling JS
      │                                      │ verrouille si chrono
      │                                      │ renvoie JSON sans score
      │<──────────────────── JSON état ──────│
```

## Structure simple

```text
quiz/
├── models.py          # Question, OnlineDuel, OnlineDuelAnswer
├── services.py        # logique solo / duel local / sélection questions
├── online.py          # logique duel en ligne (état partagé en base)
├── views.py           # présentation publique + solo + duel local
├── online_views.py    # vues duel en ligne
├── ai.py              # appels Gemini côté serveur
├── ai_views.py        # vues assistant IA
├── forms.py           # formulaires
├── templates/quiz/    # pages HTML, dont presentation.html
└── static/quiz/
    ├── app.css        # thème bleu nuit éditorial + dashboard + landing
    ├── app.js         # interactions UI
    ├── favicon.svg    # icône du site
    └── online_duel.js # polling duel en ligne

quizsite/
├── urls.py            # routes /robots.txt et /sitemap.xml
└── views.py           # santé + SEO
```

## Modèle de données (simplifié)

```text
Question
├── text, choices, correct, explanation
├── theme, difficulty, is_active
├── source: manual/import/ai
└── created_by (privé pour les questions IA)

OnlineDuel
├── code (partagé aux joueurs)
├── host, guest
├── themes[] + theme (libellé)
├── question_ids[]
├── timer_choice, question_started_at
├── status: waiting / active / finished
└── current_index

OnlineDuelAnswer
├── duel, user, question
├── choice ("" si timeout/non-réponse)
└── answered_at
```

## Flux d'une réponse en duel en ligne

```text
Joueur clique "Valider"
        │
        ▼
POST /duel/online/<code>/answer/
        │
        ▼
online.submit_answer()
  ├─ verrouille la ligne du duel (transaction)
  ├─ vérifie participant / statut / question courante
  ├─ si chrono expiré : enregistre non-réponses, avance
  ├─ enregistre la réponse
  └─ si les deux ont répondu : avance ou termine
        │
        ▼
redirect vers la salle
        │
        ▼
JS poll /state/ toutes les ~1.8s
  └─ si signature change : recharge la page
```

## Lancer le projet en local

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_questions
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Puis ouvrir <http://127.0.0.1:8000/>.

## Variables importantes

| Variable | Rôle |
|---|---|
| `SECRET_KEY` | Clé Django |
| `DEBUG` | Mode debug local |
| `DATABASE_URL` | PostgreSQL (sinon SQLite en local) |
| `GOOGLE_API_KEY` | Active l'assistant IA (côté serveur uniquement) |
| `GOOGLE_AI_MODEL` | Modèle Gemini |
| `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` | Sécurité/déploiement |
