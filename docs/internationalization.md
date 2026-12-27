# Çok dilli yapı

## Şu anki ayar

- Türkçe varsayılan dildir; Türkçe URL'lerde dil öneki yoktur.
- İngilizce `/en/` önekiyle etkinleştirilmiştir.
- Dil seçici Django'nun `set_language` görünümünü kullanır ve mevcut sayfanın İngilizce/Türkçe karşılığına yönlendirir.
- Şablonlar çoğaltılmaz. Aynı URL adı ve şablon, aktif dile göre kullanılır.
- REST/AJAX uçları, admin ve SEO doğrulama dosyaları dil öneki almadan çalışır.

## Kişiye göre gezinme

Ana gezinme ve yönetim menüsünde `data-nav-key` ile işaretlenmiş bağlantıların tıklama sayıları tarayıcıda, kullanıcı kimliğine ayrılmış `localStorage` anahtarında tutulur. En sık açılan menüler sonraki sayfa yüklemesinde öne alınır. Ham gezinme geçmişi sunucuya gönderilmez; hesap menüsündeki sıfırlama eylemi bu sayımları temizler. Bu ilk sürüm deterministik sıralamadır; ileride sıralama algoritması değiştirilebilir, şablonlardaki sabit anahtarlar korunur.

## Yeni arayüz metinleri

Python'da çevrilecek sabit metinler `gettext`/`gettext_lazy` ile; şablon metinleri `{% trans %}` veya `{% blocktrans %}` ile işaretlenmelidir. Cümleleri ayrı ayrı kelimelerden birleştirmekten kaçınılmalıdır; her dil farklı kelime sırası kullanabilir.

Çeviri dosyaları `locale/<dil>/LC_MESSAGES/django.po` altında tutulur. Metinler işaretlendikten sonra `makemessages` katalogları çıkarır, `.po` dosyaları gözden geçirilip doldurulur, `compilemessages` `.mo` dosyalarını üretir. Windows ortamında bu iki Django komutunun çalışması için GNU gettext araçları (`xgettext`, `msgfmt`) kurulmalıdır.

`LANGUAGES` listesine bir dil eklemek yalnızca onu seçilebilir yapar. O dile ait metin karşılıkları yoksa eksikler varsayılan Türkçe olarak görünür; yeni dilin tamamlanması için katalog çevirileri de gerekir.

## Yön ve bölge ayarları

Ana şablon `lang` ve `dir` özniteliklerini aktif dile göre üretir. Django'nun bidi bilgisi sağdan sola dillerde RTL Bootstrap dosyasını da yükler. Arapça/Hebrew/Farsça/Urduca gibi diller açılınca BookLab'a özel CSS'deki fiziksel `left`/`right` değerleri ve ikon yerleşimleri ayrıca gözden geçirilmeli; mümkün olduğunda `margin-inline-start`, `padding-inline-end`, `inset-inline-start` gibi mantıksal özellikler kullanılmalıdır.

Çince için tek bir genel seçenek yerine yazı sistemi ve hedef bölgeye göre locale seçilmelidir (ör. Basitleştirilmiş/Çin anakarası ve Geleneksel/Tayvan). Benzer biçimde Kürtçe için Kurmancî ve Sorânî ayrı dil seçenekleri olarak değerlendirilmelidir; Sorânî RTL'dir.

Arayüz katalogları veritabanındaki kullanıcı içeriğini çevirmez. Duyuru, laboratuvar ve cihaz açıklamalarının çok dilli olması istendiğinde bunlar ayrı bir içerik-çeviri modeliyle yönetilmelidir. Kullanıcı adı, yüklenen dosya ve kişisel içerik otomatik çevrilmemelidir.

## Aşamalı uygulama

1. Ortak gezinme, hesap akışları ve genel hata/başarı mesajlarını işaretleyip İngilizce kataloğunu doldur.
2. Rezervasyon, takvim, profil ve yönetim ekranlarını çevir.
3. E-posta, PDF, JavaScript ve dinamik veritabanı içeriklerini ayrı ayrı ele al.
4. Her locale'i ancak temel akışlar gözden geçirildiğinde kullanıcı seçimine aç.
