"""Shared parsing for question hints, claim binding and recovery."""
import re
from dataclasses import dataclass, replace
from unicodedata import normalize

from .legal_structure import annex_key


# The same structural convention used by legal_structure.classify for this Act.
_DEFINITIONS_ARTICLE = "3"
_NUM = r"\d+[a-z]?(?![0-9a-z])"
_ACT = r"(?:directive|regulation|recommendation)\s+(?:\(eu\)\s*)?\d+\s*/\s*\d+(?:/ec)?"
_ACT_IN_GAP = re.compile(_ACT)
_ANNEX_NUMBERS = "一 二 三 四 五 六 七 八 九 十 十一 十二 十三 十四".split()
_POINT = r"\(\s*([a-z])\s*\)"
_JOIN = r"(?:,?\s*(?:and|or)\b|,|以及|和|或|及|、)"
_RANGE = r"(?:至|到|through|to\b|[-–—])"
_REFERENCE = re.compile(
    rf"(?:(?P<prefix>{_ACT}(?:\s+annex-of-act)?)\s*[,》]?\s*)?"
    rf"(?:(?<![a-z])article(?P<articles>s)?\s+(?P<article>{_NUM})"
    rf"(?:\s*(?:,\s*)?(?:(?P<label>points?|definitions?)\s*)?\(\s*(?P<para>{_NUM})\s*\))?"
    rf"|(?<![a-z])paragraph(?P<plural>s)?\s+(?P<relative>{_NUM})"
    rf"|(?<![a-z])(?P<level>definitions?|points?)\s*\(?(?P<number>{_NUM})\)?"
    rf"|(?<![a-z])recital\s+\(?(?P<recital>{_NUM})\)?"
    r"|(?<![a-z])annex(?:es)?\s+(?P<annex>[ivxlcdm]+|\d+)(?![a-z0-9])"
    rf"(?:\s*,?\s*point\s*\(?\s*(?P<annex_point>{_NUM})\)?)?"
    r"|(?<![a-z])points?\s*(?=\(\s*[a-z]\s*\)))"
    r"(?:\s*,?\s*(?:points?\s*)?\(\s*(?P<point>[a-z])\s*\))?"
)
_BOUNDARY = re.compile(r"[。.!?;；\n]|本条|this article")
_NEXT = re.compile(rf"\s*({_JOIN}|{_RANGE})\s*(?:(paragraph\s+)|(\())?({_NUM})(?(3)\))(?!\s*[/'%])")
_NEXT_POINT = re.compile(rf"\s*({_JOIN}|{_RANGE})\s*(?:point\s*)?{_POINT}")
_OWNER = re.compile(rf"\s*,?\s+of\s+(?:article\s+({_NUM})|(this article))")
_SUFFIX = re.compile(rf"\s*,?\s+of\s+({_ACT})")


def _canonical(text):
    # Normalize only a parsing copy. Keep the submitted claim and quote intact.
    text = normalize("NFKC", text).lower()
    text = re.sub(r"第?\s*(\d+\s*/\s*\d+)\s*号\s*(指令|条例)\s*》?",
                  lambda m: ("directive " if m[2] == "指令" else "regulation ") + m[1], text)
    text = text.replace("指令", "directive ").replace("条例", "regulation ")
    text = re.sub(rf"序言\s*第?\s*\(?({_NUM})\)?\s*[项点目]?", r" recital \1", text)
    text = re.sub(rf"第\s*({_NUM}(?:\s*[、和或及至到]\s*第?\s*{_NUM})+)\s*款",
                  lambda m: re.sub(_NUM, r" paragraph \g<0>", m[1].replace("第", "")), text)
    text = re.sub(rf"第\s*({_NUM})\s*\(\s*({_NUM})\s*\)\s*(\(\s*[a-z]\s*\))?\s*条",
                  r" article \1(\2)\3", text)
    text = re.sub(rf"第\s*({_NUM})\s*条", r" article \1", text)
    text = re.sub(rf"第\s*\(?\s*({_NUM})\s*\)?\s*款", r" paragraph \1", text)
    text = re.sub(rf"(article\s+{_NUM})\s*,?\s+paragraph\s+({_NUM})(?!\s+of\s+article)", r"\1(\2)", text)
    text = re.sub(rf"第\s*({_NUM})\s*\(([a-z])\)\s*[项点目]", r" point (\1)(\2)", text)
    text = re.sub(rf"第\s*\(?\s*({_NUM})\s*\)?\s*[项点目]", r" point (\1)", text)
    text = re.sub(rf"(article\s+{_NUM}\s*,?\s*(?:points?|definitions?))\s+({_NUM})", r"\1 (\2)", text)
    text = re.sub(rf"point\s*(\([a-z]\))\s+of\s+(article\s+{_NUM}\s*\({_NUM}\))", r"\2\1", text)
    text = re.sub(r"第?\s*\(?\s*([a-z])\s*\)?\s*[项点目]", r" point (\1)", text)
    text = re.sub(r"附件\s*([一二三四五六七八九十]+)",
                  lambda m: f" annex {_ANNEX_NUMBERS.index(m[1]) + 1} "
                  if m[1] in _ANNEX_NUMBERS else m[0], text)
    text = re.sub(rf"point\s*\(?({_NUM})\)?\s*(\([a-z]\))?\s+of\s+(annex\s+(?:[ivxlcdm]+|\d+))",
                  r"\3 point (\1)\2", text)
    text = re.sub(rf"point\s*(\([a-z]\))\s+of\s+paragraph\s+({_NUM})", r"paragraph \2 point \1", text)
    # Keep the unnumbered annex of another act distinct from domestic provisions.
    text = re.sub(rf"(point\s*\({_NUM}\)|article\s+{_NUM})\s+of the annex to\s+({_ACT})",
                  r"\2 annex-of-act \1", text)
    text = re.sub(rf"({_ACT})\s*附件", r"\1 annex-of-act ", text)
    return re.sub(r"附件\s*([ivxlcdm]+|\d+)", r" annex \1 ", text)


@dataclass(frozen=True)
class Reference:
    article: str | None = None
    paragraph: str | None = None
    annex: str | None = None
    point: str | None = None
    instrument: str | None = None
    definition: str | None = None
    annex_point: str | None = None
    recital: str | None = None
    unresolved: bool = False

    def location(self):
        kind = next((key for key in ("recital", "annex", "definition", "paragraph")
                     if getattr(self, key)), "article")
        data = {"kind": kind, "number": getattr(self, kind),
                "article": self.article if kind in ("paragraph", "definition") else None}
        if self.unresolved:
            data["unresolved"] = True
        if self.instrument:
            data["instrument"] = self.instrument
        if self.annex_point:
            data["point"] = self.annex_point
            if self.point:
                data["subpoint"] = self.point
        elif self.point:
            data["point"] = self.point
        return data

    def matches(self, row, quote=None):
        if self.unresolved or self.instrument or not (self.article or self.annex or self.recital):
            return False
        if any(value and value != row.get(key) for key, value in (
                ("article", self.article), ("paragraph", self.paragraph),
                ("definition", self.definition), ("annex", self.annex), ("recital", self.recital))):
            return False
        if self.annex_point and row.get("point") != self.annex_point:
            return False
        if self.point:
            if not (self.paragraph or self.definition or self.annex_point) and any(
                    row.get(key) for key in ("paragraph", "definition", "point")):
                return False
            if self.annex_point and row.get("subpoint") not in (None, self.point):
                return False
            # A quote cut out of "see point (a)" must not become a list heading.
            text = row["text"]
            excerpt = text if quote is None else quote
            start = text.find(excerpt)
            return start >= 0 and any(
                start <= m.start(1) and m.end(1) <= start + len(excerpt)
                for m in re.finditer(rf"(?:^|[\n;])\s*(\({self.point}\))", text, re.I))
        return True


def _series(first, last, connector):
    if not re.fullmatch(_RANGE, connector.strip()):
        return [last]
    if first.isdecimal() and last.isdecimal() and max(len(first), len(last)) <= 4:
        if 0 < int(last) - int(first) <= 200:
            return [str(i) for i in range(int(first) + 1, int(last) + 1)]
    elif first.isalpha() and last.isalpha() and first < last:
        return [chr(i) for i in range(ord(first) + 1, ord(last) + 1)]
    return [None]  # Unsupported or reversed range, never treat it as its endpoints.


def _list_items(text, match, para, point):
    """Consume only adjacent siblings. Leave separately qualified targets to the scanner."""
    article_list = match["articles"] and not (point or para)
    items, end = [point or para or (match["article"] if article_list else None)], match.end()
    if not (point or para or article_list):
        return items, end
    while item := (_NEXT_POINT if point else _NEXT).match(text, end):
        if not point:
            if article_list and item[2]:
                break
            if not (article_list or item[2] or item[3] or match["plural"] or re.fullmatch(_RANGE, item[1])):
                break
            if _OWNER.match(text, item.end()) and not match["plural"]:
                break
            if re.match(r"\s*,?\s*(?:point\s*)?\([a-z]\)", text[item.end():]):
                break
        items.extend(_series(items[-1] or "", item[2 if point else 4], item[1]))
        end = item.end()
    return items, end


def references(text, source_article=None, source_paragraph=None, source_definition=None,
               *, claim_sources=None):
    """Quotes use their own source for relative references. Claim scope is clause-local."""
    text = _canonical(text)
    end = 0
    anchors = set()
    # Claim-only context. Never reinterpret relative references in quoted law.
    scope = set()
    repeated = set()
    parent = None
    external = False
    while match := _REFERENCE.search(text, end):
        gap = text[end:match.start()]
        if claim_sources is not None:
            boundaries = _BOUNDARY.findall(gap)
            if ((boundaries and boundaries != [";"]) or _ACT_IN_GAP.search(gap)
                    or match["recital"] or match["annex"]):
                scope.clear()
                repeated.clear()
        if _BOUNDARY.search(gap):
            external = False
            anchors.clear()
            parent = None
        if _ACT_IN_GAP.search(gap):
            external = True
            anchors.clear()
            parent = None
        end = match.end()
        if match["recital"]:
            anchors.clear()
            parent = None
            yield Reference(recital=match["recital"])
            continue
        para = match["para"] or match["relative"] or match["number"]
        point = match["point"]
        items, end = _list_items(text, match, para, point)
        article = match["article"]
        annex = annex_key(match["annex"]) if match["annex"] else None
        owner = _OWNER.match(text, end) if not article and not annex else None
        if owner:
            article = owner[1] or source_article
            end = owner.end()
        suffix = _SUFFIX.match(text, end)
        act = match["prefix"]
        if suffix:
            act = suffix[1]
            end = suffix.end()
        if act:
            act = re.sub(r"\s+|\(eu\)", "", act)
        if not article and not act and match["level"] in ("definition", "definitions") and not external:
            article = _DEFINITIONS_ARTICLE
        if annex or act or article:
            external = bool(act)
        if claim_sources is not None:
            if act:
                scope.clear()
                repeated.clear()
            elif article:
                # A cited address opening an explanation can supersede a bare
                # article mention, but not competing paragraph-level rules.
                if (len(scope) == 1 and not repeated and match["para"]
                        and (article, para) in claim_sources
                        and re.search(r",\s*(?:因为|由于|because)\s*$", gap)):
                    scope.clear()
                scope.add(article)
        if annex or act:
            anchors.clear()
            parent = None
        elif article:
            anchors.add(article)
        elif source_article and not external:
            article = source_article
        elif not owner and len(anchors) == 1:
            article = next(iter(anchors))
        elif (claim_sources is not None and match["relative"] and not owner and not external
              and len(scope) == 1 and not point and all(items)):
            candidate = next(iter(scope))
            # Across semicolons allow only a restatement of known siblings.
            if candidate in anchors or all((candidate, n) in repeated for n in items):
                article = candidate
        if (claim_sources and not article and match["relative"] and not owner and not external
                and not point and len(items) == 1 and not anchors
                and re.fullmatch(r"(?:\s*|.*[;。]\s*)(?:(?:作为对照|相比之下|相应地),\s*)?", text[:match.start()])
                and re.match(r"\s*对", text[end:])):
            # A clause-leading paragraph can introduce a directly cited rule
            # before its object names another article. Never infer a sibling.
            owners = {a for a, _ in claim_sources}
            if (len(owners) == 1 and (candidate := next(iter(owners))) and (candidate, para) in claim_sources
                    and (not scope or any(a == candidate for a, _ in repeated))):
                article = candidate

        if point and not para and not match["article"] and not annex:
            if source_article and article == source_article:
                para = source_definition or source_paragraph
            elif parent and parent.article == article:
                para = parent.definition or parent.paragraph
        # Never discard a trailing unsupported subdivision and bind just its parent.
        deeper = re.match(r"\s*\((?:[ivxlcdm]+|\d+[a-z]?|[a-z])\)", text[end:])
        # A compact sibling with its own child cannot be collapsed to the first target.
        nested_sibling = re.match(rf"\s*{_JOIN}\s*\({_NUM}\)\s*\([a-z]\)", text[end:])
        for value in items:
            number = para if point else value
            if match["articles"] and not (point or para):
                article, number = value, None
                if article and not act:
                    anchors.add(article)
                    if claim_sources is not None:
                        scope.add(article)
            # In the pinned Act Article 3 is a list of definitions, not paragraphs.
            definition = article == _DEFINITIONS_ARTICLE and not act
            ref = Reference(article=article, paragraph=None if definition else number, annex=annex,
                            point=value if point else None, instrument=act,
                            definition=number if definition else None, annex_point=match["annex_point"])
            if act and act.endswith("annex-of-act") and match["number"]:
                ref = Reference(annex="unnumbered", instrument=act, point=value)
            elif (deeper or nested_sibling or (not value and (point or para or match["articles"]))
                  or ((match["number"] or match["label"]) and not definition)
                  or (point and not para and not annex and not match["article"])):
                ref = replace(ref, unresolved=True)
            if (claim_sources is not None and ref.article and ref.paragraph
                    and not (ref.instrument or ref.unresolved)):
                repeated.add((ref.article, ref.paragraph))
            yield ref
        parent = ref if len(items) == 1 and not act else None


def asserts_target_rule(text, indirect):
    """A provision used as the subject of an obligation needs its own citation."""
    canonical = _canonical(text)
    for match in _REFERENCE.finditer(canonical):
        if not re.match(r"\s*(?:(?:还|另行?|同时|明确|进一步)?(?:要求(?!的)|规定(?!的|之)|禁止(?!的|性)|强制(?!性))"
                        r"|(?:also |further )?(?:requires?|mandates?|stipulates?|prohibits?)\b)",
                        canonical[match.end():]):
            continue
        ref = next(references(match[0]), None)
        if ref and ref.location() in indirect:
            return True
    return False


def claim_references(text, citations):
    """Only wholly relative claims may rely on source unanimity alone."""
    sources = {(c["article"], c.get("paragraph")) for c in citations}
    refs = list(references(text, claim_sources=sources))
    if refs and all(ref.paragraph and not (ref.article or ref.instrument or ref.unresolved) for ref in refs):
        articles = {article for article, _ in sources}
        if len(articles) == 1 and None not in articles and not _ACT_IN_GAP.search(_canonical(text)):
            return list(references(text, articles.pop()))
    return refs
