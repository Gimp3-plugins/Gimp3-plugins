"""Command line entry point of the layout tool; the code is in gimp-prosty/gp_layout.py.

Usage: python profile.py install | restore | repair | status
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'gimp-prosty'))
from gp_layout import *  # noqa: E402,F401,F403 (also used by launch.py and run_batch.py)

if __name__ == '__main__':
    sys.exit(main())
