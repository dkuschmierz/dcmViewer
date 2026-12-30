"""Editors for metadata that dcmReader writes for each entry type."""

import dcmReader as dcm
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCompleter,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QWidget,
)

from .variants import Variants


class Details(QScrollArea):
    changed = Signal(str)
    invalid = Signal(str)

    def __init__(self, entry, functions):
        super().__init__()
        self.entry = entry
        self.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("form")
        self.form = QFormLayout(body)
        self.form.setContentsMargins(16, 16, 16, 16)
        self.form.setSpacing(10)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.setWidget(body)
        if isinstance(entry, dcm.Function):
            self.field("version", "Version")
            self.field("description", "Description")
            return

        self.field("description", "Description")
        self.field("display_name", "Display name")
        function = self.field("function", "Function")
        if functions:
            function.setCompleter(QCompleter(list(functions), function))
        for key, title in (
            ("unit_x", "X unit"),
            ("unit_y", "Y unit"),
            ("unit_values", "Value unit"),
            ("x_mapping", "X mapping"),
            ("y_mapping", "Y mapping"),
        ):
            if hasattr(entry, key):
                self.field(key, title)
        if isinstance(entry, (dcm.Parameter, dcm.Block)):
            self.field("unit", "Unit")
        self.variants = Variants(entry.variants)
        self.variants.changed.connect(lambda: self.changed.emit("variants"))
        self.variants.invalid.connect(self.invalid)
        self.form.addRow("Variants", self.variants)

        comment = QPlainTextEdit()
        comment.setObjectName("comment")
        comment.setPlainText((entry.comment or "").removesuffix("\n"))
        comment.textChanged.connect(lambda: self.update_comment(comment.toPlainText()))
        self.form.addRow("Comment", comment)

    def update_comment(self, text):
        self.entry.comment = text + "\n" if text else None
        self.changed.emit("comment")

    def field(self, key, title):
        attrs = self.entry.attrs
        original = attrs.get(key)
        editor = QLineEdit("" if original is None else str(original))
        editor.setObjectName(key)
        self.form.addRow(title, editor)

        def commit():
            old = attrs.get(key)
            text = editor.text()
            if text == ("" if old is None else str(old)):
                return
            attrs[key] = text or None
            self.changed.emit(key)

        editor.editingFinished.connect(commit)
        return editor
