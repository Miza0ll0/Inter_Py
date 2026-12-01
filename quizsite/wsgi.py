"""Point d'entrée WSGI (Gunicorn, uWSGI, plateformes PaaS)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quizsite.settings.prod")

application = get_wsgi_application()
