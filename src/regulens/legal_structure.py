"""Map observed Formex structures to source-addressed legal nodes."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET

from .text_renderer import display, events, locators, raw_text

ROMAN = ("I II III IV V VI VII VIII IX X XI XII XIII XIV").split()
TYPES = {
    "CONS.ACT": "document", "ACT": "document", "CONS.ANNEX": "annex", "ANNEX": "annex",
    "PARAG": "paragraph", "ALINEA": "subparagraph", "ARTICLE": "article",
    "PREAMBLE": "preamble", "PREAMBLE.INIT": "introduction", "GR.VISA": "legal_bases",
    "VISA": "legal_basis", "GR.CONSID": "whereas", "GR.CONSID.INIT": "whereas_intro",
    "CONSID": "recital", "PREAMBLE.FINAL": "enacting_formula", "FINAL": "final",
    "ENACTING.TERMS": "enacting_terms", "QUOT.S": "quotation", "TBL": "table",
    "ROW": "row", "CELL": "cell", "NOTE": "note", "SIGNATURE": "signature",
    "BIB.INSTANCE": "metadata", "FAM.COMP": "metadata", "INFO.CONSLEG": "metadata", "INFO.PROD": "metadata",
}
WRAPPERS = {"CONS.DOC", "LIST", "CONTENTS", "CORPUS"}
INLINE = {
    "TI", "STI", "TI.ART", "STI.ART", "NO.P", "NO.PARAG", "TXT", "HT", "FT", "IE",
    "QUOT.START", "QUOT.END", "DATE", "REF.DOC", "REF.DOC.OJ", "LINK", "EEA",
    "PL.DATE", "SIGNATORY", "NOTE.REF",
}
ADDRESS = {"article", "paragraph", "point", "subpoint", "chapter", "section", "annex", "definition", "recital"}


def stable_id(*keys):
    value = json.dumps(keys, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def field(element, *paths):
    for path in paths:
        match = element.find(path)
        if match is not None:
            return raw_text(match)
    return None


def number_key(value):
    return (value or "").strip().strip("().").strip().lower()


def annex_key(value):
    value = str(value).strip().upper()
    if value.isdecimal() and 1 <= int(value) <= len(ROMAN):
        return ROMAN[int(value) - 1]
    return value


def classify(element, parent, ancestors):
    tag = element.tag
    heading = field(element, "TITLE/TI")
    owner = parent["node_type"] if parent else None
    if tag == "TITLE":
        return "heading", None, raw_text(element)
    if tag == "P":
        if owner in {"heading", "metadata", "note", "cell"} or (
            ancestors and ancestors[-1].tag in {"TI.ART", "STI.ART", "TI", "STI"}
        ):
            return None, None, None
        if not (element.text or "").strip() and all(
            child.tag in WRAPPERS | {"TBL", "GR.SEQ", "NP"} and not (child.tail or "").strip()
            for child in element
        ):
            return None, None, None
        return "text_block", None, None
    if tag in {"ITEM", "NP"}:
        if tag == "NP" and owner in {"point", "subpoint", "definition", "recital", "heading"}:
            # NP is the label+text wrapper when contained directly in ITEM/CONSID/TITLE.
            if ancestors and ancestors[-1].tag in {"ITEM", "CONSID", "TI", "STI"}:
                return None, None, None
        number = field(element, "NP/NO.P", "NO.P")
        if owner in {"heading", "metadata"}:
            return None, None, None
        if parent and parent["article"] == "3" and owner == "subparagraph" and (
            re.fullmatch(r"[0-9]+[a-z]?", number_key(number)) and ancestors and ancestors[-1].tag == "LIST"
        ) and parent["paragraph"] is None:
            return "definition", number, None
        nested = parent and (parent["point"] is not None or owner in {"point", "subpoint", "definition"})
        return ("subpoint" if nested else "point"), number, None
    if tag == "DIVISION":
        match = re.fullmatch(r"(CHAPTER|KAPITEL|SECTION|ABSCHNITT)\s+(\w+)", (heading or "").strip(), re.I)
        if match:
            return ("chapter" if match[1].lower() in {"chapter", "kapitel"} else "section"), match[2], field(element, "TITLE/STI")
        return "unknown", None, heading
    if tag == "GR.SEQ":
        label = field(element, "TITLE/TI/NP/NO.P")
        match = re.match(r"(?:section|abschnitt)\s+(\w+)", heading or "", re.I)
        return "annex_section", label or (match[1] if match else None), field(element, "TITLE/TI/NP/TXT") or heading
    if tag in {"CONS.ANNEX", "ANNEX"}:
        match = re.match(r"(?:annex|anhang)\s+([IVXLCDM]+)", heading or "", re.I)
        return "annex", match[1] if match else None, field(element, "TITLE/STI") or heading
    if tag == "ARTICLE":
        return "article", field(element, "TI.ART"), field(element, "STI.ART")
    if tag == "PARAG":
        return "paragraph", field(element, "NO.PARAG"), None
    if tag == "CONSID":
        return "recital", field(element, "NP/NO.P"), None
    if tag in TYPES:
        return TYPES[tag], None, None
    if tag in WRAPPERS | INLINE:
        return None, None, None
    return "unknown", None, None


class FormexTree(ET.TreeBuilder):
    """Track structural deletions without renumbering the original XML events."""

    def __init__(self):
        super().__init__()
        self.parents = []
        self.deleted = []
        self.open_delete = None

    def start(self, tag, attrs):
        element = super().start(tag, attrs)
        if self.open_delete and self.parents[-1] is self.open_delete[0]:
            self.deleted.append((self.parents[-1], element))
        self.parents.append(element)
        return element

    def end(self, tag):
        self.parents.pop()
        return super().end(tag)

    def pi(self, target, text):
        if target not in {"CLG.MDFO", "CLG.MDFC"}:
            return
        attrs = ET.fromstring(f"<change {text}/>").attrib
        if target == "CLG.MDFO" and attrs.get("ACTION") == "DELETED":
            if self.open_delete or attrs.get("LEVEL") != "STRUCTURE" or not self.parents:
                raise ValueError("Unsupported FORMEX deletion")
            self.open_delete = self.parents[-1], attrs, len(self.deleted)
        elif target == "CLG.MDFC" and self.open_delete:
            parent, opening, start = self.open_delete
            if attrs["ID"] == opening["IDREF"]:
                if (attrs["IDREF"] != opening["ID"] or self.parents[-1] is not parent
                        or start == len(self.deleted)):
                    raise ValueError("Invalid FORMEX deletion boundary")
                self.open_delete = None

    def close(self):
        if self.open_delete:
            raise ValueError("Unclosed FORMEX deletion")
        return super().close()


def parse_document(root_dir, metadata, sources):
    """Return records and coverage. Metadata stays represented by source nodes."""
    version = metadata.get("formex_prod_seq", metadata["language_version"])
    document_id = stable_id(metadata["celex"], metadata["language"], version)
    document = {**metadata, "document_id": document_id, "document_version": version,
                "document_kind": metadata.get("document_kind", "consolidated")}
    nodes, issues, coverage = [], [], []
    counts = defaultdict(Counter)
    main = None
    for source in sources:
        tree = FormexTree()
        root = ET.parse(root_dir / source["path"], parser=ET.XMLParser(target=tree)).getroot()
        locations = locators(root)
        assigned = {}
        event_order = {}
        positions = {}
        def index_events(element):
            positions[locations[element]] = len(event_order)
            for key in ("boundary", "marker", "text"):
                event_order[key, locations[element]] = len(event_order)
            for child in element:
                index_events(child)
                event_order["tail", locations[child]] = len(event_order)
        index_events(root)
        # Structural retrieval addresses the unmodified file by event order.
        # Remove only after indexing, before any node, parent text or reference.
        for parent, obsolete in tree.deleted:
            if (obsolete.tail or "").strip():
                raise ValueError("Unexpected mixed content after a FORMEX deletion")
            parent.remove(obsolete)
        root_parent = main
        if main is None:
            if root.tag == "CONS.ACT":
                info = root.find("INFO.CONSLEG")
                if (info.get("PROD.SEQ") != version or root.findtext("CONS.DOC/BIB.INSTANCE/LG.DOC") != document["language"].upper()
                        or info.get("START.DATE") != metadata["consolidation_start_date"].replace("-", "")):
                    raise ValueError(f"Consolidated metadata mismatch: {source['path']}")
            elif root.tag != "ACT" or root.findtext("BIB.INSTANCE/LG.DOC") != document["language"].upper():
                raise ValueError(f"Unexpected Formex act: {source['path']}")
        elif root.tag != "ANNEX" or root.findtext("BIB.INSTANCE/LG.DOC") != document["language"].upper():
            raise ValueError(f"Unexpected Formex annex: {source['path']}")
        def visit(element, parent, ancestors=()):
            kind, number, title = classify(element, parent, ancestors)
            if kind:
                parent_id = parent["node_id"] if parent else None
                key = number_key(number)
                if kind == "article":
                    key = element.attrib["IDENTIFIER"].lstrip("0").lower()
                if kind in {"chapter", "annex"}:
                    key = key.upper()
                siblings = counts[parent_id]
                siblings[kind] += 1
                key = key or str(siblings[kind])
                component = f"{kind}:{key}"
                siblings[component] += 1
                if siblings[component] > 1:
                    component += f"~{siblings[component]}"
                address = {col: parent[col] if parent else None for col in sorted(ADDRESS)}
                if kind in ADDRESS:
                    address[kind] = key
                if kind == "subpoint":
                    address["point"] = address["point"] or key
                path = (parent["structure_path"] + "/" if parent else "") + component
                node_id = stable_id(document_id, path)
                node = dict(node_id=node_id, document_id=document_id, celex=document["celex"],
                            language=document["language"], document_version=version, node_type=kind,
                            original_tag=element.tag, number=number, number_key=key if number or kind == "article" else None,
                            title=title, parent_node_id=parent_id, sibling_order=sum(siblings.values()) // 2 - 1,
                            structure_path=path, raw_text=raw_text(element),
                            rendered_text=display(events(element, locations)), text_segments=[],
                            source_file=source["path"], source_url=document["source_url"],
                            source_xml_locator=locations[element], raw_file_hash=source["sha256"],
                            source_order=positions[locations[element]], xml_attributes=dict(element.attrib), **address)
                if kind in {"unknown", "annex"} and (kind == "unknown" or not number):
                    issues.append(dict(document_id=document_id, node_id=node_id, kind="unmapped_structure",
                                       source_file=source["path"], locator=locations[element], detail=element.tag))
                if siblings[kind + ":" + key] > 1:
                    issues.append(dict(document_id=document_id, node_id=node_id, kind="duplicate_sibling_number",
                                       source_file=source["path"], locator=locations[element], detail=kind + ":" + key))
                assigned[element] = parent = node
                nodes.append(node)
            if kind == "metadata":
                return
            for child in element:
                visit(child, parent, (*ancestors, element))
        visit(root, root_parent)
        if main is None:
            main = assigned[root]
        claimed = Counter()
        for element, node in assigned.items():
            owned = events(element, locations, set(assigned) - {element})
            run = []
            def add_segment():
                if not run:
                    return
                raw = "".join(v for k, v, _ in run if k in {"text", "tail"})
                rendered = display(run)
                if raw or rendered:
                    node["text_segments"].append(dict(
                        segment_id=stable_id(node["node_id"], len(node["text_segments"])),
                        type=node["node_type"], number=node["number"], raw_text=raw, text=rendered,
                        source_order=next(event_order[k, l] for k, v, l in run if k != "boundary" and v),
                        xml_locations=list(dict.fromkeys(l for k, _, l in run if k != "boundary"))))
                run.clear()
            for event in owned:
                k, v, loc = event
                if k == "child":
                    add_segment()
                else:
                    run.append(event)
                    if k in {"text", "tail"}:
                        claimed[(k, v, loc)] += 1
            add_segment()
        expected = Counter(e for e in events(root, locations) if e[0] in {"text", "tail"})
        if claimed != expected:
            raise ValueError(f"Text ownership mismatch: {source['path']}")
        coverage.append(dict(source_file=source["path"], text_runs=sum(expected.values()),
                             deleted_xml_locations=[locations[e] for _, e in tree.deleted],
                             text_chars=sum(len(v) * n for (_, v, _), n in expected.items())))
    if document["document_kind"] == "original":
        actual = [n["annex"] for n in nodes if n["node_type"] == "annex"]
        expected_annexes = ROMAN[:13]
        if actual != expected_annexes:
            issues.append(dict(document_id=document_id, node_id=main["node_id"], kind="annex_sequence",
                               source_file=main["source_file"], locator=".", detail=f"Annex sequence: {actual}"))
    return document, nodes, issues, coverage
