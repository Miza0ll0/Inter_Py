"""Commande de chargement du jeu de questions de démonstration."""

from django.core.management.base import BaseCommand
from django.db import transaction

from quiz.models import Question
from quiz.seed_data import QUESTIONS


class Command(BaseCommand):
    help = "Charge les questions de démonstration (36 questions, 7 thèmes)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Supprime toutes les questions existantes avant l'import.",
        )
        parser.add_argument(
            "--update",
            action="store_true",
            help="Met à jour les questions existantes (repérées par leur énoncé).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["flush"]:
            deleted, _ = Question.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"{deleted} objet(s) supprimé(s)."))

        created = updated = skipped = 0
        for payload in QUESTIONS:
            existing = Question.objects.filter(text=payload["text"]).first()
            if existing is None:
                Question.objects.create(**payload)
                created += 1
            elif options["update"]:
                for field, value in payload.items():
                    setattr(existing, field, value)
                existing.save()
                updated += 1
            else:
                skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{created} question(s) créée(s), "
                f"{updated} mise(s) à jour, {skipped} ignorée(s)."
            )
        )
