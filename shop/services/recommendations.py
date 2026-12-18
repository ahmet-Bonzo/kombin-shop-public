import re
from collections import Counter

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.contrib.auth import get_user_model
from shop.models import *
from shop.exceptions import *

GEREKCE_SINIRI = 200
ADAY_SINIRI = 50      # modele gonderilen en fazla aday sayisi
ADAY_HAVUZU = 400     # kategori dagitimi icin once bu kadar urun okunur

# Katalogda gecen renk adlari. Gerekce metni bunlara karsi dogrulanir:
# secilen urunlerde bulunmayan bir renk geciyorsa metin dusurulur.
BILINEN_RENKLER = (
    'Kırık Beyaz', 'Koyu Kahve', 'Haki Bej', 'Siyah', 'Beyaz', 'Mavi', 'Lacivert',
    'Gri', 'Antrasit', 'Kahverengi', 'Yeşil', 'Haki', 'Kırmızı', 'Bordo', 'Pembe',
    'Mor', 'Lila', 'Sarı', 'Hardal', 'Bej', 'Krem', 'Taba', 'Turuncu', 'Gümüş',
    'Altın', 'Petrol', 'Vişne', 'Kiremit', 'Turkuaz',
)


def recommend_outfit(user, client, limit=3):
    '''
    GÖREV 08 — Girişsiz kullanıcıya PermissionDenied. limit: int 1..5, bool hariç;
    yanlışsa ValueError. Adaylar: aktif, en az bir stoklu varyantı olan ürünler (id sırası).
    En fazla 50 aday kullan. Aday yoksa LLM çağırma.
    history: yalnız bu kullanıcının son 20 ProductView ürün id'si (yeniden eskiye).
    client.suggest(history=history, candidates=[{'id': p.id, 'name': p.name,
    'category': p.category.name, 'color': ..., 'gender': ...}], limit=limit) çağır.
    color: ürünün stoklu varyantlarındaki renkler; gender: Product.audience etiketi.
    Yanıt {'product_ids': [int,...], 'gerekce': str} olmalı; gerekce isteğe bağlıdır.
    İzinli adaylardan en fazla limit adet, tekrarsız ürün seç; her seçim farklı kategoriden
    olsun. Uydurulmuş/pasif/stoksuz id'leri ele. Çıktı sırasını koru.
    Adaylar hedef cinsiyet (geçmişteki çoğunluk) ve Unisex ile sınırlanır, her
    kategoriden eşit pay alınır, sonra id sırasına dizilir.
    Model geçerli ama eksik seçim yaptıysa kalan yerleri adaylardan aynı kuralla
    tamamla; o durumda kaynak 'llm_partial' olur ve gerekce düşürülür. Geçerli boş liste boş sonuçtur.
    Bozuk yanıt veya RecommendationUnavailable durumunda adaylardan aynı kuralla
    deterministik fallback üret; o durumda gerekce boştur.
    gerekce güvenilmeyen metindir: str değilse boş, kırpılır, 200 karakterle sınırlanır.
    Ayrıca seçilen ürünlerde bulunmayan bir renk adı geçiyorsa gerekce düşürülür.
    Dönüş: {'products': [...], 'gerekce': str,
            'kaynak': 'llm'|'llm_partial'|'fallback'}
    Kişisel e-posta/adres/şifre gönderme. LLM çıktısını HTML olarak işleme.
    '''

    if not user.is_authenticated:
        raise PermissionDenied(
            "Kombin önerisi almak için giriş yapmalısın."
        )

    if type(limit) is not int or not 1 <= limit <= 5:
        raise ValueError("Öneri sayısı 1–5 arasında bir tam sayı olmalı.")

    history = list(
        ProductView.objects
        .filter(user=user)
        .order_by("-created_at", "-id")
        .values_list("product_id", flat=True)[:20]
    )

    candidates = _adaylar(_hedef_audience(history))

    if not candidates:
        return {"products": [], "gerekce": "", "kaynak": "fallback"}

    # Modele yalnizca urun verisi gider; kullanici adi, e-posta, adres asla.
    candidate_data = [
        {
            "id": product.id,
            "name": product.name,
            "category": product.category.name,
            "color": _renkler(product),
            "gender": product.get_audience_display(),
        }
        for product in candidates
    ]

    candidates_by_id = {product.id: product for product in candidates}

    # Hata durumunda ID sirasindaki adaylari kullanacagiz.
    fallback_ids = [product.id for product in candidates]

    kaynak = "llm"
    gerekce = ""

    try:
        result = client.suggest(
            history=history,
            candidates=candidate_data,
            limit=limit
        )
    except RecommendationUnavailable:
        product_ids, kaynak = fallback_ids, "fallback"
    else:
        product_ids = result.get("product_ids") if isinstance(result, dict) else None

        if (
            not isinstance(product_ids, list)
            or any(type(pid) is not int for pid in product_ids)
        ):
            product_ids, kaynak = fallback_ids, "fallback"
        else:
            gerekce = _gerekce(result.get("gerekce"))

    selected_products = []
    selected_ids = set()
    selected_categories = set()

    def ekle(product):
        selected_products.append(product)
        selected_ids.add(product.id)
        selected_categories.add(product.category_id)

    def uygun(product):
        return (product.id not in selected_ids
                and product.category_id not in selected_categories)

    for product_id in product_ids:
        product = candidates_by_id.get(product_id)

        # Uydurulmus id: aday kumesinde yok, ele.
        if product is None:
            continue

        # Ayni urun veya ayni kategori ikinci kez gelmesin.
        if not uygun(product):
            continue

        ekle(product)

        if len(selected_products) == limit:
            break

    # Model gecerli ama eksik secim yaptiysa (uydurma id, tekrar eden kategori)
    # kalan yerleri ayni aday havuzundan, ayni kurallarla deterministik tamamla.
    # Gecerli bos liste bilincli bir "oneri yok" cevabidir, dokunulmaz.
    tamamlandi = False
    if selected_products and len(selected_products) < limit:
        for product in candidates:
            if len(selected_products) == limit:
                break
            if uygun(product):
                ekle(product)
                tamamlandi = True

    if tamamlandi:
        # Gerekce modelin kendi secimi icin yazilmisti; secimi degistirdik,
        # artik ekranda gorunen kombini anlatmiyor.
        gerekce = ""
        if kaynak == "llm":
            kaynak = "llm_partial"

    gerekce = _gerekce_dogrula(gerekce, selected_products)

    return {"products": selected_products, "gerekce": gerekce, "kaynak": kaynak}


def _adaylar(audience=None):
    """Aktif ve stoklu urunlerden dengeli bir aday listesi kur.

    Duz id sirasi alinirsa katalog sirayla yazildigi icin ilk kategoriler
    listeyi doldurup son kategoriler hic gorunmez. Once her kategoriden esit
    pay alinir, sonra liste yine id sirasina dizilir; boylece fallback ve
    tamamlama deterministik kalir.
    """
    sorgu = Product.objects.filter(active=True, variants__stock__gt=0)
    if audience:
        sorgu = sorgu.filter(audience__in=[audience, Product.Audience.UNISEX])
    havuz = list(
        sorgu
        .select_related("category")
        .prefetch_related("variants")
        .distinct()
        .order_by("id")[:ADAY_HAVUZU]
    )
    if not havuz:
        return []

    gruplar = {}
    for product in havuz:
        gruplar.setdefault(product.category_id, []).append(product)

    pay = max(1, ADAY_SINIRI // len(gruplar))
    secim = []
    for grup in gruplar.values():
        secim.extend(grup[:pay])
    return sorted(secim, key=lambda p: p.id)[:ADAY_SINIRI]


def _hedef_audience(history_ids):
    """Kombinin cinsiyeti: once gecmisteki cogunluk, yoksa katalogdaki cogunluk.

    Cinsiyet tutarliligini modelden rica etmek yerine aday havuzunda garanti
    ediyoruz: modele yalnizca hedef cinsiyet ve Unisex urunler gidiyor.
    """
    sayac = Counter(
        Product.objects.filter(id__in=history_ids)
        .exclude(audience=Product.Audience.UNISEX)
        .values_list("audience", flat=True)
    )
    if not sayac:
        sayac = Counter(
            Product.objects.filter(active=True, variants__stock__gt=0)
            .exclude(audience=Product.Audience.UNISEX)
            .values_list("audience", flat=True)
        )
    if not sayac:
        return None
    return sorted(sayac.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def _renkler(product):
    """Urunun stokta olan varyantlarindaki renkler, tekrarsiz ve sirali."""
    renkler = sorted({v.color for v in product.variants.all() if v.stock > 0})
    return " / ".join(renkler)


def _gerekce(ham):
    """LLM'den gelen serbest metni guvenli hale getir: str degilse bos don."""
    if not isinstance(ham, str):
        return ""
    return ham.strip()[:GEREKCE_SINIRI]


def _gerekce_dogrula(gerekce, products):
    """Secilen urunlerde bulunmayan bir renk adi geciyorsa gerekceyi dusur.

    Model dogru urunleri secip yanlis bir cumle yazabiliyor; id dogrulamasi
    bunu yakalamaz. Metni de secilen kombine karsi kontrol ediyoruz.
    """
    if not gerekce:
        return ""
    izinli = " ".join(_renkler(p) for p in products).casefold()
    metin = gerekce.casefold()
    for renk in BILINEN_RENKLER:
        kucuk = renk.casefold()
        if kucuk in izinli:
            continue
        if re.search(r"\b" + re.escape(kucuk) + r"\w*", metin):
            return ""
    return gerekce
