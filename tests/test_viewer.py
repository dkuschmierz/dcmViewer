import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import dcmReader as dcm
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QLineEdit

from dcmViewer.__main__ import Viewer
from dcmViewer.chart import Chart, PlotWindow


@pytest.fixture
def viewer(tmp_path):
    app = QApplication.instance() or QApplication([])
    doc = dcm.DcmDocument()
    doc.add(dcm.Parameter("Idle", value=850, unit="rpm"))
    doc.add(dcm.Curve("Torque", x=[1, 2], values=[5, 6]))
    doc.add(dcm.Map("Fuel", x=[1, 2, 3], y=[4, 5], values=[[1, 2, 3], [4, 5, 6]]))
    path = tmp_path / "test.dcm"
    doc.write(path, mode="canonical")
    window = Viewer()
    window.load(path)
    window.show()
    app.processEvents()
    yield window
    window.setWindowModified(False)
    window.close()


def test_selection(viewer):
    viewer.table.sortByColumn(0, Qt.DescendingOrder)
    viewer.table.setCurrentIndex(viewer.proxy.index(0, 0))
    assert viewer.title.text() == "Torque"
    graph = viewer.tabs.widget(0)
    assert isinstance(graph, Chart)
    assert list(graph.canvas.figure.axes[0].lines[0].get_ydata()) == [5, 6]
    viewer.search.setText("rpm")
    assert viewer.title.text() == "Idle"
    viewer.search.setText("missing")
    assert not viewer.tabs.count()


def test_map(viewer):
    viewer.search.setText("fuel")
    graph = viewer.tabs.widget(0)
    graph.canvas.draw()
    assert graph.canvas.figure.axes[0].name == "3d"
    grid = viewer.tabs.widget(1).model()
    assert grid.index(1, 2).data() == "6"
    assert grid.headerData(1, Qt.Vertical, Qt.DisplayRole) == "5"
    graph.detach(True)
    window = viewer.findChild(PlotWindow)
    assert window.isFullScreen()
    viewer.search.setText("Idle")
    assert window.windowTitle() == "Fuel"
    window.reject()
    assert not window.isFullScreen()
    window.close()


def test_function_groups(viewer, tmp_path):
    path = tmp_path / "groups.dcm"
    path.write_text("""KONSERVIERUNG_FORMAT 2.0
FUNKTIONEN
  FKT Engine "1" "Engine controls"
  FKT Empty "2" "Unused"
END
FESTWERT Limit
  FUNKTION "Engine"
  WERT 12
END
KENNLINIE Torque 2
  FUNKTION "Engine"
  ST/X 1 2
  WERT 10 20
END
FESTWERT Other
  WERT 3
END
""")
    viewer.load(path)
    model = viewer.proxy
    assert model.rowCount() == 3
    engine = model.index(0, 0)
    assert engine.data() == "Engine"
    assert viewer.table.isExpanded(engine)
    assert model.rowCount(engine) == 2
    assert model.index(2, 0).data() == "Other"
    viewer.table.setCurrentIndex(engine)
    assert "Engine controls" in viewer.tabs.widget(0).findChild(QLineEdit, "description").text()
    viewer.table.collapse(engine)
    viewer.search.setText("torque")
    assert model.rowCount() == 1
    assert viewer.table.isExpanded(model.index(0, 0))
    assert viewer.title.text() == "Torque"
    assert isinstance(viewer.tabs.widget(0), Chart)
    viewer.search.setText("Engine")
    assert model.rowCount(model.index(0, 0)) == 2
    viewer.table.sortByColumn(0, Qt.DescendingOrder)
    viewer.table.setCurrentIndex(model.index(1, 2, model.index(0, 0)))
    assert viewer.title.text() == "Limit"


def test_overwrite(viewer, monkeypatch):
    viewer.search.setText("Idle")
    table = viewer.tabs.widget(0)
    grid = table.model()
    cell = grid.index(0, 0)
    assert not grid.setData(cell, "nan")
    assert not viewer.isWindowModified()
    table.edit(cell)
    QApplication.processEvents()
    editor = table.findChild(QLineEdit)
    editor.setText("905.25")
    editor.setFocus()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    viewer.save_button.click()
    assert dcm.load(viewer.path)["Idle"].value == 905.25
    assert viewer.proxy.index(0, 2).data() == "905.25"
    assert not viewer.isWindowModified()


def test_save_copy(viewer, tmp_path, monkeypatch):
    original = viewer.path
    before = original.read_bytes()
    target = tmp_path / "copy.dcm"
    viewer.search.setText("Fuel")
    grid = viewer.tabs.widget(1).model()
    assert grid.setData(grid.index(1, 2), "7.5")
    assert viewer.isWindowModified()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: ("", ""))
    assert not viewer.save()
    assert viewer.isWindowModified()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    assert viewer.save()
    assert viewer.path == target
    assert original.read_bytes() == before
    assert dcm.load(target)["Fuel"].values[1, 2] == 7.5


def test_curve_refresh_and_failed_save(viewer, monkeypatch):
    viewer.search.setText("Torque")
    chart = viewer.tabs.widget(0)
    grid = viewer.tabs.widget(1).model()
    assert grid.setData(grid.index(1, 1), "8.75")
    assert chart.canvas.figure.axes[0].lines[0].get_ydata()[1] == 8.75
    original = viewer.path.read_bytes()
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    missing = viewer.path.parent / "missing" / "copy.dcm"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(missing), ""))
    assert not viewer.save()
    assert warnings and viewer.isWindowModified()
    assert viewer.path.read_bytes() == original
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Cancel)
    assert not viewer.close()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    assert viewer.save()
    assert dcm.load(viewer.path)["Torque"].values[1] == 8.75


def test_details_and_markers(viewer, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QPlainTextEdit

    path = tmp_path / "details.dcm"
    path.write_text("""KONSERVIERUNG_FORMAT 2.0
FUNKTIONEN
  FKT Engine "1" "Engine controls"
  FKT Other "2" "Other controls"
END
FESTWERT Limit
  FUNKTION "Engine"
  WERT 12
  VAR Cold=1
END
""")
    viewer.load(path)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    entry = viewer.doc["Limit"]
    name = viewer.rows[entry][0]
    viewer.tabs.setCurrentIndex(1)
    details = viewer.tabs.currentWidget()

    def edit(key, text):
        editor = details.findChild(QLineEdit, key)
        editor.setText(text)
        editor.editingFinished.emit()

    edit("unit", "rpm")
    assert not name.icon().isNull()
    assert viewer.rows[entry][3].text() == "rpm"
    edit("unit", "")
    assert name.icon().isNull() and not viewer.isWindowModified()
    edit("function", "Other")
    assert name.parent().text() == "Other"
    assert viewer.table.currentIndex().data() == "Limit"
    details.variants.table.item(0, 2).setText("2.5")
    edit("description", "New limit")
    details.findChild(QPlainTextEdit, "comment").setPlainText("Line one\nLine two")
    viewer.table.setCurrentIndex(viewer.proxy.mapFromSource(name.parent().index()))
    details = viewer.tabs.currentWidget()
    edit("version", "3")
    assert len(viewer.modified) == 2
    assert viewer.save()
    assert name.icon().isNull() and name.parent().icon().isNull()
    doc = dcm.load(path)
    assert doc["Limit"].function == "Other"
    assert doc["Limit"].variants["Cold"] == 2.5
    assert doc["Limit"].description == "New limit"
    assert doc["Limit"].comment == "Line one\nLine two\n"
    assert doc.functions["Other"].version == "3"
    edit("version", "2")
    assert viewer.isWindowModified()
    edit("version", "3")
    assert not viewer.isWindowModified()


def test_value_marker(viewer):
    viewer.search.setText("Idle")
    name = viewer.rows[viewer.doc["Idle"]][0]
    grid = viewer.tabs.widget(0).model()
    grid.setData(grid.index(0, 0), "12")
    assert not name.icon().isNull()
    grid.setData(grid.index(0, 0), "850")
    assert name.icon().isNull()


def test_variant_table(viewer, monkeypatch):
    from PySide6.QtWidgets import QComboBox, QDialogButtonBox

    viewer.search.setText("Idle")
    viewer.tabs.setCurrentIndex(1)
    panel = viewer.tabs.currentWidget().variants
    table = panel.table
    assert not panel.delete.isEnabled()

    def add(name, value, kind):
        panel.add.click()
        QApplication.processEvents()
        dialog = QApplication.activeModalWidget()
        fields = dialog.findChildren(QLineEdit)
        fields[0].setText(name)
        fields[1].setText(value)
        dialog.findChild(QComboBox).setCurrentText(kind)
        buttons = dialog.findChild(QDialogButtonBox)
        buttons.button(QDialogButtonBox.Ok).click()
        if dialog.isVisible():
            dialog.reject()


    add("Cold", "1.5", "Number")
    assert table.rowCount() == 1 and panel.delete.isEnabled()
    assert viewer.isWindowModified()
    panel.delete.click()
    assert not viewer.isWindowModified()
    add("Cold", "1.5", "Number")
    add("Cold", "2", "Number")
    add("Region", "North", "Text")
    assert table.rowCount() == 2
    table.item(0, 2).setText("nan")
    assert table.item(0, 2).text() == "1.5"
    table.item(1, 0).setText("Cold")
    assert table.item(1, 0).text() == "Region"
    table.item(1, 0).setText("Code")
    table.item(1, 2).setText("001")
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    assert viewer.save()
    assert dcm.load(viewer.path)["Idle"].variants == {"Cold": 1.5, "Code": "001"}
    table.selectRow(0)
    panel.delete.click()
    assert viewer.isWindowModified()
    assert viewer.save()
    assert dcm.load(viewer.path)["Idle"].variants == {"Code": "001"}


def test_add_remove_entries(viewer, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    viewer.search.setText("missing")
    assert not viewer.remove_button.isEnabled()
    viewer.add_button.click()
    dialog = QApplication.activeModalWidget()
    dialog.name.setText("Idle")
    dialog.accept()
    assert dialog.error.text()
    dialog.name.setText("Boost")
    dialog.kind.setCurrentText("Map")
    dialog.x.setText("1000, 2000, 3000")
    dialog.value.setText("1.5")
    dialog.accept()
    entry = viewer.selected_entry()
    assert entry.name == "Boost"
    assert entry.shape == (2, 3)
    assert viewer.isWindowModified()
    assert not viewer.rows[entry][0].icon().isNull()
    assert viewer.save()
    assert dcm.load(viewer.path)["Boost"].values[1, 2] == 1.5
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    viewer.remove_button.click()
    assert "Boost" in viewer.doc
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    viewer.remove_button.click()
    assert "Boost" not in viewer.doc and viewer.isWindowModified()
    assert viewer.save()
    assert "Boost" not in dcm.load(viewer.path)


def test_function_removal_and_duplicates(viewer, monkeypatch, tmp_path):
    path = tmp_path / "duplicate.dcm"
    path.write_text("""KONSERVIERUNG_FORMAT 2.0
FUNKTIONEN
  FKT Engine "1" "Test"
END
FESTWERT Limit
  FUNKTION "Engine"
  WERT 1
END
FESTWERT Limit
  FUNKTION "Engine"
  WERT 2
END
""")
    viewer.load(path)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    viewer.add_button.click()
    dialog = QApplication.activeModalWidget()
    dialog.name.setText("Temp")
    dialog.accept()
    assert viewer.selected_entry().function == "Engine"
    viewer.remove_button.click()
    assert not viewer.isWindowModified()
    viewer.remove_button.click()
    assert viewer.doc["Limit"].value == 2
    viewer.table.setCurrentIndex(viewer.proxy.index(0, 0))
    viewer.remove_button.click()
    assert viewer.doc["Limit"].function is None
    assert viewer.save()
    result = dcm.load(path)
    assert not len(result.functions)
    assert result["Limit"].value == 2 and result["Limit"].function is None
    viewer.remove_button.click()
    assert not viewer.remove_button.isEnabled()
    assert viewer.save()
    assert not len(dcm.load(path))


def test_all_entry_types_round_trip(viewer):
    from dcmViewer.entries import AddEntry

    dialog = AddEntry(viewer, viewer.doc, None)
    for i in range(dialog.kind.count()):
        dialog.kind.setCurrentIndex(i)
        dialog.name.setText(f"NewEntry{i}")
        viewer.insert_entry(dialog.create_entry())
    result = dcm.loads(dcm.dumps(viewer.doc))
    for entry in (*viewer.doc.functions, *viewer.doc):
        group = result.functions if isinstance(entry, dcm.Function) else result
        assert type(group[entry.name]) is type(entry)
        assert str(group[entry.name]) == str(entry)
