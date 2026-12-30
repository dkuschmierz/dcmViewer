import dcmReader as dcm
import numpy as np
from PySide6.QtCore import QAbstractTableModel, Qt, Signal

KINDS = {
    getattr(dcm, name): name
    for name in (
        "Parameter",
        "TextString",
        "Block",
        "Curve",
        "FixedCurve",
        "GroupCurve",
        "Map",
        "FixedMap",
        "GroupMap",
        "Distribution",
        "Function",
    )
}


def summary(entry):
    if isinstance(entry, dcm.Function):
        return entry.version or ""
    if isinstance(entry, dcm.Distribution):
        return f"{len(entry.x)} points"
    if entry.ndim == 0:
        return str(entry.values.item())
    return " × ".join(map(str, entry.shape))


def label(name, unit):
    return f"{name} [{unit}]" if unit else name


class Grid(QAbstractTableModel):
    """Expose the underlying arrays without creating a Qt item for every cell."""

    invalid = Signal(str)

    def __init__(self, entry):
        super().__init__()
        self.entry = entry
        self._bind()

    def _bind(self):
        entry = self.entry
        self.horizontal = self.vertical = ()
        self.columns = None
        values = entry.values
        if isinstance(entry, dcm.Parameter):
            self.horizontal = ["Value"]
        if isinstance(entry, (dcm.Curve, dcm.Distribution)):
            self.columns = [entry.x]
            self.horizontal = [label("X", entry.unit_x)]
            if isinstance(entry, dcm.Curve):
                self.columns.append(values)
                self.horizontal.append(label("Value", entry.unit))
            self.rows = max(map(len, self.columns))
            self.cols = len(self.columns)
        else:
            if isinstance(entry, dcm.Map):
                self.horizontal, self.vertical = entry.x, entry.y
            if values.ndim == 1 and values.size and isinstance(values[0], np.ndarray):
                self.matrix = values
                self.cols = max(map(len, values))
            else:
                self.matrix = np.atleast_2d(values)
                self.cols = self.matrix.shape[1]
            self.rows = len(self.matrix)

    def refresh_units(self):
        self._bind()
        if self.cols:
            self.headerDataChanged.emit(Qt.Horizontal, 0, self.cols - 1)

    def rowCount(self, parent=None):
        return self.rows

    def columnCount(self, parent=None):
        return self.cols

    def headerData(self, section, orientation, role):
        if role == Qt.DisplayRole:
            axis = self.horizontal if orientation == Qt.Horizontal else self.vertical
            return str(axis[section]) if section < len(axis) else f"#{section + 1}"

    def data(self, index, role):
        if index.isValid() and role in (Qt.DisplayRole, Qt.ToolTipRole, Qt.EditRole):
            value = self.cell(index.row(), index.column())
            if value is not None:
                return str(value)

    def cell(self, row, col):
        if row >= self.rows or col >= self.cols:
            return None
        if self.columns is not None:
            vector, pos = self.columns[col], row
        else:
            vector, pos = self.matrix[row], col
        if pos < len(vector):
            return vector[pos]
        return None

    def flags(self, index):
        flags = super().flags(index)
        if self.data(index, Qt.EditRole) is not None:
            flags |= Qt.ItemIsEditable
        return flags

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.EditRole or self.data(index, role) is None:
            return False
        row, col = index.row(), index.column()
        entry = self.entry
        axis = self.columns is not None and col == 0
        array = entry.x if axis else entry.values
        position = (row,) if self.columns is not None else (row, col)
        if array.ndim == 0:
            position = ()
        elif array.ndim == 1 and self.columns is None:
            if isinstance(array[row], np.ndarray):
                array = array[row]
                position = (col,)
            else:
                position = (col,)
        old = array[position]
        text = str(value)
        if isinstance(old, str):
            if "\n" in text or "\r" in text:
                self.invalid.emit("DCM text must fit on one line.")
                return False
            new = text
        else:
            try:
                new = int(text)
            except ValueError:
                try:
                    new = float(text)
                    if not np.isfinite(new):
                        raise ValueError
                except ValueError:
                    self.invalid.emit("Enter a finite number. The previous value was kept.")
                    return False
        if new == old:
            return True

        # Object storage allows longer strings and fractional edits to integer arrays.
        if array.dtype != object:
            widened = array.astype(object)
            if axis:
                entry.coords = (widened,)
            elif array is entry.values:
                entry.values = widened
            else:
                entry.values[row] = widened
            array = widened
            self._bind()
        array[position] = new
        self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.EditRole])
        return True
