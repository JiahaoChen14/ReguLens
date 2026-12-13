"""Plan focused legal retrieval objectives from the original question."""
import re
from typing import Literal

from pydantic import Field, model_validator

from .agent_retrieval import explicit_locations
from .agent_schema import Schema
from .rule_scope import actors

TARGET_RETRY = "\nThe first response failed validation. Return a corrected plan."
CJK = re.compile(r"[\u3400-\u9fff]")

QUESTION = r"(?:what|when|who|how|which|whether|under what|is|are|can|does|do|must|should|from when)\b"
BETWEEN = re.compile(rf"[?？;；]|,?\s+and\s+(?={QUESTION})|[，,]\s*(?=[^，。？?]*(?:何时|什么|哪些|多久|是否|能否|多长|谁))", re.I)
TIMING = re.compile(r"^from when\s+(?:does|do)\s+(.+?)\s+(?:start to )?apply\??$", re.I)
ZH_TIMING = re.compile(r"^(.+?)[，,]\s*(?:自|从)?何时(?:起)?(?:开始)?适用[？?]?$")


def question_targets(question):
    """Keep explicit subquestions and preserve any shared factual setup."""
    timing = TIMING.fullmatch(question.strip()) or ZH_TIMING.fullmatch(question.strip())
    if timing:
        return [timing[1], question]
    parts = [part.strip() for part in BETWEEN.split(question) if part.strip()]
    if len(parts) < 2:
        return []
    first = parts[0]
    last_sentence = re.split(r"(?<=[.。])\s*", first)[-1]
    if last_sentence and last_sentence != first:
        setup = first[:-len(last_sentence)].strip() + " "
        first = last_sentence
    else:
        setup = ""
    return [f"{setup}{part}".strip() for part in [first, *parts[1:]][:4]]


class Target(Schema):
    target_id: str = Field(pattern=r"^q[1-9][0-9]*$")
    target_description: str = Field(min_length=1, max_length=220)
    original_language: Literal["en", "zh"]
    original_query: str = Field(min_length=1, max_length=220)
    corpus_language_query: str = Field(min_length=1, max_length=220)
    target_type: Literal[
        "applicability_date", "deadline", "scope", "classification", "threshold",
        "prohibition", "penalty", "exception", "obligation", "definition", "other",
    ]


class TargetPlan(Schema):
    targets: list[Target] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def distinct_targets(self):
        for values in ([target.target_id for target in self.targets],
                       [" ".join(target.corpus_language_query.split()).casefold() for target in self.targets]):
            if len(set(values)) != len(values):
                raise ValueError("Each target must have a unique ID and corpus query")
        return self


def _numerals(text):
    # Accept equivalent spellings of scientific notation and thousands separators.
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"(?i)(\d+(?:\.\d+)?)\s*(?:[x×*]\s*10\s*\^\s*|e\+?)\s*(\d+)",
                  r"\1×10^\2", text)
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def rewrite_rejection(text, question, locations):
    if CJK.search(text) or not re.search(r"[A-Za-z]", text):
        return "non_english"
    if any(loc not in locations for loc in explicit_locations(text)):
        return "new_location"
    if _numerals(text) - _numerals(question):
        return "new_number"
    if actors(question) and set(actors(text)) - set(actors(question)):
        return "actor_mismatch"
    return None


def validate_plan(question, language, plan):
    allowed = explicit_locations(question)
    numbers = _numerals(question) | {"2024", "1689", "20241689"}  # Corpus identifier.
    for target in plan.targets:
        if target.original_language != language or bool(CJK.search(target.original_query)) != (language == "zh"):
            raise ValueError("Target original_query must use the language of the question")
        if CJK.search(target.corpus_language_query) or not re.search(r"[A-Za-z]", target.corpus_language_query):
            raise ValueError("Target corpus_language_query must be English")
        for text in (target.target_description, target.original_query, target.corpus_language_query):
            if any(location not in allowed for location in explicit_locations(text)):
                raise ValueError("Target contains a provision reference absent from the question")
            if _numerals(text) - numbers:
                raise ValueError("Target contains numbers absent from the question")
    return plan.targets



# Statutory search vocabulary for fact types the question itself makes explicit.
BAN = re.compile(r"\bprohibitions?\b|\bprohibited\b|禁令|禁止", re.I)
PROVISION_BANS = re.compile(r"\bprohibitions\s+(?:in|under|of)\s+Article\s+(\d+[a-z]?)\b"
                           r"|第\s*(\d+[a-z]?)\s*条(?:的|所列)?(?:禁令|禁止行为)", re.I)
START = re.compile(r"\bfrom when\b|\bwhen\b.*\b(?:apply|applicable|take effect)\b|何时|何日起", re.I)
COMPUTE = re.compile(r"(?P<amount>\d+(?:[.,]\d+)?(?:\s*[x×*]\s*\d+)?\s*\^\s*\d+|\d+(?:\.\d+)?(?:e\d+)?)"
                     r"\s*(?:次\s*)?(?:floating[- ]point operations|浮点运算)", re.I)
DATE_QUERY = "entry into force and application dates Chapter on prohibited AI practices shall apply"


def _target(language, kind, english, chinese):
    original = chinese if language == "zh" else english
    return Target(target_id="q1", target_description=original, original_language=language,
                  original_query=original, corpus_language_query=english, target_type=kind)


def _replace_fact(targets, target, *, first=False):
    """Replace a covered fact type, or reserve one of the existing four slots."""
    position = next((i for i, current in enumerate(targets) if current.target_type == target.target_type), None)
    remaining = [current for current in targets if current.target_type != target.target_type]
    if first:
        remaining.insert(0, target)
    elif position is None:
        remaining.append(target)
    else:
        remaining.insert(position, target)
    return remaining[:4]


def complete_grounded_targets(question, language, targets):
    """Keep easily identified prerequisite facts independent of model wording."""
    targets = list(targets)
    if BAN.search(question) and START.search(question):
        scope = TIMING.fullmatch(question.strip())
        if scope and language == "en":
            targets = _replace_fact(targets, _target(language, "prohibition", scope[1], ""), first=True)
        if match := PROVISION_BANS.search(question):
            number = match[1] or match[2]
            targets = _replace_fact(targets, _target(
                language, "prohibition", f"Article {number} prohibited AI practices list of practices prohibited",
                f"第 {number} 条所列禁止的人工智能实践",
            ), first=True)
        targets = _replace_fact(targets, _target(
            language, "applicability_date", DATE_QUERY, "条例生效及适用日期 禁止的人工智能实践自何时起适用",
        ))
    if match := COMPUTE.search(question):
        amount = match["amount"]
        targets = _replace_fact(targets, _target(
            language, "threshold",
            "general-purpose AI model systemic risk presumption cumulative amount of computation "
            f"used for training {amount} floating point operations",
            f"通用人工智能模型训练累计计算量 {amount} 次浮点运算 系统性风险推定阈值",
        ), first=True)
    return [target.model_copy(update={"target_id": f"q{i}"}) for i, target in enumerate(targets, 1)]


def target_request(target):
    """Use the English objective in both retrieval channels and in the CE."""
    query = target.corpus_language_query
    return dict(target=target.model_dump(), dense_query=query, sparse_query=query, rerank_query=query)


# Ground statutory terms in the question and the existing objective.
CHATBOT = re.compile(r"\bchatbots?\b|聊天机器人|对话机器人", re.I)
EMOTION = re.compile(r"\bemotion recognition\b|情绪识别", re.I)
DISCLOSE = re.compile(r"\b(?:disclos\w*|inform\w*|notif\w*|tell)\b|告知|披露|通知", re.I)
HIRING = re.compile(r"\b(?:recruitment|job applications?)\b|求职申请|招聘", re.I)
RISK = re.compile(r"\bhigh[- ]risk\b|高风险", re.I)
DEADLINE = re.compile(r"\bhow quickly\b|\bhow (?:long|soon)\b|多长时间|多久", re.I)


def refine_target_query(question, target):
    """Use one legal search expression for a recognised issue in the frozen target."""
    text = target["corpus_language_query"]
    kind = target["target_type"]
    objective = " ".join(target[field] for field in
                         ("target_description", "original_query", "corpus_language_query"))
    if CHATBOT.search(question) and DISCLOSE.search(question):
        if kind == "penalty":
            return "administrative fines non-compliance with transparency obligations for providers and deployers"
        if DISCLOSE.search(objective):
            return "providers of AI systems intended to interact directly with natural persons inform them they are interacting with an AI system"
    if kind == "obligation" and EMOTION.search(question) and DISCLOSE.search(objective):
        return "deployers of emotion recognition systems inform natural persons exposed to the operation of the system"
    if kind in {"classification", "prohibition"} and HIRING.search(question) and RISK.search(objective):
        return "AI systems classified as high-risk employment recruitment selection of natural persons analyse and filter job applications"
    if kind == "penalty" and RISK.search(question):
        articles = [ref["number"] for ref in explicit_locations(text) if ref["kind"] == "article" and not ref.get("instrument")]
        if len(articles) == 1:
            return f"administrative fines non-compliance with obligations of providers of high-risk AI systems Article {articles[0]}"
    if kind == "applicability_date" and START.search(question) and RISK.search(objective):
        return "entry into force and application dates high-risk AI systems shall apply transitional provisions"
    if kind in {"obligation", "deadline"} and COMPUTE.search(question) and DEADLINE.search(question):
        suffix = " time limit after classification conditions are met" if kind == "deadline" else ""
        return "provider notification obligation for general-purpose AI model with systemic risk" + suffix
    return text
