"""Run a script as Windows's Python would from its own folder: wine python.exe win_run.py SCRIPT ARGS...

The embeddable Python (wine_check.py's) has a ._pth file, which leaves the script's own
folder off sys.path; an installed Python puts it there, and the examples' `import
gpib_port` needs it."""
import os, runpy, sys

script = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
sys.argv = sys.argv[1:]
runpy.run_path(script, run_name='__main__')
