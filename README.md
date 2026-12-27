<div align="center">

# BookLab-System

### Laboratuvar Rezervasyon ve Yönetim Sistemi

[![Version](https://img.shields.io/badge/Version-v2.0.0-0f766e?style=for-the-badge)](docs/09_changelog.md)
[![License](https://img.shields.io/badge/License-Proprietary%20%7C%20All%20Rights%20Reserved-b91c1c?style=for-the-badge)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.13.13-blue?style=for-the-badge&logo=python)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2.11-green?style=for-the-badge&logo=django)](https://www.djangoproject.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite%20WAL-lightgrey?style=for-the-badge&logo=sqlite)](https://www.sqlite.org/)

<img src="screenshots/BookLab_start.png" width="900" alt="BookLab Ana Ekran">

**BookLab**, üniversite laboratuvarlarında cihaz bazlı randevu, kullanıcı doğrulama, yönetici onayı, anlık topluluk iletişimi, arıza bildirimi, kurumsal raporlama ve takvim takibi için geliştirilmiş Django tabanlı laboratuvar yönetim platformudur.

[Canlı Demo](https://booklabtr.duckdns.org/) | [Dokümantasyon](docs/README.md) | [Sürüm Notları (v2.0.0)](docs/09_changelog.md) | [Yerel Kurulum](docs/10_local_setup.md)

</div>

---

## Proje Özeti

BookLab, öğrencilerin ve yetkili personelin laboratuvar kaynaklarını kontrollü, hızlı ve şeffaf biçimde kullanmasını sağlar. Sistem düşük bütçeli sunucularda bile yüksek kararlılıkla çalışacak şekilde tasarlanmıştır.

Ana hedefler:

- Laboratuvar, cihaz ve kullanım kılavuzlarını tek merkezden yönetmek
- Kullanıcı kayıtlarını e-posta doğrulaması ve yönetici onayı ile güvenceye almak
- 10 dakikalık slot disiplini ve cihaz bazlı çakışma engeliyle kesintisiz rezervasyon sunmak
- Kullanıcılar arası anlık genel bilgi paylaşımı ve yöneticiden kullanıcıya doğrudan sistem içi bildirim sağlamak
- Kurumsal Türkçe uyumlu PDF/Excel raporlama ve analitik istatistikler üretmek

---

## Öne Çıkan Özellikler (v2.0.0)

### Güvenlik, Gizlilik ve Kimlik Akışı

- Modern, 6 temayla uyumlu giriş, kayıt, e-posta doğrulama ve şifre sıfırlama ekranları
- Kayıt sonrası 6 haneli e-posta doğrulama kodu (10 dk geçerli, gerçek zamanlı kalan süre) ve yönetici onay süreci
- Profil e-posta değişikliğinde yeni adrese doğrulama kodu
- Misafir kullanıcılara iç laboratuvar verilerinin gizlenmesi, kurumsal tanıtım ve GitHub iş birliği alanı
- Kritik işlemlerde POST, CSRF ve Open Redirect korumaları; ters vekil (proxy) HTTPS uyumlu şifre sıfırlama

### Randevu, Takvim ve Laboratuvar Yönetimi

- 10 dakikalık dilimlere yuvarlanan otomatik onaylı tekli randevu (`randevu_al`)
- 24 saati 2 sütunlu kompakt ızgarada sunan toplu randevu (`O(S + K)` interval sweep + tek `bulk_create`)
- 48 saat geçmiş onaylı randevuların otomatik `geldi` işaretlenmesi (10 dk önbellekli throttle + `manage.py otomatik_geldi`)
- Genel takvim ve laboratuvar bazlı FullCalendar ekranları (tarih aralığı ve lab/cihaz filtreli API)
- Laboratuvar fotoğrafı ve kullanım kılavuzu (`.pdf`, `.docx`, `.txt`, `.md`) yükleme/görüntüleme

### İletişim, Duyuru ve Kişiselleştirme

- **6 Kişisel Tema:** Lacivert Kurumsal, Bordo Kırmızı, Orman Yeşili, Kehribar Toprak, Koyu Gece ve Koyu Zümrüt
- **Açılır-Kapanır Duyuru Paneli:** Kapatıldığında yer kaplamaz; yeni duyuru yayınlandığında kırmızı nabız noktası, `N yeni` rozeti ve tıklanabilir bildirim şeridi düşer; görseller Lightbox ile büyütülür
- **Anlık Genel Sohbet:** Giriş yapmış kullanıcılar arası bilgi paylaşımı, çevrimiçi kullanıcı sayısı, delta-polling (`?after_id=`), 2 sn spam koruması ve yönetici moderasyonu
- **Yönetici → Kullanıcı Sistem İçi Mesaj:** Yönetici profilinden tek kullanıcıya veya tüm aktif kullanıcılara sistem içi anlık bildirimli mesaj ve okundu takibi
- **Özel Günler Modülü:** Milli ve dini bayramlarda otomatik kurumsal kutlama/anma mesajları
- **Mini Bilim İnsanı (İsteğe Bağlı):** Tema menüsünden **Köşede** veya **Serbest** modda açılabilen, kuantum sıçramalı ve eğlenceli deney efektli laboratuvar maskotu

### Analitik, Raporlama, SEO ve Performans

- Kurumsal analitik grafikler (`Chart.js`, tek sorgulu `aggregate` + 60 sn önbellek)
- ReportLab tabanlı tam Türkçe uyumlu kurumsal PDF ve saf Python OpenXML `.xlsx` Excel dışa aktarma (5000 satır RAM korumalı)
- SEO hazır: `robots.txt`, `sitemap.xml`, Google Search Console doğrulama, Open Graph ve Schema.org JSON-LD
- Düşük bütçeli sunucu optimizasyonları: bileşik B-Tree DB indeksleri, SQLite WAL modu, Pillow otomatik görsel sıkıştırma (`1280px`), toplu mailde SMTP bağlantı havuzu

---

## Modüler Teknik Yapı

### Backend (`rezervasyon/`)

- `views.py`: uyumluluk kapısı
- `views_auth.py`: giriş, kayıt, e-posta doğrulama, şifre sıfırlama
- `views_public.py`: ana sayfa, laboratuvar detay, önbellekli istatistikler
- `views_randevu.py`: tekli randevu, iptal, profil, PDF/Excel indirme
- `views_management.py`: yönetim paneli, yoklama, toplu randevu, cihaz/lab/duyuru/arıza işlemleri
- `views_messaging.py`: yönetici→kullanıcı sistem içi mesajları ve anlık genel sohbet API'leri
- `views_calendar.py`: FullCalendar görünümleri ve tarih filtreli JSON event API'leri
- `views_profile.py`: profil ve e-posta değişikliği doğrulama
- `views_seo.py`: `robots.txt`, `sitemap.xml`, Google doğrulama
- `export_reports.py`: ReportLab PDF ve OpenXML `.xlsx` rapor motoru
- `image_utils.py`: Pillow EXIF düzeltmeli otomatik görsel sıkıştırma
- `ozel_gunler.py`: sabit ve dini özel gün takvimi
- `view_helpers.py`: doğrulama kodu, `araliklari_birlestir`, çakışma kontrolü ve throttled `otomatik_geldi_isaretle`
- `admin.py` / `admin_*.py` / `admin_helpers.py`: modüler Django Jazzmin admin yapısı

### Frontend (`static/`)

- `static/css/booklab-base.css`, `booklab-corporate.css`, `booklab-themes.css`, `booklab-chat.css`
- `static/css/pages/*.css` (modern `auth-modern.css` dahil)
- `static/js/booklab-chat.js`: sıfır bağımlılıklı, XSS korumalı, delta-poll tabanlı sohbet ve gelen kutusu motoru

---

## Kurulum ve Hızlı Başlatma

Windows için önerilen kurulum Python 3.13.13 ile yapılmalıdır:

```powershell
git clone https://github.com/resitasrav/BookLab-System.git
cd BookLab-System

$env:LOCALAPPDATA\Programs\Python\Python313\python.exe -m venv .venv
.\.venv\Scripts\activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Kurulum sonrasında Windows'ta tek tıkla başlatmak için kök dizindeki `baslat.bat` dosyasını çalıştırabilirsiniz.

Detaylı yerel kurulum notları: [docs/10_local_setup.md](docs/10_local_setup.md)

---

## Ortam Değişkenleri

`.env.example` dosyasını `.env` olarak kopyalayıp değerlerinizi girin:

```env
SECRET_KEY=change-me
DEBUG=True
EMAIL_HOST_USER=your-gmail@example.com
EMAIL_HOST_PASSWORD=your-google-app-password
DEFAULT_FROM_EMAIL=BookLab <your-gmail@example.com>
```

---

## Doğrulama Komutları

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test -v 2
.\.venv\Scripts\python.exe manage.py runserver
```

Güncel doğrulama durumu (`v2.0.0`):

- `manage.py check`: 0 sorun
- `manage.py test`: **44/44 test başarılı**
- Statik/canlı denetim: tüm şablonlar, JS sözdizimi, yetki sınırları, PDF/Excel/JSON API'ler doğrulandı

---

## Dokümantasyon

- [Dokümantasyon Merkezi](docs/README.md)
- [Sürüm Notları (Changelog)](docs/09_changelog.md)
- [Başlangıç Kılavuzu](docs/01_getting_started.md)
- [Kullanıcı Kılavuzu](docs/02_user_guide.md)
- [Yönetici Rehberi](docs/03_admin_guide.md)
- [API ve Backend](docs/04_api_docs.md)
- [Veritabanı Yapısı](docs/05_database.md)
- [Mimari](docs/06_architecture.md)
- [Geliştirici Rehberi](docs/07_dev_guide.md)
- [Refactor Notları](docs/11_refactor_notes.md)

---

## Lisans ve Telif Hakkı

**Tüm Hakları Saklıdır — Ticari Yazılım Lisansı ([LICENSE](LICENSE))**

Bu yazılım **Reşit ASRAV**'a ait özel fikri mülkiyettir. Yazılı ticari lisans sözleşmesi olmaksızın kopyalanması, dağıtılması, türev eser üretilmesi, kurum içi veya ticari amaçla kurulup çalıştırılması yasaktır. Kurumsal kurulum ve lisanslama talepleri için [GitHub](https://github.com/resitasrav) veya [LinkedIn](https://linkedin.com/in/resitasrav) üzerinden iletişime geçebilirsiniz.
