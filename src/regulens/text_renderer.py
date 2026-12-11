"""Formex character streams and display boundaries."""
from collections import defaultdict


BLOCKS = {
    "TITLE", "TI", "STI", "TI.ART", "STI.ART", "ARTICLE", "DIVISION", "GR.SEQ",
    "ALINEA", "PARAG", "P", "LIST", "ITEM", "NP", "CONTENTS", "TBL", "CONSID",
    "PREAMBLE", "PREAMBLE.INIT", "PREAMBLE.FINAL", "VISA", "GR.CONSID.INIT",
    "CONS.ANNEX", "ANNEX", "FINAL", "QUOT.S", "SIGNATURE", "ROW",
}
NUMBERS = {"NO.P", "NO.PARAG"}


def raw_text(element):
    return "".join(element.itertext())


def locators(root):
    result = {}
    def visit(element, location):
        result[element] = location
        counts = defaultdict(int)
        for child in element:
            counts[child.tag] += 1
            visit(child, f"{location}/{child.tag}[{counts[child.tag]}]")
    visit(root, ".")
    return result


def events(element, locations, skip=frozenset()):
    """Yield raw character runs, display markers, and boundaries in XML order."""
    location = locations[element]
    if element in skip:
        yield ("child", "", location)
        return
    tag = element.tag
    if tag in BLOCKS:
        yield ("boundary", "\n\n", location)
    if tag in {"NOTE", "NOTE.REF"}:
        yield ("marker", " [", location)
    if tag in {"QUOT.START", "QUOT.END"} and element.get("CODE"):
        yield ("marker", chr(int(element.attrib["CODE"], 16)), location)
    script = element.get("TYPE") if tag == "HT" else tag
    if script in {"SUP", "SUB"}:
        marker = "^" if script == "SUP" else "_"
        grouped = not raw_text(element).isdecimal()
        yield ("marker", marker + ("(" if grouped else ""), location)
    if tag == "IE":
        yield ("boundary", " ", location)
    if element.text is not None:
        yield ("text", element.text, location)
    for index, child in enumerate(element):
        if tag == "ROW" and child.tag == "CELL" and index:
            yield ("marker", "\t", locations[child])
        yield from events(child, locations, skip)
        if child.tail is not None:
            yield ("tail", child.tail, locations[child])
    if tag in {"NOTE", "NOTE.REF"}:
        yield ("marker", "] ", location)
    if script in {"SUP", "SUB"} and grouped:
        yield ("marker", ")", location)
    if tag in NUMBERS:
        yield ("boundary", " ", location)
    if tag in BLOCKS:
        yield ("boundary", "\n" if tag == "ROW" else "\n\n", location)


def display(stream):
    parts = []
    pending = ""
    for kind, value, _ in stream:
        if kind == "boundary":
            if value.count("\n") >= pending.count("\n"):
                pending = value
        elif kind != "child" and value:
            if pending and parts and (pending != " " or not parts[-1][-1].isspace() and not value[0].isspace()):
                parts.append(pending)
            parts.append(value)
            pending = ""
    return "".join(parts)
