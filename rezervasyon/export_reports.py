"""BookLab kurumsal PDF (ReportLab) ve Excel (.xlsx OpenXML) rapor motoru.

- PDF üretimi doğrudan ReportLab Platypus + gömülü Türkçe TTF fontları
  (DejaVuSans.ttf + arialbd.ttf) kullanır; xhtml2pdf/CSS font düşüşü ve
  Türkçe karakter bozulması (■) kesin olarak ortadan kaldırılır.
- Excel (.xlsx) üretimi saf Python zipfile + OpenXML ile çalışır (ek paket
  gerektirmez), Microsoft Excel / LibreOffice / Google Sheets'te Türkçe
  karakterlerle ve kurumsal stille doğrudan açılır.
"""

from __future__ import annotations

import io
import os
import zipfile
from collections import Counter
from datetime import datetime
from xml.sax.saxutils import escape as xml_escape

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── Kurumsal Renk Paleti ──────────────────────────────────────
NAVY = colors.HexColor("#0F2942")
BLUE = colors.HexColor("#1D4E89")
TEAL = colors.HexColor("#0F766E")
SLATE_900 = colors.HexColor("#0F172A")
SLATE_700 = colors.HexColor("#334155")
SLATE_500 = colors.HexColor("#64748B")
SURFACE_LIGHT = colors.HexColor("#F4F7FB")
ROW_ZEBRA = colors.HexColor("#F8FAFC")
BORDER_COLOR = colors.HexColor("#D5DFEC")
SUCCESS_INK = colors.HexColor("#047857")
WARNING_INK = colors.HexColor("#B45309")
DANGER_INK = colors.HexColor("#B42318")

FONT_REGULAR = "BookLabSans"
FONT_BOLD = "BookLabSansBold"
_FONTS_REGISTERED = False
MAX_EXPORT_SATIR = 5000


def _find_font_path(filename: str) -> str | None:
    candidates = [
        os.path.join(settings.BASE_DIR, "static", "fonts", filename),
        os.path.join(settings.BASE_DIR, "staticfiles", "fonts", filename),
        os.path.join(settings.BASE_DIR, "rezervasyon", "static", "fonts", filename),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def _ensure_pdf_fonts() -> tuple[str, str]:
    """Türkçe glif garantili TTF fontlarını ReportLab'e bir kez kaydeder."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return FONT_REGULAR, FONT_BOLD

    regular_path = _find_font_path("DejaVuSans.ttf")
    bold_path = _find_font_path("arialbd.ttf") or regular_path

    if regular_path:
        if FONT_REGULAR not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(FONT_REGULAR, regular_path))
        if FONT_BOLD not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(FONT_BOLD, bold_path))
        pdfmetrics.registerFontFamily(
            FONT_REGULAR,
            normal=FONT_REGULAR,
            bold=FONT_BOLD,
        )
        _FONTS_REGISTERED = True
        return FONT_REGULAR, FONT_BOLD

    return "Helvetica", "Helvetica-Bold"


def _sure_dakika(baslangic, bitis) -> int:
    if not baslangic or not bitis:
        return 0
    dt1 = datetime.combine(datetime.today().date(), baslangic)
    dt2 = datetime.combine(datetime.today().date(), bitis)
    return max(0, int((dt2 - dt1).total_seconds() // 60))


def _durum_etiket(randevu) -> tuple[str, str]:
    """(Türkçe okunaklı etiket, kategori: approved|done|pending|danger|muted)"""
    kod = getattr(randevu, "durum", "")
    harita = {
        "onaylandi": ("Onaylandı", "approved"),
        "geldi": ("Tamamlandı (Geldi)", "done"),
        "onay_bekleniyor": ("Onay Bekliyor", "pending"),
        "iptal_edildi": ("İptal Edildi", "muted"),
        "reddedildi": ("Reddedildi", "danger"),
        "gelmedi": ("Katılmadı", "danger"),
    }
    if kod in harita:
        return harita[kod]
    label = randevu.get_durum_display() if hasattr(randevu, "get_durum_display") else str(kod)
    return label, "muted"


def _durum_pdf_rengi(kategori: str):
    return {
        "approved": BLUE,
        "done": SUCCESS_INK,
        "pending": WARNING_INK,
        "danger": DANGER_INK,
        "muted": SLATE_500,
    }.get(kategori, SLATE_700)


class _BookLabCanvas(canvas.Canvas):
    """Her sayfaya alt bilgi, doğrulama kodu ve 'Sayfa X / Y' ekler."""

    def __init__(self, *args, belge_no: str = "", font_regular: str = FONT_REGULAR, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._belge_no = belge_no
        self._font_regular = font_regular

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int):
        width, height = A4
        margin = 16 * mm

        # Üst ince kurumsal şerit
        self.setFillColor(NAVY)
        self.rect(0, height - 4 * mm, width, 4 * mm, stroke=0, fill=1)

        # Alt ayırıcı çizgi ve sayfa bilgisi
        self.setStrokeColor(BORDER_COLOR)
        self.setLineWidth(0.6)
        self.line(margin, 13 * mm, width - margin, 13 * mm)

        self.setFont(self._font_regular, 7.5)
        self.setFillColor(SLATE_500)
        self.drawString(
            margin,
            8.5 * mm,
            f"BookLab Laboratuvar Rezervasyon Sistemi  ·  Belge No: {self._belge_no}",
        )
        self.drawRightString(
            width - margin,
            8.5 * mm,
            f"Sayfa {self._pageNumber} / {total_pages}",
        )


def randevu_pdf_olustur(
    randevular,
    *,
    rapor_baslik: str = "BİREYSEL RANDEVU RAPORU",
    kullanici=None,
    donem_etiket: str = "Tüm Dönemler",
    yonetim_modu: bool = False,
    filename: str = "BookLab_Randevu_Raporu.pdf",
) -> HttpResponse:
    """Kurumsal, tam Türkçe destekli BookLab PDF raporu üretir."""
    font_reg, font_bold = _ensure_pdf_fonts()
    # Düşük RAM'li sunucularda OOM önlemek için üst sınır
    kayitlar = list(randevular[:MAX_EXPORT_SATIR]) if hasattr(randevular, "__getitem__") else list(randevular)[:MAX_EXPORT_SATIR]
    simdi = timezone.localtime()

    user_tag = kullanici.username.upper() if kullanici else "GENEL"
    belge_no = f"BL-{simdi.strftime('%Y%m%d')}-{getattr(kullanici, 'id', 0)}-{user_tag}"

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"BookLab - {rapor_baslik}",
        author="BookLab Rezervasyon Sistemi",
    )

    page_w = A4[0] - 32 * mm

    st_sub = ParagraphStyle("Sub", fontName=font_reg, fontSize=8.5, leading=11, textColor=SLATE_500)
    st_title = ParagraphStyle("Title", fontName=font_bold, fontSize=13, leading=16, textColor=SLATE_900, alignment=TA_RIGHT)
    st_meta_lbl = ParagraphStyle("MetaLbl", fontName=font_bold, fontSize=7.5, leading=10, textColor=SLATE_500)
    st_meta_val = ParagraphStyle("MetaVal", fontName=font_reg, fontSize=9, leading=12, textColor=SLATE_900)
    st_kpi_val = ParagraphStyle("KpiVal", fontName=font_bold, fontSize=14, leading=17, textColor=NAVY, alignment=TA_CENTER)
    st_kpi_lbl = ParagraphStyle("KpiLbl", fontName=font_reg, fontSize=7.5, leading=10, textColor=SLATE_500, alignment=TA_CENTER)
    st_th = ParagraphStyle("Th", fontName=font_bold, fontSize=8.2, leading=10, textColor=colors.white)
    st_th_c = ParagraphStyle("ThC", parent=st_th, alignment=TA_CENTER)
    st_td = ParagraphStyle("Td", fontName=font_reg, fontSize=8.5, leading=11.5, textColor=SLATE_900)
    st_td_b = ParagraphStyle("TdB", fontName=font_bold, fontSize=8.5, leading=11.5, textColor=SLATE_900)
    st_td_muted = ParagraphStyle("TdM", fontName=font_reg, fontSize=7.5, leading=10, textColor=SLATE_500)
    st_note = ParagraphStyle("Note", fontName=font_reg, fontSize=8, leading=11, textColor=SLATE_500)

    story = []

    # 1. Üst Başlık Bloğu
    header_tbl = Table(
        [[
            [
                RLImage(
                    os.path.join(settings.BASE_DIR, "static", "img", "booklab-wordmark.png"),
                    width=44 * mm,
                    height=13 * mm,
                    mask="auto",
                ),
                Paragraph("Laboratuvar ve Cihaz Rezervasyon Sistemi", st_sub),
            ],
            [
                Paragraph(xml_escape(rapor_baslik), st_title),
                Paragraph(
                    f"Oluşturulma: {simdi.strftime('%d.%m.%Y %H:%M')}",
                    ParagraphStyle("Dt", parent=st_sub, alignment=TA_RIGHT),
                ),
            ],
        ]],
        colWidths=[page_w * 0.56, page_w * 0.44],
    )
    header_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -1), 1.6, NAVY),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 5 * mm))

    # 2. Metadata Bilgi Kartı (Temiz tek sol vurgu şeridi, taşmasız)
    if kullanici and not yonetim_modu:
        ad_soyad = kullanici.get_full_name() or kullanici.username
        sol_ust = [Paragraph("KULLANICI ADI SOYADI", st_meta_lbl), Paragraph(xml_escape(ad_soyad), st_meta_val)]
        sol_alt = [Paragraph("E-POSTA / HESAP", st_meta_lbl), Paragraph(xml_escape(f"{kullanici.email or '-'}  (@{kullanici.username})"), st_meta_val)]
    else:
        sorumlu = (kullanici.get_full_name() or kullanici.username) if kullanici else "Yönetici"
        sol_ust = [Paragraph("RAPOR KAPSAMI", st_meta_lbl), Paragraph("Tüm Laboratuvar ve Cihaz Kayıtları", st_meta_val)]
        sol_alt = [Paragraph("HAZIRLAYAN YETKİLİ", st_meta_lbl), Paragraph(xml_escape(sorumlu), st_meta_val)]

    sag_ust = [Paragraph("DÖNEM / FİLTRE", st_meta_lbl), Paragraph(xml_escape(donem_etiket), st_meta_val)]
    sag_alt = [Paragraph("BELGE NUMARASI", st_meta_lbl), Paragraph(xml_escape(belge_no), st_meta_val)]

    meta_tbl = Table(
        [[sol_ust, sag_ust], [sol_alt, sag_alt]],
        colWidths=[page_w * 0.55, page_w * 0.45],
    )
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SURFACE_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
        ("LINEBEFORE", (0, 0), (0, -1), 3.2, NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 0.4, BORDER_COLOR),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 4.5 * mm))

    # 3. Özet KPI Şeridi
    durum_say = Counter(r.durum for r in kayitlar)
    toplam = len(kayitlar)
    onayli = durum_say.get("onaylandi", 0) + durum_say.get("onay_bekleniyor", 0)
    tamamlanan = durum_say.get("geldi", 0)
    iptal_gelmedi = durum_say.get("iptal_edildi", 0) + durum_say.get("reddedildi", 0) + durum_say.get("gelmedi", 0)

    kpi_tbl = Table(
        [[
            [Paragraph(str(toplam), st_kpi_val), Paragraph("Toplam Kayıt", st_kpi_lbl)],
            [Paragraph(str(onayli), ParagraphStyle("Kv2", parent=st_kpi_val, textColor=BLUE)), Paragraph("Planlı / Onaylı", st_kpi_lbl)],
            [Paragraph(str(tamamlanan), ParagraphStyle("Kv3", parent=st_kpi_val, textColor=SUCCESS_INK)), Paragraph("Tamamlandı", st_kpi_lbl)],
            [Paragraph(str(iptal_gelmedi), ParagraphStyle("Kv4", parent=st_kpi_val, textColor=DANGER_INK)), Paragraph("İptal / Gelmedi", st_kpi_lbl)],
        ]],
        colWidths=[page_w / 4.0] * 4,
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 5.5 * mm))

    # 4. Ana Randevu Tablosu
    if yonetim_modu:
        col_widths = [page_w * 0.13, page_w * 0.14, page_w * 0.23, page_w * 0.30, page_w * 0.20]
        rows = [[
            Paragraph("TARİH", st_th),
            Paragraph("SAAT ARALIĞI", st_th),
            Paragraph("KULLANICI", st_th),
            Paragraph("CİHAZ VE LABORATUVAR", st_th),
            Paragraph("DURUM", st_th_c),
        ]]
    else:
        col_widths = [page_w * 0.15, page_w * 0.17, page_w * 0.46, page_w * 0.22]
        rows = [[
            Paragraph("TARİH", st_th),
            Paragraph("SAAT ARALIĞI", st_th),
            Paragraph("CİHAZ VE LABORATUVAR", st_th),
            Paragraph("DURUM", st_th_c),
        ]]

    if kayitlar:
        for r in kayitlar:
            etiket, kategori = _durum_etiket(r)
            durum_st = ParagraphStyle(
                f"Ds_{kategori}",
                fontName=font_bold,
                fontSize=8,
                leading=10,
                textColor=_durum_pdf_rengi(kategori),
                alignment=TA_CENTER,
            )
            tarih_str = r.tarih.strftime("%d.%m.%Y")
            saat_str = f"{r.baslangic_saati.strftime('%H:%M')} - {r.bitis_saati.strftime('%H:%M')}"
            cihaz_hucre = [
                Paragraph(xml_escape(r.cihaz.isim), ParagraphStyle("Ciz", parent=st_td_b, textColor=BLUE)),
                Paragraph(xml_escape(r.cihaz.lab.isim), st_td_muted),
            ]
            if yonetim_modu:
                k_ad = r.kullanici.get_full_name() or r.kullanici.username
                kullanici_hucre = [
                    Paragraph(xml_escape(k_ad), st_td_b),
                    Paragraph(xml_escape(f"@{r.kullanici.username}"), st_td_muted),
                ]
                rows.append([
                    Paragraph(tarih_str, st_td_b),
                    Paragraph(saat_str, st_td),
                    kullanici_hucre,
                    cihaz_hucre,
                    Paragraph(xml_escape(etiket), durum_st),
                ])
            else:
                rows.append([
                    Paragraph(tarih_str, st_td_b),
                    Paragraph(saat_str, st_td),
                    cihaz_hucre,
                    Paragraph(xml_escape(etiket), durum_st),
                ])
    else:
        empty_span = len(col_widths)
        rows.append(
            [Paragraph("Seçili kriterlere uygun randevu kaydı bulunmamaktadır.", ParagraphStyle("Empty", parent=st_td_muted, alignment=TA_CENTER))]
            + [""] * (empty_span - 1)
        )

    data_tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ("TOPPADDING", (0, 1), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
    ]
    if kayitlar:
        for idx in range(1, len(rows)):
            if idx % 2 == 0:
                tbl_cmds.append(("BACKGROUND", (0, idx), (-1, idx), ROW_ZEBRA))
    else:
        tbl_cmds.append(("SPAN", (0, 1), (-1, 1)))
        tbl_cmds.append(("TOPPADDING", (0, 1), (-1, 1), 16))
        tbl_cmds.append(("BOTTOMPADDING", (0, 1), (-1, 1), 16))

    data_tbl.setStyle(TableStyle(tbl_cmds))
    story.append(data_tbl)
    story.append(Spacer(1, 7 * mm))

    # 5. Alt Elektronik Doğrulama Notu
    story.append(
        Paragraph(
            "Bu belge BookLab Laboratuvar Rezervasyon Sistemi tarafından elektronik olarak oluşturulmuştur. "
            "Mühür ve ıslak imza gerektirmez.",
            st_note,
        )
    )

    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _BookLabCanvas(*a, belge_no=belge_no, font_regular=font_reg, **kw),
    )

    response = HttpResponse(buf.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


# ═══════════════════════════════════════════════════════════════
# KURUMSAL EXCEL (.xlsx) MOTORU (Saf Python OpenXML — UTF-8 Türkçe)
# ═══════════════════════════════════════════════════════════════

def _col_letter(idx_1based: int) -> str:
    res = ""
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def _cell_xml(row_idx: int, col_idx: int, value, style_id: int = 0) -> str:
    ref = f"{_col_letter(col_idx)}{row_idx}"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}" s="{style_id}"><v>{value}</v></c>'
    text = xml_escape("" if value is None else str(value))
    return f'<c r="{ref}" t="inlineStr" s="{style_id}"><is><t>{text}</t></is></c>'


def _build_sheet_xml(
    rows_spec: list[tuple[list[tuple[object, int]], float | None]],
    col_widths: list[float],
    merges: list[str] | None = None,
    freeze_row: int | None = None,
    auto_filter_ref: str | None = None,
) -> str:
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{w:.1f}" customWidth="1"/>'
        for i, w in enumerate(col_widths, start=1)
    )
    sheet_view = '<sheetView workbookViewId="0">'
    if freeze_row:
        sheet_view += f'<pane ySplit="{freeze_row}" topLeftCell="A{freeze_row + 1}" activePane="bottomLeft" state="frozen"/>'
    sheet_view += "</sheetView>"

    rows_xml = []
    for r_idx, (cells, height) in enumerate(rows_spec, start=1):
        ht_attr = f' ht="{height}" customHeight="1"' if height else ""
        c_xml = "".join(_cell_xml(r_idx, c_idx, val, sid) for c_idx, (val, sid) in enumerate(cells, start=1))
        rows_xml.append(f'<row r="{r_idx}"{ht_attr}>{c_xml}</row>')

    af_xml = f'<autoFilter ref="{auto_filter_ref}"/>' if auto_filter_ref else ""
    merge_xml = ""
    if merges:
        merge_items = "".join(f'<mergeCell ref="{m}"/>' for m in merges)
        merge_xml = f'<mergeCells count="{len(merges)}">{merge_items}</mergeCells>'

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetViews>{sheet_view}</sheetViews>"
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f"{af_xml}{merge_xml}"
        "</worksheet>"
    )


def _styles_xml() -> str:
    """BookLab kurumsal Excel stilleri:
    0: Varsayılan
    1: Lacivert başlık bandı (14pt kalın beyaz)
    2: Alt başlık bandı (9.5pt gri, açık mavi-gri zemin)
    3: Tablo başlığı (10pt kalın beyaz, lacivert zemin)
    4: Veri satırı (beyaz)
    5: Veri satırı zebra (#F8FAFC)
    6: Veri ortalı (beyaz)
    7: Veri ortalı zebra
    8: Durum — Onaylandı (mavi ton)
    9: Durum — Tamamlandı (yeşil ton)
    10: Durum — Beklemede (amber ton)
    11: Durum — İptal / Red / Gelmedi (kırmızı/gri ton)
    12: Özet bölüm başlığı (kalın lacivert, yumuşak zemin)
    13: Özet etiket (kalın koyu)
    """
    return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="9">
    <font><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="14"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><sz val="9.5"/><color rgb="FF475569"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF1D4E89"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF047857"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFB45309"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFB42318"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF0F2942"/><name val="Calibri"/></font>
  </fonts>
  <fills count="10">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF0F2942"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF4F7FB"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE0EDFF"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFD1FAE5"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEF3C7"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEE2E2"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE2E8F0"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFD5DFEC"/></left>
      <right style="thin"><color rgb="FFD5DFEC"/></right>
      <top style="thin"><color rgb="FFD5DFEC"/></top>
      <bottom style="thin"><color rgb="FFD5DFEC"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="14">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
    <xf numFmtId="0" fontId="3" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="4" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="6" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="6" fillId="7" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="7" fillId="8" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="8" fillId="9" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
    <xf numFmtId="0" fontId="8" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
  </cellXfs>
</styleSheet>'''


def _pack_xlsx(sheets: list[tuple[str, str]]) -> bytes:
    """Verilen (sayfa_adi, sheet_xml) çiftlerinden geçerli bir .xlsx arşivi üretir."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            f"{overrides}</Types>",
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        sheet_tags = "".join(
            f'<sheet name="{xml_escape(name[:31])}" sheetId="{i}" r:id="rId{i}"/>'
            for i, (name, _xml) in enumerate(sheets, start=1)
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{sheet_tags}</sheets></workbook>",
        )
        sheet_rels = "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{sheet_rels}"
            f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>",
        )
        zf.writestr("xl/styles.xml", _styles_xml())
        for i, (_name, sheet_xml) in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml)

    return buf.getvalue()


def randevu_excel_olustur(
    randevular,
    *,
    rapor_baslik: str = "BookLab — Randevu Raporu",
    kullanici=None,
    donem_etiket: str = "Tüm Dönemler",
    filename: str = "BookLab_Randevular.xlsx",
) -> HttpResponse:
    """BookLab kurumsal tasarımlı, 2 sayfalı (Randevular + Özet) .xlsx dosyası üretir."""
    kayitlar = list(randevular[:MAX_EXPORT_SATIR]) if hasattr(randevular, "__getitem__") else list(randevular)[:MAX_EXPORT_SATIR]
    simdi = timezone.localtime()
    hazirlayan = (kullanici.get_full_name() or kullanici.username) if kullanici else "BookLab"

    durum_stil_map = {
        "approved": 8,
        "done": 9,
        "pending": 10,
        "danger": 11,
        "muted": 11,
    }

    # --- SAYFA 1: RANDEVULAR ---
    headers = [
        "No", "Tarih", "Başlangıç", "Bitiş", "Süre (dk)",
        "Laboratuvar", "Cihaz", "Kullanıcı", "E-Posta", "Durum",
    ]
    col_widths = [7, 13, 11, 11, 11, 24, 24, 24, 28, 20]
    last_col = _col_letter(len(headers))

    rows1: list[tuple[list[tuple[object, int]], float | None]] = [
        ([(rapor_baslik, 1)] + [("", 1)] * (len(headers) - 1), 28),
        (
            [(f"Hazırlayan: {hazirlayan}   |   Dönem: {donem_etiket}   |   Tarih: {simdi.strftime('%d.%m.%Y %H:%M')}   |   Kayıt: {len(kayitlar)}", 2)]
            + [("", 2)] * (len(headers) - 1),
            20,
        ),
        ([("", 0)], 8),
        ([(h, 3) for h in headers], 24),
    ]

    durum_sayac: Counter[str] = Counter()
    lab_sayac: Counter[str] = Counter()
    toplam_dakika = 0

    for idx, r in enumerate(kayitlar, start=1):
        zebra = idx % 2 == 0
        s_txt = 5 if zebra else 4
        s_ctr = 7 if zebra else 6
        etiket, kategori = _durum_etiket(r)
        s_durum = durum_stil_map.get(kategori, s_ctr)
        sure = _sure_dakika(r.baslangic_saati, r.bitis_saati)
        toplam_dakika += sure
        durum_sayac[etiket] += 1
        lab_adi = r.cihaz.lab.isim if getattr(r, "cihaz", None) and getattr(r.cihaz, "lab", None) else "-"
        cihaz_adi = r.cihaz.isim if getattr(r, "cihaz", None) else "-"
        lab_sayac[lab_adi] += 1
        k_ad = (r.kullanici.get_full_name() or r.kullanici.username) if getattr(r, "kullanici", None) else "-"
        k_mail = getattr(r.kullanici, "email", "") or "-"

        rows1.append((
            [
                (idx, s_ctr),
                (r.tarih.strftime("%d.%m.%Y"), s_ctr),
                (r.baslangic_saati.strftime("%H:%M"), s_ctr),
                (r.bitis_saati.strftime("%H:%M"), s_ctr),
                (sure, s_ctr),
                (lab_adi, s_txt),
                (cihaz_adi, s_txt),
                (k_ad, s_txt),
                (k_mail, s_txt),
                (etiket, s_durum),
            ],
            20,
        ))

    if not kayitlar:
        rows1.append(([("Kriterlere uygun kayıt bulunmamaktadır.", 4)] + [("", 4)] * (len(headers) - 1), 22))

    last_data_row = max(5, len(rows1))
    sheet1_xml = _build_sheet_xml(
        rows1,
        col_widths=col_widths,
        merges=[f"A1:{last_col}1", f"A2:{last_col}2"] + ([f"A5:{last_col}5"] if not kayitlar else []),
        freeze_row=4,
        auto_filter_ref=f"A4:{last_col}{last_data_row}",
    )

    # --- SAYFA 2: ÖZET ---
    rows2: list[tuple[list[tuple[object, int]], float | None]] = [
        ([("BookLab — Rapor Özeti", 1), ("", 1)], 28),
        ([(f"Oluşturulma: {simdi.strftime('%d.%m.%Y %H:%M')}", 2), ("", 2)], 20),
        ([("", 0)], 8),
        ([("Genel Bilgiler", 12), ("Değer", 12)], 22),
        ([("Hazırlayan", 13), (hazirlayan, 4)], 20),
        ([("Dönem / Filtre", 13), (donem_etiket, 4)], 20),
        ([("Toplam Randevu", 13), (len(kayitlar), 6)], 20),
        ([("Toplam Kullanım Süresi (saat)", 13), (round(toplam_dakika / 60.0, 2), 6)], 20),
        ([("", 0)], 10),
        ([("Durum Dağılımı", 12), ("Adet", 12)], 22),
    ]
    for etiket, adet in durum_sayac.most_common():
        rows2.append(([(etiket, 4), (adet, 6)], 19))
    if not durum_sayac:
        rows2.append(([("Kayıt yok", 4), (0, 6)], 19))

    rows2.append(([("", 0)], 10))
    rows2.append(([("Laboratuvar Dağılımı", 12), ("Randevu Sayısı", 12)], 22))
    for lab_adi, adet in lab_sayac.most_common():
        rows2.append(([(lab_adi, 4), (adet, 6)], 19))
    if not lab_sayac:
        rows2.append(([("Kayıt yok", 4), (0, 6)], 19))

    sheet2_xml = _build_sheet_xml(
        rows2,
        col_widths=[34, 24],
        merges=["A1:B1", "A2:B2"],
    )

    xlsx_bytes = _pack_xlsx([("Randevular", sheet1_xml), ("Özet", sheet2_xml)])
    response = HttpResponse(
        xlsx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
