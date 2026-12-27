"""BookLab SEO uçnoktaları: robots.txt, sitemap.xml ve Google Search Console doğrulaması."""

from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone


def _base_url(request) -> str:
    return f"{request.scheme}://{request.get_host()}"


def robots_txt(request):
    """Arama motorları için robots.txt: herkese açık sayfaları açar, yönetim/özel yolları kapatır."""
    sitemap_url = f"{_base_url(request)}{reverse('sitemap_xml')}"
    satirlar = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /yonetim/",
        "Disallow: /api/",
        "Disallow: /randevularim/",
        "Disallow: /profil-duzenle/",
        "Disallow: /profil/",
        "Disallow: /sifre-degistir/",
        "Disallow: /sifre-sifirla/",
        "Disallow: /email-dogrulama/",
        "Disallow: /kod-tekrar-gonder/",
        "",
        f"Sitemap: {sitemap_url}",
        "",
    ]
    return HttpResponse("\n".join(satirlar), content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    """Google ve diğer arama motorları için dinamik XML site haritası."""
    base = _base_url(request)
    bugun = timezone.localdate().isoformat()
    sayfalar = [
        (reverse("anasayfa"), "daily", "1.0"),
        (reverse("kvkk_aydinlatma"), "monthly", "0.6"),
        (reverse("giris"), "monthly", "0.7"),
        (reverse("kayit"), "monthly", "0.8"),
    ]
    url_bloklari = "".join(
        f"  <url>\n"
        f"    <loc>{base}{yol}</loc>\n"
        f"    <lastmod>{bugun}</lastmod>\n"
        f"    <changefreq>{siklik}</changefreq>\n"
        f"    <priority>{oncelik}</priority>\n"
        f"  </url>\n"
        for yol, siklik, oncelik in sayfalar
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{url_bloklari}"
        "</urlset>\n"
    )
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def google_site_verification(request):
    """Google Search Console HTML dosya doğrulamasını sunar."""
    return HttpResponse(
        "google-site-verification: googleb2cd96e0d1f92f64.html",
        content_type="text/html; charset=utf-8",
    )
