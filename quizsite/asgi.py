"""Point d'entrée ASGI (Uvicorn, Daphne, déploiements asynchrones)."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quizsite.settings.prod")

application = get_asgi_application()
