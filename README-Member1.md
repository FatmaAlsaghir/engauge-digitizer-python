# 1. Kişi — Ana pencere ve uygulama iskeleti

Bu bölüm uygulamayı başlatır, 2. kişinin görsel panelini pencereye yerleştirir,
tıklamaları seçili araca yönlendirir ve bütün ekibin kullandığı ortak veriyi tutar.

## Bir tıklamanın yolculuğu

1. Kullanıcı görsele tıklar. `ImagePanel`, `point_clicked(x, y)` sinyalini yayar.
2. `MainWindow.handle_click` seçili araca bakar (Axis, Curve veya Erase).
3. İlgili `Project` metodu çağrılır, örneğin `add_curve_point(x, y)`.
4. `Project` önce geri alma için kopya saklar, noktayı ekler, `changed` sinyalini yayar.
5. `changed` sinyalini dinleyen her yer kendini yeniler: işaretler, yan panel, butonlar.

Ana fikir: veri tek yerde (`Project`) durur, arayüz yalnızca onu gösterir.

## Ekip için entegrasyon

Panelinizi `src/main_window.py` içindeki `_add_side_panels` metoduna tek satırla ekleyin:

    self.side_tabs.addTab(CalibrationPanel(self.project), "Calibration")

Panelinizin iskeleti:

    class CalibrationPanel(QWidget):
        def __init__(self, project):
            super().__init__()
            self.project = project
            project.changed.connect(self.refresh)

| İhtiyaç | Kullanım |
| --- | --- |
| Eksen noktaları (piksel) | `project.axis_points` → `[(x, y), ...]`, en fazla 3 |
| Eğriler (piksel) | `project.curves` → `{"Curve 1": [(x, y), ...]}` |
| Seçili eğri | `project.active_curve` |
| Nokta eklemek | `project.add_curve_point(x, y)` |
| Kalibrasyonu saklamak | `project.set_calibration({"x1": 0, "x2": 10})` |
| Değişikliği duymak | `project.changed.connect(...)` |

- Listeleri doğrudan değiştirmeyin; metotları kullanın. Yoksa geri alma ve ekran yenileme çalışmaz.
- `refresh` içinde veriyi değiştirmeyin; sonsuz döngü oluşur.
- Eksen noktası eklenince veya silinince kalibrasyon bilerek temizlenir, çünkü artık geçersizdir.
- 3 yerine 4 eksen noktası gerekiyorsa `src/project.py` içindeki `AXIS_POINT_COUNT` değişir.

## Hocanın sorabileceği sorular

**Signal nedir?** Bir nesnenin "bir şey oldu" diye haber vermesidir. Haberi veren, kimin
dinlediğini bilmez. Bu sayede ekip üyelerinin dosyaları birbirine bağımlı olmaz.

**Geri alma nasıl çalışıyor?** Her değişiklikten önce verinin kopyası bir listeye eklenir
(yığın mantığı). Undo son kopyayı geri yükler, şimdiki hâli redo listesine koyar.

**Neden `deepcopy`?** Normal kopya iç listeleri paylaşır; yeni nokta eklenince eski kopya da
değişirdi. `deepcopy` iç listeleri de kopyalar.

**Hatalar nasıl yakalanıyor?** Üç katman var. Beklenen hatalar (`ProjectError`, dosya hataları)
kullanıcıya kısa mesaj olarak gösterilir. Bozuk dosya, mevcut projeye dokunulmadan önce
baştan sona denetlenir. Beklenmeyen hatalar `main.py` içinde yakalanıp `app.log` dosyasına yazılır.

**Kayıt sırasında hata olursa?** Önce geçici dosyaya yazılır, başarılıysa asıl dosyanın yerine
geçer. Eski kayıt bozulmaz.

**Silme aracında neden yakınlaştırmaya bölünüyor?** 12 ekran pikseli, 2 kat yakınlaştırmada
görselin 6 pikseline denk gelir. Bölme işlemi silme hassasiyetini ekranda hep aynı tutar.

**`GraphPanel` neden var?** 2. kişinin `ImagePanel` sınıfından kalıtım alır ve yalnızca
`choose` metodunu değiştirir (override). Böylece onun dosyasına dokunmadan, "Open image"
butonu da kaydedilmemiş değişiklik kontrolünden geçer.

## Kullanılan kütüphaneler

Bu bölüm yalnızca PySide6 ve Python'un standart kütüphanesini kullanır (`json`, `pathlib`,
`copy`, `math`, `os`, `logging`, `string`, `sys`). NumPy ve OpenCV 2. kişinin bölümünde kullanılır.

## Bilinen sınırlar

- Noktalar şimdilik piksel cinsindendir; gerçek değerlere çevirmek kalibrasyon bölümünün işidir.
- Renk filtresi ve gri ton ayarları proje dosyasına kaydedilmez.
