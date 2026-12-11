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

REPO_URL = "https://github.com/mehmetsayman2/Makine_ve_Derin_Ogrenme"
AUTHOR = "Mehmet Sayman"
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
            # tabloyu tek parça tut: satır bölünmesin, son satır hariç hepsi sonrakine bağlı
            p.paragraph_format.keep_with_next = i < len(rows)
        tr_pr = t.rows[i]._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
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
    a = para(doc, AUTHOR, size=11.5, align="c", after=2)
    a.runs[0].bold = True
    para(doc, "Makine ve Derin Öğrenme Uygulamaları – Proje Raporu  ·  Proje türü: Derin öğrenme – görüntü sınıflandırma",
         size=9.5, align="c", italic=True, after=2)
    p = para(doc, "Kod ve tüm çıktılar: ", size=9.5, align="c", after=8)
    # tıklanabilir köprü (Word ve PDF'te çalışır)
    rid = p.part.relate_to(REPO_URL, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                           is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rid)
    r = p.add_run(REPO_URL)
    r.font.size, r.font.color.rgb, r.underline = Pt(9.5), RGBColor(0x05, 0x63, 0xC1), True
    link.append(r._r)
    p._p.append(link)

    # ---- 2. Problem
    doc.add_heading("1. Problem Tanımı", 1)
    para(doc, "Bitki hastalıkları her yıl ciddi ürün kaybına yol açıyor. Hastalık erken fark edilirse hem ilaçlama "
              "masrafı hem de verim kaybı azalıyor, fakat teşhis genellikle uzman gözüne bağlı ve her üreticinin yanında "
              "bir ziraat mühendisi bulunmuyor. Bu projede tek bir yaprağın renkli fotoğrafından, yaprağın hangi bitkiye "
              "ait olduğunu ve hastalıklı olup olmadığını tahmin eden bir model geliştirdim. Model 38 sınıftan birini "
              "seçiyor, örneğin “Domates – Erken yanıklık” ya da “Elma – Sağlıklı”. Hedefim, telefonla çekilen bir "
              "fotoğrafa ön teşhis koyabilecek bir sınıflandırıcı elde etmek ve bunun gerçek tarla koşullarında ne kadar "
              "güvenilir olduğunu ölçmekti.", align="j")

    # ---- 3. Veri seti
    doc.add_heading("2. Veri Seti", 1)
    para(doc, f"Ana veri seti olarak PlantVillage’ı kullandım (Hughes & Salathé, 2015; Mohanty vd., 2016; lisansı "
              f"CC BY-SA 3.0). Veri setinde {eda['n_crops']} bitki türüne ait {thousands(eda['n_images'])} adet 256×256 "
              f"renkli yaprak fotoğrafı ve {eda['n_classes']} sınıf var. Fotoğrafların hepsi kontrollü bir ortamda, düz "
              f"bir zeminin önünde ve tek yaprak olarak çekilmiş. Hedef değişken, “bitki___hastalık” biçimindeki sınıf "
              f"etiketi. Sınıflar arasında ciddi bir dengesizlik bulunuyor. En kalabalık sınıf olan "
              f"{short_name(eda['largest_class'][0])} {thousands(eda['largest_class'][1])} görüntüye sahipken en küçük "
              f"sınıfta ({short_name(eda['smallest_class'][0])}) sadece {eda['smallest_class'][1]} görüntü var, yani "
              f"aradaki fark yaklaşık {eda['imbalance_ratio']:.0f} kat. Görüntülerin {pct(eda['healthy_frac'], 0)}’i "
              f"sağlıklı yapraklardan oluşuyor, domates ise tek başına verinin {pct(eda['tomato_share'], 0)}’ünü kaplıyor. "
              f"Modelin laboratuvar dışında nasıl davrandığını görmek için ikinci bir veri seti olarak PlantDoc’un test "
              f"kümesini de kullandım (Singh vd., 2020; CC BY 4.0). Bu küme internetten toplanmış {pdoc['n_images']} "
              f"gerçek ortam fotoğrafından oluşuyor ve {pdoc['n_classes']} sınıfının hepsi PlantVillage’daki bir sınıfa "
              f"karşılık geliyor. Bu görüntüleri eğitimde hiç kullanmadım. Bağlantılar Kaynaklar bölümünde.", align="j")

    # ---- 4. Veri analizi ve ön işleme
    doc.add_heading("3. Veri Analizi ve Ön İşleme", 1)
    figures_side(doc, [("01_sinif_dagilimi.png", 8.4), ("03_ornek_goruntuler.png", 8.6)],
                 "Şekil 1. Sol: 38 sınıfın görüntü sayıları (yeşil: sağlıklı, kırmızı: hastalıklı). "
                 "Sağ: örnek görüntüler; üst satırda birbirine görsel olarak çok benzeyen domates hastalıkları.")
    intro = para(doc, "Veri analizinde öne çıkan dört bulgu ve bunların modelleme kararlarına etkisi şöyle:", align="j", after=2)
    intro.paragraph_format.keep_with_next = True
    para(doc, f"Sınıflar arasında {eda['imbalance_ratio']:.0f} kata varan fark olduğu için accuracy tek başına yanıltıcı "
              f"olabilirdi. Bu yüzden ana metrik olarak her sınıfa eşit ağırlık veren macro-F1’i seçtim; patates–sağlıklı, "
              f"elma–sedir pası gibi küçük sınıfların sonuçlarını ayrıca inceledim.",
         bold_prefix="Sınıf dengesizliği (Şekil 1). ", align="j", after=2)
    para(doc, "Domateste erken yanıklık, hedef leke ve septoria lekesi yaprakta benzer koyu kahverengi halkalar bırakıyor. "
              "Bu nedenle modelin en çok bu sınıflarda zorlanmasını bekledim.",
         bold_prefix="Görsel olarak benzer sınıflar. ", align="j", after=2)
    para(doc, f"Sağlıklı yaprakların pikselleri yeşil tonda (≈100°) yoğunlaşırken hastalıklı yapraklarda sarı-kahverengiye "
              f"doğru belirgin bir kayma var. 15°–70° aralığına düşen piksel oranı sağlıklı yapraklarda "
              f"{pct(eda['yellow_brown_hue_frac']['Sağlıklı'])}, hastalıklılarda "
              f"{pct(eda['yellow_brown_hue_frac']['Hastalıklı'])}. Renk ayırt edici bir bilgi olduğu için görüntüleri gri "
              f"tonlamaya çevirmedim ve renk değiştiren veri artırmayı hafif tuttum.",
         bold_prefix="Renk tonu (Şekil 2, sağ). ", align="j", after=2)
    para(doc, f"{thousands(eda['n_images'])} görüntü yalnızca {thousands(eda['n_leaves'])} farklı yaprağa ait ve "
              f"görüntülerin {pct(eda['frac_images_multi_photo_leaf'], 0)}’i birden çok kez fotoğraflanmış yapraklardan "
              f"geliyor. Veri rastgele bölünseydi aynı yaprak hem eğitimde hem testte yer alır ve başarı olduğundan "
              f"yüksek ölçülürdü (veri sızıntısı). Bu bulgu, veriyi yaprak bazında bölme kararının temel gerekçesidir.",
         bold_prefix="Aynı yaprağın birden çok fotoğrafı (Şekil 2, sol). ", align="j")
    figures_side(doc, [("04_yaprak_gruplama.png", 7.2), ("05_renk_tonu.png", 8.2)],
                 "Şekil 2. Sol: fiziksel yaprak başına fotoğraf sayısı. Sağ: yaprak piksellerinin renk tonu dağılımı.")
    para(doc, "Ön işleme adımları:", bold_prefix=None, after=1)
    bullets(doc, [
        ("Veri bölme: ", f"Veri setinin yaprak kimliğine göre hazırlanmış resmi test bölmesini kullandım. Validation "
         f"kümesini de eğitim verisinden, her sınıftaki yaprakların %12,5’ini ayırarak oluşturdum. Kontrol ederken resmi "
         f"bölmede bile {prep['leaves_split_across_official']} yaprağın iki kümeye birden düştüğünü fark ettim ve bu "
         f"yaprakların {prep['test_images_moved_to_train']} test görüntüsünü eğitime taşıdım. Sonuçta "
         f"{thousands(prep['split_sizes']['train'])} eğitim, {thousands(prep['split_sizes']['val'])} validation ve "
         f"{thousands(n_test)} test görüntüsü elde ettim (yaklaşık %70/10/20). Artık hiçbir yaprak iki kümede birden yok."),
        ("Eksik veya bozuk veri: ", "Bütün dosyalar sorunsuz açılıyor, etiketi eksik görüntü yok ve hepsi 256×256 boyutunda."),
        ("Boyutlandırma ve normalizasyon: ", "Görüntüleri 224×224’e küçülttüm, piksel değerlerini 0–1 aralığına çektim ve "
         "ön-eğitimli ağ bunu beklediği için ImageNet’in ortalama ve standart sapmasıyla standartlaştırdım."),
        ("Veri artırma: ", "Sadece eğitim verisinde rastgele kırpma, yatay ve dikey çevirme, 20 dereceye kadar döndürme ve "
         "hafif parlaklık-kontrast değişimi uyguladım. Böylece modelin yaprağın kadrajdaki yerini değil, lekelerin "
         "kendisini öğrenmesini istedim."),
    ])

    # ---- 5. Model
    doc.add_heading("4. Model / Yöntem", 1)
    para(doc, "Problem bir görüntü sınıflandırma problemi olduğu için konvolüsyonel sinir ağlarıyla (CNN) çalıştım. "
              "Konvolüsyon katmanları kenar, doku ve leke gibi yerel desenleri yakalıyor, pooling katmanları ise boyutu "
              "küçülterek bu desenlerin görüntünün neresinde olduğundan bağımsız hale gelmesini sağlıyor. Biri sıfırdan "
              "eğitilen, diğeri hazır ağırlıklarla başlayan iki modeli karşılaştırdım:", align="j")
    table(doc, ["", "Basit CNN (baseline)", "EfficientNet-B0 (transfer learning)"],
          [["Başlangıç", "Rastgele ağırlıklar", "ImageNet (1,28 M görüntü) ön-eğitimli"],
           ["Mimari", "4 blok × [Conv3×3–BN–ReLU ×2 → MaxPool2×2]\n(32-64-128-256 filtre) → GAP → Dropout(0,3) → Dense(38)",
            "MBConv blokları (depthwise conv + squeeze-excitation), SiLU aktivasyon → GAP → Dropout(0,3) → Dense(38)"],
           ["Parametre", f"{cnn['Parametre (M)']:.2f} M".replace(".", ","), f"{eff['Parametre (M)']:.2f} M".replace(".", ",")],
           ["Çıkış", "38 nöron + softmax", "38 nöron + softmax"],
           ["Neden?", "Hazır bilgi olmadan ne kadar başarılabileceğini görmek için referans", "ImageNet’ten gelen genel görsel bilgi; telefonda çalışacak kadar hafif"]],
          [2.4, 7.0, 7.6], font=8.5, bold_first_col=True)
    para(doc, "Loss fonksiyonu olarak çok sınıflı problemlerde standart olan cross-entropy’yi kullandım ve modelin "
              "gereğinden emin tahminler yapmasını engellemek için 0,1 değerinde label smoothing ekledim. Optimizer olarak "
              "AdamW’yi seçtim, çünkü weight decay’i gradyan güncellemesinden ayrı uyguluyor ve ince ayarda daha kararlı "
              "çalışıyor. Aşırı öğrenmeye karşı batch normalization ve dropout katmanlarından yararlandım.", align="j")

    # ---- 6. Eğitim
    doc.add_heading("5. Eğitim Süreci", 1)
    hc, he = hist["simple_cnn"]["meta"], hist["efficientnet_b0"]["meta"]
    table(doc, ["Hiperparametre", "Basit CNN", "EfficientNet-B0"],
          [["Epoch (en iyi epoch)", f"{hc['epochs_run']} ({hc['best_epoch']})", f"{he['epochs_run']} ({he['best_epoch']})"],
           ["Batch size", hc["batch"], he["batch"]],
           ["Başlangıç öğrenme oranı", "1e‑3", "5e‑4 (ön-eğitimli ağırlıkları korumak için)"],
           ["Eğitim süresi (RTX 4060)", f"{hc['train_minutes']:.0f} dk", f"{he['train_minutes']:.0f} dk"]],
          [5.0, 5.0, 7.0], font=8.5, bold_first_col=True)
    para(doc, "İki modelde de öğrenme oranını 1 epoch’luk lineer ısınmanın (warmup) ardından cosine eğrisiyle düşürdüm; "
              "weight decay 1e‑4 olarak kaldı. Her epoch sonunda validation kümesinde macro-F1’i hesapladım ve en iyi "
              "sonucu veren ağırlıkları sakladım. 4 epoch üst üste gelişme olmazsa eğitimi durduracak şekilde erken "
              "durdurma ekledim. Test kümesine yalnızca en sonda bir kez baktım. Eğitimi hızlandırmak için GPU’da "
              "bfloat16 karışık hassasiyet kullandım.", align="j")
    figure(doc, "06_egitim_egrileri.png", 17, "Şekil 3. Eğitim ve validation loss/accuracy eğrileri ile validation macro-F1 "
                                              "(kesikli: train, düz: validation).")
    return doc, dict(cnn=cnn, eff=eff, pairs=pairs, pairs_cnn=pairs_cnn, rep=rep, err=err, pdoc=pdoc, n_test=n_test,
                     hist=hist, eda=eda)


def build_results(doc, d):
    cnn, eff, pairs, rep, err, pdoc, n_test = d["cnn"], d["eff"], d["pairs"], d["rep"], d["err"], d["pdoc"], d["n_test"]
    conf = err["confidence"]

    # ---- 7. Değerlendirme
    doc.add_heading("6. Değerlendirme Sonuçları", 1)
    para(doc, f"İki modeli de eğitimde ve model seçiminde hiç kullanmadığım {thousands(n_test)} görüntülük test kümesinde "
              "değerlendirdim. Precision, recall ve F1 değerlerini her sınıf için ayrı hesaplayıp ortalamalarını aldım "
              "(macro). Bu sayede küçük sınıflar da büyük sınıflar kadar hesaba katılıyor.", align="j")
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
    para(doc, f"Transfer learning ile eğittiğim model bütün metriklerde öne geçti. Test kümesindeki hata sayısı "
              f"{int(cnn['Hatalı tahmin'])}’den {int(eff['Hatalı tahmin'])}’e, yani yaklaşık üçte bire indi ve macro-F1 "
              f"{num(cnn['F1 (macro)'])}’ten {num(eff['F1 (macro)'])}’e yükseldi. Eğitim eğrilerinde fark daha da net "
              f"görülüyor (Şekil 3). EfficientNet daha ilk epoch’ta %98 validation doğruluğuna ulaştı, basit CNN ise bu "
              f"seviyeye ancak 9. epoch’ta gelebildi. Eğitim ve validation eğrileri birbirine çok yakın seyrettiği için "
              f"iki modelde de belirgin bir aşırı öğrenme görmedim. Dikkat çekici bir sonuç da EfficientNet’in 3,4 kat "
              f"fazla parametresine rağmen daha hızlı çalışması. Bunun sebebi, basit CNN’in ilk katmanlarında tam "
              f"çözünürlükte konvolüsyon yapması. Sınıf bazında bakınca EfficientNet {n_perfect} sınıfta hiç hata "
              f"yapmadı. En düşük F1 skorları {weakest} sınıflarında çıktı. Basit CNN’in en çok zorlandığı sınıf da "
              f"{short_name(fc.idxmin())} oldu ({num(fc.min())}).", align="j")
    figure(doc, "07_confusion_matrix_efficientnet.png", 13.5,
           "Şekil 4. EfficientNet-B0 normalize confusion matrix (satır: gerçek sınıf). Kırmızı kutular ≥%1 karışmayı "
           "ve yüzdesini gösterir; köşegen dışındaki hücrelerin neredeyse tamamı sıfırdır.")

    # ---- 8. Hata analizi
    doc.add_heading("7. Hata Analizi", 1)
    top = pairs.head(5)
    table(doc, ["Gerçek sınıf", "Tahmin edilen", "Adet", "Gerçek sınıfın oranı"],
          [[r.gercek, r.tahmin, int(r.adet), pct(r.gercek_sinif_orani)] for r in top.itertuples()],
          [5.6, 5.6, 1.4, 3.4], font=8.5)
    para(doc, f"EfficientNet’in hatalarını tek tek incelediğimde çoğunun birkaç sınıf çiftinde toplandığını gördüm. En "
              f"büyük grup mısırdaki gri yaprak lekesi ile kuzey yaprak yanıklığı: {int(eff['Hatalı tahmin'])} hatanın "
              f"{int(top.adet.iloc[0] + top.adet.iloc[1])}’u bu ikisi arasında. İki hastalık da mısır yaprağında uzun, açık "
              f"kahverengi çizgiler bırakıyor ve erken evrede bir uzmanın bile laboratuvar testi yapmadan ayırması zor. "
              f"Gri yaprak lekesinin test kümesinde yalnızca 88 örneği olması da işi zorlaştırıyor.", align="j")
    para(doc, "Dikkat çeken ikinci hata, biberdeki bakteriyel lekenin portakal yeşillenme hastalığı olarak tahmin edilmesi. "
              "Şekil 6’ya bakınca bu biber yapraklarının tamamen sararmış olduğu görülüyor. Portakal sınıfındaki yaprakların "
              "da en belirgin özelliği sarı renk olduğundan, model burada yaprağın şekline değil rengine bakarak karar "
              "vermiş gibi görünüyor. Patates ile domatesin geç yanıklığını karıştırması ise daha anlaşılır bir hata, "
              "çünkü iki bitkide de bu hastalığa aynı patojen (Phytophthora infestans) neden oluyor ve lekeler neredeyse "
              "aynı. Model hastalığı doğru bulup bitkiyi karıştırıyor.", align="j")
    para(doc, "Hataların bir kısmının modelden değil veriden kaynaklandığını da fark ettim. Modelin en emin olduğu "
              "hatalardan biri “Soya – sağlıklı” olarak etiketlenmiş ama içinde yaprak bile olmayan boş bir zemin "
              "fotoğrafı. Bazı “Yaban mersini – sağlıklı” görüntüleri de diğerlerinden farklı olarak siyah zemin üzerinde "
              "çekilmiş. Basit CNN bunlara ek olarak domates hastalıklarını, özellikle hedef leke ile örümcek akarını, "
              "kendi aralarında daha sık karıştırdı.", align="j")
    figure(doc, "11_gradcam.png", 15.5, "Şekil 5. Grad-CAM ısı haritaları (2. satır: basit CNN, 3. satır: EfficientNet-B0). "
                                        "Yeşil: doğru, kırmızı: yanlış tahmin.")
    para(doc, "Modellerin karar verirken yaprağın neresine baktığını görmek için Grad-CAM kullandım (Şekil 5). Basit CNN "
              "çoğu örnekte doğrudan lekelere odaklanıyor. EfficientNet’in haritası ise son katmanın çözünürlüğü 7×7 "
              "olduğu için daha kaba ve yaprağın geneline yayılıyor. Mısır pası örneği ayrıca dikkat çekici, çünkü burada "
              "iki model de daha çok siyah zemine bakıyor. PlantVillage’da bazı sınıfların zemini diğerlerinden farklı "
              "olduğu için modellerin bir ölçüde zemini ezberlemiş olması muhtemel.", align="j")
    t7 = conf["efficientnet_b0"]["thr_0.7"]
    c7 = conf["simple_cnn"]["thr_0.7"]
    para(doc, f"Son olarak modelin kendinden ne kadar emin olduğuna baktım. EfficientNet doğru tahminlerinde ortalama "
              f"{pct(conf['efficientnet_b0']['mean_conf_correct'], 0)}, yanlış tahminlerinde ise "
              f"{pct(conf['efficientnet_b0']['mean_conf_wrong'], 0)} güven veriyor. Güveni 0,70’in altında kalan tahminleri "
              f"bir uzmana yönlendirdiğimizi düşünürsek görüntülerin {pct(t7['coverage'])}’i yine otomatik sınıflanıyor, "
              f"bu kısımdaki doğruluk {pct(t7['acc_above'], 2)}’ye çıkıyor ve hataların {pct(t7['errors_caught'], 0)}’i "
              f"yakalanıyor. Basit CNN’de bu oran {pct(c7['errors_caught'], 0)}. Label smoothing kullandığım için en yüksek "
              f"güven değeri %92 civarında kalıyor.", align="j")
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
    para(doc, f"Modelin gerçek kullanıma ne kadar hazır olduğunu asıl bu test gösteriyor. PlantVillage testinde {pct(eff['Accuracy'])} doğruluğa ulaşan "
              f"EfficientNet, internetten toplanmış gerçek ortam fotoğraflarında tam sınıfı ancak "
              f"{pct(e['Tam sınıf doğruluğu'])} oranında doğru buldu. Bu sonuç her seferinde en kalabalık sınıfı söylemekten "
              f"({pct(pdoc['Referans (çoğunluk)']['Tam sınıf doğruluğu'])}) çok daha iyi ve model sağlıklı ile hastalıklı "
              f"yaprağı hâlâ {pct(e['Sağlıklı/hastalıklı doğruluğu'])} doğrulukla ayırabiliyor. Yine de bu hâliyle tarlada "
              f"kullanılabilecek bir sistem değil. Bunun nedeni literatürde domain shift (alan kayması) olarak geçen durum. "
              f"Eğitim fotoğraflarının hepsi düz zeminli, tek yapraklı ve benzer ışıkta çekilmişken tarla fotoğraflarında "
              f"toprak, gökyüzü, birden fazla yaprak, gölge, filigran ve çok farklı açılar var (Şekil 7). Ortalama güvenin "
              f"{pct(e['Ortalama güven'], 0)}’e düşmesi, modelin bu belirsizliği bir ölçüde sezdiğini gösteriyor. Transfer "
              f"learning burada da daha dayanıklı çıktı: basit CNN’de tam sınıf doğruluğu "
              f"{pct(pdoc['Basit CNN']['Tam sınıf doğruluğu'])}’te kaldı.", align="j")
    figure(doc, "12_plantdoc_ornekler.png", 17, "Şekil 7. PlantDoc tarla görüntülerinde EfficientNet-B0 tahminleri "
                                               "(G: gerçek, T: tahmin; yeşil doğru, kırmızı yanlış).")

    # ---- 9. Sonuç
    doc.add_heading("8. Sonuç ve Geliştirme Önerileri", 1)
    para(doc, f"Bu projede 38 sınıflı bitki hastalığı sınıflandırması için sıfırdan eğittiğim bir CNN’i ImageNet "
              f"ağırlıklarıyla başlayan EfficientNet-B0 ile karşılaştırdım. Transfer learning hem daha başarılı oldu "
              f"({thousands(n_test)} test görüntüsünde {int(eff['Hatalı tahmin'])} hata, macro-F1 {num(eff['F1 (macro)'])}) "
              f"hem de daha kısa sürede eğitilip daha hızlı çalıştı. Veriyi yaprak bazında bölmek ve modeli bir de tarla "
              f"fotoğraflarıyla denemek ise sonuçlara daha gerçekçi bakmamı sağladı. Model kontrollü koşullarda neredeyse "
              f"hatasız çalışıyor ama bu başarı gerçek tarla fotoğraflarına aynen taşınmıyor. Güçlü yanı, düzgün çekilmiş "
              f"tek yaprak fotoğraflarında hızlı ve güvenilir bir ön teşhis koyabilmesi. Zayıf yanları ise birbirine "
              f"benzeyen hastalıkları karıştırması, zaman zaman renk ve zemin gibi ipuçlarına fazla güvenmesi ve "
              f"karmaşık arka planlarda zorlanması.", align="j")
    para(doc, "Projeyi geliştirmek için yapılabilecekler:", after=1)
    bullets(doc, [
        ("Gerçek ortam verisi: ", "Modeli PlantDoc’un eğitim kümesi veya sahada çekilmiş fotoğraflarla ince ayardan "
         "geçirmek. Alan kaymasını azaltmanın en doğrudan yolu bu."),
        ("Zeminden bağımsız eğitim: ", "PlantVillage’ın zemini silinmiş sürümünü kullanıp yaprakları rastgele doğal "
         "arka planların üzerine yerleştirerek eğitmek. Böylece model zemini ezberleyemez."),
        ("İki aşamalı sistem: ", "Önce YOLO gibi bir nesne tespit modeliyle yaprağı bulup kırpmak, sonra sınıflandırmak. "
         "Önce bitki türünü, sonra hastalığı tahmin eden hiyerarşik bir yapı da denenebilir."),
        ("Güvene göre karar: ", "Model emin olmadığında kullanıcıdan yeni bir fotoğraf istemek ya da uzmana danışmasını "
         "önermek. Olasılıkları daha güvenilir hale getirmek için temperature scaling ile kalibrasyon yapılabilir."),
        ("Veri temizliği ve daha güçlü artırma: ", "Boş veya yanlış etiketli görüntüleri ayıklamak, bulanıklık, gölge "
         "ve perspektif gibi artırmalar eklemek."),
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
