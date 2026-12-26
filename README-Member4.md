# Üye 4 · Manuel ve otomatik veri çıkarma

Mehmet Mert Yiğit · Graph Studio

Ana README'deki kurulum yeterli. Proje klasöründe PowerShell ile çalıştırın.

    .\.venv\Scripts\python.exe main.py

## Kullanım

**File → Open sample image** ile örnek grafiği açın. Noktaların hangi eğriye
ekleneceğini sağdaki **Active curve** alanından kontrol edin.

| Araç | İşlem |
| --- | --- |
| 1 · Move | Sürükleyerek kaydırın. Fare tekerleği yakınlaştırır, Ctrl+0 görüntüyü sığdırır. |
| 3 · Curve points | Eğriye tıklayarak bir nokta ekleyin. Aynı koordinata ikinci tıklama fazladan işaret bırakmaz. |
| 4 · Erase | Silmek istediğiniz işarete tıklayın. En yakın işaret 12 ekran pikseli içindeyse silinir. Eksen noktaları da silinebilir. |
| 5 · Auto trace | Kesişimden ve eksenlerden uzakta, çizginin ortasına bir kez tıklayın. Sonucu işaretlerden ve sağdaki sayıdan kontrol edin. |
| Ctrl+Z / Ctrl+Y | Son düzenlemeyi geri alın veya tekrarlayın. Otomatik çıkarım tek işlemdir. |

Auto trace mevcut noktaları değiştirmeden önce onay ister. Manuel ölçümleri
ayrı tutmak için önce **New curve** ile boş bir eğri oluşturun. Yanlış bir
seçimde Ctrl+Z kullanın. Renkler ayırt edilemiyorsa **Reset filters** ile
özgün görüntüye dönün. Hatalı bir işareti silip elle düzeltebilirsiniz.

## Teknik akış

1. Üye 2'nin `ImagePanel.point_clicked` sinyali, yakınlaştırma ve kaydırmayı
   hesaba katar. Üye 1'in `MainWindow.handle_click` metodu bu koordinatları
   doğrudan kullanır. `MarkerLayer` noktaları ayrı bir katmana çizer.
2. `trace_curve(image, x, y)`, ekranda gösterilen tam çözünürlüklü BGR
   dizisinden renk örnekler. Üye 2'nin HSV maskesini kanal farkıyla daraltır.
   OpenCV ile uzun eksen çizgilerini ve küçük parçaları ayıklar.
3. Tıklanan sütundan iki yöne ilerler. Her sütunda önceki konuma en yakın
   çizginin merkezini izler. Küçük boşlukları geçebilir, görünmeyen yerlere
   ölçüm eklemez. İşaretleri okunabilir tutmak için görüntü genişliğinin
   yaklaşık 1/80'i aralıkla örnekler.
4. `Project.replace_curve_points` yalnızca etkin eğriyi değiştirir ve bir
   `changed` sinyali gönderir. Üye 3 ve 5, bu sinyalden sonra
   `project.curves[project.active_curve]` üzerinden `[(x, y), ...]` okur.
   Birim pikseldir. Sol üst köşe (0, 0), sağ yön +x, aşağı yön +y'dir.
   İlk pikselin merkezi (0.5, 0.5) olur. Otomatik noktalar artan x sırasındadır,
   manuel noktalar tıklama sırasıyla eklenir. Gerçek birimlere dönüşümü
   kalibrasyon modülü yapar.

**Sınırlar.** Yöntem tek renkli, kesintisiz ve her x için tek y veren eğrilere
uygundur. Kesikli veya çok dik çizgilerde, aynı renkli kesişimlerde ve uzun
yatay gri bölümlerde eksik ya da yanlış seçim olabilir. Bu durumda manuel
aracı kullanın. Eksen noktası silinirse ortak model kalibrasyonu sıfırlar.

## Test

    .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_member4.py -v

Testler örnek grafikteki iki rengi ayrı ayrı izler. Ayrıca bilinen bir
parabolü üç renkte PNG ve JPEG olarak üretir, eksen, ızgara ve 1.500 gürültü
noktası ekler. Ortalama mutlak dikey hatanın 0,5 pikselden, en büyük hatanın
3 pikselden az olması beklenir. Arayüz testleri yakınlaştırma, kaydırma,
ekleme, silme, onay, geri alma ve proje dosyasını yeniden açmayı kapsar.

## Sunum ve canlı demo · yaklaşık 45 saniye

“Benim görevim grafikteki eğriyi sayısal noktalara çevirmekti. Manuel
seçimde fareyle işaretlediğim konum, görüntünün özgün piksel koordinatıyla
kaydediliyor. Otomatik seçimde tıkladığım çizginin rengini örnekliyorum.
OpenCV ile eksenleri ve gürültüyü ayıkladıktan sonra çizginin merkezini
iki yönde takip ediyorum. İki yöntem de sonuçları aynı eğri listesine
aktarıyor. Böylece kalibrasyon ve tablo modülleri aynı veriyi kullanabiliyor.”

1. Örnek grafiği açın. 3 ile mavi eğriye iki nokta koyun. Yakınlaştırıp
   1 ile kaydırın. 4 ile birini silin, Ctrl+0 ile grafiğin tamamına dönün.
2. 5 ile mavi eğrinin soldaki tepesine tıklayın. Değiştirmeyi onaylayın.
   Mor işaretlerin turuncu çizgiye geçmeden maviyi izlediğini gösterin.
3. Ctrl+Z ile manuel seçime, Ctrl+Y ile otomatik sonuca dönün. Sağdaki
   nokta sayısını göstererek piksel listesinin nasıl aktarıldığını anlatın.
