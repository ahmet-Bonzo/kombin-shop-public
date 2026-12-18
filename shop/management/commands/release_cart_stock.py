from time import sleep

from django.core.management.base import BaseCommand
from django.db import OperationalError, close_old_connections

from shop.services.cart import release_expired_reservations


class Command(BaseCommand):
    help = 'Release expired cart reservations.'

    def add_arguments(self, parser):
        parser.add_argument('--watch', action='store_true', help='Repeat every 15 seconds.')

    def handle(self, *args, watch=False, **options):
        while True:
            close_old_connections()
            try:
                released = release_expired_reservations()
                if released or not watch:
                    self.stdout.write(f'Released cart lines: {released}')
            except OperationalError as exc:
                if not watch:
                    raise
                self.stderr.write(str(exc))
            if not watch:
                return
            sleep(15)
