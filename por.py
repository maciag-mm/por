import os
import datetime
import csv
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (QAction, QDialog, QVBoxLayout, QHBoxLayout, 
                                 QLabel, QComboBox, QPushButton, QMessageBox, 
                                 QGridLayout, QFileDialog, QFrame)
from qgis.core import (QgsProject, QgsVectorLayer, QgsMapLayerType, 
                       QgsFeature, QgsVectorFileWriter, QgsWkbTypes)

class PorDialog(QDialog):
    def __init__(self, parent=None):
        super(PorDialog, self).__init__(parent)
        self.setWindowTitle("Por - Comparison Tool")
        self.setMinimumWidth(500)
        
        self.dictA, self.dictB = {}, {}
        self.keysA, self.keysB = set(), set()
        self.common, self.onlyA, self.onlyB, self.unique = set(), set(), set(), set()
        self.layerA, self.layerB = None, None

        self.setup_ui()
        self.populate_layers()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        grid = QGridLayout()

        # Selection
        grid.addWidget(QLabel("Layer A:"), 0, 0)
        self.cbLayerA = QComboBox()
        self.cbLayerA.currentIndexChanged.connect(lambda: self.update_fields(self.cbLayerA, self.cbFieldA))
        grid.addWidget(self.cbLayerA, 0, 1)

        grid.addWidget(QLabel("Key A:"), 0, 2)
        self.cbFieldA = QComboBox()
        grid.addWidget(self.cbFieldA, 0, 3)

        grid.addWidget(QLabel("Layer B:"), 1, 0)
        self.cbLayerB = QComboBox()
        self.cbLayerB.currentIndexChanged.connect(lambda: self.update_fields(self.cbLayerB, self.cbFieldB))
        grid.addWidget(self.cbLayerB, 1, 1)

        grid.addWidget(QLabel("Key B:"), 1, 2)
        self.cbFieldB = QComboBox()
        grid.addWidget(self.cbFieldB, 1, 3)

        layout.addLayout(grid)

        self.btnStart = QPushButton("START")
        self.btnStart.setMinimumHeight(40)
        self.btnStart.clicked.connect(self.run_comparison)
        layout.addWidget(self.btnStart)

        line1 = QFrame()
        line1.setFrameShape(QFrame.HLine)
        layout.addWidget(line1)

        # Results
        self.res_grid = QGridLayout()
        layout.addLayout(self.res_grid)

        self.results = {}
        rows = [
            ("totalA", "Total Layer A:"),
            ("totalB", "Total Layer B:"),
            ("common", "Common (A ∩ B):"),
            ("onlyA", "Only in A (A - B):"),
            ("onlyB", "Only in B (B - A):"),
            ("unique", "Unique (Total A-B + B-A):")
        ]

        for i, (key, label) in enumerate(rows):
            self.res_grid.addWidget(QLabel(label), i, 0)
            val_lbl = QLabel("0")
            self.res_grid.addWidget(val_lbl, i, 1)
            btn = QPushButton("Export")
            btn.setStyleSheet("color: blue; text-decoration: underline; border: none; background: none;")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setEnabled(False)
            btn.clicked.connect(self.make_export_fn(key))
            self.res_grid.addWidget(btn, i, 2)
            self.results[key] = (val_lbl, btn)

        line2 = QFrame()
        line2.setFrameShape(QFrame.HLine)
        layout.addWidget(line2)

        # Report Button
        self.btnReport = QPushButton("Generate Report (.csv)")
        self.btnReport.setMinimumHeight(40)
        self.btnReport.setEnabled(False)
        self.btnReport.clicked.connect(self.generate_report)
        layout.addWidget(self.btnReport)

    def populate_layers(self):
        layers = QgsProject.instance().mapLayers().values()
        for l in layers:
            if l.type() == QgsMapLayerType.VectorLayer:
                self.cbLayerA.addItem(l.name(), l.id())
                self.cbLayerB.addItem(l.name(), l.id())

    def update_fields(self, cbL, cbF):
        cbF.clear()
        layer = QgsProject.instance().mapLayer(cbL.currentData())
        if layer:
            cbF.addItems([f.name() for f in layer.fields()])

    def run_comparison(self):
        self.layerA = QgsProject.instance().mapLayer(self.cbLayerA.currentData())
        self.layerB = QgsProject.instance().mapLayer(self.cbLayerB.currentData())
        kA, kB = self.cbFieldA.currentText(), self.cbFieldB.currentText()

        if not self.layerA or not self.layerB or not kA or not kB:
            return

        self.dictA = {str(f[kA]): f for f in self.layerA.getFeatures() if f[kA] is not None}
        self.dictB = {str(f[kB]): f for f in self.layerB.getFeatures() if f[kB] is not None}
        
        self.keysA, self.keysB = set(self.dictA.keys()), set(self.dictB.keys())
        self.common = self.keysA & self.keysB
        self.onlyA = self.keysA - self.keysB
        self.onlyB = self.keysB - self.keysA
        self.unique = self.onlyA | self.onlyB

        data = {
            "totalA": len(self.keysA), "totalB": len(self.keysB),
            "common": len(self.common), "onlyA": len(self.onlyA),
            "onlyB": len(self.onlyB), "unique": len(self.unique)
        }

        for k, v in data.items():
            self.results[k][0].setText(str(v))
            self.results[k][1].setEnabled(v > 0)
            
        self.btnReport.setEnabled(True)

    def generate_report(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Report", "Por_Report.csv", "CSV Files (*.csv)")
        if not path:
            return

        try:
            current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Przygotowanie danych raportu
            report_rows = [
                ["POR COMPARISON REPORT"],
                ["Generated on:", current_time],
                [],
                ["--- LAYER SETTINGS ---"],
                ["Layer A Name:", self.layerA.name()],
                ["Layer A Key Field:", self.cbFieldA.currentText()],
                ["Layer B Name:", self.layerB.name()],
                ["Layer B Key Field:", self.cbFieldB.currentText()],
                [],
                ["--- RESULTS SUMMARY ---", "COUNT"],
                ["Total features in Layer A:", len(self.keysA)],
                ["Total features in Layer B:", len(self.keysB)],
                ["Common features (A ∩ B):", len(self.common)],
                ["Features only in A (A - B):", len(self.onlyA)],
                ["Features only in B (B - A):", len(self.onlyB)],
                ["Unique features (A-B + B-A):", len(self.unique)]
            ]

            # Zapis do CSV (używamy średnika jako separatora i utf-8-sig dla polskich znaków w Excelu)
            with open(path, mode='w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f, delimiter=';')
                writer.writerows(report_rows)

            QMessageBox.information(self, "Success", f"CSV report saved successfully:\n{path}")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not save CSV report:\n{str(e)}")

    def make_export_fn(self, key):
        return lambda: self.export_logic(key)

    def export_logic(self, key):
        sets = {"totalA": (self.layerA, self.dictA, self.keysA),
                "totalB": (self.layerB, self.dictB, self.keysB),
                "common": (self.layerA, self.dictA, self.common),
                "onlyA": (self.layerA, self.dictA, self.onlyA),
                "onlyB": (self.layerB, self.dictB, self.onlyB)}
        
        names = {
            "totalA": "Total_A",
            "totalB": "Total_B",
            "common": "Common",
            "onlyA": "Only_A",
            "onlyB": "Only_B",
            "unique": "Unique"
        }
        
        name = names[key]
        
        if key == "unique":
            self.perform_save_unique(name)
        else:
            layer, data, keys = sets[key]
            self.perform_save(layer, data, keys, name)

    def perform_save(self, source, data, keys, name):
        res = QMessageBox.question(self, "Export", "Save to file? (No = Memory Layer)", QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
        if res == QMessageBox.Cancel: return
        
        path = None
        if res == QMessageBox.Yes:
            path, _ = QFileDialog.getSaveFileName(self, "Save Result", f"Por_{name}.gpkg", "GeoPackage (*.gpkg)")
            if not path: return

        uri = f"{QgsWkbTypes.displayString(source.wkbType())}?crs={source.crs().authid()}" if source.wkbType() != QgsWkbTypes.NoGeometry else "None"
        out_layer = QgsVectorLayer(uri, f"Por_{name}", "memory")
        prov = out_layer.dataProvider()
        prov.addAttributes(source.fields())
        out_layer.updateFields()
        
        feats = []
        for k in keys:
            f = QgsFeature(source.fields())
            if source.wkbType() != QgsWkbTypes.NoGeometry:
                f.setGeometry(data[k].geometry())
            f.setAttributes(data[k].attributes())
            feats.append(f)
        prov.addFeatures(feats)

        if path:
            QgsVectorFileWriter.writeAsVectorFormat(out_layer, path, "UTF-8", source.crs(), "GPKG")
            final = QgsVectorLayer(path, f"Por_{name}", "ogr")
            QgsProject.instance().addMapLayer(final)
        else:
            QgsProject.instance().addMapLayer(out_layer)

    def perform_save_unique(self, name):
        res = QMessageBox.question(self, "Export", "Save to file? (No = Memory Layer)", QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
        if res == QMessageBox.Cancel: return
        
        path = None
        if res == QMessageBox.Yes:
            path, _ = QFileDialog.getSaveFileName(self, "Save Result", f"Por_{name}.gpkg", "GeoPackage (*.gpkg)")
            if not path: return

        # Unique uses Layer A as base structure
        source = self.layerA
        uri = f"{QgsWkbTypes.displayString(source.wkbType())}?crs={source.crs().authid()}" if source.wkbType() != QgsWkbTypes.NoGeometry else "None"
        out_layer = QgsVectorLayer(uri, f"Por_{name}", "memory")
        prov = out_layer.dataProvider()
        prov.addAttributes(source.fields())
        out_layer.updateFields()

        feats = []
        
        # 1. Only A
        for k in self.onlyA:
            f = QgsFeature(source.fields())
            if source.wkbType() != QgsWkbTypes.NoGeometry:
                f.setGeometry(self.dictA[k].geometry())
            f.setAttributes(self.dictA[k].attributes())
            feats.append(f)

        # 2. Only B mapped to A structure
        a_fields = source.fields()
        b_fields = self.layerB.fields()
        b_to_a_idx = {}
        for idx_b, field_b in enumerate(b_fields):
            idx_a = a_fields.lookupField(field_b.name())
            if idx_a != -1:
                b_to_a_idx[idx_b] = idx_a

        for k in self.onlyB:
            f = QgsFeature(a_fields)
            if source.wkbType() != QgsWkbTypes.NoGeometry and self.layerB.wkbType() != QgsWkbTypes.NoGeometry:
                f.setGeometry(self.dictB[k].geometry())
            
            b_attrs = self.dictB[k].attributes()
            a_attrs = [None] * len(a_fields)
            for idx_b, idx_a in b_to_a_idx.items():
                a_attrs[idx_a] = b_attrs[idx_b]
            f.setAttributes(a_attrs)
            feats.append(f)

        prov.addFeatures(feats)

        if path:
            QgsVectorFileWriter.writeAsVectorFormat(out_layer, path, "UTF-8", source.crs(), "GPKG")
            final = QgsVectorLayer(path, f"Por_{name}", "ogr")
            QgsProject.instance().addMapLayer(final)
        else:
            QgsProject.instance().addMapLayer(out_layer)

class PorPlugin:
    def __init__(self, iface):
        self.iface = iface
    def initGui(self):
        icon = os.path.join(os.path.dirname(__file__), 'icon.svg')
        self.action = QAction(QIcon(icon), "Por Compare", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
    def unload(self):
        self.iface.removeToolBarIcon(self.action)
    def run(self):
        self.dlg = PorDialog(self.iface.mainWindow())
        self.dlg.show()