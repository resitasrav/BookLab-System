# Changelog

BookLab projesindeki tüm önemli sürüm değişiklikleri [Semantic Versioning](https://semver.org/) formatında burada tutulur.

## [v2.0.0] - 2026-12-27 — Modern Arayüz, İletişim/Sohbet, Kurumsal Raporlama, SEO ve Performans Sürümü

### Eklendi

- **6 Kişisel Tema Sistemi (`booklab-themes.css`):** Lacivert Kurumsal, Bordo Kırmızı, Orman Yeşili, Kehribar Toprak, Koyu Gece ve Koyu Zümrüt temaları (navbar seçici + `localStorage` kalıcılığı).
- **Anlık Genel Sohbet Odası (`SohbetMesaji`, `views_messaging.py`, `booklab-chat.js`):** Sisteme bağlı kullanıcılar arası gerçek zamanlı bilgi paylaşımı, çevrimiçi kullanıcı sayacı, delta-poll (`?after_id=`), 2 sn spam koruması ve yönetici moderasyon silme desteği.
- **Yönetici → Kullanıcı Sistem İçi Mesajlaşma (`KullaniciMesaji`):** Yönetici profilinden tek kullanıcıya veya tüm aktif kullanıcılara sistem içi mesaj gönderme, anlık sağ-alt bildirim kartı, okunmamış rozet ve tek tıkla okundu işaretleme.
- **Açılır-Kapanır Duyuru Paneli ve Yeni Duyuru Bildirimi:** Yan panelde açılıp kapatılabilen, kapalıyken yeni duyuru eklendiğinde nabız noktası + `N yeni` rozeti + tıklanabilir bildirim şeridi düşüren duyuru akışı ve tam ekran Lightbox görsel büyütme.
- **Hızlı Yönetim Merkezi (Profil İçi):** Yöneticiler için `randevularim` sayfasında açılır-kapanır hızlı onay, pasife alma, cihaz/lab/duyuru/arıza ve kullanıcı mesaj yönetimi.
- **Laboratuvar Fotoğrafı ve Kullanım Kılavuzu:** `Laboratuvar.resim` ve `Laboratuvar.kullanim_kilavuzu` (`.pdf`, `.docx`, `.txt`, `.md`) desteği (migration `0021`).
- **Kurumsal PDF ve Excel Motoru (`export_reports.py`):** ReportLab + gömülü `DejaVuSans`/`arialbd` fontlarıyla tam Türkçe karakter destekli kurumsal PDF ve saf Python OpenXML `.xlsx` dışa aktarma.
- **Özel Günler Modülü (`ozel_gunler.py`):** Milli ve dini bayramlarda otomatik kutlama/anma şeridi (yöneticiler için `?ozel_gun_test=YYYY-MM-DD` önizleme).
- **Mini Bilim İnsanı Maskotu (`booklab-scientist.js`):** Tema menüsünden isteğe bağlı açılabilen 3 modlu (**Kapalı / Köşede / Serbest**) sürpriz maskot; sayfa geçişinde kuantum portal ışınlanması, mini deney/patlama efektleri ve 24 eğlenceli laboratuvar repliği.
- **SEO ve Misafir Gizliliği (`views_seo.py`):** `robots.txt`, `sitemap.xml`, Google Search Console doğrulama, Open Graph, Schema.org JSON-LD; misafirlere iç laboratuvarların gizlenip tanıtım ve GitHub iş birliği alanının sunulması.
- **Yerel Başlatıcı (`baslat.bat`):** Windows'ta `.venv` aktifleştirip sunucuyu tek tıkla başlatma.
- **Kapsamlı Test Paketi:** 44 adet otomatik birim ve entegrasyon testi.

### Değişti & Optimize Edildi

- **Modern Kimlik Sayfaları (`auth-modern.css`):** `kayit.html`, `giris.html`, `email_dogrulama.html` ve `password_reset_flow.html` 6 temaya uyumlu, göz butonlu, 3 adımlı modern tasarıma geçirildi.
- **Kurumsal İstatistik Grafikleri:** `Chart.js` grafikleri kurumsal palet ve 6 aylık trend grafiğiyle yenilendi; model başına tek `aggregate` sorgusu + 60 sn önbellek eklendi.
- **Veritabanı ve SQLite Optimizasyonu:** `Randevu`, `Ariza`, `KullaniciMesaji` ve `SohbetMesaji` için bileşik B-Tree indeksler (migration `0022`, `0023`); SQLite `WAL` modu, `synchronous=NORMAL`, `timeout=20` ve `cache_size=-8000` etkinleştirildi.
- **Algoritma İyileştirmeleri:** Toplu randevu 144 slot kontrolü `O(S * K)` → `O(S + K)` interval sweep'e, kayıt işlemi tek `bulk_create`'e indirildi; `otomatik_geldi_isaretle()` için 10 dk cache throttle eklendi.
- **Kaynak Korumaları:** Pillow ile otomatik görsel sıkıştırma (`image_utils.py`, max `1280px`), toplu e-postada SMTP bağlantı havuzu (`get_connection`), PDF/Excel raporlarda `MAX_EXPORT_SATIR = 5000` RAM sınırı.
- **Toplu Randevu Görünümü:** Gece/gündüz sekmesi kaldırılarak 24 saatin tamamı 2 sütunlu kompakt görünümde sunuldu.

### Düzeltildi

- **Şifre Sıfırlama & E-Posta Akışı:** Büyük/küçük harf duyarsız (`email__iexact`) ve `.strip()` arama, boş e-posta ve pasif hesap koruması, SMTP `try/except` hata yakalama, PRG yönlendirmesi (`password_reset_done`), düz metin gövdesine `<style>` CSS sızmasının engellenmesi, `SECURE_PROXY_SSL_HEADER` ile HTTPS bağlantı üretimi ve doğru kalan doğrulama süresi.
- **Takvim `json_script` Çift Kodlama Hatası:** `/takvim/` ve `/lab/<id>/takvim/` sayfalarında boş güne tıklayınca oluşan JS `devices.forEach/filter` hatası giderildi.
- **`USE_THOUSAND_SEPARATOR` (1000+ ID/Dakika) Hataları:** `16:40+` slot bozulması (`00:1.13`) ve 1000+ ID'li laboratuvar/cihaz/duyuru bağlantılarındaki noktalı biçimlendirme tüm şablonlarda `|stringformat:'d'` ile düzeltildi.
- **Gece Yarısı UTC+3 Tarih Kayması:** `egitmen_paneli` ve `gunluk_yoklama` görünümlerinde `timezone.now()` yerine `timezone.localdate()` kullanıldı.
- **Dolu Saat Tutarlılığı:** `randevu_al` ekranındaki dolu saatler listesine `GELDI` durumu eklendi ve randevu oluşturma/iptal sonrası istatistik önbelleği temizlendi.

---

## [v1.1.0] - 2026-05-04 — Ortam, Güvenlik ve Refactor Güncellemesi

### Eklendi

- Python 3.13.13 ile temiz `.venv` ortamı kuruldu.
- `.env.example` eklendi.
- `docs/10_local_setup.md` ve `docs/11_refactor_notes.md` eklendi.
- Profil e-posta değişikliği için doğrulama kodu akışı eklendi.
- Temel testler eklendi.
- Kurumsal CSS katmanı eklendi (`booklab-base.css`, `booklab-corporate.css`, `pages/*.css`).

### Değişti

- `views.py` konu bazlı view modüllerine ayrıldı.
- `admin.py` konu bazlı admin modüllerine ayrıldı.
- Template içindeki sayfa içi `<style>` blokları CSS dosyalarına taşındı.
- README ve dokümantasyon güncel Python/Django sürümlerine göre yenilendi.

### Düzeltildi

- `cryptography` kurulumu MSYS Python yerine Python 3.13.13 ile çözüldü.
- Pasif kullanıcı durum mesajındaki `pasif_ogrenci` / `pasif_kullanici` uyuşmazlığı giderildi.
- Randevu iptal ve admin durum değiştirme işlemleri POST + CSRF yapısına alındı.
- E-posta doğrulama kodu tekrar gönderme akışı düzeltildi.
- PDF font yolundaki kırılgan path kullanımı düzeltildi.

---

## [v1.0.0] - 2026-02-13 — İlk Yayın

### Eklendi

- Kullanıcı kayıt ve giriş sistemi
- E-posta doğrulama mekanizması
- Pasif/aktif kullanıcı onay hiyerarşisi
- Laboratuvar ve cihaz bazlı randevu sistemi
- Admin paneli entegrasyonu
- Randevu çakışma kontrolü
- Dokümantasyon klasörü

---

[Önceki: SSS](08_faq.md) | [Ana README](../README.md)
