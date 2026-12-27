"""BookLab view uyumluluk kapisi.

TURKCE ARAMA: views ana giris, eski URL uyumlulugu.
Asil view kodlari konu bazli modullere ayrildi. `lab_sistemi.urls` halen
`from rezervasyon import views` kullandigi icin bu dosya public isimleri yeniden
aktarir.
"""

from .views_auth import CustomLoginView, kayit, email_dogrulama, sifre_sifirla_talep, kod_tekrar_gonder
from .views_public import anasayfa, lab_detay, istatistikler, kvkk_aydinlatma
from .views_seo import robots_txt, sitemap_xml, google_site_verification
from .views_calendar import genel_takvim, tum_events_api, lab_takvim, lab_events_api
from .views_randevu import randevu_al, randevularim, randevu_pdf_indir, randevu_excel_indir, randevu_iptal
from .views_profile import profil_duzenle, email_degisim_dogrulama
from .views_management import (
    onay_bekleyen_sayisi,
    egitmen_paneli,
    yonetim_duyurular,
    yonetim_mesajlar,
    gunluk_yoklama,
    durum_guncelle,
    ariza_bildir,
    kullanici_listesi,
    kullanici_durum_degistir,
    arizali_cihaz_listesi,
    cihaz_durum_degistir,
    cihaz_ekle,
    lab_ekle,
    lab_guncelle,
    ariza_coz,
    duyuru_ekle,
    duyuru_okundu_api,
    duyuru_durum_degistir,
    tum_randevular,
    tum_randevular_export,
    toplu_islem,
    toplu_onay_ajax,
    toplu_randevu,
    ariza_bildir_genel,
)
from .views_messaging import (
    kullanici_mesaj_gonder,
    mesajlarim_api,
    mesaj_okundu_api,
    sohbet_api,
    sohbet_gonder_api,
    sohbet_sil_api,
)
