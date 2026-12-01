"""Réglages de développement local.

Ce module est le plus permissif : DEBUG activé par défaut, serveur de
fichiers statiques géré par Django, e-mails affichés dans la console.
"""

from .base import *  # noqa: F403
from .base import env_bool, env_list

DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")

INTERNAL_IPS = ["127.0.0.1"]

# Les e-mails de développement s'affichent dans le terminal.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
