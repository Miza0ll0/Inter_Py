"""Rattache les anciennes questions IA au premier superutilisateur.

Avant l'ajout des comptes, les questions générées par l'assistant n'avaient pas
de propriétaire. On les attribue à l'administrateur existant pour qu'il puisse
les retrouver dans son historique et dans l'admin, sans les exposer aux autres
utilisateurs.
"""

from django.db import migrations


def assign_orphan_ai_questions(apps, schema_editor):
    Question = apps.get_model("quiz", "Question")
    User = apps.get_model("auth", "User")

    owner = User.objects.filter(is_superuser=True).order_by("pk").first()
    if owner is None:
        return

    Question.objects.filter(source="ai", created_by__isnull=True).update(
        created_by=owner
    )


class Migration(migrations.Migration):
    dependencies = [
        ("quiz", "0006_question_created_by"),
    ]

    operations = [
        migrations.RunPython(
            assign_orphan_ai_questions,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
