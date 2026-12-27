# Bu dosya views.py dosyasindan ayrildi.
# TURKCE ARAMA ANAHTARLARI: view, sayfa, islem, BookLab

import json
import logging
from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count, Q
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
# İSTATİSTİKLER - MODÜLER VE KOLAYCA KALDIRILAB İLİR
# ========================================================
def _istatistikler_verisi_al():
    """
    İstatistikler verisini merkezi olarak hazırlar.
    Kolayca kaldırılabilir: bu fonksiyon + URL + template
    """
    bugun = timezone.now().date()
    ay_baslangici = timezone.now().replace(day=1).date()
    
    # Genel İstatistikler
    toplam_lab = Laboratuvar.objects.count()
    toplam_cihaz = Cihaz.objects.count()
    aktif_cihaz = Cihaz.objects.filter(aktif_mi=True).count()
    ariza_cihaz = Cihaz.objects.filter(aktif_mi=False).count()
    
    # Kullanıcı İstatistikleri
    toplam_kullanici = User.objects.count()
    aktif_kullanici = Profil.objects.filter(status='aktif_kullanici').count()
    onay_bekleyen = Profil.objects.filter(status='pasif_kullanici').count()
    
    # Randevu İstatistikleri
    toplam_randevu = Randevu.objects.count()
    now = timezone.now()
    ay_randevusu = Randevu.objects.filter(
        tarih__year=now.year,
        tarih__month=now.month,
    ).count()
    onaylanan_randevu = Randevu.objects.filter(durum=Randevu.ONAYLANDI).count()
    onay_bekleme_randevu = Randevu.objects.filter(durum=Randevu.ONAY_BEKLENIYOR).count()
    tamamlanan_randevu = Randevu.objects.filter(durum=Randevu.GELDI).count()
    iptal_randevu = Randevu.objects.filter(durum=Randevu.IPTAL).count()
    
    # Arıza İstatistikleri
    toplam_ariza = Ariza.objects.count()
    acik_ariza = Ariza.objects.filter(cozuldu_mu=False).count()
    cozulen_ariza = Ariza.objects.filter(cozuldu_mu=True).count()
    
    return {
        'lab': {
            'toplam': toplam_lab,
            'toplam_cihaz': toplam_cihaz,
            'aktif_cihaz': aktif_cihaz,
            'ariza_cihaz': ariza_cihaz,
        },
        'kullanici': {
            'toplam': toplam_kullanici,
            'aktif': aktif_kullanici,
            'onay_bekleyen': onay_bekleyen,
        },
        'randevu': {
            'toplam': toplam_randevu,
            'bu_ay': ay_randevusu,
            'onaylanan': onaylanan_randevu,
            'onay_bekleme': onay_bekleme_randevu,
            'tamamlanan': tamamlanan_randevu,
            'iptal': iptal_randevu,
        },
        'ariza': {
            'toplam': toplam_ariza,
            'acik': acik_ariza,
            'cozulen': cozulen_ariza,
        }
    }

@login_required
def istatistikler(request):
    """
    Herkese açık istatistikler sayfası.
    Admin ise detaylı tabloları + grafikleri görür, diğerleri genel istatistikleri görür.
    """
    veriler = _istatistikler_verisi_al()
    r = veriler['randevu']

    # Randevu durum chart'ı için JSON (herkese açık)
    randevu_chart_json = json.dumps({
        'labels': ['Onaylanan', 'Onay Bekleyen', 'Tamamlanan', 'İptal'],
        'data': [r['onaylanan'], r['onay_bekleme'], r['tamamlanan'], r['iptal']],
        'colors': ['#1e4d7b', '#b7791f', '#0f766e', '#b42318'],
    })

    context = {
        "veriler": veriler,
        "is_staff": request.user.is_staff,
        "randevu_chart_json": randevu_chart_json,
    }

    # Admin için detaylı veriler ve ek grafikler
    if request.user.is_staff:
        lab_randevular = list(
            Randevu.objects.values('cihaz__lab__isim')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
        cihaz_randevular = list(
            Randevu.objects.values('cihaz__isim')
            .annotate(count=Count('id'))
            .order_by('-count')[:10]
        )
        kullanicilar = list(Profil.objects.values('status').annotate(count=Count('id')))
        en_aktif_kullanicilar = (
            User.objects.annotate(randevu_count=Count('randevu'))
            .select_related('profil')
            .order_by('-randevu_count')[:10]
        )

        veriler['admin'] = {
            'lab_randevular': lab_randevular,
            'cihaz_randevular': cihaz_randevular,
            'kullanicilar': kullanicilar,
            'en_aktif_kullanicilar': en_aktif_kullanicilar,
        }

        # Lab dağılımı chart JSON
        context['lab_chart_json'] = json.dumps({
            'labels': [item['cihaz__lab__isim'] or 'Bilinmeyen' for item in lab_randevular],
            'data': [item['count'] for item in lab_randevular],
        })

        # Cihaz top 10 chart JSON
        context['cihaz_chart_json'] = json.dumps({
            'labels': [item['cihaz__isim'] or 'Bilinmeyen' for item in cihaz_randevular],
            'data': [item['count'] for item in cihaz_randevular],
        })

    return render(request, "istatistikler.html", context)
