# TURKCE ARAMA ANAHTARLARI: mesajlasma, yonetici mesaji, genel sohbet, anlik chat, bildirim

import json
import time

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import KullaniciMesaji, SohbetMesaji

ONLINE_CACHE_KEY = "booklab_sohbet_online_kullanicilar"
ONLINE_TTL_SANIYE = 90
SOHBET_LIMIT_SANIYE = 2
SOHBET_MAX_KARAKTER = 500


def _okunmamis_cache_key(user_id):
    return f"booklab_okunmamis_mesaj_{user_id}"


def _okunmamis_sayisi_al(user):
    key = _okunmamis_cache_key(user.id)
    val = cache.get(key)
    if val is None:
        val = KullaniciMesaji.objects.filter(alici=user, okundu_mu=False).count()
        cache.set(key, val, 15)
    return val


def _online_guncelle(user_id):
    """DB yazmadan LocMemCache uzerinde son 90 sn icinde aktif kullanici sayisini tutar."""
    simdi = time.time()
    harita = cache.get(ONLINE_CACHE_KEY) or {}
    guncel = {uid: ts for uid, ts in harita.items() if (simdi - ts) <= ONLINE_TTL_SANIYE}
    guncel[user_id] = simdi
    cache.set(ONLINE_CACHE_KEY, guncel, ONLINE_TTL_SANIYE + 30)
    return len(guncel)


def _guvenli_yonlendir(request, fallback="randevularim"):
    for aday in (request.POST.get("next"), request.META.get("HTTP_REFERER")):
        if aday and url_has_allowed_host_and_scheme(
            url=aday,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(aday)
    return redirect(fallback)


def _sohbet_serialize(msg, istek_kullanici):
    yerel = timezone.localtime(msg.tarih)
    g = msg.gonderen
    ad = (g.get_full_name() or g.username).strip()
    return {
        "id": msg.id,
        "gonderen_id": g.id,
        "gonderen_ad": ad,
        "gonderen_username": g.username,
        "gonderen_staff": bool(g.is_staff),
        "bas_harf": (ad[:1] or "?").upper(),
        "icerik": msg.icerik,
        "saat": yerel.strftime("%H:%M"),
        "tarih": yerel.strftime("%d.%m.%Y"),
        "benim": g.id == istek_kullanici.id,
        "silebilir": (g.id == istek_kullanici.id) or bool(istek_kullanici.is_staff),
    }


def _direkt_serialize(msg):
    yerel = timezone.localtime(msg.tarih)
    g = msg.gonderen
    gonderen_ad = (g.get_full_name() or g.username) if g else "Sistem Yönetimi"
    return {
        "id": msg.id,
        "baslik": msg.baslik or "Yönetici Mesajı",
        "icerik": msg.icerik,
        "gonderen_ad": gonderen_ad,
        "okundu_mu": bool(msg.okundu_mu),
        "tarih_str": yerel.strftime("%d.%m.%Y %H:%M"),
    }


@staff_member_required
@require_POST
def kullanici_mesaj_gonder(request):
    """Yönetici profilinden belirli bir kullanıcıya veya tüm aktif kullanıcılara sistem içi mesaj gönderir."""
    alici_secim = (request.POST.get("alici") or "").strip()
    baslik = (request.POST.get("baslik") or "").strip()[:120] or "Yönetici Mesajı"
    icerik = (request.POST.get("icerik") or "").strip()[:1000]

    if not icerik:
        messages.error(request, "Mesaj içeriği boş bırakılamaz.")
        return _guvenli_yonlendir(request)

    if alici_secim == "tum_aktif":
        hedefler = list(User.objects.filter(is_active=True).exclude(id=request.user.id))
        if not hedefler:
            messages.warning(request, "Mesaj gönderilecek başka aktif kullanıcı bulunamadı.")
            return _guvenli_yonlendir(request)
        KullaniciMesaji.objects.bulk_create([
            KullaniciMesaji(
                gonderen=request.user,
                alici=u,
                baslik=baslik,
                icerik=icerik,
            )
            for u in hedefler
        ])
        cache.delete_many([_okunmamis_cache_key(u.id) for u in hedefler])
        messages.success(request, f"{len(hedefler)} aktif kullanıcıya sistem içi mesaj gönderildi.")
        return _guvenli_yonlendir(request)

    if not alici_secim.isdigit():
        messages.error(request, "Lütfen geçerli bir alıcı kullanıcı seçin.")
        return _guvenli_yonlendir(request)

    alici = get_object_or_404(User, id=int(alici_secim))
    KullaniciMesaji.objects.create(
        gonderen=request.user,
        alici=alici,
        baslik=baslik,
        icerik=icerik,
    )
    cache.delete(_okunmamis_cache_key(alici.id))
    messages.success(request, f"'{alici.get_full_name() or alici.username}' kullanıcısına sistem içi mesaj gönderildi.")
    return _guvenli_yonlendir(request)


@login_required
def mesajlarim_api(request):
    """Kullanıcıya yönetici tarafından gönderilen son 25 sistem içi mesajı döner."""
    mesajlar = list(
        KullaniciMesaji.objects
        .filter(alici=request.user)
        .select_related("gonderen")
        .order_by("-tarih")[:25]
    )
    okunmamis = sum(1 for m in mesajlar if not m.okundu_mu)
    if len(mesajlar) == 25:
        okunmamis = KullaniciMesaji.objects.filter(alici=request.user, okundu_mu=False).count()
    cache.set(_okunmamis_cache_key(request.user.id), okunmamis, 15)

    return JsonResponse({
        "okunmamis_sayisi": okunmamis,
        "mesajlar": [_direkt_serialize(m) for m in mesajlar],
    })


@login_required
@require_POST
def mesaj_okundu_api(request):
    """Tek bir yönetici mesajını veya tümünü okundu olarak işaretler."""
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, UnicodeDecodeError):
        payload = {}

    hepsi = payload.get("hepsi") or request.POST.get("hepsi")
    mesaj_id = payload.get("mesaj_id") or request.POST.get("mesaj_id")

    if hepsi:
        KullaniciMesaji.objects.filter(alici=request.user, okundu_mu=False).update(okundu_mu=True)
    elif str(mesaj_id).isdigit():
        KullaniciMesaji.objects.filter(id=int(mesaj_id), alici=request.user).update(okundu_mu=True)

    cache.delete(_okunmamis_cache_key(request.user.id))
    kalan = _okunmamis_sayisi_al(request.user)
    return JsonResponse({"ok": True, "okunmamis_sayisi": kalan})


@login_required
def sohbet_api(request):
    """Düşük sunucu maliyetli delta-poll sohbet + okunmamış yönetici mesajı + çevrimiçi sayısı."""
    online_sayisi = _online_guncelle(request.user.id)
    after_raw = (request.GET.get("after_id") or "0").strip()
    after_id = int(after_raw) if after_raw.isdigit() else 0

    if after_id > 0:
        kayitlar = list(
            SohbetMesaji.objects
            .filter(id__gt=after_id)
            .select_related("gonderen")
            .order_by("id")[:50]
        )
    else:
        kayitlar = list(
            SohbetMesaji.objects
            .select_related("gonderen")
            .order_by("-id")[:50]
        )
        kayitlar.reverse()

    okunmamis_direkt = _okunmamis_sayisi_al(request.user)
    en_yeni_direkt = None
    if okunmamis_direkt > 0:
        son_okunmamis = (
            KullaniciMesaji.objects
            .filter(alici=request.user, okundu_mu=False)
            .select_related("gonderen")
            .order_by("-tarih")
            .first()
        )
        if son_okunmamis:
            en_yeni_direkt = _direkt_serialize(son_okunmamis)

    return JsonResponse({
        "online_sayisi": online_sayisi,
        "okunmamis_direkt": okunmamis_direkt,
        "en_yeni_direkt": en_yeni_direkt,
        "mesajlar": [_sohbet_serialize(m, request.user) for m in kayitlar],
    })


@login_required
@require_POST
def sohbet_gonder_api(request):
    """Genel sohbet odasına yeni mesaj ekler (2 sn spam korumalı)."""
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, UnicodeDecodeError):
        payload = {}

    icerik = (payload.get("icerik") or request.POST.get("icerik") or "").strip()
    if not icerik:
        return JsonResponse({"error": "Mesaj boş olamaz."}, status=400)
    if len(icerik) > SOHBET_MAX_KARAKTER:
        return JsonResponse({"error": f"Mesaj en fazla {SOHBET_MAX_KARAKTER} karakter olabilir."}, status=400)

    spam_key = f"booklab_sohbet_limit_{request.user.id}"
    if cache.get(spam_key):
        return JsonResponse({"error": "Çok hızlı mesaj gönderiyorsunuz. Lütfen birkaç saniye bekleyin."}, status=429)

    msg = SohbetMesaji.objects.create(gonderen=request.user, icerik=icerik)
    cache.set(spam_key, 1, SOHBET_LIMIT_SANIYE)
    _online_guncelle(request.user.id)

    return JsonResponse({"ok": True, "mesaj": _sohbet_serialize(msg, request.user)}, status=201)


@login_required
@require_POST
def sohbet_sil_api(request, mesaj_id):
    """Kullanıcı kendi mesajını veya yönetici herhangi bir sohbet mesajını silebilir."""
    msg = get_object_or_404(SohbetMesaji, id=mesaj_id)
    if msg.gonderen_id != request.user.id and not request.user.is_staff:
        return JsonResponse({"error": "Bu mesajı silme yetkiniz yok."}, status=403)
    msg.delete()
    return JsonResponse({"ok": True, "silinen_id": mesaj_id})
