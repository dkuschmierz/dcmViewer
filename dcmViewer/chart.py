import dcmReader as dcm
import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from .data import label


def draw(fig, entry):
    x = np.asarray(entry.x, dtype=float)
    values = np.asarray(entry.values, dtype=float)
    if not x.size or not values.size:
        raise ValueError("Empty coordinates or values")
    value_label = label("Value", entry.unit)
    if isinstance(entry, dcm.Map):
        y = np.asarray(entry.y, dtype=float)
        if values.shape != (len(y), len(x)):
            raise ValueError("Map dimensions do not match coordinates")
        ax = fig.add_subplot(projection="3d")
        xx, yy = np.meshgrid(x, y)
        if min(values.shape) > 1:
            artist = ax.plot_surface(
                xx, yy, values, cmap="viridis", edgecolor="#18335450", linewidth=0.45, rcount=150, ccount=150
            )
        else:
            artist = ax.scatter(xx, yy, values, c=values.ravel(), cmap="viridis")
            ax.plot(xx.ravel(), yy.ravel(), values.ravel(), color="#147e89")
        ax.set_ylabel(label("Y", entry.unit_y))
        ax.view_init(28, -55)
        fig.colorbar(artist, ax=ax, shrink=0.62, pad=0.12, label=value_label)
    else:
        ax = fig.add_subplot()
        ax.plot(
            x,
            values,
            color="#087f85",
            linewidth=2.2,
            marker="o",
            markeredgecolor="white",
            markersize=7,
            markevery=max(1, len(x) // 150),
        )
        ax.set_ylabel(value_label)
        ax.grid(color="#e0e8ef")
        ax.spines[["top", "right"]].set_visible(False)
        ax.margins(0.08)
    ax.set_xlabel(label("X", entry.unit_x))
    ax.tick_params(labelsize=9)


class Chart(QWidget):
    def __init__(self, entry, parent=None):
        super().__init__(parent)
        self.entry = entry
        fig = Figure(figsize=(5, 4), layout="constrained")
        draw(fig, entry)
        self.canvas = FigureCanvasQTAgg(fig)
        layout = QVBoxLayout(self)
        self.toolbar = NavigationToolbar2QT(self.canvas, self, coordinates=False)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, 1)
        if parent is None:
            self.toolbar.addAction("Detach", self.detach)
            self.toolbar.addAction("Full screen", lambda: self.detach(True))
        else:
            self.toolbar.addAction("Toggle full screen", parent.toggle)

    def refresh(self):
        fig = self.canvas.figure
        fig.clear()
        draw(fig, self.entry)
        self.toolbar.update()
        self.canvas.draw_idle()

    def detach(self, fullscreen=False):
        window = PlotWindow(self.entry, self.window())
        if fullscreen:
            window.showFullScreen()
        else:
            window.show()


class PlotWindow(QDialog):
    def __init__(self, entry, owner):
        super().__init__(owner, Qt.Window)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(entry.name)
        self.resize(960, 720)
        layout = QVBoxLayout(self)
        layout.addWidget(Chart(entry, self))
        QShortcut("F11", self, activated=self.toggle)

    def toggle(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def reject(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            super().reject()
