import base64, nbformat as nbf
from nbclient import NotebookClient
from pathlib import Path
nb = nbf.read('notebooks/RFM_Segmentation.ipynb', as_version=4)
NotebookClient(nb, timeout=900, resources={'metadata': {'path': 'notebooks'}}).execute()
nbf.write(nb, 'notebooks/RFM_Segmentation.ipynb')
pngs = [o['data']['image/png'] for c in nb.cells if c.cell_type == 'code' for o in c.outputs if 'image/png' in o.get('data', {})]
for n, p in enumerate(pngs, 1):
    Path(f'reports/figures/fig_{n:02d}.png').write_bytes(base64.b64decode(p))
print(len(nb.cells), 'cells,', len(pngs), 'figures')
