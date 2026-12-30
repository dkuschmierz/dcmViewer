import sys
from pathlib import Path

import dcmReader as dcm
from PySide6.QtCore import QSignalBlocker, QSortFilterProxyModel, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStyle,
    QTableView,
    QTabWidget,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .chart import Chart
from .compare import Comparison
from .data import KINDS, Grid, label, summary
from .details import Details
from .entries import AddEntry, without_entry
from .theme import STYLE, TEAL, icon


def heading(text):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
    widget.setObjectName("heading")
    return widget


class Viewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("dcmViewer")
        self.resize(1280, 780)
        self.setStyleSheet(STYLE)
        body = QWidget()
        body.setObjectName("workspace")
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(18, 16, 18, 8)
        layout.setSpacing(12)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.search = QLineEdit(placeholderText="Filter entries…", clearButtonEnabled=True)
        self.search.addAction(icon("search"), QLineEdit.LeadingPosition)
        self.search.setMinimumWidth(240)
        top.addWidget(self.search, 1)
        self.comparison = None
        self.only_diff = QCheckBox("Differences only")
        self.only_diff.hide()
        self.only_diff.toggled.connect(lambda: self.filter_rows(self.search.text()))
        top.addWidget(self.only_diff)
        self.compare_button = QPushButton("Compare…")
        self.compare_button.setEnabled(False)
        self.compare_button.clicked.connect(self.choose_comparison)
        self.exit_button = QPushButton("Close comparison")
        self.exit_button.clicked.connect(self.end_comparison)
        self.exit_button.hide()
        open_button = QPushButton("Open DCM…")
        open_button.clicked.connect(self.choose)
        self.save_button = QPushButton("Save")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self.save)
        open_button.setObjectName("primary")
        open_button.setIcon(icon("open", "white"))
        self.save_button.setIcon(icon("save"))
        self.compare_button.setIcon(icon("compare"))
        self.exit_button.setIcon(icon("close"))
        for button in (self.exit_button, open_button, self.compare_button, self.save_button):
            top.addWidget(button, 0, Qt.AlignVCenter)
        self.save_button.setMinimumWidth(open_button.sizeHint().width())
        self.save_shortcut = QShortcut(QKeySequence.Save, self, activated=self.save)
        QShortcut(QKeySequence.Open, self, activated=self.choose)
        QShortcut(QKeySequence.Find, self, activated=self.search.setFocus)

        self.welcome = QWidget()
        intro = QVBoxLayout(self.welcome)
        intro.setSpacing(14)
        intro.addStretch()
        symbol = QLabel()
        symbol.setPixmap(icon("graph", TEAL).pixmap(48, 48))
        intro.addWidget(symbol, 0, Qt.AlignCenter)
        intro.addWidget(heading("Open a calibration file"), 0, Qt.AlignCenter)
        hint = QLabel("Explore values, plot curves and maps, or compare two DCM files.")
        hint.setObjectName("muted")
        intro.addWidget(hint, 0, Qt.AlignCenter)
        start = QPushButton("Choose file…")
        start.setObjectName("primary")
        start.clicked.connect(self.choose)
        intro.addWidget(start, 0, Qt.AlignCenter)
        intro.addStretch()
        layout.addWidget(self.welcome, 1)
        self.editor = splitter = QSplitter()
        splitter.hide()
        splitter.setHandleWidth(14)
        layout.addWidget(splitter, 1)
        self.table = QTreeView()
        browser = QWidget()
        browser_layout = QVBoxLayout(browser)
        browser_layout.setContentsMargins(0, 0, 0, 0)
        self.filename = heading("")
        browser_layout.addWidget(self.filename)
        browser_layout.addWidget(self.table)
        self.table.header().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setIndentation(16)
        actions = QHBoxLayout()
        browser_layout.addLayout(actions)
        self.add_button = QPushButton("Add entry…")
        self.remove_button = QPushButton("Remove entry")
        self.add_button.setIcon(icon("add"))
        self.remove_button.setIcon(icon("remove"))
        self.remove_button.setObjectName("remove")
        self.add_button.clicked.connect(self.add_entry)
        self.remove_button.clicked.connect(self.remove_entry)
        for action in (self.add_button, self.remove_button):
            action.setEnabled(False)
            actions.addWidget(action)
        actions.addStretch()
        splitter.addWidget(browser)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.SingleSelection)
        self.table.setEditTriggers(QTableView.NoEditTriggers)
        self.table.setUniformRowHeights(True)
        self.table.setAlternatingRowColors(True)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setRecursiveFilteringEnabled(True)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.table.setModel(self.proxy)
        self.table.header().setSortIndicator(-1, Qt.AscendingOrder)
        self.table.setSortingEnabled(True)
        self.table.selectionModel().currentRowChanged.connect(self.inspect)
        self.search.textChanged.connect(self.filter_rows)

        panel = QWidget()
        splitter.addWidget(panel)
        splitter.setSizes([620, 620])
        details = QVBoxLayout(panel)
        details.setContentsMargins(0, 0, 0, 0)
        self.title = heading("Open a DCM file to explore its entries")
        details.addWidget(self.title)
        self.tabs = QTabWidget()
        details.addWidget(self.tabs)
        self.tabs.hide()

        details.setStretch(1, 1)
        self.total = 0
        self.count = QLabel()
        self.statusBar().addPermanentWidget(self.count)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open calibration", "", "DCM files (*.dcm *.DCM);;All files (*)")
        if path:
            self.load(path)

    def commit_editor(self):
        editor = QApplication.focusWidget()
        if editor and self.tabs.isAncestorOf(editor):
            editor.clearFocus()

    def save(self):
        if not self.save_button.isEnabled():
            return False
        self.commit_editor()
        target = self.path
        answer = QMessageBox.question(
            self,
            "Save DCM",
            f"Overwrite the loaded file?\n{target}",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if answer == QMessageBox.No:
            filename, _ = QFileDialog.getSaveFileName(
                self, "Save DCM as", str(target.with_name(target.stem + "_edited.dcm")), "DCM files (*.dcm)"
            )
            if not filename:
                return False
            target = Path(filename)
        elif answer != QMessageBox.Yes:
            return False
        try:
            self.doc.write(target, encoding=self.encoding)
        except (OSError, ValueError, dcm.DcmError) as error:
            QMessageBox.warning(self, "Cannot save DCM", str(error))
            return False
        for entry in self.modified:
            self.baseline[entry] = str(entry)
            self.mark(entry, False)
        self.modified.clear()
        self.removed = 0
        self.path = target
        self.filename.setText(target.name)
        self.filename.setToolTip(str(target))
        self.setWindowTitle(f"{target.name}[*] — dcmViewer")
        self.setWindowModified(False)
        self.statusBar().showMessage(f"Saved {target}", 5000)
        return True

    def can_leave(self):
        self.commit_editor()
        if not self.isWindowModified():
            return True
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            f"Save changes to {self.path.name}?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        return answer == QMessageBox.Discard or (answer == QMessageBox.Save and self.save())

    def closeEvent(self, event):
        if self.can_leave():
            event.accept()
        else:
            event.ignore()

    def read_file(self, path):
        try:
            try:
                encoding = "utf-8"
                doc = dcm.load(path)
            except UnicodeDecodeError:
                encoding = "cp1252"
                doc = dcm.load(path, encoding=encoding)
        except (OSError, ValueError, dcm.DcmError) as error:
            QMessageBox.warning(self, "Cannot open DCM", str(error))
            return

        return doc, encoding

    def choose_comparison(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Compare with", str(self.path.parent), "DCM files (*.dcm *.DCM);;All files (*)"
        )
        if path:
            self.compare(path)

    def compare(self, path):
        self.commit_editor()
        result = self.read_file(path)
        if result is None:
            return
        if self.comparison is None:
            self.original_search = self.search.text()
            self.original_count = self.count.text()
            self.editor.hide()
            self.only_diff.setChecked(False)
            self.only_diff.show()
            self.exit_button.show()
            self.save_button.hide()
            self.save_shortcut.setEnabled(False)
            with QSignalBlocker(self.search):
                self.search.clear()
        else:
            self.comparison.hide()
            self.comparison.deleteLater()
        self.comparison = Comparison(self.doc, result[0], (self.path, Path(path)))
        self.centralWidget().layout().addWidget(self.comparison, 1)
        self.filter_rows(self.search.text())
        self.statusBar().showMessage("Read-only comparison  ·  Amber: changed    Green: added    Red: removed")

    def end_comparison(self):
        if self.comparison is None:
            return
        self.comparison.hide()
        self.comparison.deleteLater()
        self.comparison = None
        self.only_diff.hide()
        self.exit_button.hide()
        self.save_button.show()
        self.save_shortcut.setEnabled(True)
        self.editor.show()
        with QSignalBlocker(self.search):
            self.search.setText(self.original_search)
        self.count.setText(self.original_count)
        self.update_dirty()

    def load(self, path):
        if not self.can_leave():
            return
        result = self.read_file(path)
        if result is None:
            return
        self.end_comparison()
        doc, encoding = result
        self.search.clear()
        self.doc, self.path, self.encoding = doc, Path(path), encoding
        self.compare_button.setEnabled(True)
        self.modified = set()
        self.baseline = {}
        self.removed = 0
        self.statusBar().clearMessage()
        self.welcome.hide()
        self.editor.show()
        self.filename.setText(self.path.name)
        self.filename.setToolTip(str(self.path))
        self.setWindowTitle(f"{self.path.name}[*] — dcmViewer")
        self.setWindowModified(False)
        self.save_button.setEnabled(True)
        self.add_button.setEnabled(True)
        self.rebuild()

    def rebuild(self, focus=None):
        doc = self.doc
        model = QStandardItemModel()
        model.setHorizontalHeaderLabels(["Name", "Type", "Value / shape", "Unit", "Function", "Description"])
        root = model.invisibleRootItem()
        groups = {}
        rows = {}
        for entry in (*doc.functions, *doc):
            unit = entry.unit_x if isinstance(entry, dcm.Distribution) else getattr(entry, "unit", "")
            fields = (entry.name, KINDS[type(entry)], summary(entry), unit, entry.function, entry.description)
            items = [QStandardItem(field or "") for field in fields]
            for item in items:
                item.setToolTip(item.text())
            rows[entry] = items
            items[0].setData(entry, Qt.UserRole)
            if isinstance(entry, dcm.Function):
                font = items[0].font()
                font.setBold(True)
                items[0].setFont(font)
                groups.setdefault(entry.name, items[0])
                root.appendRow(items)
            else:
                groups.get(entry.function, root).appendRow(items)
        self.rows, self.groups = rows, groups
        for entry in self.modified:
            self.mark(entry, True)
        self.total = len(doc) + len(doc.functions)
        self.table.setRootIsDecorated(bool(groups))
        self.proxy.setSourceModel(model)
        self.model = model
        for column, width in enumerate([265, 105, 123, 65, 200, 300]):
            self.table.setColumnWidth(column, width)
        self.filter_rows(self.search.text())
        if focus is not None:
            self.table.setCurrentIndex(self.proxy.mapFromSource(rows[focus][0].index()))

    def selected_entry(self):
        return self.table.currentIndex().siblingAtColumn(0).data(Qt.UserRole)

    def add_entry(self):
        self.commit_editor()
        current = self.selected_entry()
        function = current.name if isinstance(current, dcm.Function) else getattr(current, "function", None)
        dialog = AddEntry(self, self.doc, function)
        dialog.accepted.connect(lambda: self.insert_entry(dialog.entry))
        dialog.open()

    def insert_entry(self, entry):
        self.doc.add(entry)
        self.baseline[entry] = None
        self.modified.add(entry)
        self.search.clear()
        self.rebuild(entry)
        self.update_dirty()

    def remove_entry(self):
        self.commit_editor()
        entry = self.selected_entry()
        if entry is None:
            return
        assigned = []
        if isinstance(entry, dcm.Function) and len(self.doc.functions.get_all(entry.name)) == 1:
            assigned = [e for e in self.doc if e.function == entry.name]
        message = f"Remove {KINDS[type(entry)]} “{entry.name}” from this DCM?"
        if assigned:
            message += f"\nThe {len(assigned)} assigned entries will be kept and unassigned."
        if (
            QMessageBox.question(self, "Remove entry", message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            != QMessageBox.Yes
        ):
            return
        self.doc = without_entry(self.doc, entry)
        for child in assigned:
            if child not in self.baseline:
                self.baseline[child] = str(child)
            child.function = None
            self.track(child)
        if self.baseline.pop(entry) is not None:
            self.removed += 1
        self.modified.discard(entry)
        self.rebuild()
        self.update_dirty()

    def update_dirty(self):
        count = len(self.modified) + self.removed
        self.setWindowModified(bool(count))
        self.statusBar().showMessage(f"{count} unsaved changes" if count else "")

    def filter_rows(self, text):
        if self.comparison is not None:
            view = self.comparison
            view.apply_filter(text, self.only_diff.isChecked())
            changed = sum(bool(pair.status) for pair in view.pairs)
            self.count.setText(f"{len(view.visible)} of {len(view.pairs)} entries  ·  {changed} differences")
            return
        self.proxy.setFilterFixedString(text)
        count = self.proxy.rowCount()
        if self.table.rootIsDecorated():
            self.table.expandAll()
            count += sum(self.proxy.rowCount(self.proxy.index(i, 0)) for i in range(count))
        self.count.setText(f"{count} of {self.total} entries")
        if count:
            first = self.proxy.index(0, 0)
            if self.proxy.rowCount(first):
                first = self.proxy.index(0, 0, first)
            self.table.setCurrentIndex(first)
        else:
            self.inspect(self.proxy.index(-1, -1))

    def inspect(self, index):
        self.remove_button.setEnabled(index.isValid())
        while self.tabs.count():
            page = self.tabs.widget(0)
            self.tabs.removeTab(0)
            page.deleteLater()
        self.tabs.setVisible(index.isValid())
        if not index.isValid():
            self.title.setText("No entries to display")
            return
        entry = index.siblingAtColumn(0).data(Qt.UserRole)
        if entry not in self.baseline:
            self.baseline[entry] = str(entry)
        self.title.setText(entry.name)
        if isinstance(entry, (dcm.Map, dcm.Curve)):
            try:
                self.tabs.addTab(Chart(entry), "Graph")
            except (TypeError, ValueError, OverflowError) as error:
                self.statusBar().showMessage(f"Graph unavailable — {error}", 8000)
        if not isinstance(entry, dcm.Function):
            table = QTableView()
            grid = Grid(entry)
            grid.dataChanged.connect(lambda: self.edited(entry, "values"))
            grid.invalid.connect(lambda message: self.statusBar().showMessage(message, 6000))
            grid.setParent(table)
            table.setModel(grid)
            table.setAlternatingRowColors(True)
            table.setEditTriggers(
                QTableView.DoubleClicked
                | QTableView.EditKeyPressed
                | QTableView.AnyKeyPressed
                | QTableView.SelectedClicked
            )
            if isinstance(entry, dcm.Parameter):
                table.verticalHeader().setDefaultSectionSize(46)
            if grid.cols <= 3:
                table.horizontalHeader().setStretchLastSection(True)
            if isinstance(entry, dcm.Map):
                table.setToolTip(f"Columns: {label('X', entry.unit_x)}   Rows: {label('Y', entry.unit_y)}")
            self.tabs.addTab(table, label("Values", getattr(entry, "unit", None)))
        metadata = Details(entry, self.groups)
        metadata.changed.connect(lambda key: self.edited(entry, key))
        metadata.invalid.connect(lambda message: self.statusBar().showMessage(message, 6000))
        self.tabs.addTab(metadata, "Details")
        for i in range(self.tabs.count()):
            self.tabs.setTabIcon(i, icon(self.tabs.tabText(i).split()[0].lower()))

    def mark(self, entry, dirty):
        name = self.rows[entry][0]
        name.setIcon(self.style().standardIcon(QStyle.SP_DialogSaveButton) if dirty else QIcon())
        name.setToolTip(f"{entry.name} — Unsaved changes" if dirty else entry.name)
        font = name.font()
        font.setItalic(dirty)
        name.setFont(font)

    def regroup(self, entry):
        name = self.rows[entry][0]
        root = self.model.invisibleRootItem()
        old = name.parent() or root
        new = self.groups.get(entry.function, root)
        if old is new:
            return
        with QSignalBlocker(self.table.selectionModel()):
            new.appendRow(old.takeRow(name.row()))
            index = self.proxy.mapFromSource(name.index())
            if index.isValid():
                self.table.expand(index.parent())
                self.table.setCurrentIndex(index)
        if not index.isValid():
            self.filter_rows(self.search.text())

    def track(self, entry):
        dirty = str(entry) != self.baseline[entry]
        if dirty:
            self.modified.add(entry)
        else:
            self.modified.discard(entry)

    def edited(self, entry, key):
        self.track(entry)
        self.mark(entry, entry in self.modified)
        self.update_dirty()
        row = self.rows[entry]
        if key == "function":
            self.regroup(entry)
        unit = entry.unit_x if isinstance(entry, dcm.Distribution) else getattr(entry, "unit", None)
        for item, text in zip(row[2:], (summary(entry), unit, entry.function, entry.description), strict=True):
            if item.text() != (text or ""):
                item.setText(text or "")
                item.setToolTip(item.text())
        if key.startswith("unit"):
            for i in range(self.tabs.count()):
                table = self.tabs.widget(i)
                if isinstance(table, QTableView) and table.model().entry is entry:
                    table.model().refresh_units()
                    self.tabs.setTabText(i, label("Values", getattr(entry, "unit", None)))
                    if isinstance(entry, dcm.Map):
                        table.setToolTip(f"Columns: {label('X', entry.unit_x)}   Rows: {label('Y', entry.unit_y)}")
        if key == "values" or key.startswith("unit"):
            for chart in self.findChildren(Chart):
                if chart.entry is entry:
                    chart.refresh()


def main():
    app = QApplication(sys.argv)
    viewer = Viewer()
    viewer.show()
    if len(sys.argv) > 1:
        viewer.load(sys.argv[1])
        if len(sys.argv) > 2 and viewer.compare_button.isEnabled():
            viewer.compare(sys.argv[2])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
