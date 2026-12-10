"""Deterministic Formex references. Offsets index the owning node segment's raw text."""
import re
from collections import defaultdict

from .legal_structure import annex_key, number_key, stable_id

FLAGS = re.I
NUM = r"[0-9]+[a-z]?"
LABEL = r"(?:\([a-z0-9]+\)|(?:[0-9]+[a-z]?|(?!of\b)[a-z]{1,2}|[ivxlcdm]{3,5})\)?)"
CONNECT = r"(?:\s*,\s*|\s+(?:and|or|und|oder)\s+)"
ARTICLE_UNIT = rf"{NUM}(?:\s*\({NUM}\)(?:\s*\([a-z0-9]+\))?(?:\s*\([a-z0-9]+\))?|\s+Absatz\s+{NUM}(?:\s+Buchstabe[n]?\s+{LABEL})?)?"
ORD = r"(?:[IVXLCDM]+|\d+[a-z]?)"
ARTICLE = re.compile(rf"\b(?:Articles?|Artikel)\s+(?P<body>{ARTICLE_UNIT}(?:{CONNECT}{ARTICLE_UNIT})*)(?!\w)", FLAGS)
LEVELS = re.compile(rf"\b(?P<kind>Annex(?:es)?|Anh(?:ang|änge|ängen)|Chapter[s]?|Kapitel|Sections?|Abschnitte?[n]?)\s+(?P<body>{ORD}(?:{CONNECT}{ORD})*)(?![\w/])", FLAGS)
RELATIVE = re.compile(rf"\b(?P<kind>paragraphs?|Abs(?:atz|ätze|ätzen)|points?|Buchstabe[n]?|Nummer[n]?)\s+(?P<body>{LABEL}(?:{CONNECT}{LABEL})*)(?![\w/])", FLAGS)
SELF = re.compile(r"\b(?:this Article|dies(?:er|em|es|en) Artikel)\b", FLAGS)
INVERTED = re.compile(
    rf"\b(?:(?:points?|Buchstabe[n]?|Nummer[n]?)\s+(?P<point>{LABEL}(?:{CONNECT}{LABEL})*)"
    rf"(?:,\s*|\s+)(?:of\s+|des\s+)?"
    rf"(?:(?:paragraph|Absatz)\s+(?P<para>{NUM})(?:,\s*|\s+)(?:of\s+|des\s+)?)?"
    rf"|(?:paragraph|Absatz)\s+(?P<onlypara>{NUM})\s+(?:of|des)\s+)"
    rf"(?:Article|Artikel)\s+(?P<article>{NUM})(?![\w(])", FLAGS)
POST_POINT = re.compile(
    rf"\b(?:Article|Artikel)\s+(?P<article>{NUM})(?:\s*\((?P<enpara>{NUM})\)|\s+Absatz\s+(?P<depara>{NUM}))?"
    rf"(?:,\s*|\s+)(?:points?|Buchstabe[n]?|Nummer[n]?)\s+(?P<points>{LABEL}(?:{CONNECT}{LABEL})*)(?!\w)", FLAGS)
ANNEX_CHILD = re.compile(
    rf"\b(?:points?\s+(?P<point>{LABEL})\s+of\s+)?(?:Section|Abschnitt)\s+(?P<section>[A-Z0-9])"
    rf"\s+(?:of\s+)?(?:Annex|Anhang)\s+(?P<annex>{ORD})(?!\w)"
    rf"(?:\s+Nummer\s+(?P<number>{LABEL}))?", FLAGS)
EXTERNAL = re.compile(
    r"\b(?P<kind>Recommendations?|Regulations?|Verordnung(?:en)?|Directives?|Richtlinie[n]?|Decisions?|Beschl(?:uss|üsse))"
    r"\s*(?:\((?P<community>EU|EC|EG|EEC|EWG|Euratom)\)\s*)?(?:No\.?\s*|Nr\.?\s*)?"
    r"(?P<a>\d{1,4})\s*/\s*(?P<b>\d{1,4})(?:\s*/\s*(?:EU|EC|EG|EEC|EWG|Euratom))?(?!\w)", FLAGS)
ACT_SCOPE = re.compile(
    r"^\s*(?:(?:(?:,\s*)?Buchstaben?\s+[a-z](?:\s+(?:und|oder)\s+[a-z])?)?\s*(?:,\s*)?(?:of|under|der|des|nach|gemäß)\s+(?:the\s+)?|,\s*in\s+)"
    r"(?:Annex\s+to\s+)?(?:Council\s+)?(?:Recommendation|Regulation|Directive|Decision|Verordnung|Richtlinie|Beschluss|"
    r"Treaty|Vertrag)\b", FLAGS)
ANAPHORIC_SCOPE = re.compile(
    r"^\s*,?\s*(?:(?:of|under)\s+(?:that|the same)\s+(?:Regulation|Directive|Decision|Treaty)"
    r"|(?:jener|derselben|der genannten|der vorgenannten)\s+(?:Verordnung|Richtlinie|Entscheidung))\b", FLAGS)
TREATY_SCOPE = re.compile(r"\b(?:Treaty on (?:the Functioning of )?the European Union|Vertrag über die Arbeitsweise der Europäischen Union)\b", FLAGS)
PART = re.compile(rf"^(?P<article>{NUM})(?:\s*\((?P<p>{NUM})\)(?:\s*\((?P<a>[a-z0-9]+)\))?(?:\s*\((?P<b>[a-z0-9]+)\))?|\s+Absatz\s+(?P<dp>{NUM})(?:\s+Buchstabe[n]?\s+(?P<da>{LABEL}))?)?$", FLAGS)


def celex_for(match):
    kind, a, b = match["kind"].lower(), match["a"], match["b"]
    category = "R" if kind.startswith(("reg", "ver")) else "L" if kind.startswith(("dir", "richt")) else "D"
    if kind.startswith("recommendation"):
        category = "H"
    if len(a) == 4 and 1950 <= int(a) <= 2100 and not (len(b) == 4 and 1950 <= int(b) <= 2100):
        year, number = a, b
    elif len(b) == 4 and 1950 <= int(b) <= 2100 and not (len(a) == 4 and 1950 <= int(a) <= 2100):
        year, number = b, a
    else:
        return None
    return f"3{year}{category}{int(number):04d}"


def expressions(text):
    occupied = []
    for pattern in (ANNEX_CHILD, INVERTED, POST_POINT, ARTICLE, LEVELS, RELATIVE, SELF):
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(start < right and end > left for left, right in occupied):
                continue
            occupied.append((start, end))
            if pattern is ANNEX_CHILD:
                yield match, "annex_child", (match["annex"], match["section"], match["point"] or match["number"])
            elif pattern in {INVERTED, POST_POINT}:
                if pattern is INVERTED:
                    values = match["point"]
                    paragraph = match["para"] or match["onlypara"]
                else:
                    values = match["points"]
                    paragraph = match["enpara"] or match["depara"]
                for value in re.split(CONNECT, values, flags=FLAGS) if values else [None]:
                    yield match, "article", (match["article"], paragraph, value, None)
            elif pattern is SELF:
                yield match, "self", ()
            else:
                for value in re.split(CONNECT, match["body"], flags=FLAGS):
                    if pattern is ARTICLE:
                        part = PART.fullmatch(value)
                        if part:
                            yield match, "article", (part["article"], part["p"] or part["dp"],
                                                     part["a"] or part["da"], part["b"])
                    else:
                        kind = match["kind"].lower()
                        if kind.startswith(("paragraph", "abs", "nummer")) and not re.fullmatch(NUM, number_key(value), FLAGS):
                            continue
                        if kind.startswith(("point", "buchstabe")) and number_key(value) in {"of", "as", "to", "in", "on", "at", "is", "by", "or", "an"} and not value.startswith("("):
                            continue
                        yield match, kind, (value,)


def extract_references(documents, nodes, chunks):
    indexes = defaultdict(list)
    by_id = {node["node_id"]: node for node in nodes}
    chunk_by_segment = {sid: c["chunk_id"] for c in chunks if c["retrievable"] for sid in c["source_segment_ids"]}
    doc_by_celex_language = {(d["celex"], d["language"]): d["document_id"] for d in documents}
    for node in nodes:
        kind = node["node_type"]
        key = node["number_key"]
        doc = node["document_id"]
        if "/quotation:" in node["structure_path"]:
            continue
        if kind in {"article", "chapter", "section", "annex"}:
            indexes[doc, kind, key].append(node)
        if kind in {"paragraph", "point", "subpoint", "definition"} and key:
            indexes[doc, kind, node["article"], node["paragraph"], key].append(node)

    def ancestor(source, kind):
        node = source
        while node and node["node_type"] != kind:
            node = by_id.get(node["parent_node_id"])
        return node

    def inside(target, parent):
        return target["structure_path"].startswith(parent["structure_path"] + "/")

    def lookup(source, doc, kind, args):
        value = number_key(args[0]) if args else None
        if kind == "self":
            current = ancestor(source, "article")
            return [current] if current else []
        if kind == "article":
            article, para, point, subpoint = (number_key(a) or None for a in args)
            if point:
                if article == "3" and not para:
                    return indexes[doc, "definition", article, None, point]
                roots = indexes[doc, "definition" if article == "3" and para else "paragraph", article,
                                None if article == "3" else para, para] if para else []
                results = indexes[doc, "point", article, para, point] + indexes[doc, "subpoint", article, None if article == "3" else para, point]
                if roots:
                    results = [n for n in results if any(inside(n, root) for root in roots)]
                if subpoint:
                    return [n for n in indexes[doc, "subpoint", article, para, subpoint]
                            if any(inside(n, root) for root in results)]
                return results
            if para:
                return indexes[doc, "definition" if article == "3" else "paragraph", article,
                               None if article == "3" else para, para]
            return indexes[doc, "article", article]
        if kind == "annex_child":
            annex, section, point = args
            roots = indexes[doc, "annex", annex_key(annex)]
            matches = [n for n in nodes if n["document_id"] == doc and n["node_type"] == "annex_section"
                       and n["number_key"] == number_key(section) and any(inside(n, root) for root in roots)]
            if point:
                return [n for n in indexes[doc, "point", None, None, number_key(point)]
                        if any(inside(n, root) for root in matches)]
            return matches
        if kind.startswith(("annex", "anh")):
            return indexes[doc, "annex", annex_key(value)]
        if kind.startswith(("chapter", "kapitel")):
            return indexes[doc, "chapter", value.upper()]
        if kind.startswith(("section", "abschnitt")):
            current = ancestor(source, "annex")
            if current:
                return [n for n in nodes if n["document_id"] == doc and n["node_type"] == "annex_section"
                        and n["number_key"] == value and inside(n, current)]
            matches = indexes[doc, "section", value]
            same_chapter = [n for n in matches if source["chapter"] and n["chapter"] == source["chapter"]]
            return same_chapter or matches
        if kind.startswith(("paragraph", "abs")) and source["article"]:
            return indexes[doc, "paragraph", source["article"], value, value]
        if kind.startswith(("point", "buchstabe", "nummer")):
            scope = next((p for t in ("definition", "paragraph", "annex_section", "annex")
                          if (p := ancestor(source, t))), None)
            if scope:
                matches = [n for t in ("point", "subpoint") for n in
                           indexes[doc, t, source["article"], source["paragraph"], value] if inside(n, scope)]
                if kind.startswith("buchstabe") or not value.isdecimal():
                    current = ancestor(source, "subpoint")
                    parent_point = ancestor(current or source, "point")
                    local = [n for n in matches if parent_point and inside(n, parent_point)]
                    return local or matches
                return matches
        return []

    records = []
    for node in nodes:
        if node["node_type"] in {"metadata", "document", "introduction", "enacting_formula"}:
            continue
        def add(segment, match, kind, args, scope=None):
            celex = node["celex"]
            external = scope is not None
            if external:
                celex = celex_for(scope) if isinstance(scope, re.Match) else None
            if external:
                target_doc = doc_by_celex_language.get((celex, node["language"]))
            else:
                target_doc = node["document_id"]
            matches = lookup(node, target_doc, kind, args) if target_doc and kind != "act" else []
            if kind == "act" and target_doc:
                matches = [n for n in nodes if n["document_id"] == target_doc and n["node_type"] == "document"]
            target = matches[0] if len(matches) == 1 else None
            status = "resolved" if target else "ambiguous" if len(matches) > 1 else "unresolved"
            sid = segment["segment_id"]
            records.append(dict(reference_id=stable_id(sid, *match.span(), kind, args),
                                source_node_id=node["node_id"], source_chunk_id=chunk_by_segment.get(sid),
                                source_segment_id=sid, target_document_id=target_doc, target_celex=celex,
                                target_node_id=target["node_id"] if target else None,
                                target_structure_path=target["structure_path"] if target else None,
                                candidate_node_ids=[n["node_id"] for n in matches],
                                reference_text=match[0], reference_type="external" if external else "internal",
                                target_kind=kind, target_labels=list(args), resolution_status=status,
                                start_char=match.start(), end_char=match.end()))
        for segment in node["text_segments"]:
            text = segment["raw_text"]
            acts = list(EXTERNAL.finditer(text))
            seen = set()
            for match, kind, args in expressions(text):
                signature = (*match.span(), kind, args)
                if signature in seen:
                    continue
                seen.add(signature)
                # Article labels are structural metadata, not self-citations.
                if node["node_type"] == "article" and match.start() == 0 and kind == "article" and (
                    match[0] == node["number"] or match[0] in (node["number"] or "")
                ):
                    continue
                following = text[match.end():]
                qualifier = ACT_SCOPE.match(following)
                scope = None
                if qualifier:
                    offset = match.end() + qualifier.start()
                    scope = next((m for m in acts if offset <= m.start() <= offset + len(qualifier[0])), True)
                elif ANAPHORIC_SCOPE.match(following):
                    scope = True
                elif node["node_type"] == "legal_basis" and TREATY_SCOPE.search(text):
                    scope = True
                elif ancestor(node, "quotation"):
                    scope = True
                add(segment, match, kind, args, scope)
            for match in acts:
                add(segment, match, "act", (match["a"], match["b"]), match)
    return records
