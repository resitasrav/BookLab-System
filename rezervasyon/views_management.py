# Bu dosya views.py dosyasindan ayrildi.
# TURKCE ARAMA ANAHTARLARI: view, sayfa, islem, BookLab

import json
import logging
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .export_reports import randevu_excel_olustur, randevu_pdf_olustur
from .forms import ArizaFormu
from .image_utils import gorsel_optimize_et
from .models import Laboratuvar, Cihaz, Randevu, Profil, Ariza, Duyuru, DuyuruOkunma, KullaniciMesaji
from .view_helpers import (
    SLOT_DAKIKA,
    araliklari_birlestir,
    check_overlap,
    otomatik_geldi_isaretle,
)

logger = logging.getLogger(__name__)


def _badge_cache_temizle():
    cache.delete_many([
        "badge_sayaclari",
        "booklab_istatistikler_genel",
        "booklab_istatistikler_admin",
    ])


def _guvenli_donus(request, fallback="egitmen_paneli"):
    """POST 'next' veya HTTP_REFERER hedefini Open Redirect korumasindan gecirerek yonlendirir."""
    for aday in (request.POST.get("next"), request.META.get("HTTP_REFERER")):
        if aday and url_has_allowed_host_and_scheme(
            url=aday,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(aday)
    return redirect(fallback)

# TURKCE ARAMA: yonetim paneli, admin islemleri, ariza, toplu islem
@staff_member_required
def onay_bekleyen_sayisi(request):
    """
    Sol menüdeki bildirimleri (badge) ait oldukları sekmelere dağıtır.
    Pasif öğrenciler ve Bekleyen randevular artık ayrı sayılır.
    """
    # Bu uçnokta sol menüdeki badge'ler için sık (polling) çağrılır.
    # Sayaçlar global olduğundan 30 sn'lik kısa cache RAM/CPU yükünü azaltır.
    veri = cache.get("badge_sayaclari")
    if veri is None:
        veri = {
            "pasif_ogrenci": User.objects.filter(is_active=False).count(),
            "bekleyen_randevu": Randevu.objects.filter(durum='onay_bekleniyor').count(),
            "acik_ariza": Ariza.objects.filter(cozuldu_mu=False).count(),
        }
        cache.set("badge_sayaclari", veri, 30)
    return JsonResponse(veri)


@staff_member_required
def egitmen_paneli(request):
    # 48 saat geçmiş onaylı randevuları otomatik "geldi" yap (lazy senkron)
    otomatik_geldi_isaretle()

    # AY BASLı FİLTRELEME - varsayılan olarak şu anki ayı gösterir
    ay_ara = request.GET.get('ay_ara')
    if ay_ara is None:
        ay_ara = timezone.localdate().strftime('%Y-%m')
    
    # Ay filtresini önce çöz— lab grafiği de aynı filtreyi kullanabilsin
    yil = ay = None
    if ay_ara:
        try:
            yil, ay = ay_ara.split('-')
        except ValueError:
            pass

    # Lab grafiği: seçili aya göre filtreli randevu sayısı
    if yil and ay:
        labs = Laboratuvar.objects.annotate(
            randevu_sayisi=Count(
                'cihaz__randevu',
                filter=Q(cihaz__randevu__tarih__year=yil, cihaz__randevu__tarih__month=ay)
            )
        )
    else:
        labs = Laboratuvar.objects.annotate(randevu_sayisi=Count('cihaz__randevu'))

    # Tüm randevular (ay filtreli sayım için)
    tum_randevular = Randevu.objects.all()

    # Yaklaşan randevular: bugün ve sonrası, onaylı/işlem bekleyen randevular.
    bugun = timezone.localdate()
    yaklasan_randevular_qs = (
        Randevu.objects
        .filter(
            durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI],
            tarih__gte=bugun,
        )
        .select_related("kullanici", "cihaz__lab")
        .order_by("tarih", "baslangic_saati")
    )

    # Ay filtrelemesini yalnızca özet sayıma uygula
    if yil and ay:
        tum_randevular = tum_randevular.filter(tarih__year=yil, tarih__month=ay)

    # --- EN AKTİF KULLANICILAR (En Çok Kullanılan Lab Bazında — Top 10) ---
    top_users_of_top_lab = []
    top_lab_name = None
    try:
        ay_randevular = Randevu.objects.all()
        if yil and ay:
            ay_randevular = ay_randevular.filter(tarih__year=yil, tarih__month=ay)

        # 1. En çok kullanılan labı bul (cihaz üzerinden lab'a ulaş)
        top_lab_entry = (
            ay_randevular
            .values('cihaz__lab_id')
            .annotate(lab_count=Count('id'))
            .order_by('-lab_count')
            .first()
        )

        if top_lab_entry:
            top_lab_id = top_lab_entry['cihaz__lab_id']
            lab_obj = Laboratuvar.objects.get(pk=top_lab_id)
            top_lab_name = lab_obj.isim

            # 2. O labdaki tüm kullanıcıları randevu sayısına göre sırala (Top 10)
            user_entries = (
                ay_randevular
                .filter(cihaz__lab_id=top_lab_id)
                .values('kullanici_id')
                .annotate(booking_count=Count('id'))
                .order_by('-booking_count')[:10]
            )

            # User nesnelerini tek sorguda çek
            user_ids = [e['kullanici_id'] for e in user_entries]
            users_map = {u.pk: u for u in User.objects.filter(pk__in=user_ids)}

            for entry in user_entries:
                u = users_map.get(entry['kullanici_id'])
                if u:
                    top_users_of_top_lab.append({
                        'id': u.pk,
                        'name': u.get_full_name() or u.username,
                        'email': u.email,
                        'booking_count': entry['booking_count'],
                    })
    except Exception:
        pass

    context = {
        "toplam_randevu": tum_randevular.count(),
        "yaklasan_sayisi": yaklasan_randevular_qs.count(),
        "yaklasan_randevular": yaklasan_randevular_qs[:8],
        "arizali_cihazlar": Cihaz.objects.filter(aktif_mi=False).count(),
        "toplam_kullanici": User.objects.filter(is_active=True).count(),
        "lab_isimleri": list(labs.values_list('isim', flat=True)),
        "randevu_sayilari": [lab.randevu_sayisi for lab in labs],
        "search_ay": ay_ara,
        "top_users_of_top_lab": top_users_of_top_lab,
        "top_lab_name": top_lab_name,
        "bekleyen_kullanicilar": list(
            User.objects.filter(is_active=False).order_by("-date_joined")[:8]
        ),
        "yonetim_laboratuvarlari": list(Laboratuvar.objects.only("id", "isim").order_by("isim")),
        "mesaj_alicilari": list(
            User.objects.filter(is_active=True).exclude(pk=request.user.pk)
            .only("id", "username", "first_name", "last_name").order_by("first_name", "username")
        ),
    }
    return render(request, "yonetim_paneli.html", context)


@staff_member_required
def yonetim_duyurular(request):
    duyuru_listesi = (
        Duyuru.objects
        .prefetch_related(
            Prefetch(
                "okunmalar",
                queryset=DuyuruOkunma.objects.select_related("kullanici").order_by("-okunma_tarihi"),
            )
        )
        .order_by("-tarih")
    )
    duyurular = Paginator(duyuru_listesi, 12).get_page(request.GET.get("sayfa"))
    return render(request, "yonetim_duyurular.html", {"duyurular": duyurular})


@staff_member_required
def yonetim_mesajlar(request):
    kullanicilar = (
        User.objects
        .exclude(pk=request.user.pk)
        .order_by("-is_active", "first_name", "username")
        .only("id", "username", "first_name", "last_name", "is_active")
    )
    alici_id = (request.GET.get("alici") or "").strip()
    if not alici_id.isdigit() or not kullanicilar.filter(pk=alici_id).exists():
        alici_id = ""

    son_mesajlar = (
        KullaniciMesaji.objects
        .select_related("alici", "gonderen")
        .order_by("-tarih")[:20]
    )
    return render(request, "yonetim_mesajlar.html", {
        "kullanicilar": kullanicilar,
        "alici_id": alici_id,
        "son_mesajlar": son_mesajlar,
    })

# ============================================================
# GÜNLÜK YOKLAMA EKRANI  (MODÜLER — KOLAYCA KALDIRILABİLİR)
# Kaldırmak için: bu view + urls.py'deki "gunluk_yoklama" path'i +
# templates/egitmen_paneli.html + base.html'deki Yoklama nav linkini silmek yeterli.
# ============================================================
@staff_member_required
def gunluk_yoklama(request):
    """Bugünün randevularını saat sırasına göre listeleyen yoklama ekranı."""
    bugun = timezone.localdate()
    randevular = (
        Randevu.objects
        .filter(tarih=bugun)
        .select_related("kullanici", "cihaz__lab")
        .order_by("baslangic_saati")
    )
    return render(request, "egitmen_paneli.html", {
        "randevular": randevular,
        "bugun": bugun,
    })


# ============================================================
# TOPLU RANDEVU OLUŞTURMA  (10 dk slot ızgarası)
# ============================================================
@login_required
def toplu_randevu(request):
    """Çoklu 10 dk slot seçerek toplu randevu oluşturma.

    - Yönetici: cihaz + tarih + KULLANICI seçer, herhangi biri adına oluşturur.
    - Normal kullanıcı: cihaz + tarih seçer, randevular DAİMA KENDİ adına oluşur
      (gönderilen kullanıcı parametresi yok sayılır — başkası adına alamaz).
    Oluşturulan randevular doğrudan ONAYLANDI durumundadır.
    """
    yonetici_mi = request.user.is_staff
    secili_lab_id = (request.GET.get('lab') or '').strip()
    cihazlar_qs = Cihaz.objects.filter(aktif_mi=True).select_related('lab').order_by('lab__isim', 'isim')
    if secili_lab_id.isdigit():
        cihazlar = cihazlar_qs.filter(lab_id=int(secili_lab_id))
        if not cihazlar.exists():
            cihazlar = cihazlar_qs
            secili_lab_id = ''
    else:
        cihazlar = cihazlar_qs
        secili_lab_id = ''

    # Kullanıcı listesini yalnızca yöneticiye yükle (gereksiz veri çekme).
    kullanicilar = User.objects.filter(is_active=True).order_by('first_name', 'username') if yonetici_mi else []

    secili_cihaz_id = request.POST.get('cihaz') or request.GET.get('cihaz') or ''
    if not secili_cihaz_id and secili_lab_id:
        ilk_cihaz = cihazlar.first()
        if ilk_cihaz:
            secili_cihaz_id = str(ilk_cihaz.id)
    # Normal kullanıcıda hedef her zaman kendisidir.
    if yonetici_mi:
        secili_kullanici_id = request.POST.get('kullanici') or request.GET.get('kullanici') or ''
    else:
        secili_kullanici_id = str(request.user.id)
    tarih_str = (request.POST.get('tarih') or request.GET.get('tarih') or '').strip()[:10]

    bugun = timezone.localdate()
    try:
        secili_tarih = datetime.strptime(tarih_str, "%Y-%m-%d").date() if tarih_str else bugun
    except ValueError:
        secili_tarih = bugun

    secili_cihaz = Cihaz.objects.select_related('lab').filter(id=secili_cihaz_id).first() if secili_cihaz_id else None

    # --- POST: seçili slotlardan randevuları oluştur ---
    if request.method == 'POST' and secili_cihaz:
        # Hedef kullanıcı: yönetici seçer, normal kullanıcı her zaman kendisidir.
        if yonetici_mi:
            if not secili_kullanici_id:
                messages.error(request, "⚠️ Lütfen randevu sahibi bir kullanıcı seçin.")
                return redirect(f"{reverse('toplu_randevu')}?cihaz={secili_cihaz.id}&tarih={secili_tarih.isoformat()}")
            kullanici = get_object_or_404(User, id=secili_kullanici_id)
        else:
            kullanici = request.user
        secilen_araliklar = request.POST.getlist('aralik')  # ["09:00-09:30", ...]
        simdi = timezone.now()
        olusturulan = atlanan = 0

        # Tek DB sorgusu + bellek içi çakışma kontrolü + tek bulk_create (3*M sorgu yerine 2 sorgu)
        with transaction.atomic():
            mevcut_araliklar = list(
                Randevu.objects.filter(
                    cihaz=secili_cihaz,
                    tarih=secili_tarih,
                    durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI],
                ).values_list("baslangic_saati", "bitis_saati")
            )
            kabul_edilenler = []
            yeni_randevular = []

            for aralik in secilen_araliklar:
                try:
                    bas_str, bit_str = aralik.split('-', 1)
                    b = datetime.strptime(bas_str.strip(), "%H:%M").time()
                    bit = datetime.strptime(bit_str.strip(), "%H:%M").time()
                except (ValueError, AttributeError):
                    continue
                if bit <= b or b.minute % SLOT_DAKIKA or bit.minute % SLOT_DAKIKA:
                    atlanan += 1
                    continue
                baslangic_dt = timezone.make_aware(datetime.combine(secili_tarih, b))
                if baslangic_dt < simdi:
                    atlanan += 1
                    continue
                cakisiyor = any(db < bit and de > b for (db, de) in mevcut_araliklar) or any(
                    db < bit and de > b for (db, de) in kabul_edilenler
                )
                if cakisiyor:
                    atlanan += 1
                    continue

                kabul_edilenler.append((b, bit))
                yeni_randevular.append(
                    Randevu(
                        kullanici=kullanici,
                        cihaz=secili_cihaz,
                        tarih=secili_tarih,
                        baslangic_saati=b,
                        bitis_saati=bit,
                        durum=Randevu.ONAYLANDI,
                        onaylayan_admin=request.user,
                    )
                )

            if yeni_randevular:
                Randevu.objects.bulk_create(yeni_randevular)
                olusturulan = len(yeni_randevular)

        if olusturulan:
            _badge_cache_temizle()
            mesaj = f"{olusturulan} randevu oluşturuldu ve onaylandı."
            if atlanan:
                mesaj += f" ({atlanan} aralık dolu/geçmiş/geçersiz olduğu için atlandı.)"
            messages.success(request, mesaj)
        else:
            messages.error(request, "Randevu oluşturulamadı: aralık seçilmedi ya da seçilenlerin tamamı dolu/geçmiş.")

        geri = f"{reverse('toplu_randevu')}?cihaz={secili_cihaz.id}&tarih={secili_tarih.isoformat()}&kullanici={secili_kullanici_id}"
        return redirect(geri)

    # --- GET: slot ızgarasını hazırla — O(S + K) two-pointer interval sweep ---
    saat_gruplari = []
    if secili_cihaz:
        ham_dolu = list(
            Randevu.objects.filter(
                cihaz=secili_cihaz,
                tarih=secili_tarih,
                durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI, Randevu.GELDI],
            ).values_list('baslangic_saati', 'bitis_saati')
        )
        dolu_araliklar = araliklari_birlestir(ham_dolu)
        dolu_len = len(dolu_araliklar)
        dolu_idx = 0

        simdi = timezone.now()
        gun_basi = datetime.combine(secili_tarih, datetime.min.time())
        gun_sonu = gun_basi + timedelta(days=1)

        cur = gun_basi
        saat_map = {}
        while cur < gun_sonu:
            b = cur.time()
            bitis_dt = cur + timedelta(minutes=SLOT_DAKIKA)
            bit = bitis_dt.time()
            son_blok = bitis_dt >= gun_sonu

            dolu = False
            if not son_blok:
                while dolu_idx < dolu_len and dolu_araliklar[dolu_idx][1] <= b:
                    dolu_idx += 1
                if dolu_idx < dolu_len and dolu_araliklar[dolu_idx][0] < bit:
                    dolu = True

            gecmis = timezone.make_aware(cur) < simdi
            grup = b.strftime('%H')
            saat_map.setdefault(grup, []).append({
                'deger': b.strftime('%H:%M'),
                'mins': b.hour * 60 + b.minute,
                'pasif': dolu or gecmis or son_blok,
            })
            cur = bitis_dt
        saat_gruplari = [
            {
                'saat': k,
                'saat_int': int(k),
                'gece_mi': int(k) < 8 or int(k) >= 20,
                'slotlar': v,
            }
            for k, v in saat_map.items()
        ]

    context = {
        'yonetici_mi': yonetici_mi,
        'cihazlar': cihazlar,
        'kullanicilar': kullanicilar,
        'secili_lab_id': secili_lab_id,
        'secili_cihaz': secili_cihaz,
        'secili_cihaz_id': str(secili_cihaz_id),
        'secili_kullanici_id': str(secili_kullanici_id),
        'secili_tarih': secili_tarih.isoformat(),
        'bugun': bugun.isoformat(),
        'saat_gruplari': saat_gruplari,
    }
    return render(request, "toplu_randevu.html", context)


@staff_member_required
@require_POST
def durum_guncelle(request, randevu_id, yeni_durum):
    gecerli_durumlar = {key for key, _label in Randevu.DURUM_SECENEKLERI}
    if yeni_durum not in gecerli_durumlar:
        messages.error(request, "Geçersiz randevu durumu.")
        return redirect(request.POST.get("next") or "egitmen_paneli")
    r = get_object_or_404(Randevu, id=randevu_id)
    r.durum = yeni_durum; r.onaylayan_admin = request.user; r.save()
    _badge_cache_temizle()
    hedef = request.POST.get("next")
    if hedef and url_has_allowed_host_and_scheme(hedef, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(hedef)
    return redirect("egitmen_paneli")


@login_required
def ariza_bildir(request, cihaz_id):
    """Arıza bildirildiğinde ilgili sayaç otomatik güncellenir."""
    cihaz = get_object_or_404(Cihaz, id=cihaz_id)
    if request.method == "POST":
        form = ArizaFormu(request.POST)
        if form.is_valid():
            ariza = form.save(commit=False); ariza.kullanici = request.user; ariza.cihaz = cihaz; ariza.save()
            _badge_cache_temizle()
            messages.warning(request, "Arıza bildirimi kaydedildi.")
            return redirect("lab_detay", lab_id=cihaz.lab.id)
    return render(request, "ariza_bildir.html", {"form": ArizaFormu(), "cihaz": cihaz})

# ============================================================
# KAYIT & E-POSTA DOĞRULAMA
# ============================================================

@staff_member_required
def kullanici_listesi(request):
    tum_profiller = Profil.objects.select_related('user')
    bekleyen_sayisi = tum_profiller.filter(user__is_active=False).count()
    aktif_sayisi = tum_profiller.filter(user__is_active=True).count()

    kullanicilar = tum_profiller.order_by('user__is_active', '-id')

    query = request.GET.get('q', '').strip()
    durum = request.GET.get('durum', '').strip()

    if durum == 'bekleyen':
        kullanicilar = kullanicilar.filter(user__is_active=False)
    elif durum == 'aktif':
        kullanicilar = kullanicilar.filter(user__is_active=True)
    else:
        durum = ''

    if query:
        kullanicilar = kullanicilar.filter(
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(user__username__icontains=query) |
            Q(user__email__icontains=query)
        ).distinct()

    toplam_kullanici = kullanicilar.count()
    paginator = Paginator(kullanicilar, 25)
    sayfa = paginator.get_page(request.GET.get('sayfa'))

    return render(request, "yonetim_kullanicilar.html", {
        "kullanicilar": sayfa,
        "toplam_kullanici": toplam_kullanici,
        "bekleyen_sayisi": bekleyen_sayisi,
        "aktif_sayisi": aktif_sayisi,
        "search_q": query,
        "search_durum": durum,
    })


@staff_member_required
@require_POST
def kullanici_durum_degistir(request, user_id):
    """Kullanıcıyı ana arayüzden tek tıkla onaylar (aktif) veya pasife alır."""
    hedef = get_object_or_404(User, id=user_id)
    islem = (request.POST.get("islem") or "").strip()

    # İstenen hedef durum: açıkça belirtilmezse tersine çevir
    aktif_olsun = (islem == "aktif") if islem in ("aktif", "pasif") else (not hedef.is_active)

    if not aktif_olsun:
        if hedef.id == request.user.id:
            messages.error(request, "Kendi hesabınızı pasife alamazsınız.")
            return _guvenli_donus(request, "kullanici_listesi")
        if hedef.is_superuser and not request.user.is_superuser:
            messages.error(request, "Süper yönetici hesabını pasife alma yetkiniz yok.")
            return _guvenli_donus(request, "kullanici_listesi")
        if hedef.is_superuser and User.objects.filter(is_superuser=True, is_active=True).count() <= 1:
            messages.error(request, "Sistemdeki son aktif süper yönetici pasife alınamaz.")
            return _guvenli_donus(request, "kullanici_listesi")

    hedef.is_active = aktif_olsun
    hedef.save(update_fields=["is_active"])
    profil, _ = Profil.objects.get_or_create(user=hedef)
    profil.status = "aktif_kullanici" if aktif_olsun else "pasif_kullanici"
    profil.save(update_fields=["status"])

    _badge_cache_temizle()
    ad = hedef.get_full_name() or hedef.username
    if aktif_olsun:
        messages.success(request, f"{ad} hesabı onaylandı ve aktif edildi.")
    else:
        messages.warning(request, f"{ad} hesabı pasife alındı.")
    return _guvenli_donus(request, "kullanici_listesi")


@staff_member_required
def arizali_cihaz_listesi(request):
    """Tüm cihazları, açık arıza bildirimlerini ve hızlı ekleme araçlarını listeler."""
    cihazlar = Cihaz.objects.select_related('lab').order_by('aktif_mi', 'lab__isim', 'isim')
    laboratuvarlar = Laboratuvar.objects.all().order_by('isim')
    acik_arizalar = (
        Ariza.objects
        .filter(cozuldu_mu=False)
        .select_related('cihaz__lab', 'kullanici')
        .order_by('-tarih')
    )

    return render(request, "yonetim_arizali_cihazlar.html", {
        "cihazlar": cihazlar,
        "laboratuvarlar": laboratuvarlar,
        "acik_arizalar": acik_arizalar,
    })


@staff_member_required
@require_POST
def cihaz_ekle(request):
    """Ana arayüzden hızlı yeni cihaz ekleme."""
    lab_id = (request.POST.get("lab") or "").strip()
    isim = (request.POST.get("isim") or "").strip()
    aciklama = (request.POST.get("aciklama") or "").strip()
    aktif_mi = request.POST.get("aktif_mi", "on") in ("on", "true", "1", "yes")
    resim = request.FILES.get("resim")

    if not lab_id.isdigit() or not isim:
        messages.error(request, "Lütfen laboratuvar seçin ve cihaz adını girin.")
        return _guvenli_donus(request, "egitmen_paneli")

    lab = get_object_or_404(Laboratuvar, id=int(lab_id))
    Cihaz.objects.create(
        lab=lab,
        isim=isim,
        aciklama=aciklama,
        aktif_mi=aktif_mi,
        resim=gorsel_optimize_et(resim) if resim else None,
    )
    _badge_cache_temizle()
    messages.success(request, f"'{isim}' cihazı {lab.isim} laboratuvarına eklendi.")
    return _guvenli_donus(request, "egitmen_paneli")


IZINLI_KILAVUZ_UZANTILARI = {".pdf", ".doc", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".webp"}


def _kilavuz_uzanti_gecerli_mi(dosya):
    if not dosya:
        return True
    ad = (getattr(dosya, "name", "") or "").lower()
    return any(ad.endswith(ext) for ext in IZINLI_KILAVUZ_UZANTILARI)


@staff_member_required
@require_POST
def lab_ekle(request):
    """Ana arayüzden hızlı yeni laboratuvar ekleme (opsiyonel fotoğraf ve kullanım kılavuzu ile)."""
    isim = (request.POST.get("isim") or "").strip()
    aciklama = (request.POST.get("aciklama") or "").strip()
    resim = request.FILES.get("resim")
    kilavuz = request.FILES.get("kullanim_kilavuzu")

    if not isim:
        messages.error(request, "Laboratuvar adı boş bırakılamaz.")
        return _guvenli_donus(request, "egitmen_paneli")

    if not _kilavuz_uzanti_gecerli_mi(kilavuz):
        messages.error(request, "Kullanım kılavuzu için yalnızca PDF, Word (DOC/DOCX), TXT veya görsel dosyaları yüklenebilir.")
        return _guvenli_donus(request, "egitmen_paneli")

    Laboratuvar.objects.create(
        isim=isim,
        aciklama=aciklama,
        resim=gorsel_optimize_et(resim) if resim else None,
        kullanim_kilavuzu=kilavuz,
    )
    messages.success(request, f"'{isim}' laboratuvarı oluşturuldu.")
    return _guvenli_donus(request, "arizali_cihaz_listesi")


@staff_member_required
@require_POST
def lab_guncelle(request, lab_id):
    """Mevcut laboratuvarın bilgilerini, fotoğrafını veya kullanım kılavuzunu günceller."""
    lab = get_object_or_404(Laboratuvar, id=lab_id)
    isim = (request.POST.get("isim") or "").strip()
    aciklama = (request.POST.get("aciklama") or "").strip()
    resim = request.FILES.get("resim")
    kilavuz = request.FILES.get("kullanim_kilavuzu")

    if isim:
        lab.isim = isim
    lab.aciklama = aciklama

    fallback_url = reverse("lab_detay", args=[lab.id])
    if not _kilavuz_uzanti_gecerli_mi(kilavuz):
        messages.error(request, "Kullanım kılavuzu için yalnızca PDF, Word (DOC/DOCX), TXT veya görsel dosyaları yüklenebilir.")
        return _guvenli_donus(request, fallback_url)

    if request.POST.get("resim_kaldir") == "on" and lab.resim:
        lab.resim.delete(save=False)
        lab.resim = None
    if resim:
        lab.resim = gorsel_optimize_et(resim)

    if request.POST.get("kilavuz_kaldir") == "on" and lab.kullanim_kilavuzu:
        lab.kullanim_kilavuzu.delete(save=False)
        lab.kullanim_kilavuzu = None
    if kilavuz:
        lab.kullanim_kilavuzu = kilavuz

    lab.save()
    messages.success(request, f"'{lab.isim}' laboratuvar bilgileri güncellendi.")
    return _guvenli_donus(request, fallback_url)


@staff_member_required
@require_POST
def ariza_coz(request, ariza_id):
    """Açık bir arıza veya genel sistem bildirimi kaydını çözüldü olarak kapatır."""
    ariza = get_object_or_404(Ariza, id=ariza_id)
    ariza.cozuldu_mu = True
    ariza.save(update_fields=["cozuldu_mu"])
    _badge_cache_temizle()
    hedef = ariza.cihaz.isim if ariza.cihaz else "Genel sistem"
    messages.success(request, f"{hedef} bildirimi çözüldü olarak işaretlendi.")
    return _guvenli_donus(request, "arizali_cihaz_listesi")


@staff_member_required
@require_POST
def duyuru_ekle(request):
    """Ana arayüzden hızlı yeni duyuru yayınlama."""
    baslik = (request.POST.get("baslik") or "").strip()
    icerik = (request.POST.get("icerik") or "").strip()
    kapatilabilir_mi = request.POST.get("kapatilabilir_mi") in ("on", "true", "1", "yes")
    gorsel = request.FILES.get("gorsel")

    if not baslik:
        messages.error(request, "Duyuru başlığı boş bırakılamaz.")
        return _guvenli_donus(request, "yonetim_duyurular")

    Duyuru.objects.create(
        baslik=baslik,
        icerik=icerik,
        gorsel=gorsel_optimize_et(gorsel) if gorsel else None,
        kapatilabilir_mi=kapatilabilir_mi,
        aktif_mi=True,
    )
    messages.success(request, f"'{baslik}' duyurusu yayınlandı.")
    return _guvenli_donus(request, "yonetim_duyurular")


@login_required
@require_POST
def duyuru_okundu_api(request):
    """Giri? yapan kullan?c?n?n bir duyuruyu g?r?nt?ledi?ini tek kez kaydeder."""
    duyuru_id = (request.POST.get("duyuru_id") or "").strip()
    if not duyuru_id.isdigit():
        return JsonResponse({"ok": False, "error": "Ge\u00e7ersiz duyuru."}, status=400)

    duyuru = get_object_or_404(Duyuru, pk=int(duyuru_id), aktif_mi=True)
    _, created = DuyuruOkunma.objects.get_or_create(
        duyuru=duyuru,
        kullanici=request.user,
    )
    return JsonResponse({"ok": True, "created": created})


@staff_member_required
@require_POST
def duyuru_durum_degistir(request, duyuru_id):
    """Duyuruyu yayına alır veya yayından kaldırır."""
    duyuru = get_object_or_404(Duyuru, id=duyuru_id)
    duyuru.aktif_mi = not duyuru.aktif_mi
    duyuru.save(update_fields=["aktif_mi"])
    if duyuru.aktif_mi:
        messages.success(request, f"'{duyuru.baslik}' duyurusu yayına alındı.")
    else:
        messages.warning(request, f"'{duyuru.baslik}' duyurusu yayından kaldırıldı.")
    return _guvenli_donus(request, "yonetim_duyurular")


@staff_member_required
@require_POST
def cihaz_durum_degistir(request, cihaz_id):
    """Cihazı aktif/pasif yapar. Pasife alınca arıza kaydı düşer, aktife alınca arızalar çözülür."""
    cihaz = get_object_or_404(Cihaz, id=cihaz_id)

    if cihaz.aktif_mi:
        cihaz.aktif_mi = False
        Ariza.objects.create(
            cihaz=cihaz,
            kullanici=request.user,
            aciklama="Cihaz yönetim paneli üzerinden manuel olarak pasife alındı.",
            cozuldu_mu=False
        )
        messages.warning(request, f"{cihaz.isim} pasife alındı ve arıza kaydı oluşturuldu.")
    else:
        cihaz.aktif_mi = True
        cihaz.ariza_set.filter(cozuldu_mu=False).update(cozuldu_mu=True)
        messages.success(request, f"{cihaz.isim} aktif edildi, açık arızalar çözüldü olarak işaretlendi.")

    cihaz.save()
    _badge_cache_temizle()
    return _guvenli_donus(request, 'arizali_cihaz_listesi')

def _tum_randevular_filtrele(request):
    """tum_randevular ve disa aktarim endpoint'leri icin ortak filtre mantigi."""
    randevular = (
        Randevu.objects
        .select_related('kullanici', 'cihaz__lab')
        .order_by('-tarih', '-baslangic_saati')
    )

    q     = request.GET.get('q', '').strip()
    cihaz = request.GET.get('cihaz', '').strip()
    lab   = request.GET.get('lab', '').strip()
    durum = request.GET.get('durum', '').strip()
    gecerli_durumlar = dict(Randevu.DURUM_SECENEKLERI)

    ay_ara = request.GET.get('ay_ara')
    if ay_ara is None:
        ay_ara = timezone.localdate().strftime('%Y-%m')

    if q:
        randevular = randevular.filter(
            Q(kullanici__first_name__icontains=q) |
            Q(kullanici__last_name__icontains=q) |
            Q(kullanici__username__icontains=q)
        )
    if cihaz:
        randevular = randevular.filter(cihaz__isim__icontains=cihaz)
    if lab:
        randevular = randevular.filter(cihaz__lab__isim__icontains=lab)
    if durum in gecerli_durumlar:
        randevular = randevular.filter(durum=durum)
    else:
        durum = ''

    if ay_ara:
        try:
            yil, ay = ay_ara.split('-')
            randevular = randevular.filter(tarih__year=yil, tarih__month=ay)
        except ValueError:
            pass

    return randevular, {
        "q": q,
        "cihaz": cihaz,
        "lab": lab,
        "durum": durum,
        "ay_ara": ay_ara,
        "durum_etiket": gecerli_durumlar.get(durum, ""),
    }


@staff_member_required
def tum_randevular(request):
    # 48 saat geçmiş onaylı randevuları otomatik "geldi" yap (lazy senkron)
    otomatik_geldi_isaretle()

    randevular, filtre = _tum_randevular_filtrele(request)
    toplam_kayit = randevular.count()
    paginator = Paginator(randevular, 50)
    sayfa = paginator.get_page(request.GET.get('sayfa'))

    context = {
        "randevular":   sayfa,
        "toplam_kayit": toplam_kayit,
        "search_q":     filtre["q"],
        "search_cihaz": filtre["cihaz"],
        "search_lab":   filtre["lab"],
        "search_ay":    filtre["ay_ara"],
        "search_durum": filtre["durum"],
        "durum_secenekleri": Randevu.DURUM_SECENEKLERI,
    }
    return render(request, "tum_randevular.html", context)


@staff_member_required
def tum_randevular_export(request):
    """Filtrelenmiş randevu kayıtlarını kurumsal PDF veya Excel (.xlsx) olarak indirir."""
    otomatik_geldi_isaretle()
    randevular, filtre = _tum_randevular_filtrele(request)
    parcalar = []
    if filtre["ay_ara"]:
        parcalar.append(f"Dönem: {filtre['ay_ara']}")
    if filtre["lab"]:
        parcalar.append(f"Lab: {filtre['lab']}")
    if filtre["cihaz"]:
        parcalar.append(f"Cihaz: {filtre['cihaz']}")
    if filtre["durum_etiket"]:
        parcalar.append(f"Durum: {filtre['durum_etiket']}")
    if filtre["q"]:
        parcalar.append(f"Arama: {filtre['q']}")
    donem_etiket = " · ".join(parcalar) if parcalar else "Tüm Kayıtlar"

    tarih_damga = timezone.localdate().strftime("%Y%m%d")
    fmt = (request.GET.get("format") or "xlsx").lower()
    if fmt == "pdf":
        return randevu_pdf_olustur(
            randevular,
            rapor_baslik="YÖNETİM RANDEVU RAPORU",
            kullanici=request.user,
            donem_etiket=donem_etiket,
            yonetim_modu=True,
            filename=f"BookLab_Yonetim_Randevular_{tarih_damga}.pdf",
        )
    return randevu_excel_olustur(
        randevular,
        rapor_baslik="BookLab — Yönetim Randevu Raporu",
        kullanici=request.user,
        donem_etiket=donem_etiket,
        filename=f"BookLab_Yonetim_Randevular_{tarih_damga}.xlsx",
    )



@staff_member_required
def toplu_islem(request):
    """Seçilen randevulara toplu durum uygular (onayla / reddet / geldi / gelmedi)."""
    if request.method != 'POST':
        return redirect('tum_randevular')

    secilen_ids = request.POST.getlist('secilen_randevular')
    islem = request.POST.get('islem', '')

    gecerli_islemler = {
        'onaylandi': 'onaylandi',
        'reddedildi': 'reddedildi',
        'geldi': 'geldi',
        'gelmedi': 'gelmedi',
    }

    if islem not in gecerli_islemler or not secilen_ids:
        messages.error(request, "Geçersiz işlem veya seçim yapılmadı.")
        return redirect('tum_randevular')

    guncellenen = Randevu.objects.filter(id__in=secilen_ids).update(
        durum=gecerli_islemler[islem],
        onaylayan_admin=request.user
    )
    _badge_cache_temizle()
    islem_adi = {'onaylandi': 'Onaylandı', 'reddedildi': 'Reddedildi',
                 'geldi': 'Geldi olarak işaretlendi', 'gelmedi': 'Gelmedi olarak işaretlendi'}
    messages.success(request, f"{guncellenen} randevu güncellendi ({islem_adi[islem]}).")
    return redirect('tum_randevular')


@staff_member_required
def toplu_onay_ajax(request):
    """Dashboard için AJAX toplu onay/red endpoint'i. JSON döner."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Yalnızca POST kabul edilir.'}, status=405)
    try:
        data = json.loads(request.body)
        ids   = [int(i) for i in data.get('ids', [])]
        islem = data.get('islem', '')
    except (ValueError, KeyError, json.JSONDecodeError):
        return JsonResponse({'error': 'Geçersiz veri.'}, status=400)

    gecerli = {'onaylandi', 'reddedildi'}
    if islem not in gecerli or not ids:
        return JsonResponse({'error': 'Geçersiz islem veya boş seçim.'}, status=400)

    with transaction.atomic():
        guncellenen = Randevu.objects.filter(id__in=ids).update(
            durum=islem,
            onaylayan_admin=request.user
        )

    _badge_cache_temizle()
    bugun = timezone.localdate()
    yeni_yaklasan = Randevu.objects.filter(
        durum__in=[Randevu.ONAY_BEKLENIYOR, Randevu.ONAYLANDI],
        tarih__gte=bugun,
    ).count()
    yeni_bekleyen = Randevu.objects.filter(durum=Randevu.ONAY_BEKLENIYOR).count()
    return JsonResponse({
        'updated': guncellenen,
        'yeni_yaklasan': yeni_yaklasan,
        'yeni_bekleyen': yeni_bekleyen,
    })


@login_required
@require_POST
def ariza_bildir_genel(request):
    aciklama = (request.POST.get('aciklama') or '').strip()
    if aciklama:
        Ariza.objects.create(
            cihaz=None,
            kullanici=request.user,
            aciklama=f"[GENEL SİSTEM SORUNU]: {aciklama}",
            cozuldu_mu=False,
        )
        _badge_cache_temizle()
        messages.success(request, "Sorun bildiriminiz yöneticiye iletildi.")
    else:
        messages.error(request, "Lütfen sorun açıklamasını boş bırakmayınız.")

    hedef_url = request.META.get('HTTP_REFERER')
    if hedef_url:
        is_safe = url_has_allowed_host_and_scheme(
            url=hedef_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
        if is_safe:
            return redirect(hedef_url)

    return redirect('anasayfa')
# ============================================================
#ŞİFRE SIFIRLAMA GÖRÜNÜMLERİ
# ============================================================#
