"""
Uygulama URL Konfigürasyonu
"""
from django.contrib import admin
from django.urls import include, path
from django.conf.urls.i18n import i18n_patterns
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
from django.conf import settings
from django.conf.urls.static import static

# Views modülünü bütün olarak çekiyoruz
from rezervasyon import views

urlpatterns = [
    # ========================================================
    # 1. YÖNETİM VE API (SİSTEM)
    # ========================================================
    path("admin/", admin.site.urls),
    
    # --- API ENDPOINTS ---
    path("api/onay-bekleyen-sayisi/", views.onay_bekleyen_sayisi, name="onay_bekleyen_sayisi"),
    path("api/tum-randevular/", views.tum_events_api, name="tum_events_api"),
    path('api/lab/<int:lab_id>/events/', views.lab_events_api, name='lab_events_api'),
    path('api/toplu-onay/', views.toplu_onay_ajax, name='toplu_onay_ajax'),
    path("api/mesajlarim/", views.mesajlarim_api, name="mesajlarim_api"),
    path("api/mesajlarim/okundu/", views.mesaj_okundu_api, name="mesaj_okundu_api"),
    path("api/sohbet/", views.sohbet_api, name="sohbet_api"),
    path("api/sohbet/gonder/", views.sohbet_gonder_api, name="sohbet_gonder_api"),
    path("api/sohbet/sil/<int:mesaj_id>/", views.sohbet_sil_api, name="sohbet_sil_api"),
    path("api/duyuru-okundu/", views.duyuru_okundu_api, name="duyuru_okundu_api"),

    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap_xml"),
    path("googleb2cd96e0d1f92f64.html", views.google_site_verification, name="google_site_verification"),
    path("i18n/", include("django.conf.urls.i18n")),
]

urlpatterns += i18n_patterns(
    # ========================================================
    # 2. ANA SAYFA, GENEL VE SEO
    # ========================================================
    path("", views.anasayfa, name="anasayfa"),
    path("istatistikler/", views.istatistikler, name="istatistikler"),
    path("kvkk/", views.kvkk_aydinlatma, name="kvkk_aydinlatma"),

    # ========================================================
    # 3. KİMLİK DOĞRULAMA VE DOĞRULAMA (AUTH)
    # ========================================================
    path("giris/", views.CustomLoginView.as_view(), name="giris"),
    path("cikis/", auth_views.LogoutView.as_view(next_page="anasayfa"), name="cikis"),
    
    # Kayıt ve Email Doğrulama Akışı
    path("kayit/", views.kayit, name="kayit"),
    path("email-dogrulama/", views.email_dogrulama, name="email_dogrulama"),
    path('kod-tekrar-gonder/', views.kod_tekrar_gonder, name='kod_tekrar_gonder'),

    # Şifre Değiştirme (Giriş Yapmış Kullanıcı İçin)
    path("sifre-degistir/", auth_views.PasswordChangeView.as_view(template_name="sifre_degistir.html"), name="password_change"),
    path("sifre-degistir/tamam/", auth_views.PasswordChangeDoneView.as_view(template_name="sifre_basarili.html"), name="password_change_done"),

    # ========================================================
    # 4. ŞİFRE SIFIRLAMA (PASSWORD RESET - GÖRSEL MAİL ENTEGRELİ)
    # ========================================================
    
    # 1. Aşama: E-posta isteme 
    path('sifre-sifirla/', views.sifre_sifirla_talep, name='password_reset'),

    # 2. Aşama: E-posta gönderildi onay sayfası
    path(
        "sifre-sifirla/tamam/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="password_reset_flow.html",
            extra_context={"stage": "done"},
        ),
        name="password_reset_done",
    ),

    # 3. Aşama: Maile gelen linke tıklama (Yeni şifre belirleme)
    path(
        "sifre-sifirla/confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="password_reset_flow.html",
            extra_context={"stage": "confirm"},
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),

    # 4. Aşama: Şifre başarıyla sıfırlandı sayfası
    path(
        "sifre-sifirla/tamamlandi/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="password_reset_flow.html",
            extra_context={"stage": "complete"},
        ),
        name="password_reset_complete",
    ),

    # ========================================================
    # 5. TAKVİM VE LABORATUVAR İŞLEMLERİ
    # ========================================================
    path("takvim/", views.genel_takvim, name="genel_takvim"),
    path("lab/<int:lab_id>/", views.lab_detay, name="lab_detay"),
    path("cihaz/<int:cihaz_id>/", views.randevu_al, name="randevu_al"),
    path("ariza-bildir/<int:cihaz_id>/", views.ariza_bildir, name="ariza_bildir"),
    path("sorun-bildir/", views.ariza_bildir_genel, name="ariza_bildir_genel"),
    path('lab/<int:lab_id>/takvim/', views.lab_takvim, name='lab_takvim'),
    path('yonetim/cihaz-durum/<int:cihaz_id>/', views.cihaz_durum_degistir, name='cihaz_durum_degistir'),

    # ========================================================
    # 6. KULLANICI PROFİLİ VE YÖNETİM
    # ========================================================
    path("randevularim/", views.randevularim, name="randevularim"),
    path("randevularim/pdf-indir/", views.randevu_pdf_indir, name="randevu_pdf_indir"),
    path("randevularim/excel-indir/", views.randevu_excel_indir, name="randevu_excel_indir"),
    path("iptal/<int:randevu_id>/", views.randevu_iptal, name="randevu_iptal"),
    path("profil-duzenle/", views.profil_duzenle, name="profil_duzenle"),
    path("profil/email-dogrula/", views.email_degisim_dogrulama, name="email_degisim_dogrulama"),

    # Eğitmen Paneli
    path("yonetim/", views.egitmen_paneli, name="egitmen_paneli"),
    path("yonetim/duyurular/", views.yonetim_duyurular, name="yonetim_duyurular"),
    path("yonetim/mesajlar/", views.yonetim_mesajlar, name="yonetim_mesajlar"),
    # Günlük Yoklama (modüler — kaldırmak için bu satırı + view'ı + template'i sil)
    path("yonetim/yoklama/", views.gunluk_yoklama, name="gunluk_yoklama"),
    path("yonetim/kullanicilar/", views.kullanici_listesi, name="kullanici_listesi"),
    path("yonetim/kullanici-durum/<int:user_id>/", views.kullanici_durum_degistir, name="kullanici_durum_degistir"),
    path("yonetim/arizali-cihazlar/", views.arizali_cihaz_listesi, name="arizali_cihaz_listesi"),
    path("yonetim/cihaz-ekle/", views.cihaz_ekle, name="cihaz_ekle"),
    path("yonetim/lab-ekle/", views.lab_ekle, name="lab_ekle"),
    path("yonetim/lab-guncelle/<int:lab_id>/", views.lab_guncelle, name="lab_guncelle"),
    path("yonetim/ariza-coz/<int:ariza_id>/", views.ariza_coz, name="ariza_coz"),
    path("yonetim/duyuru-ekle/", views.duyuru_ekle, name="duyuru_ekle"),
    path("yonetim/duyuru-durum/<int:duyuru_id>/", views.duyuru_durum_degistir, name="duyuru_durum_degistir"),
    path("yonetim/mesaj-gonder/", views.kullanici_mesaj_gonder, name="kullanici_mesaj_gonder"),
    path("yonetim/tum-randevular/", views.tum_randevular, name="tum_randevular"),
    path("yonetim/tum-randevular/disa-aktar/", views.tum_randevular_export, name="tum_randevular_export"),
    path("yonetim/toplu-randevu/", views.toplu_randevu, name="toplu_randevu"),
    path("durum-degis/<int:randevu_id>/<str:yeni_durum>/", views.durum_guncelle, name="durum_guncelle"),
    path("yonetim/toplu-islem/", views.toplu_islem, name="toplu_islem"),
    prefix_default_language=False,
)

# --- MEDYA DOSYALARI ---
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
