# Üye 5 · Veri yönetimi ve görselleştirme

## Canlı demo

Ana README'deki sanal ortamda `python -m pip install -r requirements.txt` ve
`python main.py` komutlarını çalıştırın. Daha önce kurduysanız Matplotlib için
gereksinimleri yeniden yükleyin.

1. **File → Open project** ile `demo_member5.gstudio` dosyasını açın.
   **Data** sekmesinde mavi eğriden seçilmiş 23 örnek nokta görünür.
   İlk nokta (0, 5), tepe değeri 8'dir. Bu dosya örnek eksen dönüşümünü
   içerir. Üye 3'ün kalibrasyon ekranına ihtiyaç duymaz.
2. **Y** başlığına tıklayarak sıralayın. Tekrar tıklamak yönü değiştirir.
   Üçüncü tıklama giriş sırasına döner. X ve Y birlikte taşınır.
3. Bir hücreye çift tıklayıp `4,25` veya `4.25` girin ve Enter'a basın.
   Görseldeki işaret de hareket eder. Ctrl+Z ile geri alın, Ctrl+Y ile yineleyin.
   Örneği korumak için değişiklikleri **Save project as** ile farklı adla kaydedin.
4. **Export CSV** virgülle, **Export TXT** sekmeyle ayrılmış UTF-8 dosyası
   üretir. Satır sırası tablodaki gibidir. Ekrandaki yuvarlama dosyaya uygulanmaz.
   Birden fazla eğri varsa hepsi aynı dosyaya yazılır ve başa **Curve** sütunu eklenir.
5. **Redraw graph → Save PNG** ile Matplotlib grafiğini kaydedin. Grafikte
   noktalar artan X sırasında birleştirilir. Bu seçim tek değerli eğriler içindir.
   Bütün eğriler, görseldeki işaretlerin renkleriyle aynı grafikte çizilir.

6. Tablonun altındaki **Read Y at X** kutusuna bir X yazın, örneğin `2,5`.
   Eğrinin o X'teki Y değeri hemen altında görünür. Değer, soldan sağa komşu iki
   nokta arasında doğrusal orantıyla bulunur. Log eksende orantı logaritmalarla
   kurulur. Eğrinin dışındaki X için tahmin yapılmaz, kapsanan aralık yazılır.
   Birden fazla eğri varsa her birinin değeri ayrı satırda, adıyla gösterilir.

7. **Find equation** noktalara doğru, parabol, kübik, üstel ve logaritmik eğri
   uydurur ve yeterince uyan en basit türü denklemiyle gösterir. R² 1'e ne kadar
   yakınsa uyum o kadar iyidir. Hiçbiri uymazsa denklem yazılmaz. Sonuç resimden
   okunan noktalara dayanan bir tahmindir. Tam veya yarım sayılı katsayılar da
   noktalara uyuyorsa **With round numbers** satırında ayrıca önerilir.
   Yöntem `src/curve_fit.py` içindedir.

Kendi görselinizde **Curve points** ile nokta ekleyin. Otomatik çıkarma
modülü de aynı listeyi günceller. **Overview** sekmesinden eğri değiştirilebilir.
Kalibrasyon yoksa sütunlar ve çıktı **X (px), Y (px)** olarak etiketlenir.
Bu durumda Y aşağı doğru artar. Ekseni silmek kalibrasyonu sıfırlar.

## Ekip için bağlantı

`DataPanel(project)`, `Project.changed` sinyalinde etkin eğriyi yeniden okur.
`CurveModel` her satırın özgün indeksini tutar. Düzenlemeler
`Project.edit_curve_point` üzerinden piksel olarak kaydedilir. Böylece işaretler,
proje kaydı ve geri alma aynı veriyle çalışır. Dosya çıktısı için Python'un
`csv` modülü kullanılır. Ek bir Pandas kurulumu gerekmez.

**Üye 3 ile doğrulanacak arayüz** — Bu dal hazırlanırken ana dalda kalibrasyon
sözlüğünün biçimi tanımlı değildi. `src/curve_data.py` içindeki `converters`
aşağıdaki iki biçimi destekler. Dönüşüm yalnızca bir kez uygulanır.

- `project.calibration` doluyken `project.pixel_to_data(x, y)` gerçek bir
  (X, Y) çifti döndürür. Varsa `project.data_to_pixel(X, Y)` düzenlemeyi
  geri dönüştürür. Tersi yoksa tablo salt okunurdur, çıktı alınabilir.
- Alternatif olarak `project.set_calibration({"pixel_to_data": [[a,b,c],[d,e,f]]})`
  ile verilen katsayılar X = a·x + b·y + c ve Y = d·x + e·y + f anlamındadır.
  Örnekte X = (x − 80) / 86 ve Y = (500 − y) / 40 kullanılır.
  Katsayılar üç referans noktasını seçen modülden gelmelidir.

Biçim tanınmazsa veya matris tekilse tablo uyarı verir ve dışa aktarmayı
kapatır. Gerçek arayüz farklıysa yalnızca `converters` uyarlanmalıdır.

## Test

`python -m unittest discover -s tests -p test_member5.py -v`

Tüm ekip testleri için `python -m unittest discover -s tests -v` çalıştırın.
Testler sıralama, geri alma, kalibrasyon, dosya bütünlüğü ve Qt içinden PNG
kaydetmeyi içerir. Geçici klasörler kullanılır.
