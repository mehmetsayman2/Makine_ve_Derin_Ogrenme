"""Proje raporunu (Word .docx) artifacts/ ve figures/ altındaki çıktılardan üretir.

Kullanım:  python -m src.build_report
"""
import json

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from src.config import ARTIFACTS, FIGURES, ROOT, short_name

REPO_URL = "https://github.com/mehmetsayman/Makine_ve_Derin_Ogrenme"
OUT = ROOT / "reports" / "Bitki_Hastaligi_Tespiti_Proje_Raporu.docx"
ACCENT = RGBColor(0x1F, 0x4E, 0x79)
FONT = "Calibri"


def J(name):
    return json.loads((ARTIFACTS / name).read_text(encoding="utf-8"))


def pct(x, d=1):
    return f"%{x * 100:.{d}f}".replace(".", ",")


def num(x, d=3):
    return f"{x:.{d}f}".replace(".", ",")


def thousands(n):
    return f"{n:,}".replace(",", ".")


# ---------------------------------------------------------------- yardımcılar
def setup(doc):
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = FONT, Pt(11)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.line_spacing = 1.1
    for lvl, size in ((1, 13), (2, 11)):
        h = doc.styles[f"Heading {lvl}"]
        h.font.name, h.font.size, h.font.bold = FONT, Pt(size), True
        h.font.color.rgb = ACCENT
        rf = h.element.rPr.rFonts
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
        pf = h.paragraph_format
        pf.space_before, pf.space_after, pf.keep_with_next = Pt(10 if lvl == 1 else 6), Pt(3), True
    # sayfa numarası
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    for t, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if t:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), t)
        else:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = txt
        r._r.append(e)
    r.font.size = Pt(9)


def para(doc, text, bold_prefix=None, size=None, align=None, italic=False, after=None):
    p = doc.add_paragraph()
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
        if size:
            r.font.size = Pt(size)
    r = p.add_run(text)
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    if align == "j":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "c":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def bullets(doc, items):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        if isinstance(it, tuple):
            p.add_run(it[0]).bold = True
            p.add_run(it[1])
        else:
            p.add_run(it)
        p.paragraph_format.space_after = Pt(1)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def figure(doc, fname, width_cm, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(FIGURES / fname), width=Cm(width_cm))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(caption)
    r.italic, r.font.size = True, Pt(8.5)
    c.paragraph_format.space_after = Pt(6)


def figures_side(doc, items, caption):
    """İki görseli yan yana koyar (kenarlıksız tablo)."""
    t = doc.add_table(rows=1, cols=len(items))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, (fname, w) in zip(t.rows[0].cells, items):
        cp = cell.paragraphs[0]
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.add_run().add_picture(str(FIGURES / fname), width=Cm(w))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(caption)
    r.italic, r.font.size = True, Pt(8.5)
    c.paragraph_format.space_after = Pt(6)


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:color"), "auto")
    s.set(qn("w:fill"), hex_color)
    tcPr.append(s)


def table(doc, header, rows, widths_cm, font=9, bold_first_col=False, highlight_row=None):
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate([header] + rows):
        for j, val in enumerate(row):
            cell = t.rows[i].cells[j]
            cell.width = Cm(widths_cm[j])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            r.font.size = Pt(font)
            if i == 0:
                r.bold = True
                r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                shade(cell, "1F4E79")
            elif (bold_first_col and j == 0) or (highlight_row is not None and i - 1 == highlight_row):
                r.bold = True
            if j > 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


# ---------------------------------------------------------------- rapor içeriği
def build():
    eda, prep = J("eda_summary.json"), J("prepare_log.json")
    hist = {m: J(f"history_{m}.json") for m in ("simple_cnn", "efficientnet_b0")}
    cmp_ = pd.read_csv(ARTIFACTS / "model_comparison.csv")
    err = J("error_summary.json")
    pairs = pd.read_csv(ARTIFACTS / "confused_pairs_efficientnet_b0.csv")
    pairs_cnn = pd.read_csv(ARTIFACTS / "confused_pairs_simple_cnn.csv")
    rep = {m: pd.read_csv(ARTIFACTS / f"class_report_{m}.csv", index_col=0) for m in hist}
    pdoc = err["plantdoc"]
    cnn, eff = cmp_.iloc[0], cmp_.iloc[1]
    n_test = prep["split_sizes"]["test"]

    doc = Document()
    setup(doc)

    # ---- 1. Başlık
    t = para(doc, "Yaprak Görüntülerinden Bitki Hastalığı Tespiti:\nSıfırdan CNN ile Transfer Learning'in Karşılaştırılması",
             size=16, align="c", after=2)
    for r in t.runs:
        r.bold, r.font.color.rgb = True, ACCENT
    para(doc, "Makine ve Derin Öğrenme Uygulamaları – Proje Raporu  ·  Proje türü: Derin öğrenme – görüntü sınıflandırma",
         size=9.5, align="c", italic=True, after=2)
    p = para(doc, "Kod ve tüm çıktılar: ", size=9.5, align="c", after=8)
    r = p.add_run(REPO_URL)
    r.font.size, r.font.color.rgb, r.underline = Pt(9.5), RGBColor(0x05, 0x63, 0xC1), True

    # ---- 2. Problem
    doc.add_heading("1. Problem Tanımı", 1)
    para(doc, "Bitki hastalıkları dünyada tarımsal ürün kaybının önemli nedenlerinden biridir ve erken teşhis, ilaçlama "
              "maliyetini ve verim kaybını doğrudan azaltır. Ancak teşhis çoğunlukla uzman gözlemine dayanır ve her "
              "üreticinin bir ziraat mühendisine hızlı erişimi yoktur. Bu projede girdi olarak tek bir yaprağın renkli "
              "fotoğrafı alınmakta, çıktı olarak ise yaprağın ait olduğu bitki ve hastalık durumu (38 sınıftan biri; "
              "ör. “Domates – Erken yanıklık” veya “Elma – Sağlıklı”) tahmin edilmektedir. Amaç, bir mobil uygulamada "
              "üreticiye ön teşhis sunabilecek doğrulukta bir görüntü sınıflandırıcı geliştirmek ve bunun gerçek "
              "tarla koşullarında ne kadar güvenilir olduğunu dürüstçe ölçmektir.", align="j")

    # ---- 3. Veri seti
    doc.add_heading("2. Veri Seti", 1)
    para(doc, f"Ana veri seti PlantVillage’dır (Hughes & Salathé, 2015; Mohanty vd., 2016; lisans CC BY-SA 3.0). "
              f"{thousands(eda['n_images'])} adet 256×256 RGB yaprak görüntüsü, {eda['n_crops']} bitki türü ve "
              f"{eda['n_classes']} sınıf içerir; görüntüler kontrollü ortamda, düz arka plan önünde tek yaprak olarak "
              f"çekilmiştir. Hedef değişken sınıf etiketidir (bitki___hastalık). Sınıflar belirgin şekilde dengesizdir: "
              f"en büyük sınıf ({short_name(eda['largest_class'][0])}, {thousands(eda['largest_class'][1])}) en küçük "
              f"sınıftan ({short_name(eda['smallest_class'][0])}, {eda['smallest_class'][1]}) yaklaşık "
              f"{eda['imbalance_ratio']:.0f} kat büyüktür; görüntülerin {pct(eda['healthy_frac'], 0)}’i sağlıklı yapraktır "
              f"ve domates tek başına verinin {pct(eda['tomato_share'], 0)}’ünü oluşturur. Modelin laboratuvar dışındaki "
              f"davranışını ölçmek için ayrıca PlantDoc test kümesi (Singh vd., 2020; CC BY 4.0) kullanılmıştır: "
              f"internetten toplanmış {pdoc['n_images']} gerçek tarla görüntüsü, {pdoc['n_classes']} sınıf "
              f"(hepsi PlantVillage sınıflarıyla eşleşiyor). Bu küme eğitimde hiç kullanılmamıştır. Bağlantılar Kaynaklar bölümündedir.", align="j")

    # ---- 4. Veri analizi ve ön işleme
    doc.add_heading("3. Veri Analizi ve Ön İşleme", 1)
    figures_side(doc, [("01_sinif_dagilimi.png", 8.4), ("03_ornek_goruntuler.png", 8.6)],
                 "Şekil 1. Sol: 38 sınıfın görüntü sayıları (yeşil: sağlıklı, kırmızı: hastalıklı). "
                 "Sağ: örnek görüntüler; üst satırda birbirine görsel olarak çok benzeyen domates hastalıkları.")
    bullets(doc, [
        ("Sınıf dengesizliği (Şekil 1): ", f"{eda['imbalance_ratio']:.0f} kata varan fark nedeniyle accuracy tek başına "
         "yanıltıcı olabilir; bu yüzden ana metrik olarak her sınıfa eşit ağırlık veren macro-F1 seçilmiştir. Küçük "
         "sınıfların (ör. patates–sağlıklı, elma–sedir pası) performansı ayrıca sınıf bazında incelenmiştir."),
        ("Benzer sınıflar: ", "Domates erken yanıklık, hedef leke (target spot) ve septoria lekesi; hepsi koyu kahverengi, "
         "halkalı lekeler üretir. Modelin en çok bu sınıflarda zorlanması beklenir."),
        ("Renk bilgisi (Şekil 2 sağ): ", f"Sağlıklı yaprak pikselleri yeşilde (≈100°) yoğunlaşırken hastalıklı yapraklarda "
         f"sarı-kahve tonlara kayma vardır (15°–70° aralığındaki piksel oranı: sağlıklı "
         f"{pct(eda['yellow_brown_hue_frac']['Sağlıklı'])}, hastalıklı {pct(eda['yellow_brown_hue_frac']['Hastalıklı'])}). "
         "Renk ayırt edici olduğu için gri tonlamaya çevrilmemiş, renk artırımı (color jitter) düşük tutulmuştur."),
        ("Aynı yaprağın birden çok fotoğrafı (Şekil 2 sol): ", f"{thousands(eda['n_images'])} görüntü yalnızca "
         f"{thousands(eda['n_leaves'])} fiziksel yaprağa aittir ve görüntülerin {pct(eda['frac_images_multi_photo_leaf'], 0)}’i "
         "birden fazla fotoğrafı olan bir yaprağa aittir. Rastgele bölme yapılsaydı aynı yaprak hem eğitimde hem testte "
         "bulunur ve başarı olduğundan yüksek ölçülürdü (veri sızıntısı)."),
    ])
    figures_side(doc, [("04_yaprak_gruplama.png", 7.2), ("05_renk_tonu.png", 8.2)],
                 "Şekil 2. Sol: fiziksel yaprak başına fotoğraf sayısı. Sağ: yaprak piksellerinin renk tonu dağılımı.")
    para(doc, "Uygulanan ön işleme adımları:", bold_prefix=None, after=1)
    bullets(doc, [
        ("Veri bölme (yaprak bazlı): ", f"Veri setinin yaprak kimliğine göre hazırlanmış resmi test bölmesi kullanılmış, "
         f"validation kümesi train içinden her sınıfta yaprakların %12,5’i seçilerek ayrılmıştır. Resmi bölmede iki kümeye "
         f"birden düşen {prep['leaves_split_across_official']} yaprak tespit edilmiş, bunların {prep['test_images_moved_to_train']} "
         f"test görüntüsü train’e taşınmıştır. Sonuç: train {thousands(prep['split_sizes']['train'])} / validation "
         f"{thousands(prep['split_sizes']['val'])} / test {thousands(n_test)} görüntü (≈ %70/10/20), kümeler arasında ortak yaprak yok."),
        ("Eksik / bozuk veri: ", "Tüm dosyalar açılabilir durumdadır; eksik etiket yoktur. Tüm görüntüler 256×256’dır."),
        ("Yeniden boyutlandırma ve normalizasyon: ", "Görüntüler 224×224’e küçültülmüş, piksel değerleri 0–1 aralığına "
         "çekildikten sonra ImageNet ortalama/standart sapması ile standardize edilmiştir (ön-eğitimli ağın beklediği girdi)."),
        ("Veri artırma (yalnızca train): ", "Rastgele kırpma-ölçekleme (%70–100), yatay/dikey çevirme, ±20° döndürme ve "
         "hafif parlaklık/kontrast/doygunluk değişimi. Amaç, modelin yaprağın konumunu ve çekim açısını değil, lezyonların "
         "kendisini öğrenmesidir."),
    ])

    # ---- 5. Model
    doc.add_heading("4. Model / Yöntem", 1)
    para(doc, "Görüntü sınıflandırma problemi olduğu için konvolüsyonel sinir ağları (CNN) kullanılmıştır: konvolüsyon "
              "katmanları yerel kenar, doku ve leke örüntülerini öğrenir, pooling katmanları uzamsal boyutu azaltarak "
              "konumdan bağımsız temsil üretir. İki model karşılaştırılmıştır:", align="j")
    table(doc, ["", "Basit CNN (baseline)", "EfficientNet-B0 (transfer learning)"],
          [["Başlangıç", "Rastgele ağırlıklar", "ImageNet (1,28 M görüntü) ön-eğitimli"],
           ["Mimari", "4 blok × [Conv3×3–BN–ReLU ×2 → MaxPool2×2]\n(32-64-128-256 filtre) → GAP → Dropout(0,3) → Dense(38)",
            "MBConv blokları (depthwise conv + squeeze-excitation), SiLU aktivasyon → GAP → Dropout(0,3) → Dense(38)"],
           ["Parametre", f"{cnn['Parametre (M)']:.2f} M".replace(".", ","), f"{eff['Parametre (M)']:.2f} M".replace(".", ",")],
           ["Çıkış", "38 nöron + softmax", "38 nöron + softmax"],
           ["Gerekçe", "Problemin sıfırdan öğrenilebilirliğini gösteren referans", "Az veriyle güçlü genel görsel öznitelikler; mobilde çalışabilecek kadar hafif"]],
          [2.4, 7.0, 7.6], font=8.5, bold_first_col=True)
    para(doc, "Loss fonksiyonu olarak çok sınıflı sınıflandırmanın standardı olan çapraz entropi (cross-entropy) "
              "kullanılmış; modelin aşırı emin tahminler üretmesini azaltmak için label smoothing (0,1) eklenmiştir. "
              "Optimizer olarak ağırlık çürümesini (weight decay) gradyandan ayrı uygulayan AdamW seçilmiştir. "
              "Batch normalization ve dropout düzenlileştirme (regularization) amacıyla kullanılmıştır.", align="j")

    # ---- 6. Eğitim
    doc.add_heading("5. Eğitim Süreci", 1)
    hc, he = hist["simple_cnn"]["meta"], hist["efficientnet_b0"]["meta"]
    table(doc, ["Hiperparametre", "Basit CNN", "EfficientNet-B0"],
          [["Epoch (en iyi epoch)", f"{hc['epochs_run']} ({hc['best_epoch']})", f"{he['epochs_run']} ({he['best_epoch']})"],
           ["Batch size", hc["batch"], he["batch"]],
           ["Başlangıç öğrenme oranı", "1e‑3", "5e‑4 (ön-eğitimli ağırlıkları korumak için)"],
           ["Eğitim süresi (RTX 4060)", f"{hc['train_minutes']:.0f} dk", f"{he['train_minutes']:.0f} dk"]],
          [5.0, 5.0, 7.0], font=8.5, bold_first_col=True)
    para(doc, "Her iki modelde öğrenme oranı 1 epoch lineer ısınmadan sonra cosine eğrisiyle azaltılmış; weight decay 1e‑4, "
              "label smoothing 0,1 alınmıştır. Her epoch sonunda validation kümesinde macro-F1 hesaplanmış, en yüksek değeri veren ağırlıklar saklanmış "
              "ve 4 epoch boyunca iyileşme olmazsa eğitimin durması (erken durdurma) sağlanmıştır. Test kümesine yalnızca "
              "en sonda, bir kez bakılmıştır. Eğitim, karışık hassasiyet (bfloat16) ile GPU’da yapılmıştır.", align="j")
    figure(doc, "06_egitim_egrileri.png", 17, "Şekil 3. Eğitim ve validation loss/accuracy eğrileri ile validation macro-F1 "
                                              "(kesikli: train, düz: validation).")
    return doc, dict(cnn=cnn, eff=eff, pairs=pairs, pairs_cnn=pairs_cnn, rep=rep, err=err, pdoc=pdoc, n_test=n_test,
                     hist=hist, eda=eda)


def build_results(doc, d):
    cnn, eff, pairs, rep, err, pdoc, n_test = d["cnn"], d["eff"], d["pairs"], d["rep"], d["err"], d["pdoc"], d["n_test"]
    conf = err["confidence"]

    # ---- 7. Değerlendirme
    doc.add_heading("6. Değerlendirme Sonuçları", 1)
    para(doc, f"Modeller, eğitim ve model seçiminde hiç kullanılmamış {thousands(n_test)} görüntülük test kümesinde "
              "değerlendirilmiştir. Precision, recall ve F1 her sınıf için ayrı hesaplanıp ortalaması alınmıştır "
              "(macro); böylece küçük sınıflar büyük sınıflar kadar ağırlık taşır.", align="j")
    rows = []
    for r in (cnn, eff):
        rows.append([r["Model"], pct(r["Accuracy"], 2), num(r["Precision (macro)"]), num(r["Recall (macro)"]),
                     num(r["F1 (macro)"]), int(r["Hatalı tahmin"]), f"{r['Eğitim süresi (dk)']:.0f} dk / {int(r['Epoch'])} ep",
                     thousands(int(round(r["Çıkarım (görüntü/sn)"], -1)))])
    table(doc, ["Model", "Accuracy", "Precision", "Recall", "F1 (macro)", "Hata", "Eğitim", "Çıkarım (görüntü/sn)"],
          rows, [3.9, 1.7, 1.7, 1.6, 1.8, 1.2, 2.5, 2.6], font=8.5, highlight_row=1)
    fe = rep["efficientnet_b0"]["f1-score"].sort_values()
    fc = rep["simple_cnn"]["f1-score"]
    weakest = ", ".join(f"{short_name(c)} ({num(fe[c])})" for c in fe.index[:3])
    n_perfect = int((fe >= 0.9999).sum())
    para(doc, f"Transfer learning modeli her metrikte daha iyidir: test hatası {int(cnn['Hatalı tahmin'])}’den "
              f"{int(eff['Hatalı tahmin'])}’e (yaklaşık üçte bire) inmiş, macro-F1 {num(cnn['F1 (macro)'])}’ten "
              f"{num(eff['F1 (macro)'])}’e çıkmıştır. EfficientNet ilk epoch’ta %98 validation doğruluğuna ulaşırken "
              f"basit CNN bu seviyeye ancak 9. epoch’ta gelmiştir (Şekil 3); ImageNet öznitelikleri öğrenmeyi büyük "
              f"ölçüde hızlandırmıştır. Train ve validation eğrileri birbirine çok yakın olduğundan belirgin bir aşırı "
              f"öğrenme yoktur. EfficientNet 3,4 kat fazla parametreye rağmen daha hızlıdır, çünkü basit CNN ilk "
              f"katmanlarda tam çözünürlükte konvolüsyon yapar. Sınıf bazında "
              f"EfficientNet {n_perfect} sınıfta hatasızdır; en düşük F1 skorları {weakest} sınıflarındadır. "
              f"Basit CNN’de de en zayıf sınıf {short_name(fc.idxmin())} ({num(fc.min())}) olmuştur.", align="j")
    figure(doc, "07_confusion_matrix_efficientnet.png", 13.5,
           "Şekil 4. EfficientNet-B0 normalize confusion matrix (satır: gerçek sınıf). Kırmızı kutular ≥%1 karışmayı "
           "ve yüzdesini gösterir; köşegen dışındaki hücrelerin neredeyse tamamı sıfırdır.")

    # ---- 8. Hata analizi
    doc.add_heading("7. Hata Analizi", 1)
    top = pairs.head(5)
    table(doc, ["Gerçek sınıf", "Tahmin edilen", "Adet", "Gerçek sınıfın oranı"],
          [[r.gercek, r.tahmin, int(r.adet), pct(r.gercek_sinif_orani)] for r in top.itertuples()],
          [5.6, 5.6, 1.4, 3.4], font=8.5)
    bullets(doc, [
        ("Mısır gri yaprak lekesi ↔ kuzey yaprak yanıklığı: ", f"Hataların en büyük grubu ({int(top.adet.iloc[0] + top.adet.iloc[1])} "
         f"/ {int(eff['Hatalı tahmin'])}). İki hastalık da mısır yaprağında uzun, açık kahverengi nekrotik çizgiler oluşturur; "
         "erken evrede uzmanlar bile laboratuvar testi olmadan zor ayırır. Bu sınıfın test örneği de azdır (88)."),
        ("Biber bakteriyel leke → portakal yeşillenme hastalığı: ", "Hatalı tahmin galerisinde (Şekil 6) bu biber "
         "yapraklarının tamamen sararmış olduğu görülür. Portakal sınıfının ayırt edici özelliği de sarı yapraktır; "
         "model şekil yerine renge dayanan bir kısa yol (shortcut) kullanmıştır."),
        ("Patates ↔ domates geç yanıklığı: ", "Her iki bitkide de aynı patojen (Phytophthora infestans) benzer lezyonlar "
         "oluşturur. Model hastalığı doğru tanıyıp bitki türünü karıştırmaktadır; bu, “mantıklı” bir hatadır."),
        ("Veri kalitesi: ", "En emin olunan hatalardan biri “Soya – sağlıklı” etiketli ama yaprak içermeyen boş bir "
         "arka plan fotoğrafıdır; bazı “Yaban mersini – sağlıklı” örnekleri ise diğerlerinden farklı olarak siyah arka "
         "planlıdır. Yani hataların bir kısmı modelden değil, etiket/çekim hatalarından kaynaklanır."),
        ("Basit CNN: ", "Ek olarak domates hastalıklarını kendi aralarında (hedef leke ↔ örümcek akarı) karıştırmıştır."),
    ])
    figure(doc, "11_gradcam.png", 15.5, "Şekil 5. Grad-CAM ısı haritaları (2. satır: basit CNN, 3. satır: EfficientNet-B0). "
                                        "Yeşil: doğru, kırmızı: yanlış tahmin.")
    para(doc, "Grad-CAM (Şekil 5), son konvolüsyon katmanındaki gradyanları kullanarak modelin kararını etkileyen bölgeleri "
              "gösterir. Basit CNN çoğu örnekte doğrudan hastalık lekelerine odaklanmaktadır. EfficientNet’in haritası daha "
              "kaba (7×7 çözünürlük) ve yaprağın geneline yayılmıştır. Mısır pası örneğinde ise iki model de ağırlıklı "
              "olarak siyah arka plana bakmaktadır: PlantVillage’da bazı sınıfların arka planı farklı olduğundan, "
              "modeller kısmen arka planı ezberlemiş olabilir.", align="j")
    t7 = conf["efficientnet_b0"]["thr_0.7"]
    c7 = conf["simple_cnn"]["thr_0.7"]
    para(doc, f"Güven analizi: EfficientNet’in doğru tahminlerdeki ortalama güveni {pct(conf['efficientnet_b0']['mean_conf_correct'], 0)}, "
              f"yanlışlarda {pct(conf['efficientnet_b0']['mean_conf_wrong'], 0)}’dır. Güveni 0,70’in altındaki tahminler "
              f"uzmana yönlendirilirse görüntülerin {pct(t7['coverage'])}’i otomatik sınıflanır, bu kısımda doğruluk "
              f"{pct(t7['acc_above'], 2)}’ye çıkar ve hataların {pct(t7['errors_caught'], 0)}’i yakalanır (basit CNN’de "
              f"{pct(c7['errors_caught'], 0)}); sistem böylece “emin değilim” diyebilir. (Label smoothing nedeniyle "
              f"maksimum güven ≈ %92’dir.)", align="j")
    figure(doc, "09_hatali_tahminler.png", 16.5, "Şekil 6. EfficientNet-B0’ın en yüksek güvenle yaptığı yanlış tahminler.")

    # PlantDoc
    doc.add_heading("Laboratuvar dışı test: gerçek tarla görüntüleri (PlantDoc)", 2)
    names = ["Referans (çoğunluk)", "Basit CNN", "EfficientNet-B0"]
    table(doc, ["", "Tam sınıf doğruluğu", "Bitki türü doğruluğu", "Sağlıklı / hastalıklı doğruluğu"],
          [[("Referans: hep çoğunluk sınıfı" if n.startswith("Referans") else n),
            pct(pdoc[n]["Tam sınıf doğruluğu"]), pct(pdoc[n]["Bitki türü doğruluğu"]),
            pct(pdoc[n]["Sağlıklı/hastalıklı doğruluğu"])] for n in names],
          [5.0, 3.6, 3.6, 4.6], font=8.5, highlight_row=2)
    e = pdoc["EfficientNet-B0"]
    para(doc, f"Asıl sınama bu testtir. PlantVillage testinde {pct(eff['Accuracy'])} doğruluk veren EfficientNet, internetten "
              f"toplanmış gerçek ortam görüntülerinde tam sınıfı yalnızca {pct(e['Tam sınıf doğruluğu'])} oranında doğru "
              f"bulmaktadır. Sonuç rastgele tahminin ({pct(pdoc['Referans (çoğunluk)']['Tam sınıf doğruluğu'])}) belirgin "
              f"üzerindedir ve sağlıklı/hastalıklı ayrımında {pct(e['Sağlıklı/hastalıklı doğruluğu'])} doğruluk korunmaktadır, "
              f"ancak sistem bu hâliyle tarlada kullanılamaz. Nedeni “alan kayması”dır (domain shift): eğitim görüntüleri "
              f"düz arka planlı, tek yapraklı ve standart ışıklıdır; tarla görüntülerinde ise toprak, gökyüzü, birden çok "
              f"yaprak, gölge, filigran ve farklı kamera açıları vardır (Şekil 7). Ortalama güvenin "
              f"{pct(e['Ortalama güven'], 0)}’e düşmesi, modelin bu belirsizliği kısmen fark ettiğini gösterir. Transfer "
              f"learning burada da basit CNN’den daha dayanıklıdır ({pct(pdoc['Basit CNN']['Tam sınıf doğruluğu'])} → "
              f"{pct(e['Tam sınıf doğruluğu'])}).", align="j")
    figure(doc, "12_plantdoc_ornekler.png", 17, "Şekil 7. PlantDoc tarla görüntülerinde EfficientNet-B0 tahminleri "
                                               "(G: gerçek, T: tahmin; yeşil doğru, kırmızı yanlış).")

    # ---- 9. Sonuç
    doc.add_heading("8. Sonuç ve Geliştirme Önerileri", 1)
    para(doc, f"Bu çalışmada 38 sınıflı bitki hastalığı sınıflandırması için sıfırdan eğitilen bir CNN ile ImageNet "
              f"ön-eğitimli EfficientNet-B0 karşılaştırılmıştır. Transfer learning daha yüksek başarı (macro-F1 "
              f"{num(eff['F1 (macro)'])}, {thousands(n_test)} test görüntüsünde {int(eff['Hatalı tahmin'])} hata), daha kısa "
              f"eğitim ve daha hızlı çıkarım sağlamıştır. Sızıntısız (yaprak bazlı) değerlendirme ve laboratuvar dışı test "
              f"ise modelin kontrollü koşullarda neredeyse kusursuz olduğunu, ancak bu başarının tarla fotoğraflarına "
              f"doğrudan taşınmadığını göstermiştir. Modelin "
              f"güçlü yönü, iyi çekilmiş tek yaprak fotoğraflarında hızlı ve güvenilir ön teşhis koyabilmesidir; zayıf "
              f"yönleri görsel olarak benzer hastalıkları karıştırması, renk ve arka plan gibi kısa yollara dayanabilmesi "
              f"ve karmaşık arka planlara dayanıksız olmasıdır.", align="j")
    para(doc, "Geliştirme önerileri:", after=1)
    bullets(doc, [
        ("Gerçek ortam verisi: ", "PlantDoc’un eğitim kümesi veya sahada çekilmiş fotoğraflarla ince ayar yapmak; alan "
         "kaymasını azaltmanın en etkili yoludur."),
        ("Arka plan bağımsızlığı: ", "PlantVillage’ın arka planı silinmiş (segmented) sürümünü kullanıp yaprakları rastgele "
         "doğal arka planlara yapıştırarak eğitmek; böylece arka plan kısa yolu ortadan kalkar."),
        ("İki aşamalı sistem: ", "Önce bir nesne tespit modeliyle (ör. YOLO) yaprağı bulup kırpmak, sonra sınıflandırmak; "
         "ayrıca önce bitki türünü, sonra hastalığı tahmin eden hiyerarşik bir yapı."),
        ("Güvene dayalı karar: ", "Güveni düşük tahminlerde kullanıcıya yeni fotoğraf çekmesini veya uzmana danışmasını "
         "önermek; daha güvenilir olasılıklar için kalibrasyon (temperature scaling)."),
        ("Veri temizliği ve daha güçlü artırma: ", "Boş/yanlış etiketli görüntülerin ayıklanması; bulanıklık, gölge ve "
         "perspektif gibi artırmaların eklenmesi."),
    ])

    # ---- Kaynaklar
    doc.add_heading("Kaynaklar", 1)
    refs = [
        "Hughes, D. P., & Salathé, M. (2015). An open access repository of images on plant health to enable the "
        "development of mobile disease diagnostics. arXiv:1511.08060.",
        "Mohanty, S. P., Hughes, D. P., & Salathé, M. (2016). Using deep learning for image-based plant disease "
        "detection. Frontiers in Plant Science, 7, 1419. Veri: huggingface.co/datasets/mohanty/PlantVillage (CC BY-SA 3.0).",
        "Singh, D., Jain, N., Jain, P., Kayal, P., Kumawat, S., & Batra, N. (2020). PlantDoc: A dataset for visual plant "
        "disease detection. CODS-COMAD 2020. Veri: github.com/pratikkayal/PlantDoc-Dataset (CC BY 4.0).",
        "Tan, M., & Le, Q. (2019). EfficientNet: Rethinking model scaling for convolutional neural networks. ICML 2019.",
        "Selvaraju, R. R. vd. (2017). Grad-CAM: Visual explanations from deep networks via gradient-based localization. ICCV 2017.",
    ]
    for i, r in enumerate(refs, 1):
        para(doc, f"[{i}] {r}", size=9, after=1)


def main():
    doc, d = build()
    build_results(doc, d)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print("kaydedildi:", OUT)


if __name__ == "__main__":
    main()
