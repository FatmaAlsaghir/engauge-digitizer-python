# Üye 3 · Eksen kalibrasyonu

Görseldeki piksel konumlarını grafiğin gerçek X ve Y değerlerine çevirir.

## Kullanım

1. Görseli açın, **Axis points** (2) aracıyla değerini bildiğiniz üç noktayı işaretleyin.
   En kolayı başlangıç noktası ile her eksenden birer noktadır. Noktalar birbirinden
   uzak olursa sonuç daha doğru çıkar. Üçü aynı doğru üzerinde olamaz.
2. **Calibration** sekmesinde her noktanın X ve Y değerini girin (`2.5` veya `2,5`).
3. Eksen logaritmikse ölçeği `log` yapın. Log eksende değerler sıfırdan büyük olmalıdır.
4. **Calibrate** düğmesine veya Enter'a basın. Ctrl+Z ile geri alınabilir.

Örnek görselde A1 = (0, 0), A2 = (10, 0), A3 = (0, 10) kullanılabilir.
Bir eksen noktası silinirse kalibrasyon sıfırlanır. Diğer noktaların değerleri formda
kalır; eksik noktayı yeniden işaretleyip tekrar **Calibrate** demek yeterlidir.

Kalibrasyondan sonra iki durumda uyarı çıkar, ama kalibrasyon engellenmez:

- X sağa doğru veya Y yukarı doğru azalıyorsa (`reversed_axes`).
- X yukarı aşağı veya Y sağa sola değişiyorsa, yani eksenler yan yatmış görünüyorsa
  (`looks_sideways`). Bunun nedeni genellikle bir değerin yanlış noktaya yazılmasıdır.
  Gerçekten yan duran bir görselde uyarı dikkate alınmayabilir.

Yanlış yazılmış bir sayı (10 yerine 12 gibi) bu uyarılarla fark edilmez.

## Nasıl çalışıyor?

Üç nokta, altı bilinmeyenli bir afin dönüşümü belirler:

    U = a·x + b·y + c
    V = d·x + e·y + f

(x, y) pikseldir. Doğrusal eksende U gerçek X değeridir, log eksende log10(X) değeridir.
Her nokta iki denklem verir: 3 nokta × 2 = 6 denklem. `numpy.linalg.solve` katsayıları
bulur. b ve d sıfırdan farklı olabildiği için eğik taranmış görseller de çalışır.

| Dosya | Görevi |
| --- | --- |
| `src/calibration.py` | Hesaplama. Qt kullanmaz. |
| `src/calibration_panel.py` | Calibration sekmesi |
| `src/project.py` | `pixel_to_data` ve `data_to_pixel` metotları |

## Ekip için bağlantı

`project.calibration` doluyken:

- `project.pixel_to_data(x, y)` gerçek (X, Y) değerlerini döndürür.
- `project.data_to_pixel(X, Y)` ters dönüşümü yapar.

Geçersiz durumda ikisi de `CalibrationError` verir (`ValueError` alt sınıfı).
Saklanan sözlük:

    {"pixel_to_data": [[a, b, c], [d, e, f]], "x_scale": "linear", "y_scale": "log",
     "values": [[X1, Y1], [X2, Y2], [X3, Y3]]}

Matrisi doğrudan kullanmayın, metotları çağırın: log eksende matris log10 değerini verir.

## Hocanın sorabileceği sorular

**Neden 3 nokta?** Altı bilinmeyen var, her nokta iki denklem veriyor. İki nokta yetmez.

**Noktalar neden aynı doğru üzerinde olamaz?** O durumda denklemler birbirinden bağımsız
olmaz ve matrisin tersi alınamaz. Diğer eksen hakkında bilgi yoktur.

**Log eksende neden log10 alınıyor?** Log eksende eşit piksel aralıkları eşit oranlara
karşılık gelir. Logaritma alınca ilişki doğrusal olur, sonunda 10 üzeri ile geri dönülür.

**Y neden ters?** Görselde y aşağı doğru artar. Bu, e katsayısının negatif çıkmasıyla
kendiliğinden çözülür.

## Test

    .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_member3.py -v
