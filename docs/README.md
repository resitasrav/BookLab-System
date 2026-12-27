# BookLab Dokümantasyon Merkezi

Bu klasör **BookLab v2.0.0** projesinin kurulum, kullanım, yönetim, API, veritabanı, mimari ve sürüm notlarını içerir.

## Rehber Haritası

| Dosya | İçerik | Hedef Kitle |
| :--- | :--- | :--- |
| [01_getting_started.md](01_getting_started.md) | Python 3.13.13 ile yerel kurulum ve çalıştırma | Geliştirici |
| [02_user_guide.md](02_user_guide.md) | Kullanıcı kayıt, giriş, profil ve randevu işlemleri | Öğrenci / Kullanıcı |
| [03_admin_guide.md](03_admin_guide.md) | Yönetici paneli, onay, randevu, cihaz ve mesaj yönetimi | Yönetici / Akademisyen |
| [04_api_docs.md](04_api_docs.md) | Backend endpointleri, sohbet/mesaj API'leri ve iş kuralları | Geliştirici |
| [05_database.md](05_database.md) | Modeller, indeksler, SQLite WAL ve ilişkiler | Geliştirici |
| [06_architecture.md](06_architecture.md) | Güncel modüler mimari ve iş akışları | Geliştirici / Mimar |
| [07_dev_guide.md](07_dev_guide.md) | Kod standartları, modül düzeni ve test komutları | Geliştirici |
| [08_faq.md](08_faq.md) | Sık karşılaşılan sorunlar | Herkes |
| [09_changelog.md](09_changelog.md) | Sürüm geçmişi (`v1.0.0` → `v2.0.0`) | Herkes |
| [10_local_setup.md](10_local_setup.md) | Yerel Python 3.13.13 ortam notları | Geliştirici |
| [11_refactor_notes.md](11_refactor_notes.md) | View, admin ve CSS refactor raporu | Geliştirici |

## Güncel Durum (`v2.0.0`)

- **Sürüm:** `v2.0.0` (`VERSION` ve `settings.APP_VERSION`)
- **Altyapı:** Python 3.13.13, Django 5.2.11, SQLite WAL modu
- **Özellikler:** 6 kişisel tema, açılır-kapanır bildirimli duyurular, anlık genel sohbet, yönetici→kullanıcı sistem içi mesajlaşma, laboratuvar fotoğraf/kılavuz desteği, kurumsal PDF/Excel motoru, özel günler ve SEO
- **Testler:** `manage.py check` (0 sorun) ve `manage.py test` (**44/44 test başarılı**)

## Hızlı Çalıştırma

```powershell
.\baslat.bat
```

veya manuel olarak:

```powershell
.\.venv\Scripts\activate
python manage.py runserver
```

Ana README'ye dönmek için: [../README.md](../README.md)
