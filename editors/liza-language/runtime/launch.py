"""Interpreter entry point. Called with python -I by the installed extension."""
from pathlib import Path
import runpy
import sys

base = Path(__file__).resolve().parent
# VSIX includes the runtime. A developer symlink uses the source checkout.
sys.path.insert(0, str(base if (base / "liza").is_dir() else base.parents[2]))
runpy.run_module("liza", run_name="__main__")
