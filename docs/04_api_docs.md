# API ve Backend Notları (v2.0.0)

BookLab klasik Django MVT mimarisiyle çalışır. Takvim, yönetim rozetleri, anlık sohbet ve kullanıcı mesajları için hafif JSON endpointleri bulunur.

## JSON API Endpointleri

| Endpoint | Method | Açıklama | Yetki |
| :--- | :--- | :--- | :--- |
| `/api/onay-bekleyen-sayisi/` | GET | Pasif kullanıcı, bekleyen randevu ve açık arıza sayılarını döner (30 sn önbellekli) | Staff |
| `/api/tum-randevular/` | GET | Genel takvim event listesi (`?start=&end=&lab=&durum=` filtreli) | Giriş gerekli |
| `/api/lab/<lab_id>/events/` | GET | Laboratuvar takvimi event listesi (`?start=&end=&cihaz=` filtreli) | Giriş gerekli |
| `/api/toplu-onay/` | POST | Seçili randevulara AJAX toplu durum güncellemesi | Staff |
| `/api/mesajlarim/` | GET | Kullanıcıya yöneticiden gelen son 25 sistem içi mesaj ve okunmamış sayısı | Giriş gerekli |
| `/api/mesajlarim/okundu/` | POST | Tek mesajı (`mesaj_id`) veya tümünü (`hepsi=1`) okundu işaretler | Giriş gerekli |
| `/api/sohbet/` | GET | Delta-poll sohbet akışı (`?after_id=`), çevrimiçi kullanıcı sayısı ve okunmamış yönetici mesaj özeti | Giriş gerekli |
| `/api/sohbet/gonder/` | POST | Genel sohbete mesaj ekler (max 500 karakter, kullanıcı başına 2 sn spam koruması) | Giriş gerekli |
| `/api/sohbet/sil/<mesaj_id>/` | POST | Kullanıcının kendi mesajını veya yöneticinin herhangi bir mesajı silmesi | Sahibi veya Staff |
| `/cihaz/<cihaz_id>/?tarih=YYYY-MM-DD&format=json` | GET | Seçilen tarihteki dolu saat aralıklarını döner | Giriş gerekli |

## Sayfa, Rapor ve Yönetim Akışları

| URL | Method | Açıklama | Yetki |
| :--- | :--- | :--- | :--- |
| `/robots.txt`, `/sitemap.xml` | GET | Arama motoru tarama ve site haritası uçları | Herkese açık |
| `/kayit/`, `/email-dogrulama/`, `/kod-tekrar-gonder/` | GET/POST | Kayıt ve 6 haneli e-posta kod doğrulaması | Herkese açık |
| `/sifre-sifirla/` | GET/POST | Büyük/küçük harf duyarsız, aktif hesap kontrollü şifre sıfırlama | Herkese açık |
| `/profil/email-dogrula/` | GET/POST | Profil e-posta değişikliği doğrulama | Giriş gerekli |
| `/cihaz/<cihaz_id>/` | GET/POST | 10 dk dilimli tekli randevu alma | Giriş gerekli |
| `/yonetim/toplu-randevu/` | GET/POST | 24 saatlik kompakt ızgarada çoklu randevu oluşturma | Giriş gerekli |
| `/iptal/<randevu_id>/` | POST | Kullanıcının kendi randevusunu iptal etmesi | Giriş gerekli |
| `/randevularim/pdf-indir/`, `/randevularim/excel-indir/` | GET | Bireysel kurumsal PDF / `.xlsx` dışa aktarma | Giriş gerekli |
| `/yonetim/tum-randevular/disa-aktar/?format=pdf\|xlsx` | GET | Filtreli kurumsal yönetim raporu (max 5000 satır) | Staff |
| `/yonetim/mesaj-gonder/` | POST | Tek kullanıcıya veya tüm aktif kullanıcılara sistem içi mesaj gönderme | Staff |
| `/yonetim/lab-ekle/`, `/yonetim/lab-guncelle/<lab_id>/` | POST | Laboratuvar ekleme, fotoğraf ve kullanım kılavuzu güncelleme | Staff |
| `/yonetim/cihaz-ekle/`, `/yonetim/cihaz-durum/<cihaz_id>/` | POST | Cihaz ekleme ve aktif/pasif yapma | Staff |
| `/yonetim/duyuru-ekle/`, `/yonetim/duyuru-durum/<duyuru_id>/` | POST | Duyuru oluşturma ve yayına alma/kaldırma | Staff |
| `/yonetim/ariza-coz/<ariza_id>/` | POST | Açık arızayı çözüldü işaretleme | Staff |
| `/durum-degis/<randevu_id>/<yeni_durum>/` | POST | Randevu durum güncelleme | Staff |
| `/yonetim/toplu-islem/` | POST | Seçili randevulara toplu işlem | Staff |

## Randevu Çakışma Mantığı

Randevu çakışması yalnızca **cihaz ve tarih** bazında kontrol edilir. Aktif sayılan durumlar: `onay_bekleniyor`, `onaylandi`, `geldi`. Toplu randevuda mevcut aralıklar `araliklari_birlestir()` ile `O(K log K)` sürede birleştirilip 144 slot `O(S + K)` iki işaretçili taramayla işaretlenir.

## Güvenlik Notları

- Durum değiştiren tüm işlemler `@require_POST` ve CSRF korumalıdır.
- `next` / `HTTP_REFERER` yönlendirmeleri `url_has_allowed_host_and_scheme` ile Open Redirect saldırılarına karşı korunur.
- Sohbet mesajları frontend'de `textContent` ile render edilerek XSS engellenir.

---

[Önceki: Yönetici Rehberi](03_admin_guide.md) | [Sonraki: Veritabanı](05_database.md)
