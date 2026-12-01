"""Configuration Django découpée par environnement.

- ``quizsite.settings.dev``  : développement local (``manage.py``)
- ``quizsite.settings.prod`` : production / déploiement (``wsgi.py``, ``asgi.py``)

Les valeurs communes sont définies dans ``base.py`` et surchargées par
les modules d'environnement.
"""
