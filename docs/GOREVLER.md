# Görev rehberi

## Nasıl çalışacaksın?

Önce test dosyasını oku. Arrange: veri; Act: çağrı; Assert: beklenen sonuç.
Sözleşme fonksiyonun üç tırnaklı açıklamasındadır. İmzaları koru.
`NotImplementedError` yerine kod yaz. Hataları `except Exception: pass` ile gizleme.
Testler kusursuzluk kanıtı değil, davranış örnekleridir; ek sınır durumlarını tartışabiliriz.

## 01 — Filtreleme

Dosya: `shop/services/catalog.py`. Test: `test_task 1`.
Gereken kavramlar: QuerySet, ForeignKey, ters ilişki, `distinct`, `order_by`.
`variants__size` ve `variants__color` aynı varyantta eşleşmeli.
Örnek: siyah M + beyaz L varyantları olan ürün beyaz M sorgusuna uymamalı.
Boş sonuç `[]` gibi davranan QuerySet olabilir. Filtre değerleri tam eşleşir.
İlk ipucu: koşulları bir sözlükte toplayıp tek `filter(**conditions)` çağrısı yapmayı düşün.

## 02 — Favoriler

`set_favorite` toggle değildir: enabled=True her tekrarında favori kalır.
Bir kullanıcının silmesi diğerini etkilemez. UniqueConstraint son savunmadır.
`AnonymousUser` için Django `PermissionDenied` kullan.

## 03 — Sepet

Miktar validasyonu bool'u da dışlamalı (`bool`, Python'da int alt sınıfıdır).
Eklemede toplam miktar kontrol edilir; güncellemede yeni mutlak miktar atanır.
Sepette stok rezerve edilmez. Kullanıcı kimliğini formdan alma, request.user kullanılır.
Aynı kullanıcıya gelen istekleri sıraya koymak için kullanıcı satırını kilitle.

## 04 — Sipariş

Sepeti okuma, tüm kalemleri kontrol, stok azaltma, sipariş ve snapshot kayıtları,
sepeti temizleme tek transaction'da olmalı. Hata olunca hiçbir kısmi kayıt kalmasın.
Fiyat ve ürün adı OrderItem'a kopyalanır; katalog fiyatı değişince eski sipariş değişmez.
checkout_key kullanıcı kapsamında tekrar isteği aynı siparişe bağlar.
Anahtar uzunluğu ve boşluğu doğrulanır; burada ödeme API'si çağrılmaz.

## 05 — Ödeme

`gateway` dış bağımlılığı testte Mock olarak gelir.
`succeeded` -> paid; `declined` -> cancelled + rezervasyonu iade et.
Timeout, declined değildir. Pending tut, aynı idempotency anahtarıyla yeniden dene.
Sipariş satırını kilitle; tekrar istekte event/stok iadesi bir kez yapılmalı.
Ödeme sonucuna göre yerel güncellemeler atomic olmalı.
Bu eğitimde DB kilidiyle 5 saniyelik ağ isteği basitlik içindir; üretimde uygun değildir.
Rezervasyon iptal/zaman aşımı ve webhook ayrı ileri seviye çalışmadır.

## 06 — Sipariş takibi

Sipariş sahibine okuma hakkı, personel olmayanlara durum değiştirme yasağı.
Personel yalnız paid->shipped->delivered yapabilir. Kargoda takip kodu zorunlu.
Durum geçmişi OrderEvent kayıtlarıyla tutulur. Üretimde gerçek kargo API'si ayrıca gerekir.

## 07 — Eşzamanlılık

04'te yazdığın kodu PostgreSQL'de çalıştır. Test iki thread ve ayrı DB bağlantıları açar.
Bir bariyer istekleri birlikte başlatır. Beklenen: tek sipariş, tek başarısız alıcı, stok 0.
Aynı kullanıcının aynı checkout_key çağrıları aynı siparişi döndürmeli.
Kilit sırası: kullanıcı -> varyantlar (artan id). Ödeme: sipariş -> varyantlar (artan id).
SQLite satır kilitlemesini doğrulamaz; `test_task 7` bu nedenle SQLite'da hata verir.

## 08 — Kombin önerisi

Geçmiş son 20 görüntülenen ürün id'sidir; yalnız ilgili kullanıcıya aittir.
Aday kümesi aktif/stoklu ilk 50 üründür. Her aday id/name/category içerir.
client.suggest çıktısı güvenilmeyen veridir. product_ids bir int listesi olmalı (bool değil).
Eksik/yanlış tipte liste -> fallback. Geçerli listedeki bilinmeyen id -> ele.
Tekrarları ve aynı kategoriyi ele; limit dolunca dur. Geçerli boş liste boş sonuçtur.
Fallback aynı adayları id sırasıyla farklı kategorilerden limit kadar seçer.
LLM çıktısını HTML olarak işleme. E-posta/adres/şifre gibi bilgiler prompt'a girmez.

## Kendini kontrol et

Her görevden sonra: neyi test ediyoruz, hangi veriyi değiştiriyoruz, işlem yarıda kalırsa
ne olur, başka kullanıcının verisine erişilebilir mi? Bu dört soruyu kod üzerinden açıkla.

Kaynaklar:
- https://docs.djangoproject.com/en/5.2/topics/testing/overview/
- https://docs.djangoproject.com/en/5.2/topics/db/transactions/
- https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update
- https://docs.ollama.com/api/chat
