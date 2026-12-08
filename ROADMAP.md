# Proje Yol Haritası — Makine ve Derin Öğrenme Uygulamaları

Kaynak: `Makine ve Derin Öğrenme Uygulamaları Proje Yönergesi.2026.pdf`

## Teslim gereksinimleri (yönergeden)
- **Teslim:** 3–5 sayfalık proje raporu. Kod teslim edilmez; rapora **GitHub/Colab linki** konur.
- **Veri kaynağı/linki** raporda yazılmalı, lisans kontrol edilmeli.
- **Zorunlu adımlar (Bölüm 3):**
  1. Problem tanımı (girdi, hedef çıktı, gerçek dünya ihtiyacı — 3–5 cümle)
  2. Veri seti tanıtımı (kaynak, örnek sayısı, değişken/sınıflar, hedef, sınıf dengesizliği)
  3. Veri keşfi — **en az 3 anlamlı görselleştirme** + yorum
  4. Ön işleme (eksik/aykırı değer, encoding, scaling, resize, augmentation, veri bölme — gerekenler)
  5. Model seçimi/tasarımı (DL: mimari, katmanlar, aktivasyon, loss, optimizer + gerekçe)
  6. Eğitim (epoch, batch size, validation yaklaşımı, hiperparametre ayarı)
  7. Değerlendirme — sınıflandırmada accuracy, precision, recall, F1, **confusion matrix** (grafikli)
  8. Sonuç yorumu — güçlü/zayıf yönler, hata yaptığı durumlar, geliştirme önerileri
- **Rapor şablonu (Bölüm 9):** Başlık · Problem · Veri Seti · Veri Analizi ve Ön İşleme · Model/Yöntem · Eğitim · Değerlendirme · Hata Analizi · Sonuç ve Öneriler
- **Not:** Referans örnekler (Fashion-MNIST, Churn) birebir kopyalanmamalı.

## Değerlendirme ölçütleri → bizim karşılığımız
| Ölçüt | Nasıl karşılanacak |
|---|---|
| Problem ve veri tanımı | Net problem cümlesi + veri seti tablosu (kaynak, boyut, sınıflar, dengesizlik) |
| Veri analizi ve ön işleme | ≥3 görsel (sınıf dağılımı, örnek görüntüler, boyut/renk istatistikleri) + gerekçeli ön işleme |
| Model seçimi ve geliştirme | Baseline + ana model karşılaştırması, her seçimin gerekçesi |
| Model değerlendirme | Accuracy / macro-F1 / sınıf bazlı P-R-F1 tablosu + confusion matrix + eğitim eğrileri |
| Sonuç ve hata analizi | Yanlış tahmin örnekleri, en çok karışan sınıflar, Grad-CAM, geliştirme önerileri |
| Rapor kalitesi | Şablona birebir uyan, 3–5 sayfa, temiz figürler |

## Fazlar
- [x] **F0 – Kurulum:** proje klasör yapısı, sanal ortam, PyTorch (CUDA, RTX 4060), git + GitHub repo
- [x] **F1 – Konu ve veri:** konu kesinleştir, veriyi indir, lisansı not et
- [x] **F2 – Veri keşfi (EDA):** ≥3 görselleştirme + gözlemler (`figures/` altına kaydet)
- [x] **F3 – Ön işleme:** resize, normalize, augmentation, stratified train/val/test bölme (seed sabit)
- [x] **F4 – Modeller:** (a) sıfırdan basit CNN = baseline, (b) transfer learning ana model
- [x] **F5 – Eğitim:** epoch, batch, early stopping, LR scheduler; loss/accuracy eğrileri
- [x] **F6 – Değerlendirme:** test metrikleri, sınıf bazlı rapor, confusion matrix, model karşılaştırma tablosu
- [x] **F7 – Hata analizi:** yanlış tahmin galerisi, karışan sınıf çiftleri, Grad-CAM; (opsiyonel) gerçek saha görüntüleriyle dayanıklılık testi
- [x] **F8 – Rapor:** şablona göre 3–5 sayfa rapor (Word/PDF), GitHub linki, Bölüm 10 kontrol listesi
- [ ] **F9 – Son kontrol:** README, notebook temiz çalışıyor mu, linkler açık mı

## Proje klasör yapısı (planlanan)
```
data/            # ham veri (git'e girmez)
notebooks/       # ana notebook (GitHub'da görüntülenecek, çıktılarıyla)
src/             # yardımcı kodlar (dataset, model, train, eval)
figures/         # rapora girecek tüm grafikler
reports/         # rapor dosyası
README.md
requirements.txt
```

## Seçilen konu
**Yaprak görüntülerinden bitki hastalığı tespiti** — PlantVillage (38 sınıf), basit CNN vs EfficientNet-B0 transfer learning,
Grad-CAM ve PlantDoc tarla görüntüleriyle dayanıklılık testi.

- Test: EfficientNet-B0 %99,70 accuracy / 0,995 macro-F1 (31 hata), basit CNN %99,17 / 0,988 (87 hata)
- PlantDoc (tarla): EfficientNet %22,5 tam sınıf, %83,9 sağlıklı/hastalıklı

**Kalan:** GitHub repo oluşturup push etmek ve rapordaki `REPO_URL` yer tutucusunu gerçek linkle değiştirmek
(`src/build_report.py` → `python -m src.build_report`).
