"""Run the compiled C++ tool (if available) to produce a PROFILE file and visualize it
using the existing PyQt `MainWindow` in `main.py`.

Default behaviour:
 - Look for the PROFILE file at ../source/hf_losses/build/x64/Debug/PROFILE_5.000000.txt
 - If not present, try to find an .exe in that same folder and run it to produce the file
 - Launch the PyQt app (MainWindow) with the profile path so markers are visualized

Usage examples:
  python run_and_visualize.py
  python run_and_visualize.py --output ..\source\hf_losses\build\x64\Debug\PROFILE_5.000000.txt --force
  python run_and_visualize.py --exe "C:\...\main.exe" --output ... --force
"""
import os
import sys
import time
import subprocess
from argparse import ArgumentParser

# Always use PROFILE.txt as output filename (no timestamp, no frequency)
DEFAULT_REL_OUTPUT = os.path.join('..', 'source', 'hf_losses', 'build', 'x64', 'Debug', 'PROFILE.txt')


def find_exe_in_dir(d: str):
    if not os.path.isdir(d):
        return None
    for name in os.listdir(d):
        if name.lower().endswith('.exe'):
            return os.path.join(d, name)
    return None



# Minimal version: only one function at top level
import os, time, subprocess

def generate_and_show_map(tx_lat, tx_lon, freq, exe_path=None, output_path=None, wait=10):
    """
    Runs the C++ profile generator and visualizes the result on a map.
    Parameters:
        tx_lat, tx_lon, freq: transmitter coordinates and frequency
        exe_path: path to C++ exe (if None, auto-searches)
        output_path: path to PROFILE.txt (if None, auto-uses build folder)
        wait: seconds to wait for output file
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))
    default_output = os.path.abspath(output_path or os.path.join(script_dir, '..', 'source', 'hf_losses', 'build', 'x64', 'Debug', 'PROFILE.txt'))
    out_dir = os.path.dirname(default_output)

    # Find exe if not given
    def find_exe(d):
        if not os.path.isdir(d): return None
        for name in os.listdir(d):
            if name.lower().endswith('.exe'):
                return os.path.join(d, name)
        return None
    exe = exe_path or find_exe(out_dir) or find_exe(os.path.dirname(out_dir))
    if not exe:
        raise FileNotFoundError(f'No .exe found in {out_dir} or its parent')

    # Build command
    cmd = [exe, '--out', default_output, '--tx-lat', str(tx_lat), '--tx-lon', str(tx_lon), '--freq', str(freq)]
    print('Running:', ' '.join(cmd))
    proc_cwd = os.path.dirname(os.path.abspath(exe))
    proc = subprocess.Popen(cmd, cwd=proc_cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    start = time.time()
    while True:
        if os.path.exists(default_output) and os.path.getsize(default_output) > 0:
            time.sleep(0.2)
            break
        if proc.poll() is not None:
            break
        if time.time() - start > wait:
            proc.kill()
            raise TimeoutError(f'Waiting for output file timed out after {wait}s')
        time.sleep(0.2)
    try:
        stdout, stderr = proc.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        stdout, stderr = '', ''
    rc = proc.poll()
    if rc not in (None, 0):
        raise RuntimeError(f'Exe returned non-zero exit code {rc}\nstdout: {stdout}\nstderr: {stderr}')
    if not os.path.exists(default_output) or os.path.getsize(default_output) == 0:
        raise RuntimeError(f'Output file not created or empty: {default_output}')

    # Visualize
    try:
        from main import MainWindow
        from PyQt5.QtWidgets import QApplication
    except Exception as e:
        raise RuntimeError(f'Failed to import visualization: {e}')
    app = QApplication.instance() or QApplication([])
    w = MainWindow(profile_path=default_output)
    w.show()
    app.exec_()

# Example usage: just call with your parameters
if __name__ == '__main__':
    generate_and_show_map(
        tx_lat=55.75,
        tx_lon=37.62,
        freq=5.0,
        exe_path=None,         # auto-search
        output_path=None,      # always PROFILE.txt in build folder
        wait=10               # seconds to wait for output
    )