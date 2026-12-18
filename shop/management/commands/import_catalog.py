import csv
import random
import shutil
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand

RAW = Path(settings.BASE_DIR) / 'data' / 'raw'
OUT = Path(settings.BASE_DIR) / 'data' / 'catalog.csv'
STATIC = Path(settings.BASE_DIR) / 'shop' / 'static' / 'shop' / 'photos' / 'catalog'

# articleType -> (slot, Türkçe tip)
TIP = {
    'Tshirts': ('Üst', 'Tişört'), 'Shirts': ('Üst', 'Gömlek'),
    'Tops': ('Üst', 'Bluz'), 'Sweatshirts': ('Üst', 'Sweatshirt'),
    'Sweaters': ('Üst', 'Kazak'), 'Jackets': ('Üst', 'Ceket'),
    'Jeans': ('Alt', 'Jean'), 'Trousers': ('Alt', 'Pantolon'),
    'Shorts': ('Alt', 'Şort'), 'Track Pants': ('Alt', 'Eşofman Altı'),
    'Casual Shoes': ('Ayakkabı', 'Günlük Ayakkabı'),
    'Sports Shoes': ('Ayakkabı', 'Spor Ayakkabı'),
    'Formal Shoes': ('Ayakkabı', 'Klasik Ayakkabı'),
    'Heels': ('Ayakkabı', 'Topuklu Ayakkabı'),
    'Flats': ('Ayakkabı', 'Babet'), 'Sandals': ('Ayakkabı', 'Sandalet'),
    'Watches': ('Aksesuar', 'Kol Saati'), 'Sunglasses': ('Aksesuar', 'Güneş Gözlüğü'),
    'Belts': ('Aksesuar', 'Kemer'), 'Wallets': ('Aksesuar', 'Cüzdan'),
    'Backpacks': ('Aksesuar', 'Sırt Çantası'), 'Caps': ('Aksesuar', 'Şapka'),
}

RENK = {
    'Black': 'Siyah', 'White': 'Beyaz', 'Off White': 'Kırık Beyaz',
    'Blue': 'Mavi', 'Navy Blue': 'Lacivert', 'Grey': 'Gri',
    'Charcoal': 'Antrasit', 'Brown': 'Kahverengi', 'Coffee Brown': 'Koyu Kahve',
    'Green': 'Yeşil', 'Olive': 'Haki', 'Red': 'Kırmızı', 'Maroon': 'Bordo',
    'Pink': 'Pembe', 'Purple': 'Mor', 'Lavender': 'Lila', 'Yellow': 'Sarı',
    'Mustard': 'Hardal', 'Beige': 'Bej', 'Cream': 'Krem', 'Tan': 'Taba',
    'Orange': 'Turuncu', 'Khaki': 'Haki Bej', 'Silver': 'Gümüş',
    'Gold': 'Altın', 'Teal': 'Petrol', 'Burgundy': 'Vişne',
    'Rust': 'Kiremit', 'Turquoise Blue': 'Turkuaz',
}

CINSIYET = {'Men': 'Erkek', 'Women': 'Kadın', 'Unisex': ''}
# Bazi tipler yalnizca belirli cinsiyetlerde anlamli
SADECE = {'Heels': {'Women'}, 'Flats': {'Women'}, 'Tops': {'Women'}}
FIYAT = {'Üst': (299, 1299), 'Alt': (499, 1799),
         'Ayakkabı': (799, 2999), 'Aksesuar': (199, 2499)}
SLOTLAR = ('Üst', 'Alt', 'Ayakkabı', 'Aksesuar')


class Command(BaseCommand):
    help = 'Ham Kaggle datasetinden data/catalog.csv ve urun gorsellerini uretir.'

    def add_arguments(self, parser):
        parser.add_argument('--per-slot', type=int, default=20)

    def handle(self, *args, **options):
        per_slot = options['per_slot']
        rnd = random.Random(42)
        images = RAW / 'images'
        STATIC.mkdir(parents=True, exist_ok=True)

        secilen = {}
        with open(RAW / 'styles.csv', newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                tip, renk, cins = row['articleType'], row['baseColour'], row['gender']
                if tip not in TIP or renk not in RENK or cins not in CINSIYET:
                    continue
                if tip in SADECE and cins not in SADECE[tip]:
                    continue
                if not (images / f"{row['id']}.jpg").exists():
                    continue
                secilen.setdefault((tip, renk, cins), row)

        havuz = {}
        for (tip, _, _), row in secilen.items():
            havuz.setdefault(TIP[tip][0], {}).setdefault(tip, []).append(row)
        for slot in havuz:
            for tip in havuz[slot]:
                havuz[slot][tip].sort(key=lambda r: int(r['id']))

        satirlar = []
        for slot in SLOTLAR:
            tipler = sorted(havuz.get(slot, {}))
            alinan = tur = 0
            while alinan < per_slot and tipler:
                ilerledi = False
                for tip in tipler:
                    if tur < len(havuz[slot][tip]) and alinan < per_slot:
                        satirlar.append(self.satir(havuz[slot][tip][tur], slot, rnd, images))
                        alinan += 1
                        ilerledi = True
                if not ilerledi:
                    break
                tur += 1
            self.stdout.write(f'{slot}: {alinan} urun')

        OUT.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(
                f, fieldnames=['kaynak_id', 'kategori', 'ad', 'renk', 'cinsiyet', 'fiyat', 'gorsel'])
            w.writeheader()
            w.writerows(satirlar)
        self.stdout.write(self.style.SUCCESS(
            f'{len(satirlar)} urun -> {OUT}, gorseller -> {STATIC}'))

    def satir(self, row, slot, rnd, images):
        tip_tr = TIP[row['articleType']][1]
        renk_tr = RENK[row['baseColour']]
        cins_tr = CINSIYET[row['gender']]
        ad = ' '.join(p for p in (renk_tr, cins_tr, tip_tr) if p)
        alt, ust = FIYAT[slot]
        fiyat = rnd.randrange(alt, ust, 10) + 0.90
        dosya = f"{row['id']}.jpg"
        shutil.copyfile(images / dosya, STATIC / dosya)
        return {'kaynak_id': row['id'], 'kategori': slot, 'ad': ad,
                'renk': renk_tr, 'cinsiyet': cins_tr or 'Unisex',
                'fiyat': f'{fiyat:.2f}',
                'gorsel': f'shop/photos/catalog/{dosya}'}
