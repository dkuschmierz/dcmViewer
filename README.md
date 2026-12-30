# dcmViewer

A Qt desktop viewer and value editor for automotive DCM calibration files. Requires Python 3.10+ and dcmReader 1.0.1 or later. The checkout instructions assume a dcmReader checkout alongside this directory.

## Run from a checkout

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ../dcmReader -e .
dcmViewer ../dcmReader/tests/Sample.dcm
```

You can also run `python -m dcmViewer` and choose **Open DCM**. Files are read as UTF-8 with a Windows-1252 fallback.

## Explore calibrations

- Filter across columns using the search field. Select a row to inspect values and metadata. Expand or collapse a function to browse its assigned entries. Select the function itself for its metadata. Entries without a matching declaration stay at the top level.
- Map columns correspond to X and rows to Y. Use **Values** for exact samples. Large surface plots may be downsampled for rendering.
- Use the graph toolbar to pan, zoom, reset the view or save an image. Drag a surface to rotate it with the pan and zoom tools inactive.
- **Detach** opens an independent plot of the selected entry so you can compare it with another. **Full screen** opens it directly in full screen. F11 toggles full screen and Escape returns to windowed mode or closes a windowed plot.

## Compare two files

Open a DCM, then choose **Compare…** to select a second file. You can also start with both paths.

```sh
dcmViewer original.dcm revised.dcm
```

The left side includes any unsaved edits. Comparison is read-only. **Close comparison** returns to the original editor with its selection and filter intact.

- Select a row on either side to inspect both entries below. The tables scroll together. Matching tabs switch together, including interactive graphs.
- For two curves or two maps, open **Graph → Overlay** on either side. The separate window plots both files on shared axes. Toggle **Original** or **Comparison** to isolate one dataset. F11 toggles full screen. When units differ, the labels list them in original / comparison order. Values are plotted without conversion.
- Amber marks changes, green marks additions in the second file and red marks removals. **Differences only** combines with the search field.
- **Values** highlights changed cells by position. A Δ marks changed map coordinates. **Details** highlights metadata and variant changes.
- Entries are matched by name in a flat list, with functions matched separately. Repeated names are paired in file order. The comparison covers parsed entries, not file formatting or top-level comments.

## Add and remove entries

With a DCM open, click **Add entry** below the entry list. Choose a type and a unique name. The selected function is preselected for new calibrations. Enter comma- or space-separated axis coordinates for curves, maps and distributions. Blocks use column and row counts. The initial value fills every cell. New arrays are limited to one million cells.

**Remove entry** asks for confirmation and removes only the selected row, even when names repeat. Removing a function keeps its calibrations and clears their assignment if no other declaration of that function remains. Use **Save** to write additions and removals.

## Edit and save

Double-click a cell on the **Values** tab, type a new value and press Enter. Escape cancels the cell edit. Numeric cells accept finite numbers, and text cells accept single-line text. You can edit curve X coordinates and distribution points directly. Map axis coordinates remain read-only.

Use **Details** to edit descriptions, display names, function assignments, units, axis mappings and comments. Function rows have version and description fields. Press Enter or leave a field to apply the edit. Changing a function assignment moves the entry to the corresponding group.

In **Details → Variants**, choose **Add variant** and enter a unique name, a type and a value. Choose **Text** to retain leading zeros. Double-click a name or value to edit it. Select a row and click **Delete variant** to remove it. Changes are written when you save the DCM.

A save icon and italic name identify each modified row. Restoring all of a row’s saved values clears its marker. A successful save clears all markers.

Choose **Save** (Ctrl+S or Command+S). **Yes** overwrites the loaded file. **No** opens a file dialog and makes the saved copy the active file. **Cancel** keeps edits in memory. Closing the window or opening another file prompts you about unsaved edits.

The writer preserves the detected encoding and unchanged blocks. dcmReader regenerates modified blocks, so their formatting can change.

## Test

```sh
python -m pip install pytest
python -m pytest -q
```
