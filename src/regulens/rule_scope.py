"""Link operative paragraphs in the candidate pool without assigning a coverage vote."""
import re

from .verifier_locations import references


_ACTORS = {
    "SMC": re.compile(r"\b(?:SMCs?|small mid[- ]cap (?:enterprises?|companies|company))\b|小型中盘企业", re.I),
    "SME": re.compile(r"\b(?:SMEs?|small and medium[- ]sized enterprises?)\b|中小企业", re.I),
}
_OVERRIDE = re.compile(r"\b(?:notwithstanding|by way of derogation from)\s+(?=paragraphs?\s+)", re.I)
# Restrict closed-set reasoning to the noun phrase that defines the fines.
# A later reference giving amounts (or another article) does not define scope.
_FINE = re.compile(r"\bin the case of (SMCs?|SMEs?),\s+each fine referred to in "
                   r"(paragraphs?\s+\d+[a-z]?(?:(?:,\s*|\s+(?:and|or)\s+)\d+[a-z]?)*)\s+shall\b", re.I)
_PROHIBITED = re.compile(r"\bprohibit\w*\s+(?:of\s+)?(?:the\s+)?(?:AI\s+)?practices?\b|禁止.{0,6}实践", re.I)


_ACTOR_FINE = re.compile(r"^(?:\d+[a-z]?\.\s*)?in the case of (SMCs?|SMEs?),"
                         r"(?: including start-ups,)? each fine referred to\b", re.I)


def actors(question):
    return [name for name, pattern in _ACTORS.items() if pattern.search(question)]


def fine_subject(question):
    subjects = actors(question)
    if len(subjects) == 1 and re.search(r"\bfines?\b|罚款", question, re.I):
        return subjects[0]
    return None


def fine_actor(row):
    if row.get("article") and row.get("paragraph"):
        match = _ACTOR_FINE.match(" ".join(row["text"].split()))
        if match:
            return match[1].upper().rstrip("S")
    return None


def comparison_links(question, links):
    """Focus only a single cap comparison, never a request for other remedies or calculations."""
    if not fine_subject(question) or not re.search(r"\b(?:capped|lower|higher)\b|上限|取低|取高", question, re.I):
        return []
    if re.search(r"[?？;；].+\S|\b(?:also|compare|define|explain|and (?:what|when|how|who))\b|以及|另[外一]",
                 question, re.I):
        return []
    return [link for link in links if link.get("actor")]


def scope_instruction(links):
    """Describe only set membership, independently of model reasoning."""
    return [
        f"{link['actor']} 的特别规定（{link['special']}）列举第{'、'.join(link['referenced_paragraphs'])}款。"
        f"题设对应的一般规定（{link['base']}）是第{link['base_paragraph']}款，"
        + ("不在列举范围内。特别规定不能改变该款，按一般规定判断。排除适用本身不是缺证。"
           if link["relation"] == "outside_scope" else "在列举范围内。核对主体后按特别规定判断。")
        for link in links
    ]


def rule_links(question, locations, bases, candidates):
    """Return source-local links. IDs can be either retrieval IDs or model aliases."""
    explicit = {(loc["article"], loc["number"]) for loc in locations
                if loc["kind"] == "paragraph" and not loc.get("instrument")}
    subjects = actors(question)
    links = []
    for special in candidates:
        article = special.get("article")
        if not article or not special.get("paragraph"):
            continue
        text = " ".join(special["text"].split())
        fine = _FINE.search(text)
        override = _OVERRIDE.search(text)
        if fine and subjects == [fine_actor(special)]:
            scope = fine[2]
        elif override and not fine:
            scope = text[override.end():].split(",", 1)[0]
        else:
            continue
        paragraphs = [ref.paragraph for ref in references(scope, article)
                      if ref.article == article and ref.paragraph and not ref.instrument and not ref.unresolved]
        if not paragraphs:
            continue
        for base in bases:
            paragraph = base.get("paragraph")
            if (not paragraph or base.get("article") != article or base.get("document_id") != special.get("document_id")
                    or paragraph == special["paragraph"]):
                continue
            named = (article, paragraph) in explicit
            inside = paragraph in paragraphs
            if fine:
                if not (named or (_PROHIBITED.search(question) and _PROHIBITED.search(base["text"]))):
                    continue
                if not re.search(r"\badministrative fines?\b", base["text"], re.I):
                    continue
                detail = dict(actor=subjects[0], relation="inside_scope" if inside else "outside_scope")
            elif inside and (named or base.get("merged_rank") == 1 or any(
                    source.get("rank") == 1 for source in base.get("retrieval_sources", []))):
                detail = dict(relation="conditional_override")
            else:
                continue
            links.append(dict(base=base["chunk_id"], special=special["chunk_id"], article=article,
                              base_paragraph=paragraph, referenced_paragraphs=paragraphs, **detail))
    return links
