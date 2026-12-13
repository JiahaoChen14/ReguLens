"""Conservative source preferences and inclusive calendar deadlines."""
import re

_DATE = re.compile(r"\bby\s+(\d{1,2})\s+(January|February|March|April|May|June|July|August|"
                   r"September|October|November|December)\s+(\d{4})\b", re.I)
_MONTHS = "january february march april may june july august september october november december".split()


def application_date(question, row):
    """Only the general commencement of application, never entry into force or phase-ins."""
    if not row.get("article") or row.get("paragraph") or row.get("recital"):
        return False
    if not re.fullmatch(r"(?:from what date|from when|when) does (?:the )?(?:EU AI Act|AI Act|Regulation) "
                        r"generally apply\??|(?:欧盟)?(?:人工智能法案|AI法案|本条例)一般(?:自|从)?何时(?:开始)?适用[？?]?",
                        " ".join(question.split()), re.I):
        return False
    return bool(re.fullmatch(r"(?:It|This Regulation) shall apply from \d{1,2} [A-Za-z]+ \d{4}\.",
                             " ".join(row["text"].split()), re.I))


def deadlines(text):
    for match in _DATE.finditer(text):
        yield f"{match[3]}年{_MONTHS.index(match[2].lower()) + 1}月{int(match[1])}日"


def deadline_gap(answer, quotes):
    # Only test dates explicitly governed by 'by'. Earlier 'before' eligibility
    # thresholds in the same sentence must retain their exclusive meaning.
    compact = re.sub(r"\s+", "", answer)
    compact = re.sub(r"(?<=[年月])0(?=\d[月日])", "", compact)
    for quote in quotes:
        for date in deadlines(quote):
            if re.search(re.escape(date) + r"(?:之前|以前|前)(?!后)", compact):
                return f"引文中 by 包含截止当日，请写成“不迟于{date}”，保留 before 的严格界点。"
    return ""


def order_deadline(text, quotes):
    """Fix a misplaced Chinese adverb only for the exact 'by' date in a bound quote."""
    for quote in quotes:
        for date in deadlines(quote):
            pattern = r"\s*".join(re.findall(r"\d+|[年月日]", date))
            text = re.sub(rf"(?<!迟)于\s*{pattern}\s*不迟于", "不迟于" + date, text)
    return text
