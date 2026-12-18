# İskelet doğrulaması — 11 Kasım 2026

- Python 3.12 / Django 5.2.19: `check` başarılı.
- `makemigrations --check --dry-run`: değişiklik yok.
- SQLite: migration ve örnek ürün komutu başarılı; 20 altyapı testi geçti.
- PostgreSQL 16.2: 20 altyapı testi geçti.
- PostgreSQL 16.2: 47 görev testi çalıştı, atlanan test yok. Bütün hata kayıtları
  kasıtlı `NotImplementedError` kaynaklı. Alt senaryolar nedeniyle hata sayısı test sayısından fazla olabilir.
- Yerel mock ödeme API'sine gerçek HTTP isteği, tekrar istek ve reddedilen ödeme altyapı testlerinde doğrulandı.
- Gerçek Ollama modeli çağrılmadı; HTTP adaptörü sahte yanıtlarla test edildi.

Bu sonuçlar altyapıyı ve başlangıç RED durumunu doğrular. Öğrenci iş kuralları henüz
uygulanmadığı için satın alma/eşzamanlı stok davranışının doğru olduğu iddia edilmez.
Her görev tamamlandığında ilgili testlerin GREEN olması gerekir.
CI PostgreSQL 17 kullanır; bu dosyadaki sayılar yerel doğrulamaya aittir.
