"""Read a native Figma .fig file without Figma.

Archival tool for docs/design-archive/figma. It only reads: the .fig file is opened
read-only and nothing is written next to it. Output goes to the paths you give.

Requires Python 3.12+ and the ``zstandard`` package (pip install zstandard).

Usage:
    python -I fig_archive_tool.py verify FILE.fig [--metadata PAGE.xml]
    python -I fig_archive_tool.py export FILE.fig LAYERS.json LIVE_TEXT.md
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib

PRIMITIVES = ["bool", "byte", "int", "uint", "float", "string", "int64", "uint64"]


class Reader:
    """Kiwi binary reader (format of github.com/evanw/kiwi)."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0

    def byte(self) -> int:
        value = self.data[self.pos]
        self.pos += 1
        return value

    def var_uint(self, limit: int = 35) -> int:
        result = shift = 0
        while True:
            part = self.byte()
            result |= (part & 127) << shift
            shift += 7
            if part < 128 or shift >= limit:
                return result

    def var_int(self, limit: int = 35) -> int:
        value = self.var_uint(limit)
        return ~(value >> 1) if value & 1 else value >> 1

    def var_float(self) -> float:
        first = self.byte()
        if first == 0:
            return 0.0
        bits = first | (self.byte() << 8) | (self.byte() << 16) | (self.byte() << 24)
        bits = ((bits << 23) | (bits >> 9)) & 0xFFFFFFFF
        return struct.unpack("<f", struct.pack("<I", bits))[0]

    def string(self) -> str:
        end = self.data.index(0, self.pos)
        value = self.data[self.pos : end].decode("utf-8", "replace")
        self.pos = end + 1
        return value

    def byte_array(self) -> bytes:
        length = self.var_uint()
        value = self.data[self.pos : self.pos + length]
        self.pos += length
        return bytes(value)


def read_schema(data: bytes) -> list[tuple[str, int, list[tuple[str, int, bool, int]]]]:
    reader = Reader(data)
    definitions = []
    for _ in range(reader.var_uint()):
        name = reader.string()
        kind = reader.byte()
        fields = []
        for _ in range(reader.var_uint()):
            field_name = reader.string()
            field_type = reader.var_int()
            is_array = bool(reader.byte() & 1)
            fields.append((field_name, field_type, is_array, reader.var_uint()))
        definitions.append((name, kind, fields))
    return definitions


def decode_message(definitions, data: bytes):
    reader = Reader(data)
    by_name = {definition[0]: definition for definition in definitions}

    def read_type(type_index: int):
        if type_index < 0:
            primitive = PRIMITIVES[~type_index]
            if primitive == "bool":
                return bool(reader.byte())
            if primitive == "byte":
                return reader.byte()
            if primitive == "int":
                return reader.var_int()
            if primitive == "uint":
                return reader.var_uint()
            if primitive == "float":
                return reader.var_float()
            if primitive == "string":
                return reader.string()
            if primitive == "int64":
                return reader.var_int(70)
            return reader.var_uint(70)
        return read_definition(definitions[type_index])

    def read_field(field):
        _, type_index, is_array, _ = field
        if is_array:
            if type_index < 0 and PRIMITIVES[~type_index] == "byte":
                return reader.byte_array()
            return [read_type(type_index) for _ in range(reader.var_uint())]
        return read_type(type_index)

    def read_definition(definition):
        name, kind, fields = definition
        if kind == 0:  # enum
            value = reader.var_uint()
            return next((f[0] for f in fields if f[3] == value), value)
        if kind == 1:  # struct
            return {field[0]: read_field(field) for field in fields}
        by_id = {field[3]: field for field in fields}
        message = {}
        while True:
            field_id = reader.var_uint()
            if field_id == 0:
                return message
            if field_id not in by_id:
                raise ValueError(f"unknown field {field_id} in {name} at byte {reader.pos}")
            message[by_id[field_id][0]] = read_field(by_id[field_id])

    message = read_definition(by_name["Message"])
    return message, reader.pos


def decompress(chunk: bytes) -> bytes:
    if chunk[:4] == b"\x28\xb5\x2f\xfd":
        import zstandard

        return zstandard.ZstdDecompressor().decompressobj().decompress(chunk)
    return zlib.decompress(chunk, -15)


def load(path: str):
    """Return (zip info, version, schema size, document, bytes used, document size)."""
    with open(path, "rb") as handle:
        raw = handle.read()
    archive = zipfile.ZipFile(io.BytesIO(raw))
    canvas = archive.read("canvas.fig")
    if canvas[:8] != b"fig-kiwi":
        raise ValueError("canvas.fig does not start with fig-kiwi")
    version = struct.unpack("<I", canvas[8:12])[0]
    chunks, offset = [], 12
    while offset < len(canvas):
        size = struct.unpack("<I", canvas[offset : offset + 4])[0]
        chunks.append(canvas[offset + 4 : offset + 4 + size])
        offset += 4 + size
    schema = read_schema(decompress(chunks[0]))
    document = decompress(chunks[1])
    message, used = decode_message(schema, document)
    return raw, archive, version, len(schema), message, used, len(document)


def guid(value) -> str:
    return f"{value['sessionID']}:{value['localID']}"


def hex_colour(colour) -> str:
    red, green, blue = (round(colour[key] * 255) for key in "rgb")
    rgb = f"#{red:02x}{green:02x}{blue:02x}"
    alpha = round(colour.get("a", 1), 3)
    return rgb if alpha == 1 else f"{rgb}@{alpha:.2f}"


class Document:
    def __init__(self, message) -> None:
        self.nodes = {guid(node["guid"]): node for node in message["nodeChanges"]}
        self.children = collections.defaultdict(list)
        for node_id, node in self.nodes.items():
            parent = node.get("parentIndex")
            if parent:
                self.children[guid(parent["guid"])].append((parent["position"], node_id))
        for siblings in self.children.values():
            siblings.sort()
        self.variables = {k: n for k, n in self.nodes.items() if n["type"] == "VARIABLE"}

    def path(self, node_id: str) -> str:
        names = []
        while node_id in self.nodes:
            node = self.nodes[node_id]
            names.append(node.get("name", ""))
            parent = node.get("parentIndex")
            if not parent:
                break
            node_id = guid(parent["guid"])
        return " / ".join(reversed(names))

    def variable_value(self, variable, depth: int = 0):
        value = variable["variableDataValues"]["entries"][0]["variableData"]["value"]
        if "colorValue" in value:
            return hex_colour(value["colorValue"])
        if "floatValue" in value:
            return value["floatValue"]
        alias = value.get("alias", {}).get("guid")
        if alias and guid(alias) in self.variables and depth < 8:
            return self.variable_value(self.variables[guid(alias)], depth + 1)
        return None

    def variable_alias(self, variable):
        value = variable["variableDataValues"]["entries"][0]["variableData"]["value"]
        alias = value.get("alias", {}).get("guid")
        return self.variables[guid(alias)].get("name") if alias else None

    def spec_text(self, node) -> str:
        content = node.get("specBlockContent") or {}
        buffer = content.get("historyStringContentBuffer", b"")
        text = ""
        for op in content.get("historyOpsWithLoc", []):
            if op["type"] == "INSERT":
                span = op["contentBytesInBuffer"]
                piece = buffer[span["startIndex"] : span["endIndexExclusive"]].decode("utf-8")
                at = op["range"]["startIndex"]
                text = text[:at] + piece + text[at:]
        return text

    def page_ids(self) -> set[str]:
        found: set[str] = set()

        def walk(node_id: str) -> None:
            found.add(node_id)
            for _, child in self.children[node_id]:
                walk(child)

        for node_id, node in self.nodes.items():
            if node["type"] == "CANVAS" and not node.get("internalOnly"):
                walk(node_id)
        return found


def paint(document: Document, value) -> dict:
    result = {"type": value.get("type")}
    if value.get("visible") is False:
        result["visible"] = False
    if "color" in value:
        result["color"] = hex_colour(value["color"])
    if value.get("opacity", 1) != 1:
        result["opacity"] = round(value["opacity"], 3)
    image_hash = value.get("image", {}).get("hash")
    if image_hash:
        result["image_sha1"] = image_hash.hex()
    alias = ((value.get("colorVar") or {}).get("value") or {}).get("alias", {}).get("guid")
    if alias and guid(alias) in document.variables:
        variable = document.variables[guid(alias)]
        result["variable"] = variable.get("name")
        result["color"] = document.variable_value(variable)
    return result


def layer_record(document: Document, node_id: str, node) -> dict:
    parent = node.get("parentIndex")
    record = {
        "id": node_id,
        "parent": guid(parent["guid"]) if parent else None,
        "order": parent["position"] if parent else None,
        "type": node["type"],
        "name": node.get("name"),
    }
    transform = node.get("transform") or {}
    if "size" in node:
        record.update(
            x=round(transform.get("m02", 0), 2),
            y=round(transform.get("m12", 0), 2),
            w=round(node["size"]["x"], 2),
            h=round(node["size"]["y"], 2),
        )
    if transform and (abs(transform.get("m01", 0)) > 1e-6 or abs(transform.get("m10", 0)) > 1e-6):
        record["rotated"] = True
    if node.get("visible") is False:
        record["visible"] = False
    if node.get("opacity", 1) != 1:
        record["opacity"] = round(node["opacity"], 3)
    fills = [paint(document, p) for p in node.get("fillPaints") or []]
    if fills:
        record["fills"] = fills
    strokes = [paint(document, p) for p in node.get("strokePaints") or []]
    if strokes:
        record.update(
            strokes=strokes,
            strokeWeight=node.get("strokeWeight"),
            strokeAlign=node.get("strokeAlign"),
        )
    if node.get("cornerRadius"):
        record["radius"] = node["cornerRadius"]
    if node.get("rectangleCornerRadiiIndependent"):
        corners = ("TopLeft", "TopRight", "BottomRight", "BottomLeft")
        record["radii"] = [node.get(f"rectangle{c}CornerRadius") for c in corners]
    if node.get("effects"):
        record["effects"] = [
            {
                "type": e["type"],
                "offset": e.get("offset"),
                "radius": e.get("radius"),
                "spread": e.get("spread"),
                "color": hex_colour(e["color"]) if "color" in e else None,
            }
            for e in node["effects"]
        ]
    if node.get("stackMode") and node["stackMode"] != "NONE":
        keys = (
            "stackMode",
            "stackSpacing",
            "stackHorizontalPadding",
            "stackVerticalPadding",
            "stackPaddingRight",
            "stackPaddingBottom",
            "stackPrimarySizing",
            "stackCounterSizing",
            "stackPrimaryAlignItems",
            "stackCounterAlignItems",
        )
        record["autoLayout"] = {k: node[k] for k in keys if node.get(k) is not None}
    if node.get("stackPositioning"):
        record["layoutPositioning"] = node["stackPositioning"]
    if node["type"] == "TEXT":
        font = node.get("fontName") or {}
        record["text"] = (node.get("textData") or {}).get("characters", "")
        record["font"] = {
            "family": font.get("family"),
            "style": font.get("style"),
            "size": node.get("fontSize"),
            "lineHeight": node.get("lineHeight"),
            "letterSpacing": node.get("letterSpacing"),
            "align": node.get("textAlignHorizontal"),
            "autoResize": node.get("textAutoResize"),
        }
    if node.get("specBlockType") == "DOCUMENT":
        record["specBlock"] = True
    symbol = (node.get("symbolData") or {}).get("symbolID")
    if node["type"] == "INSTANCE" and symbol:
        record["component"] = guid(symbol)
    if node["type"] == "SYMBOL":
        if node.get("symbolDescription"):
            record["description"] = node["symbolDescription"]
        if node.get("componentPropDefs"):
            record["propertyDefs"] = [
                {
                    "id": guid(p["id"]) if p.get("id") else None,
                    "name": p.get("name"),
                    "type": p.get("type"),
                    "default": ((p.get("initialValue") or {}).get("textValue") or {}).get(
                        "characters", (p.get("initialValue") or {}).get("boolValue")
                    ),
                }
                for p in node["componentPropDefs"]
            ]
    if node.get("isStateGroup"):
        record["variantGroup"] = True
    if node.get("componentPropRefs"):
        record["propertyRefs"] = [
            {
                "field": r.get("componentPropNodeField"),
                "def": guid(r["defID"]) if r.get("defID") else None,
            }
            for r in node["componentPropRefs"]
        ]
    if node.get("vectorData") or node.get("fillGeometry"):
        record["hasVectorGeometry"] = True
    return record


def command_verify(args) -> int:
    raw, archive, version, schema_size, message, used, size = load(args.file)
    document = Document(message)
    report = {
        "file": args.file,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "zip_test": archive.testzip(),
        "zip_entries": [(i.filename, i.file_size, f"{i.CRC:08x}") for i in archive.infolist()],
        "meta": json.loads(archive.read("meta.json")),
        "fig_kiwi_version": version,
        "schema_definitions": schema_size,
        "document_bytes_decoded": f"{used} of {size}",
        "node_types": collections.Counter(n["type"] for n in document.nodes.values()),
        "images": [],
    }
    for info in archive.infolist():
        if info.filename.startswith("images/") and not info.is_dir():
            data = archive.read(info)
            entry = {
                "name": info.filename,
                "sha1_matches_name": hashlib.sha1(data).hexdigest() == info.filename[7:],
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            }
            if data[:8] == b"\x89PNG\r\n\x1a\n":
                entry["png"] = struct.unpack(">II", data[16:24])
            report["images"].append(entry)
    if args.metadata:
        archived = {}
        for element in ET.parse(args.metadata).getroot().iter():
            if element.get("id"):
                archived[element.get("id")] = (
                    element.get("name"),
                    float(element.get("width", 0)),
                    float(element.get("height", 0)),
                )
        missing = [k for k in archived if k not in document.nodes]
        different = []
        for node_id, (name, width, height) in archived.items():
            node = document.nodes.get(node_id)
            if not node or node["type"] == "CANVAS":
                continue
            size_ = node.get("size", {"x": 0.0, "y": 0.0})
            if (
                node.get("name") != name
                or abs(size_["x"] - width) > 0.6
                or abs(size_["y"] - height) > 0.6
            ):
                different.append(node_id)
        report["metadata_compare"] = {
            "archived_nodes": len(archived),
            "missing_from_fig": missing,
            "name_or_size_differs": different,
            "page_nodes_not_in_metadata": len(document.page_ids() - set(archived)),
        }
    json.dump(report, sys.stdout, indent=1, default=str)
    print()
    return 0


def command_export(args) -> int:
    _, archive, version, _, message, _, _ = load(args.file)
    document = Document(message)
    title = json.loads(archive.read("meta.json")).get("file_name")
    layers = [
        layer_record(document, node_id, node)
        for node_id, node in document.nodes.items()
        if node["type"] != "VARIABLE"
        and not (node["type"] == "SPEC_BLOCK" and node.get("specBlockType") != "DOCUMENT")
    ]
    variables = []
    for node_id, node in document.variables.items():
        variables.append(
            {
                "id": node_id,
                "name": node.get("name"),
                "type": node.get("variableResolvedType"),
                "aliasOf": document.variable_alias(node),
                "value": document.variable_value(node),
                "scopes": node.get("variableScopes") or [],
            }
        )
    payload = {
        "schema": "tmt-figma-native-layers/1",
        "file": title,
        "source": f"decoded from a local native .fig copy (canvas.fig, fig-kiwi v{version})",
        "note": "Vector geometry blobs and image bytes are not included. Image fills are "
        "identified by SHA-1, the name Figma gives the image inside the .fig.",
        "variables": variables,
        "layers": layers,
    }
    with open(args.layers, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=0)
        handle.write("\n")
    lines = [f"# Live text: {title}", ""]
    lines.append("Generated from the native .fig by `tools/fig_archive_tool.py export`.")
    lines.append("Text is copied exactly as stored; line breaks inside a layer appear as ` / `.")
    lines.append(
        "This is a historical transcription. Status words in the layers (such as"
        ' "Review candidate") are the original Figma text; current status is in'
        " `../STATUS_REGISTER.md`."
    )
    lines.append("")
    pages = [k for k, n in document.nodes.items() if n["type"] == "CANVAS"]
    for page in pages:
        if document.nodes[page].get("internalOnly"):
            continue
        for _, top in document.children[page]:
            node = document.nodes[top]
            texts = []

            def walk(node_id: str, texts=texts) -> None:
                current = document.nodes[node_id]
                if current["type"] == "TEXT":
                    texts.append((node_id, (current.get("textData") or {}).get("characters", "")))
                if current.get("specBlockType") == "DOCUMENT":
                    texts.append((node_id, "(spec block; see specs/)"))
                for _, child in document.children[node_id]:
                    walk(child)

            walk(top)
            if not texts:
                continue
            lines.append(f"## `{top}` {node.get('name')}")
            lines.append("")
            lines.append("| Layer | Text |")
            lines.append("|---|---|")
            for node_id, text in texts:
                clean = text.replace("|", "\\|").replace("\r", "").replace("\n", " / ")
                lines.append(f"| `{node_id}` | {clean} |")
            lines.append("")
    with open(args.live_text, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines).rstrip() + "\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("verify", help="check a .fig and print a JSON report")
    verify.add_argument("file")
    verify.add_argument("--metadata", help="archived metadata/*.xml page to compare against")
    verify.set_defaults(run=command_verify)
    export = commands.add_parser("export", help="write layer JSON and live-text Markdown")
    export.add_argument("file")
    export.add_argument("layers")
    export.add_argument("live_text")
    export.set_defaults(run=command_export)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
