from pathlib import Path
import argparse
import shutil
import tempfile
import zipfile
import xml.etree.ElementTree as ET


parser = argparse.ArgumentParser(description="Patch DOCX fonts and common manuscript layout settings.")
parser.add_argument("docx", type=Path)
parser.add_argument("--font", default="Times New Roman")
parser.add_argument("--double-spacing", action="store_true")
parser.add_argument("--line-numbers", action="store_true")
args = parser.parse_args()

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", W_NS)
W = f"{{{W_NS}}}"


def wattr(name):
    return W + name


def ensure_child(parent, tag, prepend=False):
    child = parent.find(tag)
    if child is None:
        child = ET.Element(tag)
        if prepend:
            parent.insert(0, child)
        else:
            parent.append(child)
    return child


def set_rfonts(rpr):
    rfonts = ensure_child(rpr, W + "rFonts", prepend=True)
    for attr in ["ascii", "hAnsi", "cs", "eastAsia"]:
        rfonts.set(wattr(attr), args.font)


def ensure_bold(rpr):
    for tag in ["b", "bCs"]:
        child = ensure_child(rpr, W + tag)
        child.set(wattr("val"), "1")


def set_double_spacing(ppr):
    spacing = ensure_child(ppr, W + "spacing")
    spacing.set(wattr("line"), "480")
    spacing.set(wattr("lineRule"), "auto")


def add_line_numbers(sectpr):
    ln = ensure_child(sectpr, W + "lnNumType")
    ln.set(wattr("countBy"), "1")
    ln.set(wattr("restart"), "continuous")


def patch_styles(root):
    doc_defaults = root.find(W + "docDefaults")
    if doc_defaults is not None:
        rpr_default = ensure_child(doc_defaults, W + "rPrDefault")
        rpr = ensure_child(rpr_default, W + "rPr")
        set_rfonts(rpr)
        if args.double_spacing:
            ppr_default = ensure_child(doc_defaults, W + "pPrDefault")
            ppr = ensure_child(ppr_default, W + "pPr")
            set_double_spacing(ppr)

    for style in root.iter(W + "style"):
        style_id = style.get(wattr("styleId"), "")
        rpr = ensure_child(style, W + "rPr")
        set_rfonts(rpr)
        if style_id.startswith("Heading"):
            ensure_bold(rpr)
        if args.double_spacing and style_id in {"Normal", "BodyText", "BodyText2", "BodyText3"}:
            ppr = ensure_child(style, W + "pPr")
            set_double_spacing(ppr)


def patch_document(root):
    for r in root.iter(W + "r"):
        rpr = r.find(W + "rPr")
        if rpr is None:
            rpr = ET.Element(W + "rPr")
            r.insert(0, rpr)
        set_rfonts(rpr)

    for p in root.iter(W + "p"):
        ppr = p.find(W + "pPr")
        if ppr is None:
            ppr = ET.Element(W + "pPr")
            p.insert(0, ppr)
        if args.double_spacing:
            set_double_spacing(ppr)

    if args.line_numbers:
        for sectpr in root.iter(W + "sectPr"):
            add_line_numbers(sectpr)


def patch_generic_xml(root):
    for r in root.iter(W + "r"):
        rpr = r.find(W + "rPr")
        if rpr is None:
            rpr = ET.Element(W + "rPr")
            r.insert(0, rpr)
        set_rfonts(rpr)


def patch_xml(data, filename):
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return data

    if filename == "word/styles.xml":
        patch_styles(root)
    elif filename == "word/document.xml":
        patch_document(root)
    elif filename.startswith("word/") and filename.endswith(".xml"):
        patch_generic_xml(root)
    else:
        return data

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
    tmp_path = Path(tmp.name)

with zipfile.ZipFile(args.docx, "r") as zin, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename.startswith("word/") and item.filename.endswith(".xml"):
            data = patch_xml(data, item.filename)
        zout.writestr(item, data)

shutil.move(str(tmp_path), str(args.docx))
