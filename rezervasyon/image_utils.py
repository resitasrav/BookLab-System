"""Yüklenen görselleri düşük bütçeli sunucu (disk & bant genişliği) için optimize eder."""

from __future__ import annotations

import io
import os

from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageOps


def gorsel_optimize_et(dosya, *, max_px: int = 1280, quality: int = 82):
    """Yüklenen büyük görselleri EXIF doğrultarak küçültür ve sıkıştırır.

    Pillow tarafından işlenemeyen veya zaten küçük olan dosyalarda hata
    fırlatmadan orijinal dosyayı geri döner.
    """
    if not dosya:
        return dosya

    try:
        dosya.seek(0)
        img = Image.open(dosya)
        img = ImageOps.exif_transpose(img)
        orijinal_format = (img.format or "").upper()

        # Animasyonlu GIF'lere dokunma
        if orijinal_format == "GIF" and getattr(img, "is_animated", False):
            dosya.seek(0)
            return dosya

        # Boyutu max_px'i aşıyorsa orantılı küçült
        if max(img.size) > max_px:
            img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        base_name = os.path.splitext(os.path.basename(getattr(dosya, "name", "gorsel.jpg")))[0]

        has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
        if has_alpha:
            img = img.convert("RGBA")
            img.save(buf, format="PNG", optimize=True)
            yeni_ad = f"{base_name}.png"
            ctype = "image/png"
        else:
            img = img.convert("RGB")
            img.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
            yeni_ad = f"{base_name}.jpg"
            ctype = "image/jpeg"

        buf.seek(0)
        yeni_boyut = buf.getbuffer().nbytes
        eski_boyut = getattr(dosya, "size", yeni_boyut + 1)

        # Eğer yeniden kodlama dosyayı küçültmediyse ve boyut da uygunsa orijinali koru
        if yeni_boyut >= eski_boyut and max(img.size) <= max_px:
            dosya.seek(0)
            return dosya

        return InMemoryUploadedFile(
            file=buf,
            field_name=getattr(dosya, "field_name", None),
            name=yeni_ad,
            content_type=ctype,
            size=yeni_boyut,
            charset=None,
        )
    except Exception:
        try:
            dosya.seek(0)
        except Exception:
            pass
        return dosya
