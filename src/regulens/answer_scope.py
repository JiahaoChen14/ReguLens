"""Conservative generation projection. Retrieval and Coverage retain their full evidence."""
import re

from .legal_conditions import fold, matches_example, source_conditions
from .verifier_locations import references


_BROAD = re.compile(
    r"\b(?:compare|list|all|each|exceptions?|exemptions?|background|explain|why|define|"
    r"definitions?|recitals?|including|also|respectively|what if|open.source|other purposes)\b"
    r"|比较|所有|全部|列举|例外|豁免|背景|为什么|定义|序言|分别|开源|以及|同时|另[外一]|[?？].+\S", re.I)
_TOPIC = re.compile(r"\b(?:regarding|concerning|in relation to|with respect to|about)\s+([^?;]+)\??$", re.I)
_MARKER = re.compile(r"^\(([a-z]+)\)\s+", re.I)
_LIMIT = re.compile(r"\b(?:unless|except|notwithstanding|by way of derogation|provided that|"
                    r"only if|subject to|shall not apply)\b", re.I)
_STATUS = re.compile(r"^(?:does|do|is|are|can|would)\b|是否|算不算|适用吗", re.I)
_WORD = re.compile(r"[a-z]{4,}", re.I)
_COMMON = set("this that does which must regulation shall apply system systems models model used using "
              "only have under with from their such they purpose purposes where what should".split())


def separate_comparison(question, text, quotes, prior):
    """A standalone general-rule contrast after the applicable exception was answered."""
    if _BROAD.search(question) or not re.match(r"作为对照|by contrast|for comparison", text, re.I):
        return False
    for special, general in (("lower", "higher"), ("higher", "lower")):
        rule = re.compile(rf"whichever (?:thereof )?is {special}")
        if (any(f"whichever is {general}" in fold(q) for q in quotes)
                and any(rule.search(fold(q)) for q in prior)
                and not any(rule.search(fold(q)) for q in quotes)):
            return True
    return False


def _terms(text):
    return {word.rstrip("s") for word in _WORD.findall(fold(text)) if word not in _COMMON}


def _listed_duty(question, parts):
    """Select a uniquely named sibling duty, keeping its lead-in and all children."""
    match = _TOPIC.search(question)
    if not match or not re.search(r"\b(?:must|shall|required|obligations?|duties)\b", question, re.I):
        return None
    if re.search(r"\b(?:and|or|both)\b|[,;:]", question, re.I):
        return None
    topic = _terms(match[1])
    if not topic:
        return None
    items = list(parts.items())
    if not items or not re.search(r"\b(?:shall|must)\s*:$", items[0][1], re.I):
        return None
    groups = {}
    for eid, text in items[1:]:
        marker = _MARKER.match(text)
        if not marker:
            return None
        label = marker[1].lower()
        if label == chr(ord("a") + len(groups)):
            group = groups[label] = {}
        elif not groups or not re.fullmatch("[ivx]+", label):
            return None
        group[eid] = text
    if len(groups) < 2:
        return None
    hits = []
    for label, group in groups.items():
        text = " ".join(group.values())
        terms = _terms(text)
        # A publication request needs both the publication act and its object.
        if re.search(r"\bpublish\b", question, re.I):
            hit = bool(topic & terms and re.search(r"\b(?:publish|make publicly available)\b", text, re.I))
        else:
            hit = topic <= terms
        if hit:
            hits.append(label)
    if len(hits) != 1:
        return None
    chosen = groups[hits[0]]
    if any(re.search(r"\bpoints?\s*\(", text, re.I) for text in parts.values()):
        return None
    if any(_LIMIT.search(text) for group in groups.values() if group is not chosen for text in group.values()):
        return None
    return {items[0][0]: items[0][1], **chosen}


def _direct_definition(question, aliases, excerpts):
    match = re.fullmatch(
        r"(?:how does (?:the )?(?:regulation|(?:EU )?AI Act) define|what is the definition of)"
        r"\s+(?:(?:an?|the)\s+)?['‘“\"]([^’'”\"]+)['’”\"]\??", question.strip(), re.I)
    if not match:
        return None
    hits = {}
    for alias, row in aliases.items():
        if row.get("recital") or fold(row["text"]).endswith("the following definitions apply:"):
            continue
        if not row.get("definition"):
            return None
        term = re.match(r"^\(\d+[a-z]?\)\s*‘([^’]+)’ means\b", fold(row["text"]))
        if term and term[1] == fold(match[1]):
            if list(references(row["text"])) or not row["text"].rstrip().endswith((";", ".")):
                return None
            hits[alias] = excerpts[alias]
    return hits if len(hits) == 1 else None


def project_scope(question, aliases, excerpts):
    """Return original IDs. Ambiguous focus always keeps the complete selection."""
    definition = _direct_definition(question, aliases, excerpts)
    if definition:
        return definition
    if _BROAD.search(question) or re.search(r"\b(?:and|or)\s+(?:is|does|what|how|when|who|must)\b", question, re.I):
        return excerpts
    headings = {a for a, row in aliases.items()
                if fold(row["text"]).endswith("the following definitions apply:")}
    operative = {a: parts for a, parts in excerpts.items()
                 if a not in headings and aliases[a].get("article") and not aliases[a].get("definition")}
    if not operative:
        return excerpts
    narrowed = dict(operative)
    direct = False
    if len(operative) == 1:
        alias, parts = next(iter(operative.items()))
        selected = _listed_duty(question, parts)
        if selected:
            narrowed[alias] = selected
            direct = True
    if _STATUS.search(question):
        for alias, parts in operative.items():
            for text in parts.values():
                body = fold(text)
                if len(_terms(question) & _terms(body)) < 2:
                    continue
                if re.search(r"\b(?:does not apply to|shall not qualify as|shall not be considered as)\b", body):
                    direct = True
                # A specific exclusion can settle a yes/no question about a named
                # condition. The referenced rule is not a second requested finding.
                if ("shall not be considered as" in body and any(
                        matches_example(frame, question) for frame in source_conditions(text))):
                    targets = set(references(question)).intersection(
                        references(text, aliases[alias]["article"], aliases[alias]["paragraph"]))
                    for other, row in aliases.items():
                        if other == alias or other not in operative or _LIMIT.search(row["text"]):
                            continue
                        if any(ref.paragraph and ref.matches(row) for ref in targets):
                            narrowed.pop(other, None)
    if not direct:
        return excerpts
    # Keep normative provisions, annexes, explicitly requested sources and
    # operative conditions even when they do not repeat the question's terms.
    operative_text = " ".join(fold(t) for group in narrowed.values() for t in group.values())
    asked = [*references(question), *references(operative_text)]
    operative_terms = _terms(operative_text)
    topic = _TOPIC.search(question)
    terms = _terms(topic[1] if topic else question)
    for alias, row in aliases.items():
        if alias in operative or alias in headings:
            continue
        body = fold(row["text"])
        defined = re.search(r"‘([^’]+)’ means\b", body)
        relevant = not defined or re.search(rf"\b{re.escape(defined[1])}s?\b", operative_text)
        exceptions = re.findall(r"\b(?:shall not apply|by way of derogation|only if|except where)\b([^.;]+)", body)
        # Do not restate a definition's separate consequence when the operative
        # rule already states the same limiting phrase.
        extra = any(len(_terms(clause)) < 3 or not _terms(clause) <= operative_terms
                    or re.search(r"\b(?:not|never|without|unless)\b", clause) for clause in exceptions)
        for sentence in re.split(r"[.;]", body):
            if re.search(r"\b(?:unless|provided that|notwithstanding)\b", sentence):
                # A shared topic alone does not link an exception to the duty.
                shared = _terms(sentence) & operative_terms
                if terms and terms <= shared and (not topic or shared - terms):
                    extra = True
        if (not (row.get("recital") or row.get("definition"))
                or any(ref.matches(row) for ref in asked) or (relevant and extra)):
            narrowed[alias] = excerpts[alias]
    return {alias: narrowed[alias] for alias in excerpts if alias in narrowed} or excerpts


def other_enterprise_rule(question, row):
    """Do not transfer a permission expressly granted to a different actor."""
    from .rule_scope import actors

    subjects = actors(question)
    if len(subjects) != 1 or not row.get("article"):
        return False
    text = " ".join(row["text"].split())
    grant = re.match(r"^(?:\d+[a-z]?\.\s*)?(SMEs|SMCs)(?:, including start-ups,)? may\b", text)
    return bool(grant and subjects[0] not in actors(text) and not list(references(question)))


def missing_statute(question, evidence):
    """An express, sole basis in a different statute cannot be proved by similar AI Act rules."""
    if re.search(r"\b(?:AI|Artificial Intelligence) Act\b|人工智能法|比较|compare|interact|relation", question, re.I):
        return None
    match = re.search(r"\bunder (?:the )?([A-Z][\w-]*(?: [A-Z][\w-]*){0,6} Act)\s*\??$", question)
    if not match:
        match = re.search(r"(?:依据|根据|依照)《([^》]+法)》", question)
    if not match or any(fold(match[1]) in fold(row["text"]) for row in evidence):
        return None
    return f"所问依据为《{match[1]}》，现有人工智能法案摘录不能证明该法的规定。"


def assumed_classification(question):
    """The provider's finding is a premise only for questions about subsequent duties."""
    return (bool(re.search(r"\b(?:concludes?|has concluded|considers?)\b[^?]{0,100}\bnot high[- ]risk\b"
                           r"|(?:认为|认定).{0,45}(?:不属于|并非|不是)高风险", question, re.I))
            and bool(re.search(r"\b(?:register|registration|before placing)\b|注册|登记|投放市场前", question, re.I))
            and not re.search(r"\b(?:correct|valid|criteria|conditions|qualify|whether|why|when is|can it conclude|is (?:it|the system) high[- ]risk)"
                              r"\b|是否正确|成立条件|如何认定|判断依据|是否属于高风险", question, re.I))


def separate_classification(question, text):
    return (assumed_classification(question)
            and bool(re.search(r"重大损害|实质性影响|画像|significant risk of harm|\bprofiling\b", text, re.I))
            and not re.search(r"记录|文件|登记|注册|提交|投放|投入使用|document|register|registration", text, re.I))


def premarket_only(question):
    return (assumed_classification(question)
            and bool(re.search(r"before placing|投放市场前", question, re.I))
            and not re.search(r"request|authorit|after|other duties|请求|主管|后续|其他", question, re.I))


def separate_production_request(question, text, quotes):
    return (premarket_only(question) and any("upon request" in fold(t) for t in quotes)
            and bool(re.search(r"应.{0,10}请求|提出要求|提出请求|收到.{0,10}要求|upon request", text, re.I))
            and not re.search(r"注册|登记|记录|上市前|投放|投入使用|register|before placing", text, re.I))


def disclosure_branch(question, aliases, excerpts):
    """Preserve the complete media paragraph, including exclusions and disclosure manner."""
    if (not re.search(r"deep[ -]?fake|深度伪造", question, re.I)
            or not re.search(r"disclos|披露", question, re.I)
            or re.search(r"\b(?:text|define|recital|also|compare|why|other|and|timing|deadline)\b|^when\b"
                         r"|文字|文本|序言|何时|定义|以及|[?？].+\S", question, re.I)):
        return excerpts
    selected = {}
    for alias, parts in excerpts.items():
        if not aliases[alias].get("article"):
            continue
        for key, part in parts.items():
            body = fold(part)
            if ("constituting a deep fake" in body and "shall disclose" in body
                    and "does not hamper" in body and "limited to disclosure" in body):
                selected[alias] = {key: part}
    if len(selected) != 1:
        return excerpts
    for a, parts in excerpts.items():
        if aliases[a].get("article") and not aliases[a].get("definition"):
            for key, part in parts.items():
                if key not in selected.get(a, {}) and "generates or manipulates text" not in fold(part):
                    return excerpts
    return selected
