# Bu dosya views.py dosyasindan ayrildi.
# TURKCE ARAMA ANAHTARLARI: view, sayfa, islem, BookLab

import json
import logging
from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404

from .models import Laboratuvar, Cihaz, Randevu

logger = logging.getLogger(__name__)


def _parse_iso_date(deger):
    """FullCalendar'in gonderdigi ISO tarih/tarih-saat parametresinden date cikarir."""
    if not deger:
        return None
    try:
        return datetime.strptime(deger[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


# TURKCE ARAMA: takvim, fullcalendar, event api, cihaz takvimi
@login_required
def genel_takvim(request):
    """Tüm laboratuvarların ortak takvimi"""
    labs = Laboratuvar.objects.all().order_by("isim")
    cihazlar_sorgu = Cihaz.objects.filter(aktif_mi=True).select_related("lab").order_by("lab__isim", "isim")
    cihazlar = [
        {"id": c.id, "isim": f"{c.lab.isim} — {c.isim}", "lab_id": c.lab_id}
        for c in cihazlar_sorgu
    ]
    cihazlar_json = json.dumps(cihazlar, cls=DjangoJSONEncoder)
    return render(
        request,
        "genel_takvim.html",
        {
            "cihazlar_json": cihazlar_json,
            "labs": labs,
        },
    )


@login_required
def tum_events_api(request):
    """
    Genel Takvim API: FullCalendar gorunur tarih araligina (?start=&end=) ve
    istege bagli lab/durum filtrelerine gore optimize edilmis JSON doner.
    """
    color_map = {
        Randevu.ONAYLANDI: "#1e4d7b",
        Randevu.ONAY_BEKLENIYOR: "#b7791f",
        Randevu.GELDI: "#0f766e",
        Randevu.GELMEDI: "#64748b",
        Randevu.REDDEDILDI: "#b42318",
    }

    gecerli_durumlar = [Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI]
    randevular = (
        Randevu.objects
        .filter(durum__in=gecerli_durumlar)
        .select_related("cihaz__lab", "kullanici")
    )

    # FullCalendar gorunur tarih araligi filtresi (tum gecmisi cekmeyi onler)
    start_date = _parse_iso_date(request.GET.get("start"))
    end_date = _parse_iso_date(request.GET.get("end"))
    if start_date:
        randevular = randevular.filter(tarih__gte=start_date)
    if end_date:
        randevular = randevular.filter(tarih__lte=end_date)

    lab_id = request.GET.get("lab")
    if lab_id and lab_id.isdigit():
        randevular = randevular.filter(cihaz__lab_id=int(lab_id))

    durum = request.GET.get("durum")
    if durum in gecerli_durumlar:
        randevular = randevular.filter(durum=durum)

    events = [
        {
            "id": r.id,
            "title": f"{r.cihaz.isim} ({r.baslangic_saati.strftime('%H:%M')}-{r.bitis_saati.strftime('%H:%M')})",
            "start": f"{r.tarih.isoformat()}T{r.baslangic_saati.strftime('%H:%M:%S')}",
            "end": f"{r.tarih.isoformat()}T{r.bitis_saati.strftime('%H:%M:%S')}",
            "color": color_map.get(r.durum, "#1e4d7b"),
            "extendedProps": {
                "lab_adi": r.cihaz.lab.isim,
                "lab_id": r.cihaz.lab_id,
                "cihaz_isim": r.cihaz.isim,
                "kullanici": r.kullanici.get_full_name() or r.kullanici.username,
                "durum": r.get_durum_display(),
                "durum_kod": r.durum,
            },
        }
        for r in randevular
    ]
    return JsonResponse(events, safe=False)


@login_required
def lab_takvim(request, lab_id):
    lab = get_object_or_404(Laboratuvar, id=lab_id)
    cihazlar = list(Cihaz.objects.filter(lab=lab, aktif_mi=True).order_by("isim").values("id", "isim"))
    return render(
        request,
        "lab_takvim.html",
        {
            "lab": lab,
            "cihazlar": cihazlar,
            "cihazlar_json": json.dumps(cihazlar, cls=DjangoJSONEncoder),
        },
    )


@login_required
def lab_events_api(request, lab_id):
    color_map = {
        Randevu.ONAYLANDI: "#1e4d7b",
        Randevu.ONAY_BEKLENIYOR: "#b7791f",
        Randevu.GELDI: "#0f766e",
    }
    gecerli_durumlar = [Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI]
    randevular = (
        Randevu.objects
        .filter(cihaz__lab_id=lab_id, durum__in=gecerli_durumlar)
        .select_related("cihaz", "kullanici")
    )

    start_date = _parse_iso_date(request.GET.get("start"))
    end_date = _parse_iso_date(request.GET.get("end"))
    if start_date:
        randevular = randevular.filter(tarih__gte=start_date)
    if end_date:
        randevular = randevular.filter(tarih__lte=end_date)

    cihaz_id = request.GET.get("cihaz")
    if cihaz_id and cihaz_id.isdigit():
        randevular = randevular.filter(cihaz_id=int(cihaz_id))

    events = [
        {
            "id": r.id,
            "title": r.cihaz.isim,
            "start": f"{r.tarih.isoformat()}T{r.baslangic_saati.strftime('%H:%M:%S')}",
            "end": f"{r.tarih.isoformat()}T{r.bitis_saati.strftime('%H:%M:%S')}",
            "color": color_map.get(r.durum, "#1e4d7b"),
            "extendedProps": {
                "cihaz_isim": r.cihaz.isim,
                "kullanici": r.kullanici.get_full_name() or r.kullanici.username,
                "durum": r.get_durum_display(),
                "durum_kod": r.durum,
            },
        }
        for r in randevular
    ]
    return JsonResponse(events, safe=False)
