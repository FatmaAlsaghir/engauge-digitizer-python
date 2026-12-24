from pathlib import Path
import sys
from PySide6.QtWidgets import QApplication
from src.image_viewer import ImagePanel

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet("""
        QWidget {color:#173147; background:#f6f8fb; font-size:14px;}
        QPushButton, QSpinBox {background:white; padding:7px 14px; border:1px solid #c2cfda; border-radius:6px;}
        QPushButton:hover {background:#dceae9;}
        QPushButton#primary {background:#116960; color:white; font-weight:bold;}
        QGraphicsView {border:1px solid #c2cfda;}
        QCheckBox::indicator {width:16px; height:16px; border:1px solid #7a93a3; background:white; border-radius:4px;}
        QCheckBox::indicator:checked {background:#116960;}
    """)
    panel = ImagePanel()
    panel.setWindowTitle('Graph Studio   /   Image workspace')
    panel.resize(940, 650)
    panel.show()
    panel.load(Path(__file__).parent / 'assets' / 'member2_sample.png')
    sys.exit(app.exec())
