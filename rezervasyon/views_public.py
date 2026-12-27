# Bu dosya views.py dosyasindan ayrildi.
# TURKCE ARAMA ANAHTARLARI: view, sayfa, islem, BookLab

import json
import logging
from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.shortcuts import render, get_object_or_404
from django.utils import timezone

from .models import Laboratuvar, Cihaz, Randevu, Profil, Duyuru, Ariza
from .ozel_gunler import ozel_gun_getir

logger = logging.getLogger(__name__)


# TURKCE ARAMA: ana sayfa, laboratuvar detay, duyuru, ozel gun
def anasayfa(request):
    bugun = timezone.localdate()

    # Özel gün kontrolü (yöneticiler ?ozel_gun_test=YYYY-MM-DD ile önizleme yapabilir)
    test_tarih = None
    if request.user.is_authenticated and request.user.is_staff:
        test_str = (request.GET.get("ozel_gun_test") or "").strip()[:10]
        if test_str:
            try:
                test_tarih = datetime.strptime(test_str, "%Y-%m-%d").date()
            except ValueError:
                test_tarih = None
    ozel_gun = ozel_gun_getir(test_tarih)

    context = {
        "labs": [],
        "duyurular": [],
        "bugun": bugun,
        "ozel_gun": ozel_gun,
        "ozel_gun_onizleme": bool(test_tarih),
    }

    # Laboratuvarlar, cihaz sayıları ve duyurular yalnızca giriş yapmış kullanıcılara gösterilir.
    if request.user.is_authenticated:
        context["labs"] = (
            Laboratuvar.objects
            .annotate(
                toplam_cihaz=Count("cihaz", distinct=True),
                aktif_cihaz=Count("cihaz", filter=Q(cihaz__aktif_mi=True), distinct=True),
            )
            .order_by("isim")
        )
        context["duyurular"] = Duyuru.objects.filter(aktif_mi=True).order_by("-tarih")

        simdi_yerel = timezone.localtime()
        aktif_sorgu = (
            Randevu.objects
            .filter(
                kullanici=request.user,
                durum__in=[Randevu.ONAYLANDI, Randevu.ONAY_BEKLENIYOR],
            )
            .filter(
                Q(tarih__gt=bugun)
                | Q(tarih=bugun, bitis_saati__gt=simdi_yerel.time())
            )
            .select_related("cihaz__lab")
            .order_by("tarih", "baslangic_saati")
        )
        context["aktif_randevu_sayisi"] = aktif_sorgu.count()
        context["siradaki_randevu"] = aktif_sorgu.first()

    return render(request, "index.html", context)


@login_required
def lab_detay(request, lab_id):
    secilen_lab = get_object_or_404(Laboratuvar, id=lab_id)
    simdi = timezone.localtime()
    bugun = simdi.date()
    simdi_saat = simdi.time()

    cihaz_listesi = list(
        Cihaz.objects
        .filter(lab=secilen_lab)
        .annotate(
            bugun_randevu_sayisi=Count(
                "randevu",
                filter=Q(
                    randevu__tarih=bugun,
                    randevu__durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI],
                ),
            )
        )
        .order_by("-aktif_mi", "isim")
    )

    kullanimdaki_idler = set(
        Randevu.objects
        .filter(
            cihaz__lab=secilen_lab,
            tarih=bugun,
            durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI],
            baslangic_saati__lte=simdi_saat,
            bitis_saati__gt=simdi_saat,
        )
        .values_list("cihaz_id", flat=True)
    )
    for cihaz in cihaz_listesi:
        cihaz.su_an_kullanimda = cihaz.id in kullanimdaki_idler

    return render(
        request,
        "lab_detay.html",
        {
            "lab": secilen_lab,
            "cihazlar": cihaz_listesi,
        },
    )


# ========================================================
# İSTATİSTİKLER - TEK SORGULU AGGREGATE + 60 SN ÖNBELLEK
# ========================================================
_AY_ADLARI_TR = {
    1: "Oca", 2: "Şub", 3: "Mar", 4: "Nis", 5: "May", 6: "Haz",
    7: "Tem", 8: "Ağu", 9: "Eyl", 10: "Eki", 11: "Kas", 12: "Ara",
}


def _son_6_ay_trendi():
    """Son 6 ayın toplam ve tamamlanan randevu trendini tek sorguda hesaplar."""
    bugun = timezone.localdate()
    aylar = []
    yil, ay = bugun.year, bugun.month
    for _ in range(6):
        aylar.append((yil, ay))
        ay -= 1
        if ay == 0:
            ay = 12
            yil -= 1
    aylar.reverse()

    baslangic_yil, baslangic_ay = aylar[0]
    baslangic_tarih = bugun.replace(year=baslangic_yil, month=baslangic_ay, day=1)

    satirlar = (
        Randevu.objects
        .filter(tarih__gte=baslangic_tarih)
        .annotate(ay=TruncMonth("tarih"))
        .values("ay")
        .annotate(
            toplam=Count("id"),
            tamamlanan=Count("id", filter=Q(durum=Randevu.GELDI)),
        )
    )
    harita = {
        (s["ay"].year, s["ay"].month): (s["toplam"], s["tamamlanan"])
        for s in satirlar if s["ay"]
    }

    return {
        "labels": [f"{_AY_ADLARI_TR[a]} {y}" for y, a in aylar],
        "toplam": [harita.get((y, a), (0, 0))[0] for y, a in aylar],
        "tamamlanan": [harita.get((y, a), (0, 0))[1] for y, a in aylar],
    }


def _istatistikler_verisi_al():
    """Model başına tek aggregate sorgusu + 60 sn cache ile düşük bütçeli sunucu dostu özet."""
    cached = cache.get("booklab_istatistikler_genel")
    if cached is not None:
        return cached

    now = timezone.localtime()

    cihaz_agg = Cihaz.objects.aggregate(
        toplam_cihaz=Count("id"),
        aktif_cihaz=Count("id", filter=Q(aktif_mi=True)),
        ariza_cihaz=Count("id", filter=Q(aktif_mi=False)),
    )
    profil_agg = Profil.objects.aggregate(
        aktif=Count("id", filter=Q(status="aktif_kullanici")),
        onay_bekleyen=Count("id", filter=Q(status="pasif_kullanici")),
    )
    randevu_agg = Randevu.objects.aggregate(
        toplam=Count("id"),
        bu_ay=Count("id", filter=Q(tarih__year=now.year, tarih__month=now.month)),
        onaylanan=Count("id", filter=Q(durum=Randevu.ONAYLANDI)),
        onay_bekleme=Count("id", filter=Q(durum=Randevu.ONAY_BEKLENIYOR)),
        tamamlanan=Count("id", filter=Q(durum=Randevu.GELDI)),
        iptal=Count("id", filter=Q(durum__in=[Randevu.IPTAL, Randevu.REDDEDILDI])),
        gelmedi=Count("id", filter=Q(durum=Randevu.GELMEDI)),
    )
    ariza_agg = Ariza.objects.aggregate(
        toplam=Count("id"),
        acik=Count("id", filter=Q(cozuldu_mu=False)),
        cozulen=Count("id", filter=Q(cozuldu_mu=True)),
    )

    sonuc = {
        "lab": {
            "toplam": Laboratuvar.objects.count(),
            **cihaz_agg,
        },
        "kullanici": {
            "toplam": User.objects.count(),
            **profil_agg,
        },
        "randevu": randevu_agg,
        "ariza": ariza_agg,
        "trend": _son_6_ay_trendi(),
    }
    cache.set("booklab_istatistikler_genel", sonuc, 60)
    return sonuc


@login_required
def istatistikler(request):
    """Modern analitik istatistik sayfası (60 sn önbellekli)."""
    veriler = dict(_istatistikler_verisi_al())
    r = veriler["randevu"]

    randevu_chart_data = {
        "labels": ["Onaylandı", "Tamamlandı", "Beklemede", "İptal / Red", "Katılmadı"],
        "data": [r["onaylanan"], r["tamamlanan"], r["onay_bekleme"], r["iptal"], r["gelmedi"]],
    }

    context = {
        "veriler": veriler,
        "is_staff": request.user.is_staff,
        "randevu_chart_data": randevu_chart_data,
        "trend_chart_data": veriler["trend"],
    }

    if request.user.is_staff:
        admin_veri = cache.get("booklab_istatistikler_admin")
        if admin_veri is None:
            lab_randevular = list(
                Randevu.objects.values("cihaz__lab__isim")
                .annotate(count=Count("id"))
                .order_by("-count")
            )
            cihaz_randevular = list(
                Randevu.objects.values("cihaz__isim")
                .annotate(count=Count("id"))
                .order_by("-count")[:10]
            )
            kullanicilar = list(Profil.objects.values("status").annotate(count=Count("id")))
            en_aktif_kullanicilar = list(
                User.objects.annotate(randevu_count=Count("randevu"))
                .filter(randevu_count__gt=0)
                .values("username", "first_name", "last_name", "randevu_count")
                .order_by("-randevu_count")[:10]
            )
            admin_veri = {
                "lab_randevular": lab_randevular,
                "cihaz_randevular": cihaz_randevular,
                "kullanicilar": kullanicilar,
                "en_aktif_kullanicilar": en_aktif_kullanicilar,
            }
            cache.set("booklab_istatistikler_admin", admin_veri, 60)

        veriler["admin"] = admin_veri
        context["lab_chart_data"] = {
            "labels": [item["cihaz__lab__isim"] or "Diğer" for item in admin_veri["lab_randevular"]],
            "data": [item["count"] for item in admin_veri["lab_randevular"]],
        }
        context["cihaz_chart_data"] = {
            "labels": [item["cihaz__isim"] or "Diğer" for item in admin_veri["cihaz_randevular"]],
            "data": [item["count"] for item in admin_veri["cihaz_randevular"]],
        }

    return render(request, "istatistikler.html", context)


def kvkk_aydinlatma(request):
    """6698 sayili KVKK Aydinlatma Metni ve Gizlilik Politikasi sayfasi."""
    return render(request, "kvkk.html", {"son_guncelleme": "27 Aralık 2026"})
