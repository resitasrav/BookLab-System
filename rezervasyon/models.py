from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db.models.signals import post_save
from django.dispatch import receiver

# 1. Kapsayıcı: Laboratuvar
class Laboratuvar(models.Model):
    isim = models.CharField(max_length=100, verbose_name="Laboratuvar Adı")
    aciklama = models.TextField(blank=True, verbose_name="Açıklama")
    resim = models.ImageField(
        upload_to="laboratuvarlar/",
        blank=True,
        null=True,
        verbose_name="Laboratuvar Fotoğrafı",
    )
    kullanim_kilavuzu = models.FileField(
        upload_to="kilavuzlar/",
        blank=True,
        null=True,
        verbose_name="Kullanım Kılavuzu (PDF / Belge)",
    )

    class Meta:
        verbose_name = "Laboratuvar"
        verbose_name_plural = "Laboratuvarlar"

    def __str__(self):
        return self.isim


# 2. Rezerve Edilecek Nesne: Cihaz
# 2. Rezerve Edilecek Nesne: Cihaz
class Cihaz(models.Model):
    lab = models.ForeignKey(Laboratuvar, on_delete=models.CASCADE, verbose_name="Bağlı Olduğu Laboratuvar")
    isim = models.CharField(max_length=100, verbose_name="Cihaz Adı")
    aktif_mi = models.BooleanField(default=True, verbose_name="Kullanıma Açık mı?")
    aciklama = models.TextField(blank=True, null=True, verbose_name="Açıklama")
    resim = models.ImageField(upload_to="cihazlar/", blank=True, null=True, verbose_name="Cihaz Resmi")

    class Meta:
        verbose_name = "Cihaz"
        verbose_name_plural = "Cihazlar"

    def __str__(self):
        return f"{self.isim} ({self.lab.isim})"


    @property
    def son_ariza_notu(self):
        # Bu cihaza ait olan ve henüz çözülmemiş en son arıza kaydını bul
        son_ariza = self.ariza_set.filter(cozuldu_mu=False).last() 
        if son_ariza:
            return son_ariza.aciklama
        return "Manuel pasife alındı veya not yok."

# 3. İşlem: Randevu
class Randevu(models.Model):
    # DURUM SABİTLERİ 
    ONAY_BEKLENIYOR = "onay_bekleniyor"
    ONAYLANDI = "onaylandi"
    REDDEDILDI = "reddedildi"
    GELDI = "geldi"
    GELMEDI = "gelmedi"
    IPTAL = "iptal_edildi"

    DURUM_SECENEKLERI = [
        (ONAY_BEKLENIYOR, "Onay Bekleniyor"),
        (ONAYLANDI, "Onaylandı"),
        (REDDEDILDI, "Reddedildi"),
        (GELDI, "Geldi"),
        (GELMEDI, "Gelmedi"),
        (IPTAL, "İptal Edildi"),
    ]

    kullanici = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Randevuyu Alan")
    cihaz = models.ForeignKey(Cihaz, on_delete=models.PROTECT, verbose_name="Seçilen Cihaz")
    tarih = models.DateField(verbose_name="Randevu Tarihi")
    baslangic_saati = models.TimeField(verbose_name="Başlangıç Saati")
    bitis_saati = models.TimeField(verbose_name="Bitiş Saati")
    olusturulma_zamani = models.DateTimeField(auto_now_add=True)

    durum = models.CharField(
        max_length=20,
        choices=DURUM_SECENEKLERI,
        # İŞ KURALI: Randevular yönetici tarafından iptal/reddedilmedikçe
        # otomatik olarak ONAYLANDI durumunda oluşur. Onay bekleme aşaması
        # kaldırılmıştır (yönetici sonradan iptal edebilir).
        default=ONAYLANDI,
        verbose_name="Rezervasyon Durumu",
    )

    onaylayan_admin = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="İşlemi Yapan Yönetici",
        related_name="onaylanan_randevular",
    )

    class Meta:
        verbose_name = "Randevu"
        verbose_name_plural = "Randevular"
        indexes = [
            models.Index(fields=["cihaz", "tarih", "durum"], name="idx_rnd_cihaz_tar_dur"),
            models.Index(fields=["durum", "tarih"], name="idx_rnd_durum_tarih"),
            models.Index(fields=["kullanici", "tarih"], name="idx_rnd_kull_tarih"),
            models.Index(fields=["tarih", "baslangic_saati"], name="idx_rnd_tarih_saat"),
        ]

    def __str__(self):
        return f"{self.kullanici.username} - {self.cihaz.isim} - {self.tarih}"

    def clean(self):
        # Çakışma kontrolü yalnız aktif yer kaplayan durumlarda yapılır;
        # iptal/red/gelmedi güncellemeleri mevcut başka bir kayıtla takılmaz.
        if self.durum in [self.ONAY_BEKLENIYOR, self.ONAYLANDI, self.GELDI]:
            cakisma_var_mi = Randevu.objects.filter(
                cihaz=self.cihaz,
                tarih=self.tarih,
                durum__in=[self.ONAY_BEKLENIYOR, self.ONAYLANDI, self.GELDI],
            ).exclude(pk=self.pk)

            cakisma = cakisma_var_mi.filter(
                baslangic_saati__lt=self.bitis_saati,
                bitis_saati__gt=self.baslangic_saati,
            )

            if cakisma.exists():
                raise ValidationError("Bu saat aralığında bu cihaz için başka bir randevu zaten mevcut!")

            if self.baslangic_saati >= self.bitis_saati:
                raise ValidationError("Başlangıç saati, bitiş saatinden sonra veya aynı olamaz.")
    def onayla(self, admin_user):
        """Randevuyu onaylar ve admini kaydeder"""
        self.durum = self.ONAYLANDI
        self.onaylayan_admin = admin_user

    def geldi_isaretle(self):
        """Kullanıcının laboratuvara geldiğini kaydeder"""
        self.durum = self.GELDI

    def gelmedi_isaretle(self):
        """Kullanıcının randevuya gelmediğini kaydeder"""
        self.durum = self.GELMEDI

    def sonradan_iptal(self):
        """Herhangi bir aşamada randevuyu iptal/red durumuna çeker"""
        self.durum = self.REDDEDILDI  # Veya self.IPTAL
    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

# 4. Profil
class Profil(models.Model):
    # ✨ ÖĞRENCI STATUS SEÇENEKLERI
    STATUS_CHOICES = [
        ('pasif_kullanici', 'Pasif kullanıcı (Email Doğrulı)'),
        ('aktif_kullanici', 'Aktif Kullanıcı (Admin Onaylı)'),
        ('iptal', 'İptal Edildi'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name="Kullanıcı")
    telefon = models.CharField(max_length=15, blank=True, verbose_name="Telefon Numarası")
    resim = models.ImageField(upload_to="profil_resimleri/", blank=True, null=True, verbose_name="Profil Resmi")
    dogrulama_kodu = models.CharField(max_length=6, blank=True, null=True, verbose_name="E-Posta Doğrulama Kodu")
    kod_olusturma_tarihi = models.DateTimeField(null=True, blank=True)
    
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pasif_kullanici',
        verbose_name="Kullanıcı Durumu"
    )
    email_dogrulandi = models.BooleanField(
        default=False,
        verbose_name="Email Doğrulandı mı?"
    )
    email_dogrulama_tarihi = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Email Doğrulama Tarihi"
    )
    kvkk_onay_tarihi = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="KVKK Aydınlatma Onay Tarihi"
    )

    class Meta:
        verbose_name = "Kullanıcı Profili"
        verbose_name_plural = "Kullanıcı Profilleri"

    def __str__(self):
        return f"{self.user.username} Profili"

@receiver(post_save, sender=User)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    profil, created = Profil.objects.get_or_create(user=instance)
    profil.save()


# 5. Arıza Bildirimi
class Ariza(models.Model):
    kullanici = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Bildiren Kişi")
    cihaz = models.ForeignKey(
        Cihaz,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="Arızalı Cihaz",
    )
    aciklama = models.TextField(verbose_name="Arıza Açıklaması")
    cozuldu_mu = models.BooleanField(default=False, verbose_name="Çözüldü mü?")
    tarih = models.DateTimeField(auto_now_add=True, verbose_name="Bildirim Tarihi")

    class Meta:
        verbose_name = "Arıza Bildirimi"
        verbose_name_plural = "Arıza Bildirimleri"
        ordering = ["-tarih"]
        indexes = [
            models.Index(fields=["cozuldu_mu", "tarih"], name="idx_ariza_coz_tarih"),
        ]
    
    def __str__(self):
        hedef = self.cihaz.isim if self.cihaz else "Genel Sistem"
        return f"Arıza: {hedef} - {self.kullanici.username}"
        

# 6. Duyurular
class Duyuru(models.Model):
    baslik = models.CharField(max_length=200, verbose_name="Duyuru Başlığı")
    icerik = models.TextField(blank=True, verbose_name="Duyuru İçeriği")
    gorsel = models.ImageField(upload_to="duyurular/", blank=True, null=True, verbose_name="Görsel / Reklam Afişi")
    kapatilabilir_mi = models.BooleanField(default=True, verbose_name="Kapatılabilir mi?", help_text="İşaretliyse kullanıcılar çarpıya basıp bir daha görmeyebilir.")
    aktif_mi = models.BooleanField(default=True, verbose_name="Yayında mı?")
    tarih = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Duyuru"
        verbose_name_plural = "Duyurular"
        ordering = ["-tarih"]
    
    def __str__(self):
        return self.baslik


class DuyuruOkunma(models.Model):
    duyuru = models.ForeignKey(
        Duyuru,
        on_delete=models.CASCADE,
        related_name="okunmalar",
        verbose_name="Duyuru",
    )
    kullanici = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="duyuru_okumalari",
        verbose_name="Kullan\u0131c\u0131",
    )
    okunma_tarihi = models.DateTimeField(auto_now_add=True, verbose_name="\u0130lk g\u00f6r\u00fcnt\u00fclenme")

    class Meta:
        verbose_name = "Duyuru okuma kayd\u0131"
        verbose_name_plural = "Duyuru okuma kay\u0131tlar\u0131"
        ordering = ["-okunma_tarihi"]
        constraints = [
            models.UniqueConstraint(fields=("duyuru", "kullanici"), name="uniq_duyuru_okunma_user"),
        ]
        indexes = [
            models.Index(fields=["duyuru", "-okunma_tarihi"], name="idx_duyuru_okunma_tarih"),
        ]

    def __str__(self):
        return f"{self.kullanici.username} - {self.duyuru.baslik}"


# 7. Proxy Modeller
class OnayBekleyenler(User):
    class Meta:
        proxy = True
        verbose_name = "Onay Bekleyen (Pasif)"
        verbose_name_plural = "🔴 Onay Bekleyenler"

class AktifKullanicilar(User):
    class Meta:
        proxy = True
        verbose_name = "Aktif Kullanıcı"
        verbose_name_plural = "🟢 Aktif Kullanıcılar"


# 8. Yönetici -> Kullanıcı Sistem İçi Mesaj
class KullaniciMesaji(models.Model):
    gonderen = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gonderilen_sistem_mesajlari",
        verbose_name="Gönderen Yönetici",
    )
    alici = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="gelen_sistem_mesajlari",
        verbose_name="Alıcı Kullanıcı",
    )
    baslik = models.CharField(max_length=120, default="Yönetici Mesajı", verbose_name="Konu")
    icerik = models.TextField(max_length=1000, verbose_name="Mesaj")
    okundu_mu = models.BooleanField(default=False, verbose_name="Okundu mu?")
    tarih = models.DateTimeField(auto_now_add=True, verbose_name="Gönderim Tarihi")

    class Meta:
        verbose_name = "Kullanıcı Mesajı"
        verbose_name_plural = "Kullanıcı Mesajları"
        ordering = ["-tarih"]
        indexes = [
            models.Index(fields=["alici", "okundu_mu", "-tarih"], name="idx_kmesaj_alici_okundu"),
        ]

    def __str__(self):
        return f"{self.alici.username} — {self.baslik}"


# 9. Genel Anlık Bilgi Paylaşımı / Sohbet Odası
class SohbetMesaji(models.Model):
    gonderen = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="sohbet_mesajlari",
        verbose_name="Gönderen",
    )
    icerik = models.CharField(max_length=500, verbose_name="Mesaj")
    tarih = models.DateTimeField(auto_now_add=True, verbose_name="Tarih")

    class Meta:
        verbose_name = "Genel Sohbet Mesajı"
        verbose_name_plural = "Genel Sohbet Mesajları"
        ordering = ["id"]
        indexes = [
            models.Index(fields=["tarih"], name="idx_sohbet_tarih"),
        ]

    def __str__(self):
        return f"{self.gonderen.username}: {self.icerik[:40]}"
