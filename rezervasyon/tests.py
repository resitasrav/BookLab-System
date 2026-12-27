from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Ariza, Cihaz, Duyuru, Laboratuvar, Randevu
from .ozel_gunler import ozel_gun_getir
from .view_helpers import araliklari_birlestir, otomatik_geldi_isaretle, saat_yuvarla


class RandevuKurallariTestleri(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ogrenci", password="testpass123")
        self.lab = Laboratuvar.objects.create(isim="Kimya Lab")
        self.cihaz = Cihaz.objects.create(lab=self.lab, isim="Mikroskop")

    def test_ayni_cihazda_cakisan_randevu_engellenir(self):
        Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=date(2026, 6, 1),
            baslangic_saati=time(10, 0),
            bitis_saati=time(11, 0),
        )

        ikinci = Randevu(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=date(2026, 6, 1),
            baslangic_saati=time(10, 30),
            bitis_saati=time(11, 30),
        )

        with self.assertRaises(ValidationError):
            ikinci.full_clean()

    def test_iptal_edilen_randevu_cakisma_olusturmaz(self):
        Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=date(2026, 6, 1),
            baslangic_saati=time(10, 0),
            bitis_saati=time(11, 0),
            durum=Randevu.IPTAL,
        )

        yeni = Randevu(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=date(2026, 6, 1),
            baslangic_saati=time(10, 0),
            bitis_saati=time(11, 0),
        )
        yeni.full_clean()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class GuvenliIslemTestleri(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin",
            password="testpass123",
            is_staff=True,
            is_superuser=True,
        )
        self.user = User.objects.create_user(username="ogrenci", password="testpass123")
        self.lab = Laboratuvar.objects.create(isim="Fizik Lab")
        self.cihaz = Cihaz.objects.create(lab=self.lab, isim="Osiloskop")
        self.randevu = Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=date(2026, 6, 1),
            baslangic_saati=time(10, 0),
            bitis_saati=time(11, 0),
            durum=Randevu.ONAYLANDI,
        )

    def test_durum_guncelleme_get_ile_calismamalidir(self):
        self.client.force_login(self.admin)
        url = reverse("durum_guncelle", args=[self.randevu.id, Randevu.ONAYLANDI])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 405)

    def test_durum_guncelleme_gecersiz_durumu_kaydetmez(self):
        self.client.force_login(self.admin)
        url = reverse("durum_guncelle", args=[self.randevu.id, "gecersiz"])

        self.client.post(url)
        self.randevu.refresh_from_db()

        # Geçersiz durum kaydedilmemeli; randevu oluşturulduğu gibi kalmalı.
        self.assertEqual(self.randevu.durum, Randevu.ONAYLANDI)

    def test_randevu_iptali_get_ile_calismamalidir(self):
        self.client.force_login(self.user)
        url = reverse("randevu_iptal", args=[self.randevu.id])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 405)


class IsKuraliTestleri(TestCase):
    """Otomatik onay, 48 saat otomatik geldi ve saat yuvarlama kuralları."""

    def setUp(self):
        self.user = User.objects.create_user(username="ogrenci", password="testpass123")
        self.lab = Laboratuvar.objects.create(isim="Biyoloji Lab")
        self.cihaz = Cihaz.objects.create(lab=self.lab, isim="Santrifüj")

    def test_yeni_randevu_otomatik_onaylanir(self):
        r = Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=date(2099, 1, 1),
            baslangic_saati=time(10, 0),
            bitis_saati=time(11, 0),
        )
        self.assertEqual(r.durum, Randevu.ONAYLANDI)

    def test_48_saat_gecmis_onayli_randevu_otomatik_geldi_olur(self):
        gecmis = (timezone.now() - timedelta(hours=72)).date()
        r = Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=gecmis,
            baslangic_saati=time(9, 0),
            bitis_saati=time(10, 0),
            durum=Randevu.ONAYLANDI,
        )
        guncellenen = otomatik_geldi_isaretle(force=True)
        r.refresh_from_db()
        self.assertEqual(guncellenen, 1)
        self.assertEqual(r.durum, Randevu.GELDI)

    def test_gelmedi_isaretli_randevu_otomatik_gelmez(self):
        gecmis = (timezone.now() - timedelta(hours=72)).date()
        r = Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=gecmis,
            baslangic_saati=time(9, 0),
            bitis_saati=time(10, 0),
            durum=Randevu.GELMEDI,
        )
        otomatik_geldi_isaretle(force=True)
        r.refresh_from_db()
        self.assertEqual(r.durum, Randevu.GELMEDI)

    def test_yakin_zamanli_randevu_otomatik_geldi_olmaz(self):
        yakin = (timezone.now() - timedelta(hours=2)).date()
        r = Randevu.objects.create(
            kullanici=self.user,
            cihaz=self.cihaz,
            tarih=yakin,
            baslangic_saati=time(0, 0),
            bitis_saati=time(0, 10),
            durum=Randevu.ONAYLANDI,
        )
        otomatik_geldi_isaretle(force=True)
        r.refresh_from_db()
        self.assertEqual(r.durum, Randevu.ONAYLANDI)

    def test_saat_yuvarla_en_yakin_10a_yuvarlar(self):
        self.assertEqual(saat_yuvarla(datetime(2026, 1, 1, 9, 7)).time(), time(9, 10))
        self.assertEqual(saat_yuvarla(datetime(2026, 1, 1, 9, 4)).time(), time(9, 0))
        self.assertEqual(saat_yuvarla(datetime(2026, 1, 1, 9, 58)).time(), time(10, 0))


class TopluRandevuTestleri(TestCase):
    """Yönetici toplu randevu oluşturma akışı."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", password="x", is_staff=True, is_superuser=True
        )
        self.hedef = User.objects.create_user(username="hedef", password="x")
        self.lab = Laboratuvar.objects.create(isim="Lab")
        self.cihaz = Cihaz.objects.create(lab=self.lab, isim="Cihaz")
        self.ileri = (timezone.now() + timedelta(days=10)).date().isoformat()

    def test_araliktan_randevu_olusur(self):
        # İlk slot başlangıç, ikinci slot bitiş: 09:00-09:30 tek randevu olur
        self.client.force_login(self.admin)
        self.client.post("/yonetim/toplu-randevu/", {
            "cihaz": self.cihaz.id,
            "tarih": self.ileri,
            "kullanici": self.hedef.id,
            "aralik": ["09:00-09:30"],
        })
        randevular = Randevu.objects.filter(cihaz=self.cihaz, tarih=self.ileri)
        self.assertEqual(randevular.count(), 1)
        r = randevular.first()
        self.assertEqual(r.baslangic_saati, time(9, 0))
        self.assertEqual(r.bitis_saati, time(9, 30))
        # Yönetici oluşturduğu için doğrudan onaylı
        self.assertEqual(r.durum, Randevu.ONAYLANDI)

    def test_coklu_aralik_ayri_randevu_olusur(self):
        self.client.force_login(self.admin)
        self.client.post("/yonetim/toplu-randevu/", {
            "cihaz": self.cihaz.id,
            "tarih": self.ileri,
            "kullanici": self.hedef.id,
            "aralik": ["09:00-09:20", "10:00-10:30"],
        })
        self.assertEqual(Randevu.objects.filter(cihaz=self.cihaz, tarih=self.ileri).count(), 2)

    def test_dolu_aralik_atlanir(self):
        # 09:00-09:10 dolu olsun
        Randevu.objects.create(
            kullanici=self.hedef, cihaz=self.cihaz, tarih=self.ileri,
            baslangic_saati=time(9, 0), bitis_saati=time(9, 10), durum=Randevu.ONAYLANDI,
        )
        self.client.force_login(self.admin)
        self.client.post("/yonetim/toplu-randevu/", {
            "cihaz": self.cihaz.id,
            "tarih": self.ileri,
            "kullanici": self.hedef.id,
            "aralik": ["09:00-09:20", "10:00-10:20"],  # ilki çakışır -> atlanır, ikincisi oluşur
        })
        # Toplam 2 randevu: 1 önceden + 1 yeni (10:00-10:20); çakışan aralık atlandı
        self.assertEqual(Randevu.objects.filter(cihaz=self.cihaz, tarih=self.ileri).count(), 2)

    def test_1000_dakika_uzeri_slot_binlik_ayracla_bozulmaz(self):
        # 18:50 = 1130 dk; USE_THOUSAND_SEPARATOR=True iken '1.130' degil '1130' basilmali
        self.client.force_login(self.admin)
        resp = self.client.get(f"/yonetim/toplu-randevu/?cihaz={self.cihaz.id}&tarih={self.ileri}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn('data-mins="1130"', html)
        self.assertNotIn('data-mins="1.130"', html)


@override_settings(OZEL_GUN_OTOMATIK_CEK=False)
class OzelGunTestleri(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_ozel", password="x", is_staff=True, is_superuser=True
        )
        self.user = User.objects.create_user(username="ogrenci_ozel", password="x")

    def test_sabit_milli_ve_anma_gunleri(self):
        cumhuriyet = ozel_gun_getir(date(2026, 10, 29))
        self.assertIsNotNone(cumhuriyet)
        self.assertEqual(cumhuriyet["tema"], "bayram")

        on_kasim = ozel_gun_getir(date(2026, 11, 10))
        self.assertIsNotNone(on_kasim)
        self.assertEqual(on_kasim["tema"], "anma")

        normal = ozel_gun_getir(date(2026, 12, 27))
        self.assertIsNone(normal)

    def test_dini_bayram_yerel_yedek_calisir(self):
        ramazan = ozel_gun_getir(date(2026, 3, 20))
        self.assertIsNotNone(ramazan)
        self.assertIn("Ramazan", ramazan["baslik"])

        kurban = ozel_gun_getir(date(2026, 5, 27))
        self.assertIsNotNone(kurban)
        self.assertIn("Kurban", kurban["baslik"])

    def test_staff_ozel_gun_onizleme_calisir(self):
        self.client.force_login(self.admin)
        resp = self.client.get("/?ozel_gun_test=2026-10-29")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "29 Ekim Cumhuriyet Bayramı")

        self.client.force_login(self.user)
        resp_user = self.client.get("/?ozel_gun_test=2026-10-29")
        self.assertEqual(resp_user.status_code, 200)
        self.assertNotContains(resp_user, "29 Ekim Cumhuriyet Bayramı")
        self.assertNotContains(resp_user, 'id="ozelGunBanner"')


class TakvimVeOptimizasyonTestleri(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_cal", password="x", is_staff=True, is_superuser=True
        )
        self.user = User.objects.create_user(username="ogrenci_cal", password="x")
        self.lab1 = Laboratuvar.objects.create(isim="Elektronik Lab")
        self.lab2 = Laboratuvar.objects.create(isim="Mekanik Lab")
        self.cihaz1 = Cihaz.objects.create(lab=self.lab1, isim="Osiloskop")
        self.cihaz2 = Cihaz.objects.create(lab=self.lab2, isim="Torna")

        Randevu.objects.create(
            kullanici=self.user, cihaz=self.cihaz1, tarih=date(2026, 6, 10),
            baslangic_saati=time(9, 0), bitis_saati=time(10, 0), durum=Randevu.ONAYLANDI,
        )
        Randevu.objects.create(
            kullanici=self.user, cihaz=self.cihaz1, tarih=date(2026, 6, 11),
            baslangic_saati=time(11, 0), bitis_saati=time(12, 0), durum=Randevu.GELDI,
        )
        Randevu.objects.create(
            kullanici=self.user, cihaz=self.cihaz2, tarih=date(2026, 9, 15),
            baslangic_saati=time(14, 0), bitis_saati=time(15, 0), durum=Randevu.ONAYLANDI,
        )

    def test_tum_events_api_tarih_ve_lab_filtreler(self):
        self.client.force_login(self.user)
        resp = self.client.get("/api/tum-randevular/?start=2026-06-01&end=2026-06-30")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 2)

        resp_lab = self.client.get(f"/api/tum-randevular/?lab={self.lab2.id}")
        self.assertEqual(len(resp_lab.json()), 1)

    def test_lab_events_api_geldi_rengi_ve_cihaz_filtresi(self):
        self.client.force_login(self.user)
        resp = self.client.get(f"/api/lab/{self.lab1.id}/events/?start=2026-06-11&end=2026-06-11")
        data = resp.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["color"], "#0f766e")

    def test_randevu_al_json_dolu_saat_doner(self):
        self.client.force_login(self.user)
        resp = self.client.get(f"/cihaz/{self.cihaz1.id}/?tarih=2026-06-10&format=json")
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertEqual(len(payload["randevular"]), 1)
        self.assertEqual(payload["randevular"][0]["baslangic"], "09:00")

    def test_ariza_bildir_genel_cihaz_olmadan_da_calisir(self):
        # Cihaz olmayan senaryoda genel sistem arızası cihaz=None ile kaydedilmeli
        self.client.force_login(self.user)
        resp = self.client.post("/sorun-bildir/", {"aciklama": "Takvim filtre hatası"})
        self.assertEqual(resp.status_code, 302)
        ariza = Ariza.objects.filter(cihaz__isnull=True).first()
        self.assertIsNotNone(ariza)
        self.assertIn("Takvim filtre hatası", ariza.aciklama)

    def test_toplu_onay_ajax_yaklasan_sayisini_doner(self):
        gelecek = (timezone.localdate() + timedelta(days=5))
        r1 = Randevu.objects.create(
            kullanici=self.user, cihaz=self.cihaz1, tarih=gelecek,
            baslangic_saati=time(10, 0), bitis_saati=time(11, 0), durum=Randevu.ONAYLANDI,
        )
        Randevu.objects.create(
            kullanici=self.user, cihaz=self.cihaz2, tarih=gelecek,
            baslangic_saati=time(12, 0), bitis_saati=time(13, 0), durum=Randevu.ONAYLANDI,
        )
        self.client.force_login(self.admin)
        resp = self.client.post(
            "/api/toplu-onay/",
            data='{"ids": [' + str(r1.id) + '], "islem": "reddedildi"}',
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["updated"], 1)
        self.assertEqual(body["yeni_yaklasan"], 1)

    def test_tum_randevular_ic_ice_form_icermemeli(self):
        self.client.force_login(self.admin)
        resp = self.client.get("/yonetim/tum-randevular/?ay_ara=2026-06&durum=onaylandi")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        # topluForm icinde baska <form> etiketi olmamali
        start = html.index('id="topluForm"')
        end = html.index('</form>', start)
        self.assertNotIn("<form", html[start:end])


class HizliYonetimTestleri(TestCase):
    """Ana profil ve yönetim ekranlarındaki tek tık admin işlemleri."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="yonetici", password="x", is_staff=True, is_superuser=True
        )
        self.pasif_ogrenci = User.objects.create_user(
            username="bekleyen", password="x", is_active=False
        )
        self.aktif_ogrenci = User.objects.create_user(
            username="aktif_ogr", password="x", is_active=True
        )
        self.lab = Laboratuvar.objects.create(isim="Optik Lab")

    def test_kullanici_onayla_ve_pasife_al(self):
        self.client.force_login(self.admin)

        # Onayla
        resp = self.client.post(
            reverse("kullanici_durum_degistir", args=[self.pasif_ogrenci.id]),
            {"islem": "aktif"},
        )
        self.assertEqual(resp.status_code, 302)
        self.pasif_ogrenci.refresh_from_db()
        self.assertTrue(self.pasif_ogrenci.is_active)
        self.assertEqual(self.pasif_ogrenci.profil.status, "aktif_kullanici")

        # Pasife al
        resp2 = self.client.post(
            reverse("kullanici_durum_degistir", args=[self.pasif_ogrenci.id]),
            {"islem": "pasif"},
        )
        self.assertEqual(resp2.status_code, 302)
        self.pasif_ogrenci.refresh_from_db()
        self.assertFalse(self.pasif_ogrenci.is_active)
        self.assertEqual(self.pasif_ogrenci.profil.status, "pasif_kullanici")

    def test_yonetici_kendini_pasife_alamaz(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse("kullanici_durum_degistir", args=[self.admin.id]),
            {"islem": "pasif"},
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_normal_kullanici_yonetim_islemlerine_erisemez(self):
        self.client.force_login(self.aktif_ogrenci)
        resp = self.client.post(
            reverse("cihaz_ekle"),
            {"lab": self.lab.id, "isim": "Yetkisiz Cihaz"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Cihaz.objects.filter(isim="Yetkisiz Cihaz").exists())

    def test_cihaz_lab_duyuru_ekle_ve_ariza_coz(self):
        self.client.force_login(self.admin)

        # Lab ekle
        self.client.post(reverse("lab_ekle"), {"isim": "Robotik Lab", "aciklama": "B blok"})
        yeni_lab = Laboratuvar.objects.get(isim="Robotik Lab")

        # Cihaz ekle
        self.client.post(
            reverse("cihaz_ekle"),
            {"lab": yeni_lab.id, "isim": "Lazer Kesici", "aciklama": "60W", "aktif_mi": "on"},
        )
        self.assertTrue(Cihaz.objects.filter(lab=yeni_lab, isim="Lazer Kesici", aktif_mi=True).exists())

        # Duyuru ekle & pasife al
        self.client.post(reverse("duyuru_ekle"), {"baslik": "Bakım Duyurusu", "icerik": "Yarın kapalı"})
        duyuru = Duyuru.objects.get(baslik="Bakım Duyurusu")
        self.assertTrue(duyuru.aktif_mi)
        self.client.post(reverse("duyuru_durum_degistir", args=[duyuru.id]))
        duyuru.refresh_from_db()
        self.assertFalse(duyuru.aktif_mi)

        # Genel arızayı çöz
        ariza = Ariza.objects.create(kullanici=self.aktif_ogrenci, cihaz=None, aciklama="Test sorunu")
        self.client.post(reverse("ariza_coz", args=[ariza.id]))
        ariza.refresh_from_db()
        self.assertTrue(ariza.cozuldu_mu)

    def test_ana_profil_sade_kalir_ve_yonetim_merkezine_baglanti_sunar(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("randevularim"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Y?netim Merkezi")
        self.assertNotContains(resp, "H?zl? Y?netim")

        self.client.force_login(self.aktif_ogrenci)
        resp_ogr = self.client.get(reverse("randevularim"))
        self.assertEqual(resp_ogr.status_code, 200)
        self.assertNotContains(resp_ogr, "Y?netim Merkezi")


class RaporExportTestleri(TestCase):
    """Kurumsal PDF (ReportLab) ve Excel (.xlsx) Türkçe karakter ve yapı testleri."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="resit_admin",
            first_name="Reşit",
            last_name="Çağılğüşö",
            email="resit@ornek.edu.tr",
            password="x",
            is_staff=True,
            is_superuser=True,
        )
        self.lab = Laboratuvar.objects.create(isim="Görüntü İşleme & Ölçüm Lab")
        self.cihaz = Cihaz.objects.create(lab=self.lab, isim="Işın Ölçer Ş-200")
        Randevu.objects.create(
            kullanici=self.admin,
            cihaz=self.cihaz,
            tarih=date(2026, 6, 15),
            baslangic_saati=time(9, 0),
            bitis_saati=time(10, 30),
            durum=Randevu.GELDI,
        )

    def test_pdf_raporu_turkce_karakterlerle_uretilir(self):
        import io
        from pypdf import PdfReader

        self.client.force_login(self.admin)
        resp = self.client.get(reverse("randevu_pdf_indir"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertTrue(resp.content.startswith(b"%PDF"))

        reader = PdfReader(io.BytesIO(resp.content))
        metin = "\n".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("Reşit", metin)
        self.assertIn("Işın Ölçer Ş-200", metin)
        self.assertIn("Görüntü İşleme", metin)
        self.assertIn("Tamamlandı", metin)

    def test_excel_xlsx_raporu_gecerli_ve_turkce_uyumlu(self):
        import io
        import zipfile

        self.client.force_login(self.admin)
        resp = self.client.get(reverse("randevu_excel_indir"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml.sheet", resp["Content-Type"])

        with zipfile.ZipFile(io.BytesIO(resp.content), "r") as zf:
            names = zf.namelist()
            self.assertIn("xl/worksheets/sheet1.xml", names)
            self.assertIn("xl/worksheets/sheet2.xml", names)
            sheet1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            sheet2 = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
            self.assertIn("Reşit Çağılğüşö", sheet1)
            self.assertIn("Işın Ölçer Ş-200", sheet1)
            self.assertIn("Tamamlandı (Geldi)", sheet1)
            self.assertIn("Toplam Randevu", sheet2)

    def test_yonetim_tum_randevular_pdf_ve_xlsx_export(self):
        self.client.force_login(self.admin)
        r_pdf = self.client.get(reverse("tum_randevular_export") + "?format=pdf&ay_ara=2026-06")
        self.assertEqual(r_pdf.status_code, 200)
        self.assertTrue(r_pdf.content.startswith(b"%PDF"))

        r_xlsx = self.client.get(reverse("tum_randevular_export") + "?format=xlsx&ay_ara=2026-06")
        self.assertEqual(r_xlsx.status_code, 200)
        self.assertIn("spreadsheetml.sheet", r_xlsx["Content-Type"])

    def test_lab_kilavuz_ekleme_guncelleme_ve_uzanti_korumasi(self):
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile

        with tempfile.TemporaryDirectory() as tmp_media, override_settings(MEDIA_ROOT=tmp_media):
            self.client.force_login(self.admin)

            # Geçersiz uzantı (.exe) reddedilmeli
            kotu = SimpleUploadedFile("zararli.exe", b"MZ", content_type="application/octet-stream")
            self.client.post(reverse("lab_ekle"), {"isim": "Yasak Lab", "kullanim_kilavuzu": kotu})
            self.assertFalse(Laboratuvar.objects.filter(isim="Yasak Lab").exists())

            # Geçerli PDF kılavuz ile oluşturma
            kilavuz = SimpleUploadedFile("kilavuz.pdf", b"%PDF-1.4 test", content_type="application/pdf")
            self.client.post(
                reverse("lab_ekle"),
                {"isim": "Fotonik Lab", "aciklama": "C Blok", "kullanim_kilavuzu": kilavuz},
            )
            lab = Laboratuvar.objects.get(isim="Fotonik Lab")
            self.assertTrue(bool(lab.kullanim_kilavuzu))

            # Detay sayfasında Kullanım Kılavuzu linki görünmeli
            detay = self.client.get(reverse("lab_detay", args=[lab.id]))
            self.assertEqual(detay.status_code, 200)
            self.assertContains(detay, "Kullanım Kılavuzu")

            # Kılavuzu kaldırma
            self.client.post(
                reverse("lab_guncelle", args=[lab.id]),
                {"isim": "Fotonik Lab", "aciklama": "C Blok", "kilavuz_kaldir": "on"},
            )
            lab.refresh_from_db()
            self.assertFalse(bool(lab.kullanim_kilavuzu))


class SeoTestleri(TestCase):
    """robots.txt, sitemap.xml, Google doğrulama ve SEO meta etiketleri."""

    def test_robots_sitemap_ve_google_dogrulama(self):
        r_robots = self.client.get("/robots.txt")
        self.assertEqual(r_robots.status_code, 200)
        self.assertIn("Sitemap:", r_robots.content.decode("utf-8"))
        self.assertIn("Disallow: /admin/", r_robots.content.decode("utf-8"))

        r_map = self.client.get("/sitemap.xml")
        self.assertEqual(r_map.status_code, 200)
        self.assertIn("<urlset", r_map.content.decode("utf-8"))

        r_google = self.client.get("/googleb2cd96e0d1f92f64.html")
        self.assertEqual(r_google.status_code, 200)
        self.assertEqual(
            r_google.content.decode("utf-8").strip(),
            "google-site-verification: googleb2cd96e0d1f92f64.html",
        )

    def test_anasayfa_seo_meta_ve_jsonld_icerir(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        html = r.content.decode("utf-8")
        self.assertIn('name="description"', html)
        self.assertIn('rel="canonical"', html)
        self.assertIn('property="og:title"', html)
        self.assertIn('application/ld+json', html)
        self.assertIn('content="index, follow"', html)

    def test_misafir_kullanici_ic_laboratuvarlari_gormez_github_gorur(self):
        Laboratuvar.objects.create(isim="Gizli Dahili Lab")
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        html = r.content.decode("utf-8")
        self.assertNotIn("Gizli Dahili Lab", html)
        self.assertIn("https://github.com/resitasrav/BookLab-System", html)
        self.assertIn("Üye Girişi Gerekli", html)


class AlgoritmaOptimizasyonTestleri(TestCase):
    """Interval merge/sweep, cache throttle, toplu ic-cakisma ve gorsel sikistirma testleri."""

    def test_araliklari_birlestir_cakisan_ve_bitisik_araliklari_indirger(self):
        girdi = [
            (time(10, 0), time(11, 0)),
            (time(9, 0), time(10, 0)),
            (time(10, 30), time(12, 0)),
            (time(14, 0), time(15, 0)),
        ]
        sonuc = araliklari_birlestir(girdi)
        self.assertEqual(sonuc, [(time(9, 0), time(12, 0)), (time(14, 0), time(15, 0))])

    def test_otomatik_geldi_throttle_ikinci_cagrida_db_sorgusu_atmaz(self):
        from django.core.cache import cache
        cache.clear()
        otomatik_geldi_isaretle()  # ilk calisma: throttle set eder
        with self.assertNumQueries(0):
            self.assertEqual(otomatik_geldi_isaretle(), 0)

    def test_gorsel_optimize_et_buyuk_resmi_kucultur(self):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .image_utils import gorsel_optimize_et

        buf = io.BytesIO()
        Image.new("RGB", (2400, 1600), color=(20, 80, 120)).save(buf, format="PNG")
        ham = SimpleUploadedFile("buyuk.png", buf.getvalue(), content_type="image/png")

        opt = gorsel_optimize_et(ham, max_px=1280)
        son = Image.open(opt)
        self.assertLessEqual(max(son.size), 1280)

    def test_toplu_randevu_ayni_istekte_ic_cakismayi_engeller(self):
        admin = User.objects.create_user(username="adm_opt", password="x", is_staff=True, is_superuser=True)
        lab = Laboratuvar.objects.create(isim="Opt Lab")
        cihaz = Cihaz.objects.create(lab=lab, isim="Opt Cihaz")
        ileri = (timezone.localdate() + timedelta(days=8)).isoformat()

        self.client.force_login(admin)
        self.client.post("/yonetim/toplu-randevu/", {
            "cihaz": cihaz.id,
            "tarih": ileri,
            "kullanici": admin.id,
            "aralik": ["10:00-11:00", "10:30-11:30", "12:00-12:30"],
        })
        # 10:30-11:30 ilk aralikla cakisir -> atlanmali; sadece 2 kayit olusmali
        self.assertEqual(Randevu.objects.filter(cihaz=cihaz, tarih=ileri).count(), 2)

    def test_acilir_kapanir_duyuru_paneli_ve_bildirim_yapisi(self):
        kullanici = User.objects.create_user(username="duyuru_uye", password="x")
        Duyuru.objects.create(id=1234, baslik="Yeni Laboratuvar Bakımı", icerik="Yarın bakım var.", aktif_mi=True)

        self.client.force_login(kullanici)
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn('id="duyuruWidget"', html)
        self.assertIn('id="duyuruPanelGovde"', html)
        self.assertIn('id="duyuruYeniBadge"', html)
        self.assertIn('id="duyuruKapaliBildirim"', html)
        self.assertIn('data-id="1234"', html)
        self.assertNotIn('data-id="1.234"', html)

    def test_takvim_json_script_cift_kodlanmamali_ve_binlik_ayrac_olmamali(self):
        import json
        import re

        kullanici = User.objects.create_user(username="takvim_uye", password="x")
        lab = Laboratuvar.objects.create(id=1205, isim="Takvim Test Lab")
        Cihaz.objects.create(id=1305, lab=lab, isim="Spektrometre", aktif_mi=True)

        self.client.force_login(kullanici)
        for url in ("/takvim/", f"/lab/{lab.id}/takvim/"):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode("utf-8")
            self.assertNotIn("1.205", html)
            self.assertNotIn("1.305", html)
            m = re.search(r'<script id="cihaz-data" type="application/json">(.*?)</script>', html, re.S)
            self.assertIsNotNone(m, f"{url} cihaz-data script eksik")
            parsed = json.loads(m.group(1))
            self.assertIsInstance(parsed, list, f"{url} cihaz-data cift kodlanmis (str dondu)")
            self.assertEqual(parsed[0]["id"], 1305)


class SifreSifirlamaVeIletisimTestleri(TestCase):
    """Şifre sıfırlama e-posta güvenilirliği, yönetici->kullanıcı mesajı ve genel sohbet testleri."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.admin = User.objects.create_user(
            username="msg_admin", email="admin@booklab.test", password="StrongPass123!",
            is_staff=True, is_superuser=True, first_name="Reşit",
        )
        self.u1 = User.objects.create_user(
            username="msg_u1", email="Ogrenci1@BookLab.Test", password="StrongPass123!",
            is_active=True, first_name="Ayşe",
        )
        self.u2 = User.objects.create_user(
            username="msg_u2", email="ogrenci2@booklab.test", password="StrongPass123!",
            is_active=True, first_name="Mehmet",
        )
        self.pasif = User.objects.create_user(
            username="msg_pasif", email="pasif@booklab.test", password="StrongPass123!",
            is_active=False,
        )

    def test_sifre_sifirlama_buyuk_kucuk_harf_duyarsiz_ve_temiz_metin(self):
        from django.core import mail

        # Boş e-posta reddedilmeli ve mail atmamalı
        r_bos = self.client.post("/sifre-sifirla/", {"email": "   "})
        self.assertEqual(r_bos.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

        # Pasif kullanıcıya geçersiz link gönderilmemeli
        r_pasif = self.client.post("/sifre-sifirla/", {"email": "pasif@booklab.test"})
        self.assertEqual(r_pasif.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

        # Büyük/küçük harf farkı ve boşlukla aktif kullanıcı bulunmalı ve PRG yönlendirmeli
        r_ok = self.client.post("/sifre-sifirla/", {"email": "  ogrenci1@booklab.test  "})
        self.assertEqual(r_ok.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertEqual(m.to, [self.u1.email])
        self.assertNotIn("font-family", m.body)  # Düz metinde CSS sızması yok
        self.assertIn("/sifre-sifirla/confirm/", m.body)

    def test_yonetici_sistem_ici_mesaj_gonderir_ve_kullanici_okundu_isaretler(self):
        from .models import KullaniciMesaji

        # Normal kullanıcı gönderemez
        self.client.force_login(self.u1)
        r_forbid = self.client.post("/yonetim/mesaj-gonder/", {"alici": self.u2.id, "icerik": "Yetkisiz"})
        self.assertEqual(r_forbid.status_code, 302)
        self.assertEqual(KullaniciMesaji.objects.count(), 0)

        # Admin tek kullanıcıya gönderir
        self.client.force_login(self.admin)
        self.client.post("/yonetim/mesaj-gonder/", {
            "alici": str(self.u1.id),
            "baslik": "Cihaz Uyarısı",
            "icerik": "Osiloskop kalibrasyonu tamamlandı.",
        })
        self.assertEqual(KullaniciMesaji.objects.filter(alici=self.u1, okundu_mu=False).count(), 1)

        # Admin tüm aktif kullanıcılara toplu gönderir
        self.client.post("/yonetim/mesaj-gonder/", {
            "alici": "tum_aktif",
            "baslik": "Genel Bilgilendirme",
            "icerik": "Bugün 17:00 sonrası bakım vardır.",
        })
        self.assertEqual(KullaniciMesaji.objects.filter(alici=self.u1).count(), 2)
        self.assertEqual(KullaniciMesaji.objects.filter(alici=self.u2).count(), 1)
        self.assertEqual(KullaniciMesaji.objects.filter(alici=self.pasif).count(), 0)

        # u1 mesajlarını API ile çeker ve tümünü okundu yapar
        self.client.force_login(self.u1)
        r_list = self.client.get("/api/mesajlarim/")
        self.assertEqual(r_list.status_code, 200)
        data = r_list.json()
        self.assertEqual(data["okunmamis_sayisi"], 2)

        r_read = self.client.post("/api/mesajlarim/okundu/", {"hepsi": "1"})
        self.assertEqual(r_read.status_code, 200)
        self.assertEqual(r_read.json()["okunmamis_sayisi"], 0)

    def test_genel_sohbet_delta_poll_spam_ve_yetkili_silme(self):
        from django.core.cache import cache

        # Misafir erişemez
        self.assertEqual(self.client.get("/api/sohbet/").status_code, 302)

        # u1 mesaj gönderir
        self.client.force_login(self.u1)
        r1 = self.client.post(
            "/api/sohbet/gonder/",
            data='{"icerik": "3D yazıcı filamenti yenilendi"}',
            content_type="application/json",
        )
        self.assertEqual(r1.status_code, 201)
        msg1_id = r1.json()["mesaj"]["id"]

        # 2 saniye spam koruması
        r_spam = self.client.post(
            "/api/sohbet/gonder/",
            data='{"icerik": "Hemen ikinci mesaj"}',
            content_type="application/json",
        )
        self.assertEqual(r_spam.status_code, 429)

        # u2 başkasının mesajını silemez
        self.client.force_login(self.u2)
        self.assertEqual(self.client.post(f"/api/sohbet/sil/{msg1_id}/").status_code, 403)

        # u2 yeni mesaj gönderir; delta poll after_id=msg1_id sadece u2'nin mesajını döner
        cache.delete(f"booklab_sohbet_limit_{self.u2.id}")
        r2 = self.client.post(
            "/api/sohbet/gonder/",
            data='{"icerik": "Teşekkürler bilgi için!"}',
            content_type="application/json",
        )
        self.assertEqual(r2.status_code, 201)
        delta = self.client.get(f"/api/sohbet/?after_id={msg1_id}").json()
        self.assertEqual(len(delta["mesajlar"]), 1)
        self.assertEqual(delta["mesajlar"][0]["icerik"], "Teşekkürler bilgi için!")
        self.assertGreaterEqual(delta["online_sayisi"], 1)

        # Yönetici moderasyon olarak u1'in mesajını silebilir
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(f"/api/sohbet/sil/{msg1_id}/").status_code, 200)

    def test_kvkk_sayfasi_sitemap_ve_kayit_onay_zorunlulugu(self):
        from .forms import KayitFormu

        r_kvkk = self.client.get("/kvkk/")
        self.assertEqual(r_kvkk.status_code, 200)
        self.assertContains(r_kvkk, "6698 sayılı")

        r_map = self.client.get("/sitemap.xml")
        self.assertContains(r_map, "/kvkk/")

        base_data = {
            "username": "kvkk_yeni",
            "first_name": "Deniz",
            "last_name": "Yılmaz",
            "email": "deniz@booklab.test",
            "telefon": "05551112233",
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
        }
        form_onaysiz = KayitFormu(data=base_data)
        self.assertFalse(form_onaysiz.is_valid())
        self.assertIn("kvkk_onay", form_onaysiz.errors)

        form_onayli = KayitFormu(data={**base_data, "kvkk_onay": True})
        self.assertTrue(form_onayli.is_valid(), form_onayli.errors)
