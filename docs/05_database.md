# Veritabanı Yapısı (v2.0.0)

BookLab geliştirme ve düşük bütçeli üretim ortamlarında SQLite (**WAL modu**, `synchronous=NORMAL`, `timeout=20`, `cache_size=-8000`) kullanır. Modeller `rezervasyon/models.py` içinde tanımlıdır.

## Ana Modeller

### Laboratuvar

| Alan | Açıklama |
| :--- | :--- |
| `isim` | Laboratuvar adı |
| `aciklama` | Laboratuvar açıklaması |
| `resim` | Laboratuvar fotoğrafı (Pillow ile otomatik optimize edilir) |
| `kullanim_kilavuzu` | Kullanım kılavuzu dosyası (`.pdf`, `.docx`, `.txt`, `.md`) |

### Cihaz

| Alan | Açıklama |
| :--- | :--- |
| `lab` | Bağlı olduğu laboratuvar (`ForeignKey`) |
| `isim` | Cihaz adı |
| `aktif_mi` | Kullanıma açık mı |
| `aciklama` | Cihaz açıklaması veya bakım notu |
| `resim` | Cihaz fotoğrafı (Pillow ile otomatik optimize edilir) |

### Randevu

| Alan | Açıklama |
| :--- | :--- |
| `kullanici` | Randevuyu alan kullanıcı |
| `cihaz` | Seçilen cihaz |
| `tarih` | Randevu tarihi |
| `baslangic_saati` | Başlangıç saati (10 dk dilimli) |
| `bitis_saati` | Bitiş saati (10 dk dilimli) |
| `durum` | `onay_bekleniyor`, `onaylandi` (varsayılan), `reddedildi`, `geldi`, `gelmedi`, `iptal_edildi` |
| `onaylayan_admin` | İşlemi yapan yönetici |

**Bileşik İndeksler (Migration `0022`):**
- `idx_rnd_cihaz_tar_dur`: `(cihaz, tarih, durum)` — çakışma ve cihaz takvimi sorguları
- `idx_rnd_durum_tarih`: `(durum, tarih)` — yaklaşan randevular ve 48 saat otomatik `geldi` taraması
- `idx_rnd_kull_tarih`: `(kullanici, tarih)` — kullanıcı geçmişi ve raporları
- `idx_rnd_tarih_saat`: `(tarih, baslangic_saati)` — genel takvim ve günlük yoklama

### Profil

Django `User` modeline bire bir bağlı ek kullanıcı bilgisidir.

| Alan | Açıklama |
| :--- | :--- |
| `user` | Django kullanıcı bağlantısı (`OneToOneField`) |
| `telefon` | 0 ile başlayan 11 haneli telefon numarası |
| `resim` | Profil resmi |
| `dogrulama_kodu` | Uyumluluk doğrulama kodu alanı |
| `kod_olusturma_tarihi` | Kod oluşturma zamanı |
| `status` | `pasif_kullanici`, `aktif_kullanici`, `iptal` |
| `email_dogrulandi` | E-posta doğrulandı mı |
| `email_dogrulama_tarihi` | Doğrulama zamanı |

### Ariza

| Alan | Açıklama |
| :--- | :--- |
| `kullanici` | Bildiren kullanıcı |
| `cihaz` | İlgili cihaz (`null=True` ise genel sistem sorunu) |
| `aciklama` | Arıza açıklaması |
| `cozuldu_mu` | Çözüldü mü |
| `tarih` | Bildirim zamanı |

**Bileşik İndeks:** `idx_ariza_coz_tarih` (`cozuldu_mu, tarih`).

### Duyuru

| Alan | Açıklama |
| :--- | :--- |
| `baslik` | Duyuru başlığı |
| `icerik` | Duyuru içeriği |
| `gorsel` | İsteğe bağlı duyuru görseli (Lightbox ile büyütülür) |
| `kapatilabilir_mi` | Kullanıcı tarafından okundu işaretlenebilir mi |
| `aktif_mi` | Yayında mı |
| `tarih` | Oluşturma zamanı |

### KullaniciMesaji (Yeni — Migration `0023`)

Yöneticiden belirli bir kullanıcıya (veya toplu olarak tüm aktif kullanıcılara) gönderilen sistem içi bildirim mesajlarını saklar.

| Alan | Açıklama |
| :--- | :--- |
| `gonderen` | Gönderen yönetici (`SET_NULL`) |
| `alici` | Alıcı kullanıcı (`CASCADE`) |
| `baslik` | Mesaj konusu (max 120 karakter) |
| `icerik` | Mesaj metni (max 1000 karakter) |
| `okundu_mu` | Alıcı tarafından okundu mu |
| `tarih` | Gönderim zamanı |

**Bileşik İndeks:** `idx_kmesaj_alici_okundu` (`alici, okundu_mu, -tarih`).

### SohbetMesaji (Yeni — Migration `0023`)

Sisteme giriş yapmış kullanıcıların anlık genel bilgi paylaşımı yaptığı sohbet mesajlarını saklar.

| Alan | Açıklama |
| :--- | :--- |
| `gonderen` | Mesajı yazan kullanıcı (`CASCADE`) |
| `icerik` | Mesaj metni (max 500 karakter) |
| `tarih` | Gönderim zamanı |

**İndeks:** `idx_sohbet_tarih` (`tarih`) + birincil anahtar `id` üzerinde delta-poll (`id__gt`).

## Proxy Modeller

- `OnayBekleyenler` — pasif / onay bekleyen kullanıcılar admin görünümü
- `AktifKullanicilar` — aktif kullanıcılar admin görünümü

---

[Önceki: API ve Backend](04_api_docs.md) | [Sonraki: Mimari](06_architecture.md)
