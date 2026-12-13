"""Evidence-grounded qualification hints and independent checks of the cited rule."""
import re

from .verifier_locations import references


# Preserve the English spans exactly. Only comparisons use folded whitespace.
_ALTERNATIVES = re.compile(
    r"\b(?:in the event of|in the case of|in respect of|in relation to|for)\s+"
    r"(?:an?|the)\s+(?P<first>[^,;.\n]{2,80}?)\s+or\s+(?:an?|the)\s+"
    r"(?P<second>[^,;.\n]{2,80}?)\s+(?P<modifier>as defined in\s+"
    r"Article\s+\d+[a-z]?(?:\s*,?\s*(?:point\s*)?\([0-9a-z]+\))*)", re.I)
_EXCLUSION = re.compile(
    r"\b(?P<scope>(?:solely|only)\s+(?:due to|because of|on account of)\s+"
    r"[^,;.]{1,100}?\s+other than\s+[^,;.]{1,100})"
    r"(?:,\s*(?:in particular|including)\s+(?P<examples>[^,;.]{1,180}?)\s+"
    r"(?P<modifier>(?:that|which)\s+(?:do|does)\s+not\s+affect\s+[^,;.]+))?", re.I)
_LIMIT = re.compile(r"\b(?:only if|provided that|except where|unless|to the extent that)\b[^.;]+", re.I)
_OVERRIDE = re.compile(r"^\s*(?:\d+[a-z]?\.\s*)?notwithstanding\s+paragraph\s+(\d+[a-z]?)\s*,", re.I)


def fold(text):
    return " ".join(text.lower().split())


def source_conditions(text):
    """Extract narrowly defined syntactic relations, never a conclusion from Coverage."""
    for match in _ALTERNATIVES.finditer(text):
        if " or " not in fold(match["first"]) and " or " not in fold(match["second"]):
            yield {"relation": "alternative_definition", **match.groupdict()}
    for match in _EXCLUSION.finditer(text):
        yield {"relation": "exclusive_cause", **{k: v for k, v in match.groupdict().items() if v}}
    for match in _LIMIT.finditer(text):
        yield {"relation": "qualification", "span": match[0]}
    if match := _OVERRIDE.match(text):
        yield {"relation": "override", "span": match[0], "paragraph": match[1]}


def coverage_spans(result, aliases):
    """Convert model aliases to stable passage IDs only for unique verbatim spans."""
    accepted = []
    for item in result.condition_spans:
        row = aliases.get(item.chunk_id)
        if not row or row["chunk_id"] not in result.supporting_chunk_ids:
            continue
        if len(item.span.split()) < 3 or row["text"].count(item.span) != 1:
            continue
        span = {"chunk_id": row["chunk_id"], "span": item.span}
        if span not in accepted:
            accepted.append(span)
    return accepted


def generation_conditions(assessments, passages, aliases, excerpts):
    """Rebind each objective's support to currently visible atomic excerpts."""
    hints = []
    for assessment in assessments:
        qid = assessment["subquery_id"]
        for cid in assessment["supporting_chunk_ids"]:
            atoms = passages.get(cid, ())
            for alias, row in aliases.items():
                if row["chunk_id"] not in atoms:
                    continue
                for eid, text in excerpts[alias].items():
                    address = dict(subquery_id=qid, chunk_id=alias, excerpt_id=eid)
                    frames = list(source_conditions(text))
                    for item in assessment.get("condition_spans", []):
                        span = item["span"]
                        if (item["chunk_id"] == cid and text.count(span) == 1
                                and not any(span in v for frame in frames for v in frame.values())):
                            frames.append({"relation": "review_in_context", "span": span})
                    for frame in frames:
                        hint = {**address, **frame}
                        if hint not in hints:
                            hints.append(hint)
    return hints


def _mentions(term, text):
    aliases = {"widespread infringement": r"(?:广泛性?|大规模)(?:侵权|违规|违法)",
               "serious incident": r"严重(?:事件|事故)"}
    key = fold(term)
    return key in fold(text) or bool(key in aliases and re.search(aliases[key], text))


def unused_definition(frame, question, answer):
    """Only remove the modifier, never the underlying rule or its timing limits."""
    if frame["relation"] != "alternative_definition":
        return False
    first, second = frame["first"], frame["second"]
    if not _mentions(first, question) or _mentions(second, question + " " + answer):
        return False
    if re.search(r"定义|界定|所称|defined|definition", answer, re.I) or any(
            ref.article == target.article for target in references(frame["modifier"])
            for ref in references(answer)):
        return False
    return _mentions(first, answer) or bool(re.match(
        r"^(?:在)?(?:题述|上述|所述)情形下|^in (?:that|this|the stated) case\b", answer.strip(), re.I))


def reporting_gap(question, answer, quotes):
    rule = ("shall be provided immediately, and not later than two days after the provider "
            "or, where applicable, the deployer becomes aware of that incident")
    if not any(rule in fold(q) for q in quotes) or not re.search(
            r"deadline|when|how (?:soon|long)|时限|期限|何时|多久", question, re.I):
        return ""
    two_days = r"(?<![\d十百])[两二2]\s*[天日]"
    if not re.search(r"立即|即刻|马上|immediately", answer, re.I) or not re.search(
            rf"(?:最迟|不(?:得)?(?:迟|晚)于).{{0,65}}{two_days}|{two_days}(?:以|之)?内"
            r"|(?:not? later than|within|at most) (?:two|2) days", answer, re.I):
        return "须保留立即报告和最迟两日的期限。"
    if not all(re.search(pattern, answer, re.I) for pattern in (
            r"提供[者方商]|provider", r"部署[者方商]|deployer", r"知悉|获悉|得知|知晓|aware",
            r"或|\bor\b", r"(?:如|若|在|当).{0,6}适用|适用时|(?:where|if) applicable")):
        return "须保留起算主体及例外：提供者或（如适用）部署者知悉该事件。"
    return ""


def _misplaced_definition(frame, question, answer):
    # Only veto when the question explicitly selects the unmodified alternative.
    if not _mentions(frame["first"], question) or _mentions(frame["second"], question):
        return False
    target = next(references(frame["modifier"]), None)
    if not target:
        return False
    for clause in re.split(r"[。;；!?]", answer):
        if target not in references(clause):
            continue
        if _mentions(frame["second"], clause) and not _mentions(frame["first"], clause):
            continue
        if re.search(r"并非|不是指|不适用|未定义|并不修饰|does not (?:apply|define)", clause, re.I):
            continue
        # Inspect the event phrase, not a later disjunction between reporting actors.
        parts = re.split(r"或者|或|\bor\b", clause, flags=re.I)
        if _mentions(frame["second"], parts[0]):
            continue
        if target in references(parts[0]) and re.search(
                r"定义|所指|所称|界定|所述|\bdefined\b", parts[0], re.I):
            return True
    return False


# Only apply a bilingual lexical veto for fully recognised objects. Other
# predicates and translations still receive the structured semantic check.
_OBJECTS = {
    "health": r"健康|卫生", "safety": r"安全", "security": r"安全|保障",
    "fundamental rights": r"基本权利|基本权", "privacy": r"隐私|私隐",
    "property": r"财产", "the environment": r"环境", "personal data": r"个人数据|个人信息",
}
_NEGATIVE_EFFECT = re.compile(
    r"(?:不(?:会|得|会对|应|致)?|未(?:曾)?|没有)(?:影响|危及|涉及|损害|对|造成)"
    r"|无关|无影响|没有影响|不受影响|以外|之外|不构成风险|无损于"
    r"|\b(?:not (?:affect|endanger)|other than|unrelated to|no (?:impact|effect) on)\b", re.I)


def _missing_exclusion(frame, answer):
    modifier = fold(frame.get("modifier", ""))
    if "not affect " not in modifier:
        return False
    objects = re.split(r" and | or ", modifier.split("not affect ", 1)[1])
    if not all(term in _OBJECTS for term in objects):
        return False
    for clause in re.split(r"[。；;!?，,]", answer):
        for negative in _NEGATIVE_EFFECT.finditer(clause):
            scope = clause[max(0, negative.start() - 24):negative.end() + 48]
            if all(re.search(_OBJECTS[term] + "|" + re.escape(term), scope, re.I) for term in objects):
                return False
    return True


def condition_gap(frames, question, answer):
    for frame in frames:
        if frame["relation"] == "alternative_definition" and _misplaced_definition(frame, question, answer):
            return (f'定义仅修饰 “{frame["second"]}”，不能移到 “{frame["first"]}”。'
                    '按问题所选分支回答，核对定义归属。')
        if frame["relation"] == "exclusive_cause":
            if _missing_exclusion(frame, answer):
                return f'主张须保留排除条件及其否定方向，并说明限定的对象：“{frame["modifier"]}”。'
            exclusive = r"仅|只因|单纯|唯一|完全由于|完全出于|solely|only|exclusively"
            if not re.search(exclusive, answer, re.I) and not (
                    "题述" in answer and re.search(exclusive, question, re.I)):
                return f'核对并保留原因的排他性：“{frame["scope"]}”。'
    return ""


def review_gap(frames, verdicts, answer, question=""):
    """A generic positive verdict cannot override missing or misaligned checks."""
    if len(verdicts) != len(frames):
        return "核验结果未逐项覆盖原文限定，请对照引文检查主张。"
    for frame, check in zip(frames, verdicts):
        verdict, span = check["verdict"], check["claim_span"]
        if verdict == "preserved" and span and span in answer:
            if frame["relation"] == "exclusive_cause" and _missing_exclusion(frame, span):
                return "限定核验所选的主张片段未包含排除条件及其对象。"
            continue
        if verdict == "not_applicable" and not span:
            if frame["relation"] == "qualification":
                continue
            if (frame["relation"] == "alternative_definition"
                    and not _mentions(frame["second"], question + " " + answer)
                    and not set(references(frame["modifier"])).intersection(references(answer))):
                continue
        return (f'引文 {frame["citation_index"]} 的限定核验未通过'
                f'（{frame["relation"]}, {verdict}），请核对主张中的对应措辞及归属。')
    return ""


def matches_example(frame, question):
    """Require a specific multi-word example in the actual question."""
    if frame["relation"] != "exclusive_cause" or "examples" not in frame:
        return False
    examples = re.split(r"\s+or\s+|\s+and\s+", fold(frame["examples"]))
    return any(len(p.split()) >= 2 and p in fold(question) for p in examples)


def missing_linked_condition(citations, evidence, goal_citations, question):
    """Detect omission of an applicable restriction even when its excerpt was dropped."""
    for row, text in evidence:
        if any(c.chunk_id == row["chunk_id"] and c.quote == text for c in goal_citations):
            continue
        # Require both an exact scenario phrase and a link to the cited provision.
        for frame in source_conditions(text):
            if not matches_example(frame, question):
                continue
            targets = list(references(text, row["article"], row["paragraph"]))
            if any(ref.paragraph and ref.matches({**c.model_dump(), "text": c.quote})
                   and (c.celex, c.document_version) == (row["celex"], row["document_version"])
                   for ref in targets for c in citations):
                return f'请核对并附引限制所问情形的原文：“{frame["scope"]} … {frame["modifier"]}”。'
        match = _OVERRIDE.match(text)
        if not match or not row["article"]:
            continue
        for cite in citations:
            if (cite.article, cite.paragraph, cite.celex, cite.document_version) != (
                    row["article"], match[1], row["celex"], row["document_version"]):
                continue
            predicate = re.search(r"\bshall (not )?([^.;,]+)", fold(cite.quote))
            if not predicate or len(predicate[2].split()) < 2:
                continue
            opposite = "shall " + ("" if predicate[1] else "not ") + predicate[2]
            if opposite in fold(text):
                return f'请一并核查并附引同条的反向例外：“{match[0].strip()} … {opposite}”。'
    return ""
