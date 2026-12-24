# engauge-digitizer-python

Python-based graph digitization application developed as a university course project.
It is inspired by Engauge Digitizer: open the image of a graph, mark its axes and
curves, and keep the points in a project file.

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
