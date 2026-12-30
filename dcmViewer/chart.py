import dcmReader as dcm
import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.colors import LinearSegmentedColormap, to_rgba
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .data import label
from .theme import INK, ORANGE, PATHS, TEAL, icon

SURFACE = LinearSegmentedColormap.from_list(
    "calibration", ["#203972", "#2469a2", "#008d99", "#35b99f", "#a9df8b", "#ffe192"]
)
MUTED = "#50657c"


def style_axes(ax):
    is_map = ax.name == "3d"
    axes = [ax.xaxis, ax.yaxis]
    if is_map:
        axes.append(ax.zaxis)
        ax.view_init(29, -55)
        ax.set_box_aspect((1.28, 1, 0.86), zoom=0.9)
    else:
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dce6ee", linewidth=0.8)
        ax.grid(axis="x", color="#eef2f6", linewidth=0.7)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#cddae5")
        ax.tick_params(length=0, pad=8)
        ax.margins(x=0.045, y=0.1)
    for axis in axes:
        axis.label.set(color=INK, fontsize=10)
        axis.labelpad = 3 if is_map else 10
        axis.set_tick_params(colors=MUTED, labelsize=9)
        if is_map:
            axis.set_pane_color((0.95, 0.97, 0.99, 0.75))
            axis.line.set_color("#aebfd1")
            axis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))


def shade_curve(ax, x, values):
    # Clip a vertical tint to the area under the measured polyline.
    if len(x) < 2 or not (np.all(np.diff(x) > 0) or np.all(np.diff(x) < 0)):
        return
    limits = ax.get_xlim()
    lower, upper = ax.get_ylim()
    gradient = np.array([to_rgba(TEAL, alpha) for alpha in np.linspace(0.01, 0.21, 256)])
    image = ax.imshow(
        gradient[:, None],
        extent=(min(x), max(x), lower, upper),
        aspect="auto",
        origin="lower",
        interpolation="bilinear",
        zorder=0,
    )
    area = ax.fill_between(x, values, lower, color="none")
    image.set_clip_path(area.get_paths()[0], ax.transData)
    ax.set_xlim(limits)
    ax.set_ylim(lower, upper)


def surface(ax, x, y, values):
    # Subdivide each sparse cell bilinearly for shading, retaining the original
    # sample positions in the wireframe even for nonuniform axes.
    def subdivide(vector, rows):
        steps = max(1, 36 // (len(vector) - 1))
        if steps == 1:
            return vector, rows
        indices = np.arange(len(vector))
        samples = np.linspace(0, len(vector) - 1, (len(vector) - 1) * steps + 1)
        return np.interp(samples, indices, vector), np.array([np.interp(samples, indices, row) for row in rows])

    if values.size <= 2500:
        dense_x, z = subdivide(x, values)
        dense_y, transposed = subdivide(y, z.T)
        z = transposed.T
    else:
        dense_x, dense_y, z = x, y, values
    artist = ax.plot_surface(
        *np.meshgrid(dense_x, dense_y),
        z,
        cmap=SURFACE,
        vmin=values.min(),
        vmax=values.max(),
        antialiased=False,
        linewidth=0,
        rcount=150,
        ccount=150,
    )
    ax.plot_wireframe(*np.meshgrid(x, y), values, color="#14385070", linewidth=0.65, rcount=25, ccount=25)
    return artist


def style_toolbar(toolbar):
    toolbar.setIconSize(QSize(18, 18))
    symbols = {"Save": "save", "Subplots": "details", "Customize": "graph", "Toggle full screen": "Full screen"}
    for action in toolbar.actions():
        if not action.isSeparator():
            key = symbols.get(action.text(), action.text())
            if key in PATHS:
                action.setIcon(icon(key))


def plot_layout(widget):
    widget.setObjectName("plot")
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(10, 6, 10, 10)
    layout.setSpacing(6)
    return layout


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
        style_axes(ax)
        if min(values.shape) > 1:
            artist = surface(ax, x, y, values)
        else:
            xx, yy = np.meshgrid(x, y)
            artist = ax.scatter(xx, yy, values, c=values.ravel(), cmap=SURFACE)
            ax.plot(xx.ravel(), yy.ravel(), values.ravel(), color="#147e89")
        for axis, coords in ((ax.xaxis, x), (ax.yaxis, y)):
            if 1 < len(coords) <= 6 and len(np.unique(coords)) == len(coords):
                axis.set_ticks(coords)
        ax.set_ylabel(label("Y", entry.unit_y))
        bar = fig.colorbar(artist, ax=ax, shrink=0.6, pad=0.08, aspect=24)
        bar.outline.set_visible(False)
        bar.ax.tick_params(colors=MUTED, labelsize=9, length=0, pad=6)
        bar.set_label(value_label, color=INK, fontsize=10, labelpad=8)
    else:
        ax = fig.add_subplot()
        style_axes(ax)
        ax.plot(
            x,
            values,
            color=TEAL,
            linewidth=2.2,
            marker="o",
            markeredgecolor="white",
            markeredgewidth=1.5,
            markersize=8 if len(x) < 40 else 5,
            markevery=max(1, len(x) // 150),
        )
        ax.set_ylabel(value_label)
        shade_curve(ax, x, values)
    ax.set_xlabel(label("X", entry.unit_x))
    ax.tick_params(labelsize=9)


class Chart(QWidget):
    def __init__(self, entry, parent=None):
        super().__init__(parent)
        self.entry = entry
        fig = Figure(figsize=(5, 4), layout="constrained", facecolor="white")
        draw(fig, entry)
        self.canvas = FigureCanvasQTAgg(fig)
        layout = plot_layout(self)
        self.toolbar = NavigationToolbar2QT(self.canvas, self, coordinates=False)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, 1)
        self.toolbar.addSeparator()
        if parent is None:
            self.toolbar.addAction("Detach", self.detach)
            self.toolbar.addAction("Full screen", lambda: self.detach(True))
        else:
            self.toolbar.addAction("Toggle full screen", parent.toggle)
        style_toolbar(self.toolbar)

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


class GraphWindow(QDialog):
    def __init__(self, title, owner):
        super().__init__(owner, Qt.Window)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(title)
        self.resize(960, 720)

        QShortcut("F11", self, activated=self.toggle)

    def toggle(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def reject(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            super().reject()


class PlotWindow(GraphWindow):
    def __init__(self, entry, owner):
        super().__init__(entry.name, owner)
        layout = QVBoxLayout(self)
        layout.addWidget(Chart(entry, self))


class OverlayWindow(GraphWindow):
    """Keep the selected pair visible independently of subsequent row selections."""

    def __init__(self, pair, paths, owner):
        super().__init__(f"{pair.name} — Overlay", owner)
        layout = plot_layout(self)
        fig = Figure(figsize=(9, 6), layout="constrained")
        self.canvas = FigureCanvasQTAgg(fig)
        toolbar = NavigationToolbar2QT(self.canvas, self)
        toolbar.addAction("Toggle full screen", self.toggle)
        style_toolbar(toolbar)
        layout.addWidget(toolbar)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        layout.addWidget(self.canvas, 1)

        is_map = isinstance(pair.entries[0], dcm.Map)
        ax = fig.add_subplot(projection="3d" if is_map else None)
        style_axes(ax)
        fig.suptitle(pair.name, parse_math=False, color=INK, fontsize=13, fontweight="bold")
        handles = []
        for side, entry in enumerate(pair.entries):
            name = ("Original", "Comparison")[side]
            color = (TEAL, ORANGE)[side]
            style = ("-", "--")[side]
            marker = ("o", "^")[side]
            x = np.asarray(entry.x, dtype=float)
            values = np.asarray(entry.values, dtype=float)
            if is_map:
                xx, yy = np.meshgrid(x, np.asarray(entry.y, dtype=float))
                if min(values.shape) > 1:
                    artist = ax.plot_surface(
                        xx,
                        yy,
                        values,
                        color=color,
                        alpha=0.42,
                        edgecolor=color,
                        linewidth=0.7,
                        shade=False,
                        rcount=90,
                        ccount=90,
                    )
                else:
                    (artist,) = ax.plot(
                        xx.ravel(), yy.ravel(), values.ravel(), color=color, marker=marker, linestyle=style
                    )
            else:
                (artist,) = ax.plot(
                    x,
                    values,
                    color=color,
                    linestyle=style,
                    marker=marker,
                    linewidth=2.2,
                    markersize=7 - side * 2,
                    markevery=max(1, len(x) // 150),
                )
            handles.append(
                Line2D(
                    [],
                    [],
                    color=color,
                    linestyle=style if not is_map else "-",
                    linewidth=4 if is_map else 2,
                    label=f"{name} · {paths[side].name}",
                )
            )
            toggle = QCheckBox(name)
            toggle.setChecked(True)
            toggle.setToolTip(str(paths[side]))
            toggle.toggled.connect(artist.set_visible)
            toggle.toggled.connect(self.canvas.draw_idle)
            controls.addWidget(toggle)
        controls.addStretch()
        ax.legend(handles=handles, loc="upper left", fontsize=9, labelcolor=INK, edgecolor="#dce6ee", framealpha=0.95)
        units_differ = False
        axes = [(ax.set_xlabel, "unit_x", "X")]
        if is_map:
            axes.append((ax.set_ylabel, "unit_y", "Y"))
        axes.append((ax.set_zlabel if is_map else ax.set_ylabel, "unit", "Value"))
        for setter, key, title in axes:
            left, right = (getattr(entry, key) or "" for entry in pair.entries)
            if left != right:
                units_differ = True
            unit = left if left == right else f"{left or '—'} / {right or '—'}"
            setter(label(title, unit))
        if units_differ:
            controls.addWidget(QLabel("Different units · Original / Comparison · No conversion"))
