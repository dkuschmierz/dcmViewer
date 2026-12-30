"""Creation and identity-based removal of calibration entries."""

import dcmReader as dcm
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
)

from .data import KINDS


def without_entry(doc, removed):
    # Rebuild dcmReader's name and type indexes while retaining its source layout.
    result = dcm.DcmDocument(e for e in (*doc.functions, *doc) if e is not removed)
    result.version = doc.version
    result.source = doc.source
    result.layout = doc.layout
    result.original = doc.original
    result.issues = doc.issues
    return result


def coordinates(text):
    tokens = text.replace(",", " ").split()
    if not tokens:
        raise ValueError("Provide at least one coordinate per axis.")
    return [dcm.DcmParser.convert_value(token) for token in tokens]


class AddEntry(QDialog):
    def __init__(self, parent, doc, function):
        super().__init__(parent)
        self.setWindowTitle("Add entry")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMinimumWidth(390)
        self.doc = doc
        self.form = QFormLayout(self)
        self.name = QLineEdit()
        self.kind = QComboBox()
        for cls, label in KINDS.items():
            self.kind.addItem(label, cls)
        self.function = QComboBox()
        self.function.addItem("Unassigned", None)
        for name in doc.functions.keys():
            self.function.addItem(name, name)
        if function:
            self.function.setCurrentIndex(max(0, self.function.findData(function)))
        self.value = QLineEdit("0")
        self.x = QLineEdit("0, 1")
        self.y = QLineEdit("0, 1")
        self.columns = QSpinBox()
        self.rows = QSpinBox()
        for spin in (self.columns, self.rows):
            spin.setRange(1, 1000000)
        self.columns.setValue(2)
        for title, field in (
            ("Name", self.name),
            ("Type", self.kind),
            ("Function", self.function),
            ("Initial value", self.value),
            ("X coordinates", self.x),
            ("Y coordinates", self.y),
            ("Columns", self.columns),
            ("Rows", self.rows),
        ):
            self.form.addRow(title, field)
        self.error = QLabel()
        self.error.setTextFormat(Qt.PlainText)
        self.error.setWordWrap(True)
        self.form.addRow(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Add entry")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)
        self.kind.currentIndexChanged.connect(self.update_fields)
        self.update_fields()

    def update_fields(self):
        cls = self.kind.currentData()
        self.form.setRowVisible(self.function, cls is not dcm.Function)
        self.form.setRowVisible(self.value, cls not in (dcm.Function, dcm.Distribution))
        self.form.setRowVisible(self.x, issubclass(cls, (dcm.Curve, dcm.Map, dcm.Distribution)))
        self.form.setRowVisible(self.y, issubclass(cls, dcm.Map))
        self.form.setRowVisible(self.columns, cls is dcm.Block)
        self.form.setRowVisible(self.rows, cls is dcm.Block)
        self.error.clear()
        self.adjustSize()

    def create_entry(self):
        name = self.name.text().strip()
        cls = self.kind.currentData()
        if not name or any(c in name for c in '"\r\n'):
            raise ValueError("Enter a name without double quotes or line breaks.")
        if name in (self.doc.functions if cls is dcm.Function else self.doc):
            raise ValueError("This name already exists.")
        if cls is dcm.Function:
            return cls(name)
        function = self.function.currentData()
        if cls is dcm.Distribution:
            return cls(name, x=coordinates(self.x.text()), function=function)
        if cls is dcm.TextString:
            return cls(name, text=self.value.text(), function=function)
        value = dcm.DcmParser.convert_value(self.value.text())
        if cls is dcm.Parameter:
            return cls(name, value=value, function=function)
        axes = {}
        if cls is dcm.Block:
            width, height = self.columns.value(), self.rows.value()
        else:
            axes["x"] = coordinates(self.x.text())
            if issubclass(cls, dcm.Map):
                axes["y"] = coordinates(self.y.text())
            width, height = len(axes["x"]), len(axes.get("y", [0]))
        if width * height > 1_000_000:
            raise ValueError("Create an array with at most one million cells.")
        values = [value] * width
        if height > 1 or "y" in axes:
            values = [values] * height
        return cls(name, values=values, function=function, **axes)

    def accept(self):
        try:
            self.entry = self.create_entry()
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        super().accept()
