from django.core.management.base import BaseCommand
from django.db import transaction

from shop.models import Category, Product, ProductPhoto, ProductVariant
from shop.services.catalog import CLOTHING_SIZES


class Command(BaseCommand):
    help = 'Demo ürünleri, bedenleri ve fotoğrafları ekler. Mevcut stok adetlerini korur.'

    @transaction.atomic
    def handle(self, *args, **options):
        demo_products = [
            ('Üst', 'Basic tişört', '499.90', Product.Audience.UNISEX, 'tee', CLOTHING_SIZES),
            ('Alt', 'Jean', '899.90', Product.Audience.MEN, 'denim', CLOTHING_SIZES),
            ('Ayakkabı', 'Sneaker', '1499.90', Product.Audience.UNISEX, 'sneaker', tuple(map(str, range(35, 47)))),
            ('Alt', 'Kadın Jean', '899.90', Product.Audience.WOMEN, 'denim-women', CLOTHING_SIZES),
        ]
        for category_name, name, price, audience, photo_key, sizes in demo_products:
            category, _ = Category.objects.get_or_create(name=category_name)
            product, _ = Product.objects.get_or_create(
                name=name, category=category, defaults={'price': price, 'audience': audience},
            )
            if name == 'Jean' and product.audience == Product.Audience.UNISEX:
                product.audience = audience
                product.save(update_fields=['audience'])
            if name == 'Sneaker':
                self.update_shoe_sizes(product)

            for color, color_key in [('Siyah', 'black'), ('Beyaz', 'white')]:
                for size in sizes:
                    ProductVariant.objects.get_or_create(
                        product=product, size=size, color=color, defaults={'stock': 5},
                    )
                captions = {
                    'tee': ('Önden ürün görünümü', 'Model üzerinde renk örneği'),
                    'sneaker': ('Yan görünüm', 'Çapraz görünüm', 'Arka çapraz görünüm', 'Üstten görünüm'),
                }.get(photo_key, ('Ön görünüm', 'Arka görünüm'))
                for position, caption in enumerate(captions, 1):
                    ProductPhoto.objects.update_or_create(
                        product=product, color=color, position=position,
                        defaults={
                            'image_path': f'shop/photos/{photo_key}-{color_key}-{position}.jpg',
                            'caption': caption,
                        },
                    )
        self.stdout.write(self.style.SUCCESS('Örnek ürünler hazır.'))

    def update_shoe_sizes(self, product):
        for old_size, eu_size in [('S', '38'), ('M', '41'), ('L', '44')]:
            for variant in product.variants.filter(size=old_size):
                if product.variants.filter(color=variant.color, size=eu_size).exists():
                    self.stderr.write(f'{variant}: {eu_size} numarası zaten var. Mevcut varyant korundu.')
                    continue
                variant.size = eu_size
                variant.save(update_fields=['size'])
