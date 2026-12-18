"""Shared STEP reader with no knowledge of a particular assembly schema."""
from pathlib import Path
import cadquery as cq

def read(path):
    src=Path(path)
    assert src.is_file(),src
    shape=cq.importers.importStep(str(src)).val()
    solids=shape.Solids()
    assert solids and shape.isValid(),src
    return solids
