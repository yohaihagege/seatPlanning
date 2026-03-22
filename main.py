import sys
import json
import os
import math
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QSpinBox, QDialog, QFormLayout,
    QInputDialog, QMessageBox, QComboBox, QGraphicsView, QGraphicsScene,
    QGraphicsEllipseItem, QGraphicsTextItem, QGraphicsRectItem
)
from PyQt6.QtCore import Qt, QPointF, QTimer
from PyQt6.QtGui import QColor, QPen, QBrush, QFont, QPainter

DATA_FILE = "event_data.json"

class SeatItem(QGraphicsEllipseItem):
    """Un siège géant pour une table unique."""
    def __init__(self, seat_idx, x, y, size, guest_name, callback):
        super().__init__(x, y, size, size)
        self.seat_idx = seat_idx
        self.guest_name = guest_name
        self.callback = callback
        self.setAcceptHoverEvents(True)
        self.update_style()

    def update_style(self):
        if self.guest_name:
            self.setBrush(QBrush(QColor("#00E676"))) # Vert fluo
            self.setPen(QPen(QColor("white"), 4))
        else:
            self.setBrush(QBrush(QColor("#1E293B"))) # Fond sombre
            self.setPen(QPen(QColor("#94A3B8"), 2, Qt.PenStyle.DashLine))

    def mousePressEvent(self, event):
        self.callback(self.seat_idx)
        super().mousePressEvent(event)

class EventApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Planificateur de Table Unique")
        self.resize(1200, 900)
        self.setStyleSheet("background-color: #0F172A; color: #F8FAFC;")
        
        self.data = self.load_data()
        if not self.data:
            self.setup_new_event()
        else:
            self.init_ui()

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except: return None
        return None

    def save_data(self):
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=4)

    def setup_new_event(self):
        dialog = SetupDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.data = dialog.get_data()
            self.save_data()
            self.init_ui()
        else:
            if not self.data: sys.exit()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        
        header = QHBoxLayout()
        title = QLabel(f"✨ {self.data.get('name', 'Ma Table').upper()} ✨")
        title.setStyleSheet("font-size: 32px; font-weight: 900; color: #C084FC; padding: 15px; letter-spacing: 2px;")
        header.addWidget(title)
        
        reset_btn = QPushButton("RÉINITIALISER")
        reset_btn.setStyleSheet("background-color: #EF4444; color: white; padding: 10px 20px; border-radius: 8px; font-weight: 900;")
        reset_btn.clicked.connect(self.confirm_reset)
        header.addStretch(); header.addWidget(reset_btn); layout.addLayout(header)

        self.view = QGraphicsView()
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setStyleSheet("border: none; background-color: #0F172A;")
        layout.addWidget(self.view)
        
        self.scene = QGraphicsScene()
        self.view.setScene(self.scene)
        
        QTimer.singleShot(100, self.draw_table)

    def draw_table(self):
        self.scene.clear()
        
        shape = self.data.get("shape", "Ronde")
        seats_count = self.data["seats_per_table"]
        assignments = self.data["assignments"]
        
        # SIÈGES ENCORE PLUS GRANDS
        seat_size = 180
        padding = 40
        
        pen_table = QPen(QColor("#C084FC"), 8)
        brush_table = QBrush(QColor("#1E293B"))

        if shape == "Ronde":
            circ = seats_count * (seat_size + padding)
            radius = max(300, circ / (2 * math.pi))
            self.scene.addEllipse(-radius, -radius, radius*2, radius*2, pen_table, brush_table)
            
            seat_radius = radius + seat_size/2 + 25
            for s in range(seats_count):
                angle = (2 * math.pi * s) / seats_count
                x = seat_radius * math.cos(angle) - seat_size/2
                y = seat_radius * math.sin(angle) - seat_size/2
                self.add_seat_to_scene(s, x, y, seat_size, assignments)

            # Titre central
            label = self.scene.addText(f"TABLE CENTRALE", QFont("Segoe UI", 40, QFont.Weight.Black))
            label.setDefaultTextColor(QColor("#F8FAFC"))
            label.setPos(-label.boundingRect().width()/2, -label.boundingRect().height()/2)

        elif shape == "Carré":
            per_side = math.ceil(seats_count / 4)
            side_len = max(450, per_side * (seat_size + padding))
            self.scene.addRect(-side_len/2, -side_len/2, side_len, side_len, pen_table, brush_table)
            
            dist = side_len/2 + seat_size/2 + 25
            for s in range(seats_count):
                side = s // per_side
                pos = s % per_side
                step = side_len / per_side
                offset = -side_len/2 + pos*step + step/2
                if side == 0: sx, sy = offset, -dist
                elif side == 1: sx, sy = dist, offset
                elif side == 2: sx, sy = -offset, dist
                else: sx, sy = -dist, -offset
                self.add_seat_to_scene(s, sx - seat_size/2, sy - seat_size/2, seat_size, assignments)

        elif shape == "Rectangle":
            n_long = self.data.get("rect_long", 1)
            n_short = self.data.get("rect_short", 1)
            w = max(500, n_long * (seat_size + padding))
            h = max(350, n_short * (seat_size + padding))
            self.scene.addRect(-w/2, -h/2, w, h, pen_table, brush_table)
            
            dist_w, dist_h = w/2 + seat_size/2 + 25, h/2 + seat_size/2 + 25
            coords = []
            for s in range(n_long): coords.append((-w/2 + (s+0.5)*(w/n_long), -dist_h))
            for s in range(n_short): coords.append((dist_w, -h/2 + (s+0.5)*(h/n_short)))
            for s in range(n_long): coords.append((w/2 - (s+0.5)*(w/n_long), dist_h))
            for s in range(n_short): coords.append((-dist_w, h/2 - (s+0.5)*(h/n_short)))
            
            for s in range(min(seats_count, len(coords))):
                sx, sy = coords[s]
                self.add_seat_to_scene(s, sx - seat_size/2, sy - seat_size/2, seat_size, assignments)

        self.view.fitInView(self.scene.itemsBoundingRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def add_seat_to_scene(self, s_idx, x, y, size, assignments):
        name = assignments.get(str(s_idx), "")
        seat = SeatItem(s_idx, x, y, size, name, self.handle_seat_click)
        self.scene.addItem(seat)
        
        display_text = name if name else str(s_idx + 1)
        font = QFont("Segoe UI", 20, QFont.Weight.Black)
        text = self.scene.addText(display_text, font)
        text.setDefaultTextColor(QColor("#0F172A") if name else QColor("white"))
        
        rect = text.boundingRect()
        if rect.width() > size - 20:
            bg_w = rect.width() + 30
            bg_h = rect.height() + 10
            bg = self.scene.addRect(x + size/2 - bg_w/2, y + size/2 - bg_h/2, bg_w, bg_h, QPen(Qt.PenStyle.NoPen), QBrush(QColor(0,0,0,220)))
            text.setDefaultTextColor(QColor("white"))
        
        text.setPos(x + size/2 - rect.width()/2, y + size/2 - rect.height()/2)

    def handle_seat_click(self, s_idx):
        key = str(s_idx)
        current = self.data["assignments"].get(key, "")
        name, ok = QInputDialog.getText(self, "Gestion Place", f"Nom de l'invité (Place {s_idx+1}) :", text=current)
        if ok:
            if name.strip(): self.data["assignments"][key] = name.strip()
            else: self.data["assignments"].pop(key, None)
            self.save_data()
            QTimer.singleShot(10, self.draw_table)

    def confirm_reset(self):
        if QMessageBox.question(self, 'Reset', "Tout effacer et recommencer ?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.setup_new_event()

class SetupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Réglages de la Table Unique")
        self.setMinimumWidth(500)
        self.setStyleSheet("background-color: #1E293B; color: white;")
        layout = QFormLayout(self)
        self.name = QLineEdit("MA TABLE UNIQUE")
        self.shape = QComboBox(); self.shape.addItems(["Ronde", "Carré", "Rectangle"])
        self.rect_l = QSpinBox(); self.rect_l.setRange(1, 50); self.rect_l.setValue(6)
        self.rect_w = QSpinBox(); self.rect_w.setRange(1, 50); self.rect_w.setValue(4)
        self.manual = QSpinBox(); self.manual.setRange(1, 100); self.manual.setValue(12)
        
        dim_w = QWidget(); dim_l = QHBoxLayout(dim_w); dim_l.setContentsMargins(0,0,0,0)
        dim_l.addWidget(QLabel("Long:")); dim_l.addWidget(self.rect_l); dim_l.addWidget(QLabel("Larg:")); dim_l.addWidget(self.rect_w)
        
        layout.addRow("Nom:", self.name); layout.addRow("Forme:", self.shape)
        self.rect_row = dim_w; layout.addRow("Dimensions:", self.rect_row)
        self.manual_row = self.manual; layout.addRow("Places:", self.manual_row)
        
        self.shape.currentTextChanged.connect(self.update_ui)
        self.update_ui(); btn = QPushButton("GÉNÉRER LA TABLE"); btn.clicked.connect(self.accept)
        btn.setStyleSheet("background-color: #7C3AED; color: white; padding: 18px; font-weight: 900; margin-top: 15px; border-radius: 10px;")
        layout.addRow(btn)

    def update_ui(self):
        is_rect = self.shape.currentText() == "Rectangle"
        self.rect_row.setVisible(is_rect); self.manual_row.setVisible(not is_rect)

    def get_data(self):
        shape = self.shape.currentText()
        seats = (self.rect_l.value() + self.rect_w.value()) * 2 if shape == "Rectangle" else self.manual.value()
        return {"name": self.name.text(), "shape": shape, "tables": 1, "seats_per_table": seats, "rect_long": self.rect_l.value(), "rect_short": self.rect_w.value(), "assignments": {}}

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = EventApp()
    window.show()
    sys.exit(app.exec())
