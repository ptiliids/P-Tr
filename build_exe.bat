@echo off
REM Build P-Tr exe (Windows): Korean + English
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller

echo DEFAULT_LANG = 'ko'> build_lang.py
pyinstaller --noconfirm --clean --onefile --windowed --name P-Tr_v1.1.0_ko_kr --icon app.ico --add-data "data;data" --add-data "app.ico;." --hidden-import matplotlib.backends.backend_svg --hidden-import matplotlib.backends.backend_pdf --hidden-import matplotlib.backends.backend_ps --hidden-import shapefile --exclude-module tkinter app.py

echo DEFAULT_LANG = 'en'> build_lang.py
pyinstaller --noconfirm --clean --onefile --windowed --name P-Tr_v1.1.0_en --icon app.ico --add-data "data;data" --add-data "app.ico;." --hidden-import matplotlib.backends.backend_svg --hidden-import matplotlib.backends.backend_pdf --hidden-import matplotlib.backends.backend_ps --hidden-import shapefile --exclude-module tkinter app.py

del build_lang.py
echo.
echo Done: dist\P-Tr_v1.1.0_ko_kr.exe, dist\P-Tr_v1.1.0_en.exe
pause
