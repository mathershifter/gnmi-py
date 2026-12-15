#!/bin/sh
set -eu

REPO_ROOT="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
WORKDIR="$(mktemp -d)"
GNMI_REF="${GNMI_REF:-v0.10.0}"
PROTO_DIR="$WORKDIR/proto"
GENERATED_DIR="$WORKDIR/generated"
PACKAGE_DIR="$REPO_ROOT/gnmi/protos"

cleanup() {
    rm -rf "$WORKDIR"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

git clone --depth 1 --branch "$GNMI_REF" \
    https://github.com/openconfig/gnmi.git "$WORKDIR/gnmi-source"

mkdir -p "$PROTO_DIR" "$GENERATED_DIR"
for name in gnmi.proto gnmi_ext.proto target.proto collector.proto; do
    case "$name" in
        gnmi.proto) source_path="$WORKDIR/gnmi-source/proto/gnmi/gnmi.proto" ;;
        gnmi_ext.proto) source_path="$WORKDIR/gnmi-source/proto/gnmi_ext/gnmi_ext.proto" ;;
        target.proto) source_path="$WORKDIR/gnmi-source/proto/target/target.proto" ;;
        collector.proto) source_path="$WORKDIR/gnmi-source/proto/collector/collector.proto" ;;
    esac
    if [ ! -f "$source_path" ]; then
        echo "Missing expected proto source: $source_path" >&2
        exit 1
    fi
    cp "$source_path" "$PROTO_DIR/$name"
done

# The upstream imports use Go module paths. These files are compiled from a
# flat staging directory, so reduce those imports to their local proto names.
python3 - "$PROTO_DIR" <<'PY'
from pathlib import Path
import sys

proto_dir = Path(sys.argv[1])
replacements = {
    "github.com/openconfig/gnmi/proto/gnmi_ext/": "",
    "github.com/openconfig/gnmi/proto/gnmi/": "",
    "gnmi_ext/gnmi_ext.proto": "gnmi_ext.proto",
    "gnmi/gnmi.proto": "gnmi.proto",
}
for path in proto_dir.glob("*.proto"):
    text = path.read_text()
    for old, new in replacements.items():
        text = text.replace(old, new)
    path.write_text(text)
PY

GRPC_TOOLS_PROTO_DIR="$(python3 -c 'from pathlib import Path; import grpc_tools; print(Path(grpc_tools.__file__).parent / "_proto")')"
python3 -m grpc_tools.protoc \
    -I "$PROTO_DIR" \
    -I "$GRPC_TOOLS_PROTO_DIR" \
    --python_out="$GENERATED_DIR" \
    --grpc_python_out="$GENERATED_DIR" \
    --pyi_out="$GENERATED_DIR" \
    "$PROTO_DIR/gnmi_ext.proto" \
    "$PROTO_DIR/gnmi.proto" \
    "$PROTO_DIR/target.proto" \
    "$PROTO_DIR/collector.proto"

python3 "$REPO_ROOT/scripts/fix_proto_imports.py" "$GENERATED_DIR"

mkdir -p "$PACKAGE_DIR"
cp "$GENERATED_DIR"/*.py "$GENERATED_DIR"/*.pyi "$PACKAGE_DIR/"
echo "Generated gNMI protobuf modules in gnmi/protos (source ref: $GNMI_REF)."
