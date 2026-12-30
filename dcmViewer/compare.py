"""Aligned read-only comparison of two DCM documents."""

from collections import Counter
from dataclasses import dataclass

import dcmReader as dcm
from dcmReader.comparison import changes, equal
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSplitter,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .chart import Chart, OverlayWindow
from .data import KINDS, Grid, label, summary
from .theme import INK, icon

AMBER = "#fff0cb"
GREEN = "#d6f4e4"
RED = "#ffe1dd"


def indexed(doc):
    counts = Counter()
    result = {}
    for entry in (*doc, *doc.functions):
        key = (isinstance(entry, dcm.Function), entry.name)
        counts[key] += 1
        result[(*key, counts[key])] = entry
    return result


def fields(entry):
    if entry is None:
        return ["—"] * 5
    unit = entry.unit_x if isinstance(entry, dcm.Distribution) else getattr(entry, "unit", "")
    return [KINDS[type(entry)], summary(entry), unit or "", entry.function or "", entry.description or ""]


@dataclass
class Pair:
    name: str
    entries: tuple
    status: str
    color: str
    search: str
    show_metadata: bool


def compare(left, right):
    a, b = indexed(left), indexed(right)
    for key in dict.fromkeys((*a, *b)):
        first, second = a.get(key), b.get(key)
        _, name, number = key
        if number > 1:
            name += f"  ({number})"
        show_metadata = False
        if first is None:
            status, color = "Added", GREEN
        elif second is None:
            status, color = "Removed", RED
        else:
            diff = changes(first, second, 0, 0)
            status = ", ".join(sorted(diff)).replace("_", " ").capitalize()
            color = AMBER if diff else ""
            show_metadata = bool(diff) and diff.isdisjoint({"values", "shape", "coordinates", "type"})
        search = " ".join([name, status, *fields(first), *fields(second)]).casefold()
        yield Pair(name, (first, second), status, color, search, show_metadata)


def item(text, color=""):
    cell = QStandardItem(text)
    cell.setToolTip(text)
    if color:
        cell.setBackground(QColor(color))
        cell.setForeground(QColor(INK))
    return cell


def metadata(entry):
    if entry is None:
        return {}
    result = {"Type": KINDS[type(entry)]}
    for key, value in entry.attrs.items():
        if key != "variants" and value is not None:
            result[key.strip("_").replace("_", " ").capitalize()] = value
    for key, value in entry.variants.items():
        result[f"Variant · {key}"] = value
    if entry.extra_lines:
        result["Extra lines"] = "\n".join(entry.extra_lines)
    return result


class ComparedGrid(Grid):
    def __init__(self, entry, other):
        super().__init__(entry)
        self.other = Grid(other) if other is not None and not isinstance(other, dcm.Function) else None

    def flags(self, index):
        return Qt.ItemIsSelectable | Qt.ItemIsEnabled

    def data(self, index, role):
        if index.isValid() and role in (Qt.BackgroundRole, Qt.ForegroundRole) and self.other:
            row, col = index.row(), index.column()
            if not equal(self.cell(row, col), self.other.cell(row, col)):
                return QColor(AMBER if role == Qt.BackgroundRole else INK)
        return super().data(index, role)

    def headerData(self, section, orientation, role):
        text = super().headerData(section, orientation, role)
        if role == Qt.DisplayRole and isinstance(self.entry, dcm.Map) and self.other:
            axis = self.horizontal if orientation == Qt.Horizontal else self.vertical
            other = self.other.horizontal if orientation == Qt.Horizontal else self.other.vertical
            if section < len(axis) and (section >= len(other) or not equal(axis[section], other[section])):
                return f"Δ {text}"
        return text


def table_view():
    table = QTableView()
    table.setEditTriggers(QTableView.NoEditTriggers)
    table.verticalHeader().hide()
    table.setSelectionMode(QTableView.SingleSelection)
    table.setSelectionBehavior(QTableView.SelectRows)
    table.setShowGrid(False)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    table.verticalHeader().setDefaultSectionSize(32)
    return table


def sync_scroll(left, right):
    for bar in ("verticalScrollBar", "horizontalScrollBar"):
        a, b = getattr(left, bar)(), getattr(right, bar)()
        a.valueChanged.connect(b.setValue)
        b.valueChanged.connect(a.setValue)


class Comparison(QSplitter):
    def __init__(self, left, right, paths):
        super().__init__(Qt.Vertical)
        self.setHandleWidth(12)
        self.paths = paths
        self.pairs = list(compare(left, right))
        self.tables = []
        self.tabs = []
        self.current = None
        top, bottom = QWidget(), QWidget()
        upper, lower = QHBoxLayout(top), QHBoxLayout(bottom)
        for layout in (upper, lower):
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(14)
        self.addWidget(top)
        self.addWidget(bottom)
        self.setSizes([320, 400])
        for side, path in enumerate(paths):
            column = QVBoxLayout()
            upper.addLayout(column, 1)
            title = QLabel()
            title.setTextFormat(Qt.PlainText)
            title.setText(f"{'Original' if side == 0 else 'Comparison'}  ·  {path.name}")
            title.setToolTip(str(path))
            title.setObjectName("fileTitle")
            column.addWidget(title)
            table = table_view()
            table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
            table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
            table.setModel(QStandardItemModel(table))
            table.selectionModel().currentRowChanged.connect(self.select)
            column.addWidget(table)
            self.tables.append(table)
            tabs = QTabWidget()
            lower.addWidget(tabs, 1)
            self.tabs.append(tabs)
        sync_scroll(*self.tables)
        for side, tabs in enumerate(self.tabs):
            tabs.currentChanged.connect(lambda index, side=side: self.sync_tab(side, index))

    def sync_tab(self, side, index):
        if index < 0:
            return
        source, target = self.tabs[side], self.tabs[1 - side]
        key = source.tabText(index).split()[0]
        for i in range(target.count()):
            if target.tabText(i).split()[0] == key:
                target.setCurrentIndex(i)
                break

    def apply_filter(self, text, only_differences):
        previous = self.current
        self.current = None
        self.visible = [p for p in self.pairs if (p.status or not only_differences) and text.casefold() in p.search]
        selected = 0
        for side, table in enumerate(self.tables):
            model = table.model()
            with QSignalBlocker(table.selectionModel()):
                model.setRowCount(0)
                if not model.columnCount():
                    model.setHorizontalHeaderLabels(
                        ["Name", "Difference", "Type", "Value / shape", "Unit", "Function", "Description"]
                    )
                    for i, width in enumerate([185, 125, 95, 110, 60, 170, 250]):
                        table.setColumnWidth(i, width)
                for row, pair in enumerate(self.visible):
                    if pair is previous:
                        selected = row
                    entry = pair.entries[side]
                    values = [pair.name, pair.status if entry is not None else "Missing", *fields(entry)]
                    model.appendRow([item(value, pair.color) for value in values])
        if self.visible:
            self.tables[0].selectRow(selected)
        else:
            self.display(None)

    def select(self, index):
        if not index.isValid():
            return
        row = index.row()
        pair = self.visible[row]
        if pair is self.current:
            return
        self.current = pair
        for table in self.tables:
            if table.currentIndex().row() != row:
                table.selectRow(row)
        self.display(pair)

    def display(self, pair):
        grids, details, charts = [], [], []
        for side, tabs in enumerate(self.tabs):
            with QSignalBlocker(tabs):
                while tabs.count():
                    page = tabs.widget(0)
                    tabs.removeTab(0)
                    page.deleteLater()
                if pair is None:
                    tabs.addTab(QLabel("No matching entries", alignment=Qt.AlignCenter), "Details")
                    continue
                entry, other = pair.entries[side], pair.entries[1 - side]
                if entry is None:
                    tabs.addTab(QLabel("Entry missing from this file", alignment=Qt.AlignCenter), "Details")
                    continue
                if not isinstance(entry, dcm.Function):
                    table = QTableView()
                    grid = ComparedGrid(entry, other)
                    grid.setParent(table)
                    table.setModel(grid)
                    table.setEditTriggers(QTableView.NoEditTriggers)
                    if grid.cols <= 3:
                        table.horizontalHeader().setStretchLastSection(True)
                    tabs.addTab(table, label("Values", getattr(entry, "unit", None)))
                    grids.append(table)
                if isinstance(entry, (dcm.Map, dcm.Curve)):
                    try:
                        chart = Chart(entry)
                        charts.append(chart)
                        tabs.addTab(chart, "Graph")
                    except (ValueError, TypeError, OverflowError) as error:
                        tabs.addTab(QLabel(str(error)), "Graph")
                table = table_view()
                model = QStandardItemModel(table)
                model.setHorizontalHeaderLabels(["Detail", "Value"])
                a, b = metadata(entry), metadata(other)
                for key in sorted(a.keys() | b.keys()):
                    color = AMBER if a.get(key) != b.get(key) else ""
                    model.appendRow([item(key, color), item(str(a.get(key, "—")), color)])
                table.setModel(model)
                table.setColumnWidth(0, 170)
                table.horizontalHeader().setStretchLastSection(True)
                table.resizeRowsToContents()
                tabs.addTab(table, "Details")
                details.append(table)
                for i in range(tabs.count()):
                    tabs.setTabIcon(i, icon(tabs.tabText(i).split()[0].lower()))
                if pair.show_metadata:
                    tabs.setCurrentWidget(table)
        if len(charts) == 2 and isinstance(charts[0].entry, dcm.Map) == isinstance(charts[1].entry, dcm.Map):
            for chart in charts:
                chart.toolbar.addAction("Overlay", self.overlay)
        if len(details) == 2:
            for row in range(details[0].model().rowCount()):
                height = max(t.rowHeight(row) for t in details)
                for table in details:
                    table.setRowHeight(row, height)
        for views in (grids, details):
            if len(views) == 2:
                sync_scroll(*views)

    def overlay(self):
        window = OverlayWindow(self.current, self.paths, self.window())
        window.show()
