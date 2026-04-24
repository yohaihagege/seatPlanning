import sys
import json
import os
import math
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QSpinBox, QDialog, QFormLayout,
    QInputDialog, QMessageBox, QComboBox, QGraphicsView, QGraphicsScene,
    QGraphicsEllipseItem, QGraphicsTextItem, QGraphicsRectItem, QListWidget,
    QListWidgetItem, QFileDialog
)
from PyQt6.QtCore import Qt, QPointF, QTimer
from PyQt6.QtGui import QColor, QPen, QBrush, QFont, QPainter, QPixmap, QImage
import csv

DATA_FILE = "event_data.json"

class SeatItem(QGraphicsEllipseItem):
    """Un siège géant pour une table."""
    def __init__(self, table_idx, seat_idx, x, y, size, guest_name, callback):
        super().__init__(x, y, size, size)
        self.table_idx = table_idx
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
        event.accept()
        # On lance le callback via un timer pour sortir de l'événement en cours
        QTimer.singleShot(0, lambda: self.callback(self.table_idx, self.seat_idx))

class InteractiveGraphicsView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setBackgroundBrush(QBrush(QColor("#0F172A")))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

    def wheelEvent(self, event):
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        if event.angleDelta().y() > 0:
            zoom_factor = zoom_in_factor
        else:
            zoom_factor = zoom_out_factor
        self.scale(zoom_factor, zoom_factor)

class EventApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Planificateur de Table - Mode Drag & Drop")
        self.resize(1400, 900)
        self.setStyleSheet("background-color: #0F172A; color: #F8FAFC;")
        
        self.selected_guest_to_place = None
        self.data = self.load_data()
        if not self.data:
            self.setup_new_event()
        else:
            self.init_ui()

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                    if "guest_list" not in d: d["guest_list"] = []
                    return d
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
        main_layout = QHBoxLayout(central)
        
        # --- PANNEAU LATÉRAL (LISTE INVITÉS) ---
        side_panel = QWidget()
        side_panel.setFixedWidth(300)
        side_panel.setStyleSheet("background-color: #1E293B; border-right: 2px solid #334155;")
        side_layout = QVBoxLayout(side_panel)
        
        side_title = QLabel("INVITÉS À PLACER")
        side_title.setStyleSheet("font-weight: 900; color: #38BDF8; font-size: 16px; margin-bottom: 10px;")
        side_layout.addWidget(side_title)
        
        self.guest_list_widget = QListWidget()
        self.guest_list_widget.setStyleSheet("""
            QListWidget { background-color: transparent; border: none; }
            QListWidget::item { background-color: #334155; margin-bottom: 5px; padding: 10px; border-radius: 5px; }
            QListWidget::item:selected { background-color: #7C3AED; color: white; }
        """)
        self.guest_list_widget.itemClicked.connect(self.select_guest_from_list)
        side_layout.addWidget(self.guest_list_widget)
        
        import_layout = QHBoxLayout()
        import_btn = QPushButton("📁 IMPORT")
        import_btn.setToolTip("Importer CSV ou Excel (.xlsx)")
        import_btn.setStyleSheet("background-color: #38BDF8; color: #0F172A; font-weight: 900; padding: 12px; border-radius: 8px;")
        import_btn.clicked.connect(self.import_file)
        
        add_manual_btn = QPushButton("+")
        add_manual_btn.setFixedWidth(50)
        add_manual_btn.setStyleSheet("background-color: #4ADE80; color: #0F172A; font-weight: 900; padding: 12px; border-radius: 8px; font-size: 18px;")
        add_manual_btn.clicked.connect(self.add_manual_guest)
        
        import_layout.addWidget(import_btn)
        import_layout.addWidget(add_manual_btn)
        side_layout.addLayout(import_layout)
        
        # Bouton Export Image
        export_btn = QPushButton("💾 EXPORTER IMAGE")
        export_btn.setStyleSheet("background-color: #FACC15; color: #0F172A; font-weight: 900; padding: 12px; border-radius: 8px; margin-top: 5px;")
        export_btn.clicked.connect(self.export_image)
        side_layout.addWidget(export_btn)
        
        main_layout.addWidget(side_panel)
        
        # --- ZONE DROITE (PLAN) ---
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        
        header = QHBoxLayout()
        self.status_label = QLabel("Sélectionnez un invité à gauche...")
        self.status_label.setStyleSheet("color: #94A3B8; font-style: italic; font-size: 14px;")
        
        title = QLabel(f"✨ {self.data.get('name', 'Ma Table').upper()} ✨")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #C084FC;")
        
        reset_btn = QPushButton("RESET")
        reset_btn.setStyleSheet("background-color: #EF4444; color: white; padding: 8px 15px; border-radius: 6px; font-weight: 900;")
        reset_btn.clicked.connect(self.confirm_reset)
        
        header.addWidget(title); header.addStretch(); header.addWidget(self.status_label); header.addStretch(); header.addWidget(reset_btn)
        right_layout.addLayout(header)

        self.scene = QGraphicsScene()
        self.view = InteractiveGraphicsView(self.scene)
        right_layout.addWidget(self.view)
        
        main_layout.addWidget(right_container)
        
        self.update_guest_list_ui()
        QTimer.singleShot(100, self.draw_table)

    def select_guest_from_list(self, item):
        self.selected_guest_to_place = item.text()
        self.status_label.setText(f"Placement de : {self.selected_guest_to_place}")
        self.status_label.setStyleSheet("color: #00E676; font-weight: bold; font-size: 16px;")

    def draw_table(self):
        self.scene.clear()
        
        shape = self.data.get("shape", "Ronde")
        num_tables = self.data.get("tables", 1)
        seats_count = self.data["seats_per_table"]
        assignments = self.data["assignments"]
        
        seat_size = 180
        padding = 40
        
        pen_table = QPen(QColor("#C084FC"), 8)
        brush_table = QBrush(QColor("#1E293B"))

        # Pré-calcul des dimensions pour l'espacement
        if shape == "Ronde":
            circ = seats_count * (seat_size + padding)
            radius = max(300, circ / (2 * math.pi))
            tw, th = radius * 2, radius * 2
        elif shape == "Carré":
            per_side = math.ceil(seats_count / 4)
            side_len = max(450, per_side * (seat_size + padding))
            tw, th = side_len, side_len
        elif shape == "Rectangle":
            n_long = self.data.get("rect_long", 1)
            n_short = self.data.get("rect_short", 1)
            tw = max(500, n_long * (seat_size + padding))
            th = max(350, n_short * (seat_size + padding))

        spacing_x = tw + seat_size * 2 + 500
        spacing_y = th + seat_size * 2 + 500
        cols = math.ceil(math.sqrt(num_tables))

        for t_idx in range(num_tables):
            tx = (t_idx % cols) * spacing_x
            ty = (t_idx // cols) * spacing_y

            if shape == "Ronde":
                self.scene.addEllipse(tx - radius, ty - radius, radius*2, radius*2, pen_table, brush_table)
                seat_radius = radius + seat_size/2 + 25
                for s in range(seats_count):
                    angle = (2 * math.pi * s) / seats_count
                    sx = tx + seat_radius * math.cos(angle) - seat_size/2
                    sy = ty + seat_radius * math.sin(angle) - seat_size/2
                    self.add_seat_to_scene(t_idx, s, sx, sy, seat_size, assignments)
                
                label = self.scene.addText(f"TABLE {t_idx+1}", QFont("Segoe UI", 40, QFont.Weight.Black))
                label.setDefaultTextColor(QColor("#F8FAFC"))
                label.setPos(tx - label.boundingRect().width()/2, ty - label.boundingRect().height()/2)

            elif shape == "Carré":
                self.scene.addRect(tx - side_len/2, ty - side_len/2, side_len, side_len, pen_table, brush_table)
                dist = side_len/2 + seat_size/2 + 25
                for s in range(seats_count):
                    side = s // per_side
                    pos = s % per_side
                    step = side_len / per_side
                    offset = -side_len/2 + pos*step + step/2
                    if side == 0: sx, sy = tx + offset, ty - dist
                    elif side == 1: sx, sy = tx + dist, ty + offset
                    elif side == 2: sx, sy = tx - offset, ty + dist
                    else: sx, sy = tx - dist, ty - offset
                    self.add_seat_to_scene(t_idx, s, sx - seat_size/2, sy - seat_size/2, seat_size, assignments)
                
                label = self.scene.addText(f"TABLE {t_idx+1}", QFont("Segoe UI", 40, QFont.Weight.Black))
                label.setDefaultTextColor(QColor("#F8FAFC"))
                label.setPos(tx - label.boundingRect().width()/2, ty - label.boundingRect().height()/2)

            elif shape == "Rectangle":
                self.scene.addRect(tx - tw/2, ty - th/2, tw, th, pen_table, brush_table)
                dist_w, dist_h = tw/2 + seat_size/2 + 25, th/2 + seat_size/2 + 25
                coords = []
                for s in range(n_long): coords.append((tx - tw/2 + (s+0.5)*(tw/n_long), ty - dist_h))
                for s in range(n_short): coords.append((tx + dist_w, ty - th/2 + (s+0.5)*(th/n_short)))
                for s in range(n_long): coords.append((tx + tw/2 - (s+0.5)*(tw/n_long), ty + dist_h))
                for s in range(n_short): coords.append((tx - dist_w, ty + th/2 - (s+0.5)*(th/n_short)))
                
                for s in range(min(seats_count, len(coords))):
                    sx, sy = coords[s]
                    self.add_seat_to_scene(t_idx, s, sx - seat_size/2, sy - seat_size/2, seat_size, assignments)
                
                label = self.scene.addText(f"TABLE {t_idx+1}", QFont("Segoe UI", 30, QFont.Weight.Black))
                label.setDefaultTextColor(QColor("#F8FAFC"))
                label.setPos(tx - label.boundingRect().width()/2, ty - label.boundingRect().height()/2)

        self.view.fitInView(self.scene.itemsBoundingRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def add_seat_to_scene(self, t_idx, s_idx, x, y, size, assignments):
        key = f"{t_idx}_{s_idx}"
        name = assignments.get(key, "")
        seat = SeatItem(t_idx, s_idx, x, y, size, name, self.handle_seat_click)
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

    def update_guest_list_ui(self):
        self.guest_list_widget.clear()
        placed_guests = set(self.data["assignments"].values())
        
        guests = self.data.get("guest_list", [])
        
        def get_family_name(full_name):
            parts = full_name.strip().split()
            return parts[-1].upper() if parts else ""

        sorted_guests = sorted(guests, key=lambda x: (get_family_name(x), x))
        
        current_family = None
        colors = ["#38BDF8", "#F472B6", "#FB923C", "#A78BFA", "#4ADE80", "#FACC15"]
        color_idx = -1
        
        for g in sorted_guests:
            if g in placed_guests: continue
            
            family = get_family_name(g)
            if family != current_family:
                current_family = family
                color_idx = (color_idx + 1) % len(colors)
            
            item = QListWidgetItem(g)
            item.setForeground(QColor(colors[color_idx]))
            self.guest_list_widget.addItem(item)

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Ouvrir une liste d'invités", "", "Tous les fichiers (*.csv *.xlsx *.txt);;CSV (*.csv);;Excel (*.xlsx)")
        if not path: return
        
        new_guests = []
        try:
            if path.endswith('.xlsx'):
                import openpyxl
                wb = openpyxl.load_workbook(path, data_only=True)
                sheet = wb.active
                for row in sheet.iter_rows(values_only=True):
                    name = " ".join([str(p).strip() for p in row if p is not None and str(p).strip()])
                    if name: new_guests.append(name)
            else:
                with open(path, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        name = " ".join([part.strip() for part in row if part.strip()])
                        if name: new_guests.append(name)
            
            if new_guests:
                self.data["guest_list"] = list(set(self.data.get("guest_list", []) + new_guests))
                self.save_data()
                self.update_guest_list_ui()
                QMessageBox.information(self, "Succès", f"{len(new_guests)} invités importés !")
        except ImportError:
            QMessageBox.critical(self, "Erreur", "Pour lire Excel, installez openpyxl :\npip install openpyxl")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de l'import : {str(e)}")

    def export_image(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exporter le plan", "plan_de_table.png", "Images (*.png *.jpg)")
        if path:
            # Capturer tout le plan
            rect = self.scene.itemsBoundingRect()
            # On ajoute un peu de marge
            rect.adjust(-50, -50, 50, 50)
            
            image = QImage(rect.size().toSize(), QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.white) # Fond blanc pour l'impression
            
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.scene.render(painter, target=image.rectF(), source=rect)
            painter.end()
            
            if image.save(path):
                QMessageBox.information(self, "Export réussi", f"Le plan a été enregistré ici :\n{path}")
            else:
                QMessageBox.warning(self, "Erreur", "Impossible d'enregistrer l'image.")

    def add_manual_guest(self):
        name, ok = QInputDialog.getText(self, "Nouvel Invité", "Nom de la personne :")
        if ok and name.strip():
            name = name.strip()
            if name not in self.data["guest_list"]:
                self.data["guest_list"].append(name)
                self.save_data()
                self.update_guest_list_ui()

    def handle_seat_click(self, t_idx, s_idx):
        key = f"{t_idx}_{s_idx}"
        current = self.data["assignments"].get(key, "")
        
        if current: # Si siège occupé, on libère l'invité
            self.data["assignments"].pop(key)
            self.save_data()
            self.update_guest_list_ui()
            QTimer.singleShot(0, self.draw_table)
            return

        if self.selected_guest_to_place:
            self.data["assignments"][key] = self.selected_guest_to_place
            self.selected_guest_to_place = None
            self.status_label.setText("Sélectionnez un invité à gauche...")
            self.status_label.setStyleSheet("color: #94A3B8; font-style: italic; font-size: 14px;")
            self.save_data()
            self.update_guest_list_ui()
            QTimer.singleShot(0, self.draw_table)
        else:
            # Saisie manuelle directe sur le siège
            name, ok = QInputDialog.getText(self, "Placement Manuel", f"Nom de l'invité (Table {t_idx+1}, Place {s_idx+1}) :")
            if ok and name.strip():
                name = name.strip()
                if name not in self.data["guest_list"]:
                    self.data["guest_list"].append(name)
                self.data["assignments"][key] = name
                self.save_data()
                self.update_guest_list_ui()
                QTimer.singleShot(0, self.draw_table)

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
        self.num_tables = QSpinBox(); self.num_tables.setRange(1, 20); self.num_tables.setValue(1)
        
        dim_w = QWidget(); dim_l = QHBoxLayout(dim_w); dim_l.setContentsMargins(0,0,0,0)
        dim_l.addWidget(QLabel("Long:")); dim_l.addWidget(self.rect_l); dim_l.addWidget(QLabel("Larg:")); dim_l.addWidget(self.rect_w)
        
        layout.addRow("Nom:", self.name); layout.addRow("Forme:", self.shape)
        layout.addRow("Nb Tables:", self.num_tables)
        self.rect_row = dim_w; layout.addRow("Dimensions:", self.rect_row)
        self.manual_row = self.manual; layout.addRow("Places/Table:", self.manual_row)
        
        self.shape.currentTextChanged.connect(self.update_ui)
        self.update_ui(); btn = QPushButton("GÉNÉRER LE PLAN"); btn.clicked.connect(self.accept)
        btn.setStyleSheet("background-color: #7C3AED; color: white; padding: 18px; font-weight: 900; margin-top: 15px; border-radius: 10px;")
        layout.addRow(btn)

    def update_ui(self):
        is_rect = self.shape.currentText() == "Rectangle"
        self.rect_row.setVisible(is_rect); self.manual_row.setVisible(not is_rect)

    def get_data(self):
        shape = self.shape.currentText()
        seats = (self.rect_l.value() + self.rect_w.value()) * 2 if shape == "Rectangle" else self.manual.value()
        return {
            "name": self.name.text(), 
            "shape": shape, 
            "tables": self.num_tables.value(), 
            "seats_per_table": seats, 
            "rect_long": self.rect_l.value(), 
            "rect_short": self.rect_w.value(), 
            "assignments": {}
        }

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = EventApp()
    window.show()
    sys.exit(app.exec())
