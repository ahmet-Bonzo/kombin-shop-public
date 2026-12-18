"""Katalog gorsellerini yuksek cozunurluklu surumleriyle degistirir.

Kaggle small dataseti 60x80 piksel gorsel iceriyor; kart tasariminda bulanik duruyor.
Bu komut ayni urunlerin orijinal (Myntra CDN) ya da 384x512 (HuggingFace) surumunu indirir.
Tek seferlik calistirilir, sonucu repoya commit edilir; arkadaslarinin internete cikmasi gerekmez.
"""
import csv
import time
from pathlib import Path

import requests
from django.conf import settings
from django.core.management.base import BaseCommand

SRC = Path(settings.BASE_DIR) / 'data' / 'catalog.csv'
OUT = Path(settings.BASE_DIR) / 'shop' / 'static' / 'shop' / 'photos' / 'catalog'
API = 'https://datasets-server.huggingface.co/filter'
DATASET = 'ceyda/fashion-products-small'


class Command(BaseCommand):
    help = 'Katalog gorsellerini yuksek cozunurluklu surumleriyle degistirir (internet gerekir).'

    def handle(self, *args, **options):
        with open(SRC, newline='', encoding='utf-8') as f:
            ids = [row['kaynak_id'] for row in csv.DictReader(f)]
        OUT.mkdir(parents=True, exist_ok=True)

        adresler = {}
        for sira, urun_id in enumerate(ids, 1):
            adres = self.adres_sorgula(urun_id)
            if adres:
                adresler[urun_id] = adres
            if sira % 10 == 0 or sira == len(ids):
                self.stdout.write(f'{len(adresler)}/{sira} adres alindi')
            time.sleep(0.3)

        orijinal = yedek = hata = 0
        for urun_id in ids:
            link, src = adresler.get(urun_id, (None, None))
            veri = self.indir(link, 8)
            if veri:
                orijinal += 1
            else:
                veri = self.indir(src, 30)
                if veri:
                    yedek += 1
            if not veri:
                hata += 1
                self.stderr.write(f'{urun_id}: indirilemedi, mevcut gorsel korundu')
                continue
            (OUT / f'{urun_id}.jpg').write_bytes(veri)

        self.stdout.write(self.style.SUCCESS(
            f'{orijinal} orijinal cozunurluk, {yedek} 512px kopya, {hata} basarisiz'))

    def adres_sorgula(self, urun_id):
        """Tek bir urun icin orijinal ve 512px adreslerini dondurur."""
        try:
            r = requests.get(API, params={
                'dataset': DATASET, 'config': 'default', 'split': 'train',
                'where': f'"id"={int(urun_id)}', 'length': 1,
            }, timeout=30)
            r.raise_for_status()
        except (requests.RequestException, ValueError) as exc:
            self.stderr.write(f'{urun_id}: adres alinamadi ({exc})')
            return None
        satirlar = r.json().get('rows', [])
        if not satirlar:
            return None
        row = satirlar[0].get('row', {})
        return row.get('link'), (row.get('image') or {}).get('src')

    def indir(self, url, timeout):
        if not url:
            return None
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
        except requests.RequestException:
            return None
        if not r.headers.get('content-type', '').startswith('image/'):
            return None
        return r.content
