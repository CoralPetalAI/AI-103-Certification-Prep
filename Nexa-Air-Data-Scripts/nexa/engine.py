"""Load the sealed Nexa Air data engine.

The engine that builds Nexa Air's data ships compiled, on purpose: the patterns in the data are
for you to discover in the lessons, not to read in the code. It builds exactly the same tables on
every computer, and validate_data.py proves it.
"""
import marshal
import sys
import types
import zlib
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent / "_engine"
PACKAGE = "nexa_engine"
MODULES = ('config', 'timeutil', 'names', 'library', 'corpus_data', 'corpus', 'network', 'operations', 'crew', 'travel', 'compensation', 'contacts', 'baggage', 'evals', 'documents', 'phase1', 'pipeline')


def load_engine():
    """Return the engine package; engine.pipeline.generate(seed, scale) builds every table."""
    if PACKAGE in sys.modules:
        return sys.modules[PACKAGE]
    major, minor = sys.version_info[:2]
    blob = ENGINE_DIR / f"engine-cp{major}{minor}.bin"
    if not blob.exists():
        builds = sorted(p.stem.replace("engine-cp3", "3.") for p in ENGINE_DIR.glob("engine-cp3*.bin"))
        sys.exit(f"Python {major}.{minor} is not supported by the data generator. Use Python 3.12, "
                 f"as in Lesson 1.3 (supported: {', '.join(builds)}).")
    codes = marshal.loads(zlib.decompress(blob.read_bytes()))
    package = types.ModuleType(PACKAGE)
    package.__path__ = []
    package.__package__ = PACKAGE
    sys.modules[PACKAGE] = package
    for name in MODULES:
        module = types.ModuleType(f"{PACKAGE}.{name}")
        module.__package__ = PACKAGE
        sys.modules[module.__name__] = module
        exec(codes[name], module.__dict__)
        setattr(package, name, module)
    return package
