import csv
import random
from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from shop.models import Category, Product, ProductPhoto, ProductVariant

SRC = Path(settings.BASE_DIR) / 'data' / 'catalog.csv'

BEDEN = {
    'Üst': ('S', 'M', 'L', 'XL'),
    'Alt': ('S', 'M', 'L', 'XL'),
    'Ayakkabı': ('38', '40', '42', '44'),
    'Aksesuar': ('Tek Beden',),
}

AUDIENCE = {
    'Erkek': Product.Audience.MEN,
    'Kadın': Product.Audience.WOMEN,
    'Unisex': Product.Audience.UNISEX,
}


class Command(BaseCommand):
    help = 'data/catalog.csv dosyasini veritabanina yukler (urun, varyant, fotograf).'

    @transaction.atomic
    def handle(self, *args, **options):
        rnd = random.Random(7)
        urun = varyant = foto = 0
        with open(SRC, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                kategori, _ = Category.objects.get_or_create(name=row['kategori'])
                audience = AUDIENCE.get(row.get('cinsiyet', ''), Product.Audience.UNISEX)

                p, yeni = Product.objects.get_or_create(
                    name=row['ad'], category=kategori,
                    defaults={'price': Decimal(row['fiyat']), 'audience': audience},
                )
                urun += int(yeni)
                if p.audience != audience:
                    p.audience = audience
                    p.save(update_fields=['audience'])

                for beden in BEDEN[row['kategori']]:
                    _, v_yeni = ProductVariant.objects.get_or_create(
                        product=p, size=beden, color=row['renk'],
                        defaults={'stock': rnd.randint(3, 15)},
                    )
                    varyant += int(v_yeni)

                _, f_yeni = ProductPhoto.objects.update_or_create(
                    product=p, color=row['renk'], position=1,
                    defaults={'image_path': row['gorsel'],
                              'caption': 'Ürün görünümü'},
                )
                foto += int(f_yeni)

        self.stdout.write(self.style.SUCCESS(
            f'{urun} yeni urun, {varyant} yeni varyant, {foto} yeni fotograf'))
