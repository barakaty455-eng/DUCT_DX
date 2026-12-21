"""Reader registry: add a new reader to the list."""
import os
from .dxf_reader import DxfReader
from .dwg_reader import DwgReader
from .libredwg_reader import LibreDwgReader

READERS = [DxfReader(), DwgReader(), LibreDwgReader()]


def open_drawing(path, *, document=None):
    ext = os.path.splitext(path)[1].lower()
    errors = []
    for r in READERS:
        if ext not in r.extensions:
            continue
        try:
            if document is not None and isinstance(r, DxfReader):
                return r.read(path, document=document)
            return r.read(path)
        except RuntimeError as ex:
            errors.append(f"{r.__class__.__name__}: {ex}")
    if errors:
        raise RuntimeError("Could not open the DWG file automatically:\n\n" + "\n\n".join(errors))
    raise ValueError(f"Unsupported file format: {ext}")


def file_filter():
    exts = " ".join(f"*{e}" for r in READERS for e in r.extensions)
    return f"CAD files ({exts})"
