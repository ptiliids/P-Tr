# Third-party components

P-Tr is released under the MIT License (see `LICENSE`). It uses the following components:

| Component | License | Notes |
|---|---|---|
| [Natural Earth](https://www.naturalearthdata.com/) map data | Public domain | Built-in 1:110m; 1:50m and 1:10m downloaded by the user. Credit appreciated |
| [PySide6 / Qt for Python](https://www.qt.io/qt-for-python) | LGPL-3.0 | Bundled in the Windows executables; source: https://code.qt.io/ |
| [matplotlib](https://matplotlib.org/) | Matplotlib License (PSF-based) | |
| [NumPy](https://numpy.org/) | BSD-3-Clause | |
| [openpyxl](https://openpyxl.readthedocs.io/) | MIT | |
| [pyshp](https://github.com/GeospatialPython/pyshp) | MIT | Reads Natural Earth shapefiles |
| [Esri basemap tiles](https://www.esri.com/) | Esri terms of use | Loaded online only in exported HTML maps; attribution shown on the map |

The Windows executables are built with PyInstaller (GPL with a bootloader exception that allows
distribution of the bundled program under its own license). Qt/PySide6 libraries inside the
executables remain under LGPL-3.0; you may replace them by running P-Tr from source (`python app.py`).
