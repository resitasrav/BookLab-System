# Bu dosya views.py dosyasindan ayrildi.
# TURKCE ARAMA ANAHTARLARI: view, sayfa, islem, BookLab

import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import transaction
from django.db.models import F, Prefetch
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from django.contrib.auth.models import User
from .export_reports import randevu_excel_olustur, randevu_pdf_olustur
from .models import Ariza, Cihaz, Duyuru, DuyuruOkunma, KullaniciMesaji, Laboratuvar, Randevu
from .view_helpers import (
    SLOT_DAKIKA,
    check_overlap,
    saat_yuvarla,
    otomatik_geldi_isaretle,
)

logger = logging.getLogger(__name__)


# TURKCE ARAMA: randevu alma, randevularim, iptal, pdf rapor
@login_required
def randevu_al(request, cihaz_id):
    secilen_cihaz = get_object_or_404(Cihaz.objects.select_related("lab"), id=cihaz_id)
    simdi = timezone.localtime()

    if not secilen_cihaz.aktif_mi:
        messages.error(request, f"'{secilen_cihaz.isim}' şu an bakımda olduğu için randevuya kapalı.")
        return redirect("lab_detay", lab_id=secilen_cihaz.lab.id)

    # Tarih belirleme (tek noktadan, ISO tarih-saat gelse de ilk 10 karakteri alir)
    secilen_tarih_str = (request.GET.get("tarih") or "").strip()[:10]
    try:
        secilen_tarih = (
            datetime.strptime(secilen_tarih_str, "%Y-%m-%d").date()
            if secilen_tarih_str
            else simdi.date()
        )
    except ValueError:
        secilen_tarih = simdi.date()

    # Takvimden gelen opsiyonel baslangic saati (?saat=09:00)
    on_secili_saat = (request.GET.get("saat") or "").strip()[:5]
    try:
        if on_secili_saat:
            datetime.strptime(on_secili_saat, "%H:%M")
    except ValueError:
        on_secili_saat = ""

    if request.method == "POST":
        try:
            t_obj = datetime.strptime(request.POST.get("tarih"), "%Y-%m-%d").date()
            b_saat_ham = datetime.strptime(request.POST.get("baslangic"), "%H:%M")
            bit_saat_ham = datetime.strptime(request.POST.get("bitis"), "%H:%M")

            # SAAT YUVARLAMA MANTIĞI: elle girilen saatler en yakın 10 dk dilime
            # yuvarlanır (merkezi helper). Ör: 09:07 -> 09:10.
            b_obj = saat_yuvarla(b_saat_ham).time()
            bit_obj = saat_yuvarla(bit_saat_ham).time()
            secilen_tarih = t_obj

        except Exception:
            messages.error(request, "Geçersiz tarih veya saat formatı.")
            return redirect("randevu_al", cihaz_id=cihaz_id)

        simdi = timezone.now()
        baslangic_dt = timezone.make_aware(datetime.combine(t_obj, b_obj))
        bitis_dt = timezone.make_aware(datetime.combine(t_obj, bit_obj))

        # 1. KURAL: Geçmişe Randevu Engeli
        if baslangic_dt < simdi:
            messages.error(request, "Geçmiş bir zamana randevu alamazsınız.")
            return redirect("randevu_al", cihaz_id=cihaz_id)

        # 2. KURAL: IPTAL_MIN_SURE_SAAT Kontrolü
        limit_vakti = simdi + timedelta(hours=settings.IPTAL_MIN_SURE_SAAT)
        if baslangic_dt < limit_vakti:
            messages.error(request, f"Randevu en geç {settings.IPTAL_MIN_SURE_SAAT} saat önceden alınmalıdır.")
            return redirect("randevu_al", cihaz_id=cihaz_id)

        # SÜRE KISITLAMALARI
        fark = (bitis_dt - baslangic_dt).total_seconds() / 3600

        if fark <= 0:
            messages.error(request, "Bitiş saati başlangıç saatinden sonra olmalıdır.")
            return redirect("randevu_al", cihaz_id=cihaz_id)

        if fark < (SLOT_DAKIKA / 60.0):
            messages.error(request, f"En az {SLOT_DAKIKA} dakikalık randevu almalısınız (saatler 10 dakikalık dilimlere yuvarlanır).")
            return redirect("randevu_al", cihaz_id=cihaz_id)

        if fark > settings.MAX_RANDEVU_SAATI:
            messages.error(request, f"En fazla {settings.MAX_RANDEVU_SAATI} saatlik randevu alabilirsiniz.")
            return redirect("randevu_al", cihaz_id=cihaz_id)

        # Çakışma Kontrolü ve Kayıt (yalnız cihaz bazlı)
        with transaction.atomic():
            cihaz_cakisiyor = check_overlap(secilen_cihaz, t_obj, b_obj, bit_obj)

            if cihaz_cakisiyor:
                messages.error(request, "Bu saat aralığı dolu veya yuvarlanan saatler başka bir randevuyla çakışıyor.")
            else:
                Randevu.objects.create(
                    kullanici=request.user,
                    cihaz=secilen_cihaz,
                    tarih=t_obj,
                    baslangic_saati=b_obj,
                    bitis_saati=bit_obj,
                )
                cache.delete_many([
                    "badge_sayaclari",
                    "booklab_istatistikler_genel",
                    "booklab_istatistikler_admin",
                ])
                messages.success(request, f"Randevunuz {b_obj.strftime('%H:%M')} - {bit_obj.strftime('%H:%M')} arasına oluşturuldu ve onaylandı.")
                return redirect("randevularim")

    # Mevcut randevuları listele (Çakışma engeliyle birebir tutarlı: Bekliyor, Onaylandı, Geldi)
    mevcut_randevular = (
        Randevu.objects
        .filter(
            cihaz=secilen_cihaz,
            tarih=secilen_tarih,
            durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI],
        )
        .select_related("kullanici")
        .order_by("baslangic_saati")
    )

    # AJAX tarih degisimi icin hafif JSON yaniti (sayfa yenilenmeden dolu saat guncelleme)
    if request.GET.get("format") == "json":
        return JsonResponse({
            "tarih": secilen_tarih.strftime("%Y-%m-%d"),
            "randevular": [
                {
                    "baslangic": r.baslangic_saati.strftime("%H:%M"),
                    "bitis": r.bitis_saati.strftime("%H:%M"),
                    "kullanici": r.kullanici.get_full_name() or r.kullanici.username,
                }
                for r in mevcut_randevular
            ],
        })

    return render(request, "randevu_form.html", {
        "cihaz": secilen_cihaz,
        "secilen_tarih": secilen_tarih.strftime("%Y-%m-%d"),
        "bugun_tarih": simdi.strftime("%Y-%m-%d"),
        "on_secili_saat": on_secili_saat,
        "mevcut_randevular": mevcut_randevular,
    })

@login_required
def randevularim(request):
    # 48 saat geçmiş onaylı randevuları otomatik "geldi" yap (lazy senkron)
    otomatik_geldi_isaretle()

    # Yerel saat dilimiyle aware karsilastirma (UTC sunucularda 3 saat kayma olmaz)
    simdi = timezone.localtime()

    # AY BAZLI FİLTRELEME - varsayılan olarak şu anki ayı gösterir
    ay_ara = request.GET.get('ay_ara')
    if ay_ara is None:
        ay_ara = simdi.strftime('%Y-%m')

    durum_ara = (request.GET.get('durum') or '').strip()
    gecerli_durumlar = {k for k, _ in Randevu.DURUM_SECENEKLERI}

    qs = (
        Randevu.objects
        .filter(kullanici=request.user)
        .select_related("cihaz__lab")
        .order_by("tarih", "baslangic_saati")
    )
    if ay_ara:
        try:
            yil, ay = ay_ara.split('-')
            qs = qs.filter(tarih__year=int(yil), tarih__month=int(ay))
        except (ValueError, AttributeError):
            pass

    if durum_ara in gecerli_durumlar:
        qs = qs.filter(durum=durum_ara)
    else:
        durum_ara = ''

    # Tek sorguda materyalize et; aktif/geçmiş ayrımı yerel saatle yapılır.
    tum = list(qs)
    mevcut_tz = timezone.get_current_timezone()

    aktif = []
    gecmis = []
    for r in tum:
        r_dt = timezone.make_aware(datetime.combine(r.tarih, r.baslangic_saati), mevcut_tz)
        if r_dt >= simdi and r.durum in (Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI):
            aktif.append(r)
        else:
            gecmis.append(r)

    context = {
        "aktif_randevular": aktif,
        "gecmis_randevular": reversed(gecmis),
        "search_ay": ay_ara,
        "search_durum": durum_ara,
        "durum_secenekleri": Randevu.DURUM_SECENEKLERI,
    }

    # Yönetici ise ana profilde günlük admin işlemlerini tek merkezden sun
    if request.user.is_staff:
        bekleyen_qs = (
            User.objects
            .filter(is_active=False)
            .select_related("profil")
            .order_by("-date_joined")
        )
        aktif_kullanicilar_qs = (
            User.objects
            .filter(is_active=True)
            .exclude(id=request.user.id)
            .select_related("profil")
            .order_by(F("last_login").desc(nulls_last=True), "-date_joined")
        )
        acik_arizalar_qs = (
            Ariza.objects
            .filter(cozuldu_mu=False)
            .select_related("cihaz__lab", "kullanici")
            .order_by("-tarih")
        )
        cihazlar_qs = Cihaz.objects.select_related("lab").order_by("aktif_mi", "lab__isim", "isim")
        mesaj_alici_listesi = list(
            User.objects.exclude(id=request.user.id).order_by("-is_active", "first_name", "username")[:150]
        )
        son_gonderilen_mesajlar = list(
            KullaniciMesaji.objects
            .select_related("alici", "gonderen")
            .order_by("-tarih")[:12]
        )
        context["yonetim_ozet"] = {
            "onay_bekleyenler": list(bekleyen_qs[:8]),
            "onay_bekleyen_sayisi": bekleyen_qs.count(),
            "son_aktif_kullanicilar": list(aktif_kullanicilar_qs[:6]),
            "cihazlar": list(cihazlar_qs[:10]),
            "toplam_cihaz": cihazlar_qs.count(),
            "pasif_cihaz_sayisi": cihazlar_qs.filter(aktif_mi=False).count(),
            "laboratuvarlar": list(Laboratuvar.objects.all().order_by("isim")),
            "acik_arizalar": list(acik_arizalar_qs[:8]),
            "acik_ariza_sayisi": acik_arizalar_qs.count(),
            "duyurular": list(
                Duyuru.objects.prefetch_related(
                    Prefetch(
                        "okunmalar",
                        queryset=DuyuruOkunma.objects.select_related("kullanici").order_by("-okunma_tarihi"),
                    )
                ).order_by("-tarih")[:6]
            ),
            "mesaj_alici_listesi": mesaj_alici_listesi,
            "son_gonderilen_mesajlar": son_gonderilen_mesajlar,
        }

    return render(request, "randevularim.html", context)

def _kullanici_randevu_export_sorgusu(request):
    """Kullanicinin randevularini istege bagli ay_ara / durum filtresiyle doner."""
    qs = (
        Randevu.objects
        .filter(kullanici=request.user)
        .select_related("cihaz__lab", "kullanici")
        .order_by("tarih", "baslangic_saati")
    )
    ay_ara = (request.GET.get("ay_ara") or "").strip()
    durum_ara = (request.GET.get("durum") or "").strip()
    gecerli_durumlar = dict(Randevu.DURUM_SECENEKLERI)
    etiket_parcalari = []

    if ay_ara:
        try:
            yil, ay = ay_ara.split("-")
            qs = qs.filter(tarih__year=int(yil), tarih__month=int(ay))
            etiket_parcalari.append(f"Dönem: {ay_ara}")
        except (ValueError, AttributeError):
            pass

    if durum_ara in gecerli_durumlar:
        qs = qs.filter(durum=durum_ara)
        etiket_parcalari.append(f"Durum: {gecerli_durumlar[durum_ara]}")

    donem_etiket = " · ".join(etiket_parcalari) if etiket_parcalari else "Tüm Dönemler"
    return qs, donem_etiket


@login_required
def randevu_pdf_indir(request):
    randevular, donem_etiket = _kullanici_randevu_export_sorgusu(request)
    filename = f"BookLab_Randevular_{request.user.username}.pdf"
    return randevu_pdf_olustur(
        randevular,
        rapor_baslik="BİREYSEL RANDEVU RAPORU",
        kullanici=request.user,
        donem_etiket=donem_etiket,
        yonetim_modu=False,
        filename=filename,
    )


@login_required
def randevu_excel_indir(request):
    randevular, donem_etiket = _kullanici_randevu_export_sorgusu(request)
    filename = f"BookLab_Randevular_{request.user.username}.xlsx"
    return randevu_excel_olustur(
        randevular,
        rapor_baslik="BookLab — Bireysel Randevu Raporu",
        kullanici=request.user,
        donem_etiket=donem_etiket,
        filename=filename,
    )

@login_required
@require_POST
def randevu_iptal(request, randevu_id):
    randevu = get_object_or_404(Randevu, id=randevu_id, kullanici=request.user)

    simdi = timezone.now()
    randevu_vakti = timezone.make_aware(datetime.combine(randevu.tarih, randevu.baslangic_saati))
    limit_vakti = simdi + timedelta(hours=settings.IPTAL_MIN_SURE_SAAT)

    if randevu_vakti < limit_vakti:
        messages.error(request, f"Randevuya {settings.IPTAL_MIN_SURE_SAAT} saatten az kaldığı için artık iptal edemezsiniz.")
        return redirect("randevularim")

    if randevu.durum in [Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI]:
        randevu.durum = Randevu.IPTAL
        randevu.save()
        cache.delete_many([
            "badge_sayaclari",
            "booklab_istatistikler_genel",
            "booklab_istatistikler_admin",
        ])
        messages.success(request, "Randevunuz başarıyla iptal edildi.")
    else:
        messages.error(request, "Bu randevu şu anki durumu nedeniyle iptal edilemez.")

    return redirect("randevularim")
