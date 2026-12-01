"""Build the built-in world map (data/ne_110m.npz) from Natural Earth 1:110m files.

Usage:  python tools/build_builtin_110m.py <folder with ne_110m_* files (.zip, .shp or .geojson)>
Needed: ne_110m_admin_0_countries, ne_110m_coastline (+ optional ne_110m_lakes,
ne_110m_admin_1_states_provinces_lines). Same processing as File → Map data… in the program.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nedata  # noqa: E402

src = sys.argv[1]
tmp = tempfile.mkdtemp()
files = [os.path.join(src, f) for f in os.listdir(src) if f.startswith('ne_110m_')]
done, skipped = nedata.import_files(files, folder=tmp, progress=lambda m, f: print(f'{f * 100:5.1f}% {m}'))
if ('110m', '') not in done:
    sys.exit(f'failed: {skipped}')
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'ne_110m.npz')
shutil.move(os.path.join(tmp, 'ne_110m.npz'), out)
print('written', out, os.path.getsize(out), 'bytes')
