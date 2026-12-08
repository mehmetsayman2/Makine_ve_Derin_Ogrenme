# Yaprak Görüntülerinden Bitki Hastalığı Tespiti (CNN + Transfer Learning)

*Makine ve Derin Öğrenme Uygulamaları – Proje*

PlantVillage veri setindeki 54.305 yaprak görüntüsünü **38 sınıfa** (14 bitki türü × sağlıklı/hastalık) ayıran iki derin öğrenme modeli geliştirilmiş ve karşılaştırılmıştır:

| Model | Açıklama |
|---|---|
| **Basit CNN** (baseline) | Sıfırdan eğitilen 4 bloklu konvolüsyonel ağ (1,18 M parametre) |
| **EfficientNet-B0** | ImageNet ön-eğitimli ağın ince ayarı / transfer learning (4,06 M parametre) |

📄 **Proje raporu:** [`reports/Bitki_Hastaligi_Tespiti_Proje_Raporu.docx`](reports/Bitki_Hastaligi_Tespiti_Proje_Raporu.docx)

## Sonuçlar

**PlantVillage test kümesi** (10.466 görüntü, yaprak bazlı sızıntısız bölme):

| Model | Accuracy | Precision (macro) | Recall (macro) | F1 (macro) | Hatalı tahmin | Eğitim | Çıkarım |
|---|---|---|---|---|---|---|---|
| Basit CNN | 99,17 % | 0,989 | 0,988 | 0,988 | 87 | 27 dk / 15 epoch | 1.330 görüntü/sn |
| **EfficientNet-B0** | **99,70 %** | **0,996** | **0,994** | **0,995** | **31** | 18 dk / 8 epoch | 2.090 görüntü/sn |

**Gerçek tarla görüntüleri** (PlantDoc, 236 görüntü, eğitimde hiç kullanılmadı):

| | Tam sınıf | Bitki türü | Sağlıklı / hastalıklı |
|---|---|---|---|
| Referans (hep çoğunluk sınıfı) | 5,1 % | 29,2 % | 61,9 % |
| Basit CNN | 15,3 % | 30,9 % | 78,0 % |
| **EfficientNet-B0** | **22,5 %** | **47,9 %** | **83,9 %** |

**Öne çıkan bulgular**
- Transfer learning hatayı yaklaşık üçte bire indirdi, daha az epoch'ta eğitildi ve daha hızlı çalışıyor.
- Hataların çoğu görsel olarak gerçekten benzer sınıflarda: mısır gri yaprak lekesi ↔ kuzey yaprak yanıklığı, patates ↔ domates geç yanıklığı. Bir kısmı ise renk kısa yolundan (sararmış biber yaprağı → portakal yeşillenme hastalığı) ve veri setindeki kalite sorunlarından (boş fotoğraf) kaynaklanıyor.
- Laboratuvarda %99,7 doğruluk veren model, gerçek tarla fotoğraflarında %22,5'e düşüyor (alan kayması). Grad-CAM, modelin bazı sınıflarda arka plana baktığını gösteriyor.

| Eğitim eğrileri | Confusion matrix |
|---|---|
| ![](figures/06_egitim_egrileri.png) | ![](figures/07_confusion_matrix_efficientnet.png) |

![Grad-CAM](figures/11_gradcam.png)

## Veri

- **PlantVillage** (Hughes & Salathé, 2015; Mohanty vd., 2016), lisans **CC BY-SA 3.0**
  Kaynak: <https://huggingface.co/datasets/mohanty/PlantVillage> · <https://github.com/spMohanty/PlantVillage-Dataset>
- **PlantDoc** test kümesi (Singh vd., 2020), lisans **CC BY 4.0**: yalnızca gerçek tarla görüntülerinde dayanıklılık testi için kullanıldı.
  Kaynak: <https://github.com/pratikkayal/PlantDoc-Dataset>

**Veri sızıntısına karşı önlem:** PlantVillage'da aynı fiziksel yaprağın birden çok fotoğrafı var (görüntülerin %78'i). Bölme bu yüzden yaprak kimliğine (`leaf_id`) göre yapıldı: resmi test bölmesi kullanıldı, validation kümesi train'den yaprak grupları seçilerek ayrıldı. Resmi bölmede iki kümeye birden düşen 227 yaprağın test görüntüleri (243 adet) train'e taşındı. Son durumda hiçbir yaprak birden fazla kümede yok.

| Küme | Görüntü |
|---|---|
| Train | 38.218 |
| Validation | 5.621 |
| Test | 10.466 |

## Proje yapısı

```
src/
  config.py          yollar ve sabitler
  prepare.py         metadata + yaprak bazlı train/val/test bölmesi
  eda.py             veri keşfi grafikleri
  data.py            Dataset, ön işleme ve veri artırma
  models.py          Basit CNN ve EfficientNet-B0
  train.py           eğitim (AdamW, warmup + cosine LR, label smoothing, bf16, erken durdurma)
  evaluate.py        test metrikleri, confusion matrix, karşılaştırma
  error_analysis.py  hata analizi, Grad-CAM, PlantDoc dayanıklılık testi
  demo.py            tarayıcıda deneme arayüzü (demo/index.html)
  build_report.py    Word raporunu üretir
artifacts/           metadata, eğitim geçmişleri, metrik tabloları (CSV/JSON)
figures/             rapordaki tüm grafikler
reports/             proje raporu (.docx)
```

## Çalıştırma

```bash
pip install -r requirements.txt   # PyTorch CUDA için: https://pytorch.org/get-started/locally/

# 1) Veriyi indir (≈2,2 GB) ve yalnızca renkli görüntüleri aç
#    data/ altına: data.zip içindeki raw/color/, splits/color_*.txt, leaf_grouping/leaf-map.json
export PLANT_DATA_DIR=/veri/klasoru      # varsayılan: ./data

python -m src.prepare
python -m src.eda
python -m src.train --model simple_cnn      --epochs 15 --lr 1e-3
python -m src.train --model efficientnet_b0 --epochs 8  --lr 5e-4
python -m src.evaluate
python -m src.error_analysis              # PlantDoc test klasörü için PLANTDOC_DIR
```

### Tarayıcıda deneme (demo)

```bash
python -m src.demo        # → http://localhost:7860
```

Fotoğraf yükleyin veya hazır örneklerden (laboratuvar / tarla) birini seçin. Sayfa ilk 5 tahmini, Grad-CAM ısı haritasını ve güven %70'in altındaysa "emin değilim" uyarısını gösterir. Basit CNN ile EfficientNet arasında geçiş yapılabilir.

Donanım: NVIDIA RTX 4060 Laptop (8 GB), PyTorch 2.11 + CUDA 12.8, Python 3.14.
