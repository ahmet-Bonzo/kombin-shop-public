from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

TASKS = {1:'catalog', 2:'favorites', 3:'cart', 4:'checkout', 5:'payments', 6:'orders', 7:'concurrency', 8:'recommendations'}
class Command(BaseCommand):
    help = 'Örnek: python manage.py test_task 1. all: tüm görevler; PostgreSQL zorunlu.'
    def add_arguments(self, parser): parser.add_argument('task', choices=[str(n) for n in TASKS] + ['all'])
    def handle(self, *args, **options):
        task = options['task']
        if task in ('7', 'all') and connection.vendor != 'postgresql':
            raise CommandError('Görev 07 için PostgreSQL gerekli. .env içinde DB_ENGINE=postgres ayarla.')
        labels = ['shop.exercises'] if task == 'all' else [f'shop.exercises.test_{int(task):02d}_{TASKS[int(task)]}']
        call_command('test', *labels, verbosity=2)
