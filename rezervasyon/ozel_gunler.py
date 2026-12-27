"""Özel günler ve resmî/dinî bayram mesajları modülü.

- Sabit millî bayramlar ve anlamlı günler yerelde tanımlıdır.
- Hareketli dinî bayramlar (Ramazan & Kurban Bayramı) için önce Django önbelleği
  kontrol edilir; gerekirse Nager.Date açık API'sinden (date.nager.at) kısa
  zaman aşımıyla (1.5 sn) otomatik çekilir ve 24 saat önbelleklenir.
- İnternet yoksa veya API erişilemezse 2025-2032 yıllarını kapsayan yerel
  takvim yedeği devreye girer; sayfa yüklenmesi hiçbir zaman bloklanmaz.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

# (ay, gun) -> {baslik, mesaj, tema, ikon, alt_etiket}
# tema: "kutlama" | "bayram" | "anma" | "ozel"
SABIT_OZEL_GUNLER: dict[tuple[int, int], dict[str, str]] = {
    (1, 1): {
        "baslik": "Mutlu Yıllar",
        "mesaj": "Yeni yılın sağlık, başarı ve verimli çalışmalarla geçmesini dileriz.",
        "tema": "kutlama",
        "ikon": "bi-stars",
        "alt_etiket": "1 Ocak",
    },
    (3, 8): {
        "baslik": "8 Mart Dünya Kadınlar Günü",
        "mesaj": "Bilime, eğitime ve topluma değer katan tüm kadınların 8 Mart Dünya Kadınlar Günü kutlu olsun.",
        "tema": "ozel",
        "ikon": "bi-flower1",
        "alt_etiket": "8 Mart",
    },
    (3, 18): {
        "baslik": "18 Mart Çanakkale Zaferi ve Şehitleri Anma Günü",
        "mesaj": "Çanakkale Zaferi'nin yıl dönümünde Gazi Mustafa Kemal Atatürk ve tüm şehitlerimizi saygı ve rahmetle anıyoruz.",
        "tema": "anma",
        "ikon": "bi-flag",
        "alt_etiket": "18 Mart",
    },
    (4, 23): {
        "baslik": "23 Nisan Ulusal Egemenlik ve Çocuk Bayramı",
        "mesaj": "Ulusal Egemenlik ve Çocuk Bayramımız kutlu olsun.",
        "tema": "bayram",
        "ikon": "bi-flag-fill",
        "alt_etiket": "23 Nisan",
    },
    (5, 1): {
        "baslik": "1 Mayıs Emek ve Dayanışma Günü",
        "mesaj": "Tüm emekçilerin ve çalışanların 1 Mayıs Emek ve Dayanışma Günü kutlu olsun.",
        "tema": "ozel",
        "ikon": "bi-people",
        "alt_etiket": "1 Mayıs",
    },
    (5, 19): {
        "baslik": "19 Mayıs Atatürk'ü Anma, Gençlik ve Spor Bayramı",
        "mesaj": "Gençlerimizin ve milletimizin 19 Mayıs Atatürk'ü Anma, Gençlik ve Spor Bayramı kutlu olsun.",
        "tema": "bayram",
        "ikon": "bi-flag-fill",
        "alt_etiket": "19 Mayıs",
    },
    (7, 15): {
        "baslik": "15 Temmuz Demokrasi ve Millî Birlik Günü",
        "mesaj": "Demokrasi ve millî birlik uğruna can veren şehitlerimizi rahmet ve minnetle anıyoruz.",
        "tema": "anma",
        "ikon": "bi-flag",
        "alt_etiket": "15 Temmuz",
    },
    (8, 30): {
        "baslik": "30 Ağustos Zafer Bayramı",
        "mesaj": "30 Ağustos Zafer Bayramımız kutlu olsun. Başta Gazi Mustafa Kemal Atatürk olmak üzere tüm kahramanlarımızı saygıyla anıyoruz.",
        "tema": "bayram",
        "ikon": "bi-flag-fill",
        "alt_etiket": "30 Ağustos",
    },
    (10, 29): {
        "baslik": "29 Ekim Cumhuriyet Bayramı",
        "mesaj": "Cumhuriyetimizin yıl dönümünde 29 Ekim Cumhuriyet Bayramımız kutlu olsun.",
        "tema": "bayram",
        "ikon": "bi-flag-fill",
        "alt_etiket": "29 Ekim",
    },
    (11, 10): {
        "baslik": "10 Kasım Atatürk'ü Anma Günü",
        "mesaj": "Cumhuriyetimizin kurucusu Gazi Mustafa Kemal Atatürk'ü saygı, sevgi ve özlemle anıyoruz.",
        "tema": "anma",
        "ikon": "bi-bookmark-heart",
        "alt_etiket": "10 Kasım",
    },
    (11, 24): {
        "baslik": "24 Kasım Öğretmenler Günü",
        "mesaj": "Bilgiye ve geleceğe yön veren tüm öğretmenlerimizin ve akademisyenlerimizin Öğretmenler Günü kutlu olsun.",
        "tema": "ozel",
        "ikon": "bi-mortarboard-fill",
        "alt_etiket": "24 Kasım",
    },
}

# Yerel yedek: (yil) -> [(baslangic_tarihi, gun_sayisi, tur)]
# tur: "ramazan" | "kurban"
DINI_BAYRAM_YEDEK: dict[int, list[tuple[date, int, str]]] = {
    2025: [(date(2025, 3, 30), 3, "ramazan"), (date(2025, 6, 6), 4, "kurban")],
    2026: [(date(2026, 3, 20), 3, "ramazan"), (date(2026, 5, 27), 4, "kurban")],
    2027: [(date(2027, 3, 9), 3, "ramazan"), (date(2027, 5, 16), 4, "kurban")],
    2028: [(date(2028, 2, 26), 3, "ramazan"), (date(2028, 5, 5), 4, "kurban")],
    2029: [(date(2029, 2, 14), 3, "ramazan"), (date(2029, 4, 24), 4, "kurban")],
    2030: [(date(2030, 2, 4), 3, "ramazan"), (date(2030, 4, 13), 4, "kurban")],
    2031: [(date(2031, 1, 24), 3, "ramazan"), (date(2031, 4, 2), 4, "kurban")],
    2032: [(date(2032, 1, 13), 3, "ramazan"), (date(2032, 3, 22), 4, "kurban")],
}

_DINI_BAYRAM_SABLON = {
    "ramazan": {
        "baslik": "Ramazan Bayramınız Kutlu Olsun",
        "mesaj": "Sevdiklerinizle birlikte sağlık, huzur ve mutluluk dolu bir bayram geçirmenizi dileriz.",
        "tema": "kutlama",
        "ikon": "bi-moon-stars",
        "alt_etiket": "Ramazan Bayramı",
    },
    "kurban": {
        "baslik": "Kurban Bayramınız Kutlu Olsun",
        "mesaj": "Paylaşmanın ve dayanışmanın bereketiyle huzurlu ve mutlu bir bayram dileriz.",
        "tema": "kutlama",
        "ikon": "bi-moon-stars",
        "alt_etiket": "Kurban Bayramı",
    },
}


def _yerel_dini_bayram_haritasi(yil: int) -> dict[str, dict[str, str]]:
    """Verilen yıl için yerel yedek takvimden dinî bayram tarih haritası üretir."""
    harita: dict[str, dict[str, str]] = {}
    for baslangic, sure, tur in DINI_BAYRAM_YEDEK.get(yil, []):
        sablon = _DINI_BAYRAM_SABLON[tur]
        for gun_offset in range(sure):
            tarih = baslangic + timedelta(days=gun_offset)
            harita[tarih.isoformat()] = {
                **sablon,
                "alt_etiket": f"{sablon['alt_etiket']} ({gun_offset + 1}. Gün)",
            }
    return harita


def _api_resmi_tatilleri_cek(yil: int) -> dict[str, dict[str, str]]:
    """Nager.Date açık API'sinden Türkiye resmî tatillerini çeker (dinî bayramlar için).

    Kısa timeout kullanır; başarısız olursa boş sözlük döner.
    """
    if not getattr(settings, "OZEL_GUN_OTOMATIK_CEK", True):
        return {}

    url = f"https://date.nager.at/api/v3/PublicHolidays/{yil}/TR"
    try:
        resp = requests.get(url, timeout=1.5)
        if resp.status_code != 200:
            return {}
        veriler = resp.json()
    except Exception as exc:
        logger.debug("Özel gün API erişimi başarısız (%s): %s", yil, exc)
        return {}

    harita: dict[str, dict[str, str]] = {}
    for kayit in veriler:
        tarih_str = kayit.get("date")
        yerel_ad = (kayit.get("localName") or "").strip()
        en_ad = (kayit.get("name") or "").strip().lower()
        if not tarih_str:
            continue

        yerel_kucuk = yerel_ad.lower()
        if "ramazan" in yerel_kucuk or "ramadan" in en_ad:
            harita[tarih_str] = {
                **_DINI_BAYRAM_SABLON["ramazan"],
                "alt_etiket": yerel_ad or "Ramazan Bayramı",
            }
        elif "kurban" in yerel_kucuk or "sacrifice" in en_ad:
            harita[tarih_str] = {
                **_DINI_BAYRAM_SABLON["kurban"],
                "alt_etiket": yerel_ad or "Kurban Bayramı",
            }
    return harita


def _yil_dinamik_tatilleri(yil: int) -> dict[str, dict[str, str]]:
    """Yıl bazlı dinî bayram haritasını 24 saat önbellekleyerek döner."""
    cache_key = f"booklab_ozel_gunler_tr_{yil}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    # Önce yerel yedeği al, ardından API yanıtı gelirse onunla zenginleştir.
    harita = _yerel_dini_bayram_haritasi(yil)
    api_harita = _api_resmi_tatilleri_cek(yil)
    if api_harita:
        harita.update(api_harita)

    cache.set(cache_key, harita, 60 * 60 * 24)
    return harita


def ozel_gun_getir(hedef_tarih: date | None = None) -> dict[str, str] | None:
    """Verilen tarih (varsayılan bugün, yerel saat) için özel gün bilgisini döner."""
    tarih = hedef_tarih or timezone.localdate()

    # 1. Sabit millî / anlamlı günler
    sabit = SABIT_OZEL_GUNLER.get((tarih.month, tarih.day))
    if sabit:
        return dict(sabit)

    # 2. Hareketli dinî bayramlar (önbellekli API + yerel yedek)
    dinamik = _yil_dinamik_tatilleri(tarih.year).get(tarih.isoformat())
    if dinamik:
        return dict(dinamik)

    return None
