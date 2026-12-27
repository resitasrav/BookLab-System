"""
Django settings for lab_sistemi project.

Bu dosya:
1. Jazzmin (Admin Paneli) tasarımlarını korur.
2. Sunucu için gerekli güvenlik (.env, WhiteNoise) ayarlarını içerir.
3. Gmail ve PDF ayarlarını aktif eder.
"""

from datetime import datetime
from pathlib import Path
import os
from decouple import config  # pip install python-decouple
from django.contrib.messages import constants as message_constants

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# ========================================================
# 1. GÜVENLİK AYARLARI 
# ========================================================

# .env dosyasından okur. Yoksa varsayılan güvensize döner (ama uyarı verir).
SECRET_KEY = config('SECRET_KEY', default='django-insecure-CHANGE-THIS-IN-PRODUCTION')

# Sunucuda False, Localde True olacak (Yine .env'den okur)
DEBUG = config('DEBUG', default=True, cast=bool)

# ========================================================
# GÜVENLİK AYARLARI 
# ========================================================

# 1. Sitenin çalışacağı adresler 
ALLOWED_HOSTS = [
    "booklabtr.duckdns.org",
    "129.151.44.240",
    "localhost",
    "127.0.0.1",
    "asravresit.pythonanywhere.com",
]


# 2. Form güvenliği için gerekli ayar (CSRF hatalarını önler)
CSRF_TRUSTED_ORIGINS = [
    "https://booklabtr.duckdns.org",
    "http://booklabtr.duckdns.org",        
    "https://129.151.44.240",  
    "http://129.151.44.240",              
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "https://asravresit.pythonanywhere.com",
     "http://asravresit.pythonanywhere.com"
]


# ========================================================
# 2. UYGULAMA TANIMLARI
# ========================================================

INSTALLED_APPS = [
    # 1. Admin Teması (Mutlaka en üstte)
    "jazzmin",
    
    # 2. Django Varsayılanları
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    
    # WhiteNoise: Statik dosyaları sunmak için (Sunucu için ŞART)
    "whitenoise.runserver_nostatic", 
    "django.contrib.staticfiles",
    
    # 3. Üçüncü Parti Araçlar
    "xhtml2pdf",     # PDF Üretimi
    "widget_tweaks", 
    "django_extensions", 

    
    "rezervasyon",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise Middleware 
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "lab_sistemi.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.csrf",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "lab_sistemi.wsgi.application"


# ========================================================
# 3. VERİTABANI AYARLARI
# ========================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {
            "timeout": 20,
        },
    }
}


# ========================================================
# 4. ŞİFRE DOĞRULAMA
# ========================================================

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# ========================================================
# 5. DİL VE ZAMAN AYARLARI
# ========================================================

LANGUAGE_CODE = "tr"
# One source template per page; add locales as their translation catalogs become available.
LANGUAGES = [
    ("tr", "Türkçe"),
    ("en", "English"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = True # Sayıları 1.000,00 şeklinde yazar


# ========================================================
# 6. STATİK VE MEDYA DOSYALARI (WHITENOISE UYUMLU)
# ========================================================

STATIC_URL = "/static/"
# collectstatic komutu çalıştığında dosyaların toplanacağı klasör (Sunucu için)
STATIC_ROOT = BASE_DIR / "staticfiles"

# Geliştirme aşamasında statik dosyaların bulunduğu yer
STATICFILES_DIRS = [
    BASE_DIR / "static",
]

# WhiteNoise Sıkıştırma Ayarı (Django 5.2 resmi STORAGES formatı)
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


# ========================================================
# 7. E-POSTA AYARLARI (GMAIL - .ENV)
# ========================================================

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 10

# BookLab Yeni Yapılandırma
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default=config("EMAIL_USER", default=""))
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default=config("EMAIL_PASS", default=""))

# Gönderen kısmında "BookLab Sistemi" yazması için:
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default=EMAIL_HOST_USER)
# ========================================================
# 8. GİRİŞ / ÇIKIŞ YÖNLENDİRMELERİ
# ========================================================

LOGIN_REDIRECT_URL = "anasayfa"
LOGOUT_REDIRECT_URL = "anasayfa"
LOGIN_URL = "giris"

# Allow login by username OR email while keeping the default backend as fallback.
AUTHENTICATION_BACKENDS = [
    "rezervasyon.backends.EmailOrUsernameModelBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# Explicit CSRF / session cookie settings to avoid token mismatches
# Sane defaults for local development; adjust for production (HTTPS) as needed.
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
PASSWORD_RESET_TIMEOUT = 3600

# Django messages.error -> Bootstrap 5 alert-danger eşlemesi
MESSAGE_TAGS = {
    message_constants.DEBUG: "secondary",
    message_constants.INFO: "info",
    message_constants.SUCCESS: "success",
    message_constants.WARNING: "warning",
    message_constants.ERROR: "danger",
}

# Production güvenlik sertleştirmeleri (DEBUG=False iken devreye girer)
if not DEBUG:
    # Nginx already redirects public HTTP traffic; also enforce HTTPS at Django.
    # SECURE_PROXY_SSL_HEADER above lets Django recognize HTTPS behind the proxy.
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = config("SESSION_COOKIE_SECURE", default=True, cast=bool)
    CSRF_COOKIE_SECURE = config("CSRF_COOKIE_SECURE", default=True, cast=bool)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"


# ========================================================
# 9. UYGULAMA-SPESİFİK AYARLAR
# ========================================================

APP_VERSION = "2.0.0"
MAX_RANDEVU_SAATI = 24
IPTAL_MIN_SURE_SAAT = 0
EMAIL_DOGRULAMA_KOD_SURESI_DAKIKA = 10
OZEL_GUN_OTOMATIK_CEK = config("OZEL_GUN_OTOMATIK_CEK", default=True, cast=bool)
#OKUL_MAIL_UZANTISI = "@ogr.btu.edu.tr"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ========================================================
# 10. JAZZMIN (ADMİN PANELİ) AYARLARI
# ========================================================

JAZZMIN_SETTINGS = {
    "site_title": "BookLab Yönetim",
    "site_header": "BookLab Yönetim Merkezi",
    "site_brand": "",
    "welcome_sign": "Yönetim Merkezine Hoşgeldiniz",
    "copyright": f"BookLab Rezervasyon Sistemi {datetime.now().year}",
    "search_model": "auth.User",
    "custom_css": "fonts/css/custom_admin.css",
    "user_avatar": None,
    "site_logo": "img/booklab-wordmark-light.svg",
    "site_logo_classes": "booklab-admin-wordmark",
    "site_icon": "img/booklab-touch-icon.png",
    "login_logo": "img/booklab-wordmark.svg",
    "login_logo_dark": "img/booklab-wordmark-light.svg",
    "custom_js": "fonts/js/admin_ozel.js",
    "language_chooser": False,
    "changeform_format": "horizontal_tabs",
    "changeform_format_overrides": {
        "auth.user": "collapsible",
    },
    "related_modal_active": True,
    "topmenu_links": [
        {"name": "Ana Sayfa", "url": "admin:index", "permissions": ["auth.view_user"]},
        {"name": "Rezervasyon Sayfası", "url": "/", "new_window": True},
    ],
    "icons": {
        "auth": "fas fa-users-cog",
        "auth.user": "fas fa-user",
        "auth.Group": "fas fa-users",
        "rezervasyon.Laboratuvar": "fas fa-flask",
        "rezervasyon.Cihaz": "fas fa-microscope",
        "rezervasyon.Randevu": "fas fa-calendar-check",
        "rezervasyon.Ariza": "fas fa-tools",
        "rezervasyon.Duyuru": "fas fa-bullhorn",
        "rezervasyon.Profil": "fas fa-id-card",
        "rezervasyon.OnayBekleyenler": "fas fa-user-clock",
        "rezervasyon.AktifKullanicilar": "fas fa-user-check",
    },
    "order_with_respect_to": [
        "rezervasyon.AktifKullanicilar",
        "rezervasyon.OnayBekleyenler",
        "rezervasyon.Randevu",
        "rezervasyon.Ariza",
        "rezervasyon.Cihaz",
        "rezervasyon.Laboratuvar",
    ],
    "show_ui_builder": False,
}

JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": False,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "navbar-primary",
    "accent": "accent-primary",
    "navbar": "navbar-dark",
    "no_navbar_border": False,
    "navbar_fixed": False,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": True,
    "sidebar": "sidebar-dark-primary",
    "sidebar_nav_small_text": False,
    "theme": "flatly",
    "button_classes": {
        "primary": "btn-primary",
        "secondary": "btn-secondary",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success",
    },
}

# ========================================================
# 10. LOGGING CONFIGURATION (CSRF debug için)
# ========================================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django.security': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}

