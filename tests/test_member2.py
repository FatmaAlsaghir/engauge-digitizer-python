import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest, tempfile
from pathlib import Path
import cv2
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPointF, QPoint
from PySide6.QtTest import QTest
from src.image_processing import load_image, color_mask, process
from src.image_viewer import ImagePanel

sample = Path(__file__).resolve().parents[1]/'assets/member2_sample.png'


class ImageTests(unittest.TestCase):
    def test_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            for ext in ('.png','.jpg','.jpeg'):
                p = Path(folder)/('ölçüm'+ext)
                p.write_bytes(cv2.imencode(ext,load_image(sample))[1].tobytes())
                self.assertEqual(load_image(p).shape,(600,1000,3))

    def test_invalid(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'bad.png'
            p.write_bytes(b'broken')
            self.assertRaises(ValueError,load_image,p)

    def test_red_boundary(self):
        a = np.uint8([[[0,0,255],[8,0,255],[255,0,0],[255,255,255]]])
        self.assertEqual(color_mask(a,(0,0,255)).tolist(),[[255,255,0,0]])

    def test_filters(self):
        a = np.full((7,7,3),255,np.uint8)
        a[3,3] = 0
        self.assertTrue((process(a,denoise=True)==255).all())
        self.assertEqual(a[3,3,0],0)
        b = process(load_image(sample),grayscale=True)
        np.testing.assert_array_equal(b[:,:,0],b[:,:,2])

    def test_viewer(self):
        app = QApplication.instance() or QApplication([])
        panel = ImagePanel()
        panel.resize(820,560)
        panel.show()
        panel.load(sample)
        app.processEvents()
        view = panel.canvas
        points = []
        panel.point_clicked.connect(lambda x,y: points.append((x,y)))
        def check():
            pos = view.mapFromScene(QPointF(500,300))
            QTest.mouseClick(view.viewport(),Qt.MouseButton.LeftButton,pos=pos)
            np.testing.assert_allclose(points[-1],(500,300),atol=1.5)
        check()
        view.zoom(3)
        view.centerOn(500,300)
        app.processEvents()
        center = view.viewport().rect().center()
        old = view.horizontalScrollBar().value()
        QTest.mousePress(view.viewport(),Qt.MouseButton.LeftButton,pos=center)
        QTest.mouseMove(view.viewport(),center+QPoint(45,10))
        QTest.mouseRelease(view.viewport(),Qt.MouseButton.LeftButton,pos=center+QPoint(45,10))
        self.assertNotEqual(old,view.horizontalScrollBar().value())
        self.assertEqual(len(points),1)
        check()
        panel.gray.setChecked(True)
        check()
        panel.reset()
        np.testing.assert_array_equal(panel.current,panel.original)
        panel.close()
