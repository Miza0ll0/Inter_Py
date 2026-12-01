release: python manage.py migrate --noinput --settings=quizsite.settings.prod
web: gunicorn quizsite.wsgi --log-file -
