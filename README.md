# engauge-digitizer-python

Python-based graph digitization application developed as a university course project.
It is inspired by Engauge Digitizer: open the image of a graph, calibrate its axes,
mark or trace its curves, and export the real X and Y values.

## Features

- Open PNG and JPEG images, zoom, pan, and filter by colour
- Calibrate linear or log axes with three known points, also on rotated images,
  with a warning when an axis runs in reverse or looks turned on its side
- Add curve points by hand or trace a curve with one click
- Edit and sort the values in a table, export them as CSV or TXT,
  or copy them into a spreadsheet
- Export all curves in one file, and read the Y value of every curve at any X
- Find a simple equation that fits a curve
- Redraw all curves on one graph with Matplotlib and save it as PNG
- Clear a curve in one step, undo and redo, project files, light and dark mode

## Run

Python 3.10 or newer is required.

Windows (PowerShell):

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe main.py

macOS / Linux:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python main.py

## Use

To try it, choose **File → Open sample image**. Both of its axes run from 0 to 10.

1. **Open an image** with Ctrl+O, or drop it on the window.
2. **Mark the axes:** with **Axis points** (2), click three points whose values you know,
   for example the origin and one point on each axis.
3. **Calibrate:** in the **Calibration** tab, enter the X and Y value of each point,
   choose linear or log scales, and press **Calibrate**.
   A warning appears if X decreases to the right, if Y decreases upwards, or if the axes
   look turned on their side, for example because the values of two points were swapped.
   Check the values then, unless the graph is really drawn that way.
4. **Get the curve:** click along it with **Curve points** (3), or click it once with
   **Auto trace** (5). Remove wrong points with **Erase** (4), or
   all points of the active curve with **Clear**. Ctrl+Z brings them back. Use **New curve**
   in the **Overview** tab to keep several curves.
5. **Export:** the **Data** tab shows the values of the active curve. Edit them there, then
   use **Export CSV**, **Export TXT** or **Redraw graph**. **Copy** puts the table on the
   clipboard, ready to paste into a spreadsheet, with the decimal mark of your system.
   The exported file, the redrawn graph and **Read Y at X** include every curve that has
   points. With several curves, the file gets a **Curve** column. The table, **Copy** and
   **Find equation** use the active curve.

Save the work as a `.gstudio` project with Ctrl+S. The file stores the path of the image,
not the image itself, so keep the two together.

**Limits:** Auto trace is meant for solid, single-colour curves with one Y value per X.
Check the result, and add points by hand where it is wrong. Without a calibration, values
are shown in pixels, and the program asks before it copies or exports them. The axis
warnings only notice a wrong direction, not a wrong number such as 12 instead of 10.

## Test

Use the same interpreter as above:

    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

## Structure

| File | Responsibility |
| --- | --- |
| `main.py` | Starts the application, writes unexpected errors to `app.log` |
| `src/main_window.py` | Window, menus, tools, opening and saving |
| `src/project.py` | Shared data: points, curves, calibration, undo, project file |
| `src/markers.py` | Draws the points on the image |
| `src/overview_panel.py` | Progress list and curve selection |
| `src/theme.py` | Light and dark colours |
| `src/image_viewer.py` | Image panel: zoom, pan, filters |
| `src/image_processing.py` | Image loading and colour filtering |
| `src/calibration.py` | Conversion between pixels and real values |
| `src/calibration_panel.py` | Calibration tab |
| `src/point_extraction.py` | Automatic curve tracing |
| `src/curve_data.py` | Table values, CSV and TXT export, Matplotlib drawing |
| `src/curve_fit.py` | Finds the simplest equation that fits a curve |
| `src/data_panel.py` | Data tab |
| `tests/` | Tests, one file for each member and `test_improvements.py` for later additions |

## Team

Each part has its own notes on usage, design and tests, mostly in Turkish.

| Member | Part | Notes |
| --- | --- | --- |
| 1 · Enes | Main window and project model | [README-Member1.md](README-Member1.md) |
| 2 · Fatma | Image loading and processing | [README-Member2.md](README-Member2.md) |
| 3 · Uğur | Axis calibration | [README-Member3.md](README-Member3.md) |
| 4 · Mert | Manual and automatic point extraction | [README-Member4.md](README-Member4.md) |
| 5 · Zehra | Data table, export and redrawn graph | [README-Member5.md](README-Member5.md) |
