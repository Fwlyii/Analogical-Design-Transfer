"""Run archived lineage replay, preview, feedback, final and counterfactual. No API calls."""
import subprocess,sys
from pathlib import Path
def run(*args):
    subprocess.run([sys.executable,'-X','utf8',*args],cwd=Path(__file__).resolve().parent,check=True)
if __name__=='__main__':
    if '--keep-input' not in sys.argv:run('trace.py')
    run('build.py','pilot')
    run('feedback.py')
    run('build.py','base','swap')
    run('poster.py')
    run('compare.py')
