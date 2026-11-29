"""Diagnostics run inside GIMP (python run_batch.py probe.py): languages, environment, registration."""
from gi.repository import Gimp, GLib
from pathlib import Path
import json
import os

root = Path(os.environ.get('GIMP_PROSTY_ROOT') or Path.cwd())
data = {'languages': list(GLib.get_language_names()),
        'env': {k: os.environ.get(k) for k in ['LANG', 'LANGUAGE', 'LC_ALL']},
        'registered': Gimp.get_pdb().procedure_exists('python-fu-gimp-prosty'),
        'language': Gimp.gimprc_query('language'),
        'profile': Gimp.directory()}
(root / 'probe.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
