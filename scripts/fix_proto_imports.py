#!/usr/bin/env python3
"""Make flat protoc output importable from the ``gnmi.protos`` package."""

from pathlib import Path
import re
import sys


MODULES = ("gnmi_ext_pb2", "gnmi_pb2", "target_pb2", "collector_pb2")


def fix_imports(directory: Path) -> None:
    for path in directory.iterdir():
        if path.suffix not in {".py", ".pyi"}:
            continue

        text = path.read_text()
        for module in MODULES:
            text = re.sub(
                rf"(?m)^import {module}(\s+as\s+)",
                rf"from . import {module}\1",
                text,
            )

        if path.suffix == ".py" and path.stem.endswith("_pb2"):
            text = re.sub(
                rf"(BuildTopDescriptorsAndMessages\(DESCRIPTOR,\s*)['\"]{re.escape(path.stem)}['\"]",
                rf"\1'gnmi.protos.{path.stem}'",
                text,
            )

        path.write_text(text)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: fix_proto_imports.py GENERATED_DIRECTORY")
    fix_imports(Path(sys.argv[1]))
