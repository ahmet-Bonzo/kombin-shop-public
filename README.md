This project was developed as part of the **CEN317 – Engineering Design**
course at Çukurova University, Department of Computer Engineering.

Kombin Shop is a Django-based e-commerce platform featuring product
filtering, shopping cart management, secure stock reservations, mock
payment integration, order tracking and LLM-powered personalised
outfit recommendations.

## Project Team – Group 4

| Name | Student ID | GitHub |
|------|------------|--------|
| Sertaç Başkurt | 2023555017 | [@sertac3310](https://github.com/sertac3310) |
| Ahmet Eren Aykut | 2023555016 | [@Area1007](https://github.com/Area1007) |
| Ahmet Hasan Aygün | 2023555015 | [@ahmet-Bonzo](https://github.com/ahmet-Bonzo) |

## Repository Information

The project was originally developed collaboratively in a private
repository. This public repository was created for academic evaluation
and source code sharing.

The original commit history remains in the private repository.
Sensitive configuration files and credentials have been excluded
for security purposes.

**University:** Çukurova University  
**Department:** Computer Engineering  
**Course:** CEN317 – Engineering Design  
**Academic Year:** 2026–2027  
**Project Group:** 4

---


# Kombin Shop

Django ile geliştirilen giyim mağazası. Ürün filtreleme, süreli stok rezervasyonu, sipariş takibi, test ödemeleri ve yerel dil modeliyle kombin önerileri içerir.

## Hızlı başlangıç (PowerShell, Python 3.12)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe init_env.py
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py load_catalog
.\.venv\Scripts\python.exe manage.py runserver
```

Tarayıcıda http://127.0.0.1:8000/ adresini açın. Ödeme denemeleri için ikinci terminalde `.\.venv\Scripts\python.exe manage.py mock_payment` çalıştırın.

## Gizli ayarlar

`init_env.py` her yeni kurulum için rastgele bir Django anahtarı ve PostgreSQL parolası oluşturur. Mevcut `.env` dosyasını korur. Git yalnızca boş örnek alanları içeren `.env.example` dosyasını izler. Yerel `.env` dosyasını paylaşmayın. Sunucuda ayrı bir `DJANGO_SECRET_KEY` kullanın, `DJANGO_DEBUG=0` ayarlayın ve izin verilen alan adlarını belirtin.

## İlk proje iskeletinin görev notları

Aşağıdaki yönergeler projenin geliştirme aşamalarına aittir. Güncel sürümü çalıştırmak için yukarıdaki adımları kullanın.

# Kombin Shop — TDD çalışma projesi

Python/Django e-ticaret projesi. **Bu depo tamamlanmış mağaza değil, görevlerle tamamlayacağın çalışma iskeletidir.**
Modeller, migration, kullanıcı kayıt/giriş, admin, HTML ekranları, HTTP adaptörleri ve testler hazır.
İş kurallarını `shop/services/` içinde sen yazacaksın.

## İlk görev

1. Aşağıdaki kurulumu yap.
2. `python manage.py test_task 1` ile RED sonucunu gör.
3. `shop/services/catalog.py` içindeki üç tırnaklı açıklamayı oku.
4. Kodunu **tırnakların altına** yaz, `raise NotImplementedError(...)` satırını kaldır.
5. Aynı testi çalıştır; GREEN olunca düzenle, yeniden test et ve commit oluştur.

Kod tırnakların İÇİNE yazılmaz; o bölüm Python docstring açıklamasıdır.
Testleri sırf geçirmek için değiştirme. Bir test sözleşmesinde sorun görürsen önce davranışı tartış.

## Windows / PowerShell kurulumu

Mevcut klasöründe önce `git status` çalıştır. Bilgisayarında kaydetmediğin Product değişiklikleri varsa
`git add shop/models.py shop/tests.py` ve `git commit -m "Save local product exercise"` ile sakla.
Dosya silme veya `git reset --hard` kullanma. Sonra:

```powershell
git fetch origin
git switch --track origin/learning/tdd-scaffold
```

Dal zaten varsa `git switch learning/tdd-scaffold` kullan.
Mevcut `.venv` ortamını kullanabilirsin. Yoksa oluştur:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
python init_env.py
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

`.env` zaten varsa kopyalama; ayarlarını koru. Python 3.12 ile doğrulandı.
Sunucu: http://127.0.0.1:8000/ — yönetim: http://127.0.0.1:8000/admin/
Ürün/favori/sepet gibi tamamlanmamış görev ekranları 501 ve açıklama gösterir.
İlk görev bitince `/products/` çalışır. Kayıt/giriş ve ana sayfa baştan hazırdır.

Aşağıdaki kısa `python` komutlarını PowerShell'de `.\.venv\Scripts\python.exe` ile çalıştır.
Linux/macOS: `python -m venv .venv`, `source .venv/bin/activate`.

## Testler

```powershell
.\.venv\Scripts\python.exe manage.py test shop.tests shop.scaffold_tests
.\.venv\Scripts\python.exe manage.py test_task 1
```

| Görev | Senin dosyan | Kontrol edilen davranış |
|---|---|---|
| 01 | `shop/services/catalog.py` | Kategori + aynı varyantta beden/renk, stok, tekrar etmeyen sonuç |
| 02 | `shop/services/favorites.py` | Kullanıcıya özel, tekrarsız favori ekleme/kaldırma |
| 03 | `shop/services/cart.py` | Adet doğrulama, ekleme/güncelleme/silme, kullanıcı izolasyonu |
| 04 | `shop/services/checkout.py` | Sipariş, fiyat snapshot, transaction, rezervasyon, tekrar istek |
| 05 | `shop/services/payments.py` | Mock ödeme, timeout, tekrar ödeme ve stok iadesi |
| 06 | `shop/services/orders.py` | Yetkili takip ve personel kargo durum geçişleri |
| 07 | `shop/services/checkout.py` | PostgreSQL üzerinde iki eşzamanlı kullanıcı/aynı isteğin tekrarı |
| 08 | `shop/services/recommendations.py` | Geçmiş, LLM adayları, çıktı doğrulama ve fallback |

`test_task 2`, `test_task 3` ... şeklinde ilerle. Testler kendi verisini kurar;
örneğin ödeme testine geçmek için önce checkout çözümünü bitirmek zorunda değilsin.
Ekrandaki tam alışveriş akışı ise tüm ilgili görevleri gerektirir.

- Altyapı testleri yeşil olmalı.
- Görev testleri başlangıçta `NotImplementedError` ile RED olur; gizlenmiş `expectedFailure` yok.
- `python manage.py test` bütün testleri çalıştırır ve başlangıçta başarısız olur.
- `python manage.py test_task all` tüm görevleri çalıştırır; PostgreSQL ister.
- SQLite ile doğrudan bütün testleri çalıştırırsan 07 atlanır. Bu, eşzamanlılığın doğrulandığı anlamına GELMEZ.

## PostgreSQL (görev 07 için zorunlu)

İlk görevler kolay başlangıç için SQLite kullanır. Satır kilitlemesini öğrenirken PostgreSQL'e geç.
Docker Desktop çalışıyorsa proje klasöründe:

```powershell
docker compose up -d db
```

`.env` dosyasında `DB_ENGINE=postgres` yap. Docker Compose parolayı aynı yerel dosyadan okur.
Docker kullanmıyorsan yerel PostgreSQL'de `kombin` veritabanı ve `kombin` rolü oluştur;
rol test veritabanı oluşturabilmek için yerel geliştirmede `CREATEDB` yetkisine sahip olmalı.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py test_task 7
```

SQLite verilerin otomatik taşınmaz; PostgreSQL yeni geliştirme veritabanıdır.
Sunucuyu yeniden başlat. Docker'ı durdurmak için `docker compose stop` kullan.
`docker compose down -v` veriyi siler; rutin kullanımda gerekmez.

## Mock ödeme API

İkinci terminalde:

```powershell
.\.venv\Scripts\python.exe manage.py mock_payment
```

`http://127.0.0.1:9001/charge` üzerinde çalışan gerçek yerel HTTP servisi.
Ödeme ekranında başarılı/reddedildi seçilir; gerçek kart bilgisi alınmaz.
`PaymentGateway` adaptörü HTTP isteği ve timeout yönetimini hazır sağlar.
Sen `pay_order` içinde sipariş durumunu ve stok iadesini yönetirsin.

Mock servis idempotency kayıtlarını bellekte tutar; yeniden başlatınca silinir.
Timeout halinde sipariş pending ve stok ayrılmış kalır; aynı siparişi tekrar ödeyerek sonuç sorgulanır.
Bu eğitim kapsamı rezervasyon süresi dolumu, gerçek ödeme iadesi ve webhook sağlamaz.
Gerçek mağazaya çıkmadan önce bunlar, kalıcı ödeme kayıtları ve outbox/reconciliation eklenmelidir.

## LLM bağlantısı

Hazır `OllamaClient`, yerel Ollama `/api/chat` API'sini kullanır.
Ollama'da bir model kurup `.env` içindeki `OLLAMA_MODEL` değerine kendi model adını yaz.
URL varsayılanı `http://127.0.0.1:11434/api/chat`; modeli bu depo otomatik indirmez.
Testlerde gerçek LLM çağrılmaz; `Mock` yanıtlarıyla deterministik doğrulama yapılır.
Model bağlı değilse görev 08'de yazacağın fallback devreye girer; fallback **LLM önerisi değildir**.

## GitHub kontrolleri

Push/PR: migration tutarlılığı, Django check ve altyapı testleri PostgreSQL üzerinde çalışır.
Bu yeşil işaret uygulamanın tüm görevlerinin tamamlandığını göstermez.
Görevler `workflow_dispatch` ile 1..8/all seçilerek çalıştırılabilir; iş akışı varsayılan dala
alındıktan sonra Actions → TDD checks → Run workflow üzerinden seçilebilir.
AI kod incelemesi otomatik kurulmadı; CI test çalıştırır. Kod incelemesi ayrıca yapılır.

## Dosya rehberi

- `shop/services/`: öğrenci kodu, üç tırnaklı Türkçe sözleşmeler.
- `shop/exercises/`: görevlerin kabul testleri; `fixtures.py` ortak veri.
- `shop/scaffold_tests/`: hazır altyapının testleri.
- `shop/models.py`, `shop/migrations/`: hazır veri yapısı.
- `shop/web.py`, `shop/templates/`: hazır ekran/form bağlantıları.
- `shop/integrations.py`: ödeme ve Ollama HTTP adaptörleri.
- `docs/GOREVLER.md`: kurallar ve ipuçları.

Bu eğitim iskeleti üretime hazır değildir. Gerçek müşteri/ödeme verisi kullanma.


---------------------------------------------------------------- ahmet ekleme
docker compose up -d
docker compose stop    // dosker başlat durdur

.\.venv\Scripts\python.exe manage.py runserver  //başlatma


.\.venv\Scripts\python.exe manage.py test_task 8 // test sayı yerine hangisini test etmek istersen onu gir


.\.venv\Scripts\python.exe manage.py mock_payment // mock 
.\.venv\Scripts\python.exe manage.py test_task 6 // test hangi testi istersen no gir


eşzamanlı stock kontrolu 
=======================================================
.\.venv\Scripts\python.exe manage.py test_task 7
=======================================================

admin açma
Start-Process "http://127.0.0.1:8000/admin/"
## Sepet stok rezervasyonu

Sepete eklenen stok 20 dakika ayrılır. Adet artırılırsa rezervasyon süresi yenilenir.
Süresi dolan sepet kalemleri sayfa isteklerinde ve aşağıdaki komutla arka planda temizlenir.

```powershell
python manage.py release_cart_stock --watch
```

Komut süre sonunu 15 saniyede bir kontrol eder. Zamanlayıcıyla tek seferlik çalıştırmak için
`--watch` seçeneğini çıkar. Oluşturulmuş siparişlerin ödeme ve stok durumu bu temizliğin dışındadır.

## Docker ile kurulum (Windows / PowerShell)

Bu sürümde PostgreSQL 17 Docker içinde, Django mağazası bilgisayarındaki Python ortamında çalışır.

1. Docker Desktop ve Python 3.12 kurulu olmalı. Docker Desktop'ı aç ve motorun çalışmasını bekle.
2. PowerShell'i bu sürümün `compose.yaml` ve `manage.py` dosyalarının bulunduğu klasörde aç. İlk kurulumda Python ortamını ve ayar dosyasını hazırla.

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.lock
   if (-not (Test-Path .env)) { python init_env.py }
   notepad .env
   ```

3. Açılan dosyada `DB_ENGINE=postgres` ayarını kaydet. Docker Compose yerel .env dosyasını okur.
4. Veritabanını başlat. `docker compose ps` çıktısında `db` servisinin durumunu `healthy` olarak görebilirsin.

   ```powershell
   docker compose up -d --wait db
   docker compose ps
   ```

5. İlk kurulumda tabloları oluştur ve demo ürünlerini yükle. Ardından mağazayı başlat.

   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   .\.venv\Scripts\python.exe manage.py seed_demo
   .\.venv\Scripts\python.exe manage.py runserver
   ```

   Terminal açıkken [mağazayı tarayıcıda aç](http://127.0.0.1:8000/).

İşin bittiğinde mağazayı `Ctrl+C` ile, veritabanını `docker compose stop db` ile durdur. Veriler Docker biriminde saklanır. Sonraki açılışta `docker compose up -d --wait db` ve ardından `.\.venv\Scripts\python.exe manage.py runserver` çalıştırman yeterli.
