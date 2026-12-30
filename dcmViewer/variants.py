"""Edit numeric and text VAR records in their original order."""

import math

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def parse_value(text, numeric):
    if "\n" in text or "\r" in text:
        raise ValueError("Variant values must fit on one line.")
    if not numeric:
        return text
    try:
        return int(text)
    except ValueError:
        try:
            number = float(text)
            if math.isfinite(number):
                return number
        except ValueError:
            pass
    raise ValueError("Enter a finite number for this variant.")


def check_name(name, variants):
    if not name or any(c in name for c in "=\r\n"):
        raise ValueError("Enter a variant name without '=' or line breaks.")
    if name in variants:
        raise ValueError("This variant name already exists.")


class Variants(QWidget):
    changed = Signal()
    invalid = Signal(str)

    def __init__(self, variants):
        super().__init__()
        self.variants = variants
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Name", "Type", "Value"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(1, 80)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(120)
        layout.addWidget(self.table)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.add = QPushButton("Add variant")
        self.delete = QPushButton("Delete variant")
        self.delete.setEnabled(False)
        buttons.addWidget(self.add)
        buttons.addWidget(self.delete)
        buttons.addStretch()
        for name, value in variants.items():
            self.append_row(name, value)
        self.add.clicked.connect(self.add_variant)
        self.delete.clicked.connect(self.delete_variant)
        self.table.itemSelectionChanged.connect(lambda: self.delete.setEnabled(bool(self.table.selectedItems())))
        self.table.cellChanged.connect(self.edit_cell)

    def append_row(self, name, value):
        with QSignalBlocker(self.table):
            row = self.table.rowCount()
            self.table.insertRow(row)
            kind = QTableWidgetItem("Text" if isinstance(value, str) else "Number")
            kind.setFlags(kind.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 0, QTableWidgetItem(name))
            self.table.setItem(row, 1, kind)
            self.table.setItem(row, 2, QTableWidgetItem(str(value)))

    def edit_cell(self, row, column):
        name = list(self.variants)[row]
        old = self.variants[name]
        item = self.table.item(row, column)
        with QSignalBlocker(self.table):
            try:
                if column == 0:
                    new = item.text().strip()
                    item.setText(new)
                    if new == name:
                        return
                    check_name(new, self.variants)
                    pairs = list(self.variants.items())
                    pairs[row] = (new, old)
                    self.variants.clear()
                    self.variants.update(pairs)
                elif column == 2:
                    value = parse_value(item.text(), not isinstance(old, str))
                    self.variants[name] = value
                    item.setText(str(value))
                else:
                    return
            except ValueError as error:
                item.setText(name if column == 0 else str(old))
                self.invalid.emit(str(error))
                return
        self.changed.emit()

    def add_variant(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add variant")
        form = QFormLayout(dialog)
        name = QLineEdit()
        kind = QComboBox()
        kind.addItems(["Number", "Text"])
        value = QLineEdit()
        error = QLabel()
        form.addRow("Name", name)
        form.addRow("Type", kind)
        form.addRow("Value", value)
        form.addRow(error)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)

        def accept():
            key = name.text().strip()
            try:
                check_name(key, self.variants)
                parsed = parse_value(value.text(), kind.currentIndex() == 0)
            except ValueError as exc:
                error.setText(str(exc))
                return
            self.variants[key] = parsed
            self.append_row(key, parsed)
            self.table.setCurrentCell(self.table.rowCount() - 1, 2)
            self.changed.emit()
            dialog.accept()

        buttons.accepted.connect(accept)
        buttons.rejected.connect(dialog.reject)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.open()

    def delete_variant(self):
        selected = self.table.selectionModel().selectedRows()
        if selected:
            row = selected[0].row()
            del self.variants[self.table.item(row, 0).text()]
            self.table.removeRow(row)
            self.changed.emit()
