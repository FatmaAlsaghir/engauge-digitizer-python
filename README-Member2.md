# Member 2 | Fatma — Görsel yükleme ve işleme

## Windows quick start
Extract the ZIP. Open PowerShell in the folder containing demo_member2.py.
Use Python 3.10–3.13. Run each command separately.

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-member2.txt
    .\.venv\Scripts\python.exe demo_member2.py

On macOS or Linux use python3 -m venv .venv and .venv/bin/python instead of the Windows interpreter path.
If your team already has PySide6 and opencv-python, reuse them with NumPy. Avoid installing two OpenCV packages in one environment. Qt handles display, so headless OpenCV is sufficient.

## Try the demo
The example has two curves. Choose Filter color and enter #2563eb to isolate the blue curve. Adjust the hue range. Reset filters restores the original. Grayscale keeps three equal channels. Denoise uses a 3×3 median filter and may remove thin curves. Zoom with the wheel, drag to pan, then click a point to inspect coordinates. Fit restores the full view. Open image loads another file. Edits stay in memory.

## Ekip için entegrasyon
Enes, ana pencereye aşağıdaki bileşeni ekleyebilir. Demo dosyasını ana uygulamaya aktarmaya gerek yok.

    from src.image_viewer import ImagePanel
    panel = ImagePanel()
    layout.addWidget(panel)
    panel.point_clicked.connect(on_point)
    panel.image_loaded.connect(on_new_image)
    panel.image_changed.connect(on_processed_image)

Define handlers before connecting. panel.load(path) loads a graph programmatically. Loading a new image clears scene overlays and emits image_loaded followed by image_changed. Clear previous calibration and points on image_loaded. Filters preserve the scene and emit image_changed only. Use panel.canvas.scene() for markers above the image. The host should route clicks according to the active tool.

Uğur ve Mert için point_clicked(x, y) özgün görüntüdeki piksel koordinatlarını verir. Sol üst köşe (0, 0), x sağa, y aşağıya doğru artar. Yakınlaştırma katsayısını tekrar uygulamayın. panel.original ve panel.current tam çözünürlüklü NumPy uint8 BGR dizileridir. Değişiklik yapmadan önce .copy() kullanın. Renk maskesi için src.image_processing.color_mask(image, target_bgr, tolerance=12) kullanılabilir. Çıktı tek kanallı 0/255 maskedir.

## Tests
From the project root, using the virtual environment interpreter, run

    python -m unittest discover -s tests -p test_member2.py -v

Five automated checks cover loading, corrupt input, HSV hue wraparound, filtering, and viewer interactions. Tested offscreen on Linux. Verify native dialogs on your presentation laptop.

## Git
Create feature/image-processing from current main. Copy these files into the repository root, merging folders and keeping existing files. Check git status before committing. Do not commit .venv or __pycache__. Integration with the team's current code remains to be checked.
