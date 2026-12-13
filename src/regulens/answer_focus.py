"""Small local checks for gaps that survive otherwise valid citation binding."""
import re
from unicodedata import normalize


FEE_GAP = "现有证据无法确定具体收费金额或计费标准。付款义务本身不能说明收费多少。"


def asks_fee_amount(question):
    return bool(re.search(
        r"\bwhat (?:is (?:the )?)?(?:amount of (?:the )?)?(?:fee|charge|price)\b(?! (?:payer|recipient))|"
        r"\bhow much\b.*\b(?:pay|charge[ds]?|cost|fees?)\b|"
        r"(?:收费|费用|收取|费率|缴纳).{0,12}(?:多少|金额|标准|几欧元)|多少.{0,8}(?:费用|欧元)",
        question, re.I))


def payer_only(texts):
    """Narrow negative check. A possible price signal leaves the decision to Coverage."""
    text = " ".join(" ".join(texts).lower().split())
    return (bool(re.search(r"\b(?:fees?|costs?|charges?)\b", text))
            and bool(re.search(r"\b(?:levied on|pay(?:able|s|ing)?|paid|borne by|bear|charged to)\b", text))
            and not re.search(r"€|%|\b(?:eur|euros?|amount|rates?|tariff|calculated|calculation|"
                              r"free of charge|no fees?|fixed|proportionate|based on|per hour|determined by)\b", text))


def retention_checks(question, source):
    """Only require qualifications actually present in the operative retention text."""
    if not re.search(r"how long|duration|retention|period|多久|多长|期限|几年|几个月", question, re.I):
        return []
    source = " ".join(source.lower().split())
    if not re.search(r"\b(?:keep|kept|retain|retained|store|stored)\b", source):
        return []
    checks = []
    for actor, label, pattern in (("deployers", "部署者", r"部署|deploy"),
                                  ("providers", "提供者", r"提供|供应|provider")):
        if re.search(rf"\b{actor} of [^.]+? shall (?:keep|retain|store)\b", source):
            checks.append((label, pattern))
    if "under their control" in source:
        checks.append(("仅限其控制范围内", r"控制|掌控|支配|管控|control"))
    if "appropriate to the intended purpose" in source:
        checks.append(("期限须与预期用途相称", r"用途|目的|purpose"))
    if re.search(r"\bat least [\w-]+ (?:hours?|days?|weeks?|months?|years?)\b", source):
        checks.append(("写明最低期限及数值", r"至少|最少|不(?:得)?短于|不(?:得)?少于|不(?:得)?低于|最低|at least|minimum"))
    if "unless provided otherwise" in source:
        checks.append(("适用法律另有规定的例外", r"另有|另行|除非|除外|例外|不同规定|unless|otherwise|except"))
    return checks


def focus_excerpts(question, excerpts):
    """For narrow questions, omit adjacent duties and enumerations, never shorten quotes."""
    if re.search(r"\b(?:and|also|list|which|when|conditions?|exceptions?|violations?|infringements?|points?|"
                 r"factors?|criteria|considerations?)\b|以及|哪些|并且|何种|什么情况|条件|例外|列举|违规|违法|"
                 r"考虑|因素|裁量|[?？].+\S|[（(][a-z][）)]", question, re.I):
        return excerpts
    cap = re.search(r"\b(?:maximum|maximal|highest|largest) (?:fine|penalty)\b|"
                    r"最高.{0,6}罚款|罚款.{0,6}(?:上限|最高)", question, re.I)
    timing = re.search(r"how long|retention period|保存多久|保留多久|多长时间|期限", question, re.I)
    if not cap and not timing:
        return excerpts
    keep = {}
    in_list = False
    for key, text in excerpts.items():
        body = " ".join(text.lower().split())
        # Factors used to set the actual fine do not determine its ceiling.
        if (cap and in_list and (re.match(r"^\([a-z]\)", body) or body.startswith("in fixing the amount"))
                and not re.search(r"€|%|\beur\b|unless|except|notwithstanding|lower|higher|maximum|"
                                  r"ceiling|exceed|limit|threshold|derogation", body)):
            continue
        in_list = bool(cap and body.endswith(":") and "fine" in body and "not exceeding" in body)
        if (timing and "as part of the documentation" in body
                and not re.search(r"financial|documentation|金融|归档|文件", question, re.I)
                and not re.search(r"period|year|month|day|hour|unless|except|until|at least|longer|"
                                  r"control|intended purpose|otherwise|notwithstanding", body)):
            continue
        keep[key] = text
    return keep or excerpts


def missing_points(text, citations):
    """A list lead-in or a reference to a list cannot establish the listed items."""
    groups = {}
    for cite in citations:
        key = (cite.celex, cite.document_version, cite.article, cite.paragraph, cite.annex, cite.recital)
        labels = re.findall(r"(?:^|[\n;])\s*\(([a-z])\)", cite.quote, re.I)
        groups.setdefault(key, set()).update(label.lower() for label in labels)
    for start, end in re.findall(r"\(([a-z])\)\s*(?:至|到|through|to|[-–—])\s*\(([a-z])\)",
                                 normalize("NFKC", text).lower()):
        required = {chr(i) for i in range(ord(start), ord(end) + 1)}
        if not required or not any(required <= points for points in groups.values()):
            return f"引文未覆盖 ({start}) 至 ({end}) 的完整列举。若只问上限，删除附加列举，否则逐项附引。"
    return ""


def material_checks(question, source):
    """Keep scope-changing restrictions from the cited branch in the answer itself."""
    checks = retention_checks(question, source)
    body = " ".join(source.lower().split())
    if ("solely used for non-safety related aspects" in body and "shall not qualify" in body
            and re.search(r"safety components?|安全组件|安全部件", question, re.I)):
        checks.append(("仅限非安全相关用途", r"非安全|与安全无关|不涉及安全|不关乎安全|non[- ]safety|unrelated to safety"))
    if ("where applicable, the authorised representative shall register" in body
            and re.search(r"register|registration|注册|登记", question, re.I)):
        checks.append(("适用时可由授权代表注册",
                       r"(?:适用|适当|如有|若有).{0,16}(?:授权代表|获授权的代表|授权代理)|"
                       r"(?:授权代表|获授权的代表|授权代理).{0,10}适用|where applicable.{0,12}authorised representative"))
        if "register themselves and that system" in body:
            checks.extend([("登记主体自身", r"自身|自己|本身|本人|themselves|注册.{0,8}提供者"),
                           ("登记该系统", r"系统|system")])
    if ("proportionate to the size" in body and "degree of rigour and the level of protection" in body
            and re.search(r"size|scale|规模", question, re.I)):
        checks.extend([("不得降低合规严格程度", r"严格|严谨|rigour"),
                       ("保留所需保护水平", r"保护|protection")])
    if ("evidently artistic" in body and "does not hamper" in body
            and re.search(r"satirical|讽刺", question, re.I)):
        checks.extend([("写明作品明显属于题述类型", r"明显|显然|显著|明确|evidently"),
                       ("以适当方式披露", r"适当|恰当|合适|适宜|适切|appropriate"),
                       ("不妨碍展示或欣赏", r"不.{0,5}(?:妨碍|影响|阻碍|干扰|有碍)|does not hamper")])
    if ("at the latest at the time of the first interaction or exposure" in body
            and "shall conform to the applicable accessibility requirements" in body
            and re.search(r"when|time|何时|时间", question, re.I)):
        checks.extend([("清晰且可区分", r"清晰|清楚|明确|clear"),
                       ("最迟时点", r"最迟|至迟|不迟于|不得晚于|at the latest"),
                       ("适用的无障碍要求", r"无障碍|可访问性|可及性|可达性|accessibility")])
    return checks
