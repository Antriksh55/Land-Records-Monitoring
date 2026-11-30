"""
Management command: python manage.py init_mongodb

Creates all collections, applies schema validators, and builds all indexes.
Run once after deployment or when collections don't exist yet.
"""

from django.core.management.base import BaseCommand
from core.db.indexes import create_all_indexes
from core.db.schema_validation import apply_schema_validation


class Command(BaseCommand):
    help = "Initialise MongoDB collections, schema validators, and indexes."

    def handle(self, *args, **options):
        self.stdout.write("Applying schema validators...")
        apply_schema_validation()
        self.stdout.write("Creating indexes...")
        create_all_indexes()
        self.stdout.write(self.style.SUCCESS("MongoDB initialisation complete."))
