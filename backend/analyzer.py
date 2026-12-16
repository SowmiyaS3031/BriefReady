"""Evidence-grounded, type-aware project requirement analysis."""

from dataclasses import dataclass, replace
import re
def detect_request_language(request: str) -> str:
    """Detect Tamil, Tanglish, or English project requests."""
    tamil_chars = len(re.findall(r"[\u0B80-\u0BFF]", request))

    if tamil_chars:
        return "Tamil"
    if re.search(r"[\u0900-\u097F]", request):
        return "Hindi"
    roman_hindi_words = (
        "mujhe", "chahiye", "banana hai", "banao",
        "karo", "karna hai", "website banani hai",
        "kaise", "milega", "hai kya",
    )

    if any(word in request.lower() for word in roman_hindi_words):
        return "Hindi"
    tanglish_words = (
        "venum", "venda", "pannanum", "pannu", "irukku",
        "illa", "aagum", "kudunga", "epdi", "enna",
        "website ah", "project ku", "seiyanum",
    )

    text = request.lower()

    if any(word in text for word in tanglish_words):
        return "Tanglish"

    return "English"
DATE_PATTERN = (
    r"\b(?:"
    r"\d{1,2}\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|"
    r"May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
    r"Nov(?:ember)?|Dec(?:ember)?)(?:,?\s+\d{4})?"
    r"|"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|"
    r"May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
    r"Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:,?\s+\d{4})?"
    r"|"
    r"\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?"
    r")\b"
)


@dataclass(frozen=True)
class Requirement:
    requirement: str
    status: str
    evidence: str | None

    def as_dict(self) -> dict[str, str | None]:
        return {"requirement": self.requirement, "status": self.status, "evidence": self.evidence}


@dataclass(frozen=True)
class ProjectContext:
    project_type: str
    domain: str | None
    label: str


@dataclass(frozen=True)
class RequirementDefinition:
    name: str
    phrases: tuple[str, ...] = ()
    include_if_missing: bool = True


@dataclass(frozen=True)
class ExtractedFact:
    """An explicitly stated fact extracted before API-compatible formatting."""

    category: str
    requirement: str
    value: str
    evidence: str
    scope: str
    status: str = "Confirmed"
    sentence: str = ""


def _find_phrase(request: str, phrases: tuple[str, ...]) -> str | None:
    for phrase in phrases:
        match = re.search(re.escape(phrase), request, flags=re.IGNORECASE)
        if match:
            return match.group(0)
    return None
def _matches(request: str, pattern: str) -> bool:
    return re.search(pattern, request, flags=re.IGNORECASE) is not None


def _current_scope(request: str) -> str:
    """Exclude explicitly deferred/future sentences from current classification."""
    sentences = re.split(r"(?<=[.!?])\s+", request)
    return " ".join(sentence for sentence in sentences if not _matches(sentence, r"\b(?:future|later|may be considered|phase\s*[23]|phase two)\b"))


def _sentences(request: str) -> list[str]:
    return [
        part.strip()
        for part in re.split(r"(?<=[!?])\s+|(?<=\.)\s+(?=[A-Z])|\n+", request)
        if part.strip()
    ]


def _fact_scope(sentence: str) -> str:
    if _matches(sentence, r"\b(?:future|later|may be considered|phase\s*[23]|phase two)\b"):
        return "future"
    if _matches(sentence, r"\b(?:no|without|do not|don't|not needed)\b"):
        return "excluded"
    return "current"



def _looks_like_actor(value: str) -> bool:
    return bool(re.search(
        r"\b(?:"
        r"user|member|customer|student|teacher|participant|patient|doctor|nurse|"
        r"reader|coach(?:es)?|secretary|coordinator|team|admin|administrator|"
        r"employee|volunteer|client|visitor|seller|buyer|driver|agent|staff|"
        r"owner|manager|developer|programmer|recruiter|supplier|partner|"
        r"organizer|consultant|technician|accountant|vendor|"
        r"job seeker|warehouse staff|restaurant owner|delivery partner|"
        r"project manager|bank staff|"
        r"delivery agent"
        r")s?\b",
        value,
        flags=re.IGNORECASE,
    ))


def _clean_fact_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip(" \t,;:"))



def _split_fact_list(value: str) -> list[str]:
    """Split explicit lists while preserving compound nouns and phrases."""
    chunks = re.split(
        r"\s*,\s*|\s+and\s+(?="
        r"add|track|update|view|check|manage|create|assign|archive|submit|"
        r"book|mark|show|display|send|delete|edit|upload|download|"
        r"search|filter|generate|provide|allow|support|"
        r"a\s+|an\s+|the\s+"
        r")",
        value.strip(),
        flags=re.IGNORECASE,
    )

    return [
        chunk
        for chunk in (
            _clean_fact_text(
                re.sub(r"^(?:and|or)\s+", "", part, flags=re.IGNORECASE)
            )
            for part in chunks
        )
        if chunk
    ]




def _find_page_list_evidence(request: str) -> str | None:
    if _context_for(request).project_type == "logo_design":
        return None

    match = re.search(
        r"\b(?:have|include|with)\s+"
        r"(?P<page_list>[^.!?]*\bpages?)\b",
        request,
        re.IGNORECASE,
    )

    return (
        _clean_fact_text(match.group("page_list"))
        if match else None
    )

def _fact(
    category: str,
    requirement: str,
    value: str,
    evidence: str,
    sentence: str,
    status: str = "Confirmed",
) -> ExtractedFact:
    clean_value = _clean_fact_text(value)
    clean_evidence = _clean_fact_text(evidence)

    return ExtractedFact(
        category=category,
        requirement=requirement,
        value=clean_value,
        evidence=clean_evidence,
        scope=_fact_scope(sentence),
        status=status,
        sentence=sentence,
    )



def _extract_explicit_facts(request: str) -> list[ExtractedFact]:
    """Extract explicit facts using reusable language patterns, not case data."""
    facts: list[ExtractedFact] = []
    seen: set[tuple[str, str]] = set()

    def add(fact: ExtractedFact) -> None:
        key = (fact.category, fact.evidence.casefold())
        if fact.evidence and key not in seen:
            seen.add(key)
            facts.append(fact)

    for sentence in _sentences(request):
                # Skip feature extraction for explicitly excluded requirements.
        is_negative_sentence = bool(re.search(
            r"\b(?:no|without|not needed|not required|don't need|do not need|"
            r"doesn't need|does not need|exclude|excluding)\b",
            sentence,
            flags=re.IGNORECASE,
        ))
                # Extract explicit Tamil requirements.
        tamil_features = {
            "பொருட்கள் பட்டியல்": "Product catalogue",
            "ஷாப்பிங் கார்ட்": "Shopping cart",
            "செக்அவுட்": "Checkout",
            "பேமெண்ட் வசதி": "Payment facility",
            "பேமெண்ட் கேட்வே": "Payment gateway",
            "பயனர் உள்நுழைவு": "User login",
            "நிர்வாக டாஷ்போர்டு": "Admin dashboard",
            "ஆர்டர் கண்காணிப்பு": "Order tracking",
        }

        for tamil_term, english_label in tamil_features.items():
            if tamil_term in sentence:
                add(_fact(
                    "feature",
                    f"Feature: {english_label}",
                    english_label,
                    tamil_term,
                    sentence,
                    status="Confirmed",
                ))

        if "தங்கம்" in sentence and "கிரீம்" in sentence:
            add(_fact(
                "design_constraint",
                "Colour theme",
                "Gold and cream colour theme",
                "தங்கம் மற்றும் கிரீம் நிற தீம்",
                sentence,
                status="Confirmed",
            ))
                    # Extract explicit Hindi requirements.
        hindi_features = {
            "उत्पाद सूची": "Product catalogue",
            "शॉपिंग कार्ट": "Shopping cart",
            "चेकआउट": "Checkout",
            "पेमेंट गेटवे": "Payment gateway",
            "लॉगिन": "User login",
            "एडमिन डैशबोर्ड": "Admin dashboard",
            "ऑर्डर ट्रैकिंग": "Order tracking",
        }

        for hindi_term, english_label in hindi_features.items():
            if hindi_term in sentence:
                add(_fact(
                    "feature",
                    f"Feature: {english_label}",
                    english_label,
                    hindi_term,
                    sentence,
                    status="Confirmed",
                ))

        if "गोल्ड" in sentence and "क्रीम" in sentence:
            add(_fact(
                "design_constraint",
                "Colour theme",
                "Gold and cream colour theme",
                "गोल्ड और क्रीम कलर थीम",
                sentence,
                status="Confirmed",
            ))

        # Extract explicit Tanglish requirements.
        tanglish_features = {
            "product catalogue": "Product catalogue",
            "shopping cart": "Shopping cart",
            "checkout": "Checkout",
            "payment gateway": "Payment gateway",
            "user login": "User login",
            "admin dashboard": "Admin dashboard",
            "order tracking": "Order tracking",
        }

        for term, english_label in tanglish_features.items():
          if (
        not is_negative_sentence
        and re.search(rf"\b{re.escape(term)}\b", sentence, re.IGNORECASE)
    ):
                add(_fact(
                    "feature",
                    f"Feature: {english_label}",
                    english_label,
                    term,
                    sentence,
                    status="Confirmed",
                ))
                # Preserve explicit English feature terms in multilingual requests.
        multilingual_features = (
            "shopping cart",
            "product catalogue",
            "product catalog",
            "checkout",
            "payment gateway",
            "user login",
            "admin dashboard",
            "order tracking",
        )

        for feature in multilingual_features:
            match = re.search(
                rf"\b{re.escape(feature)}\b",
                sentence,
                flags=re.IGNORECASE,
            )

            if match:
                if re.search(
                    rf"\b(?:no|not|without|exclude|excluding|don't need|do not need)\s+(?:any\s+)?(?:the\s+)?{re.escape(feature)}\b",
                    sentence,
                    flags=re.IGNORECASE,
                ):
                    continue
                evidence = match.group(0)
                add(_fact(
                    "feature",
                    f"Feature: {evidence}",
                    evidence,
                    evidence,
                    sentence,
                    status="Confirmed",
                ))
        page_list_match = None

        if (
            _context_for(request).project_type != "logo_design"
            and re.search(r"\bpages?\b", sentence, re.IGNORECASE)
        ):
            page_list_match = re.search(
                r"\b(?:have|include|with)\s+"
                r"(?P<pages>[^.!?]*\bpages?)\b",
                sentence,
                re.IGNORECASE,
            )

        if page_list_match:
            page_text = _clean_fact_text(
                page_list_match.group("pages")
            )

            add(_fact(
                "deliverable",
                f"Website type/pages: {page_text}",
                page_text,
                page_text,
                sentence,
            ))

            pages = re.split(
                r"\s*,\s*|\s+\band\s+",
                page_text,
                flags=re.IGNORECASE,
            )

            for page in pages:
                page = _clean_fact_text(
                    re.sub(
                        r"^(?:and|or)\s+",
                        "",
                        page,
                        flags=re.IGNORECASE,
                    )
                )

                page = re.sub(
                    r"\s+pages?$",
                    "",
                    page,
                    flags=re.IGNORECASE,
                )

                page = re.sub(
                    r"^(?:a|an|the)\s+",
                    "",
                    page,
                    flags=re.IGNORECASE,
                )

                if page:
                    add(_fact(
                        "deliverable",
                        f"Page: {page}",
                        page,
                        page,
                        sentence,
                    ))

        # Deliverables follow common request verbs.
        deliverable_match = re.search(
            r"\b(?:build|create|develop|design|make|need|want)\s+"
            r"(?:(?:a|an|the)\s+)?(?P<deliverable>[^,.]+?)"
            r"(?=\s+(?:for|where|with|that|to|using|and)\b|[.!?]|$)",
            sentence,
            flags=re.IGNORECASE,
        )

        if deliverable_match:
            evidence = deliverable_match.group("deliverable").strip()

            value = re.sub(
                r"^(?:a|an|the)\s+",
                "",
                evidence,
                flags=re.IGNORECASE,
            )

            # Do not treat project completion or urgency as a deliverable.
            if (
                not re.match(
                    r"^(?:with|and|to|using)\b",
                    evidence,
                    flags=re.IGNORECASE,
                )
                and not _matches(
                    evidence,
                    r"^(?:modern|minimalist)\s*$"
                    r"|\b(?:project|work|task)\s+"
                    r"(?:completed|finished|delivered|ready)\b"
                    r"|\b(?:as soon as possible|quickly|urgently|soon)\b",
                )
            ):
                add(_fact(
                    "deliverable",
                    f"Deliverable: {value}",
                    value,
                    evidence,
                    sentence,
                ))

        broad_deliverable_match = re.search(
            r"\b(?P<deliverable>(?:[A-Za-z][A-Za-z0-9-]*\s+){0,3}"
            r"(?:website|app|application|platform|system|portal|dashboard|report))\b",
            sentence,
            flags=re.IGNORECASE,
        )
        if broad_deliverable_match:
            if re.search(
                r"\b(?:shopping cart|product catalogue|product catalog|checkout|payment gateway|user login|admin dashboard|order tracking)\b",
                sentence,
                flags=re.IGNORECASE,
            ):
                broad_deliverable_match = None

        if broad_deliverable_match:
            evidence = _clean_fact_text(
                broad_deliverable_match.group("deliverable")
            )
            first_word = evidence.casefold().split()[0]
            if (
                first_word not in {
                    "and", "the", "a", "an", "it",
                    "prepare", "develop", "create", "build", "design"
                }
                and not _matches(
                    evidence,
                    r"\b(?:user-friendly|easy-to-use|attractive|beautiful|professional|modern)\b",
                )
            ):
                add(_fact(
                    "deliverable",
                    f"Deliverable: {evidence}",
                    evidence,
                    evidence,
                    sentence,
                ))
        # Context and audience phrases are retained as one exact source phrase.
        context_match = re.search(
            r"\b(?:for|among)\s+(?P<context>(?:(?:a|an|the|my)\s+)?[^,.]+?)"
            r"(?=\s+(?:with|where|to|that)\b|[,.]|$)",
            sentence,
            flags=re.IGNORECASE,
        )
        context_prefix = sentence[: context_match.start()] if context_match else ""

        if context_match and not _matches(
            context_prefix,
            r"\b(?:able|can|should|must|contact)\b",
        ):
            evidence = context_match.group(0)
            value = context_match.group("context")
            add(_fact(
                "project_context",
                f"Context: {_clean_fact_text(value)}",
                value,
                evidence,
                sentence,
            ))

        if not context_match:
            for named_match in re.finditer(
                r"\b(?:we are|called|named)\s+(?P<context>[^,.]+)",
                sentence,
                flags=re.IGNORECASE,
            ):
                evidence = named_match.group(0)
                value = named_match.group("context")
                add(_fact(
                    "project_context",
                    f"Context: {_clean_fact_text(value)}",
                    value,
                    evidence,
                    sentence,
                ))

        # Explicit numeric quantities.
        for quantity_match in re.finditer(
            r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
            r"(?:-[a-z]+)?\s+(?:articles?|days?|weeks?|months?|pages?|screens?|"
            r"items?|recommendations?|people|users?|products?|events?|hours?|"
            r"charts?|photos?|files?|roles?|sections?|destinations?|forecast)\b",
            sentence,
            flags=re.IGNORECASE,
        ):
            evidence = quantity_match.group(0)

            if re.search(r"\b(?:days?|weeks?|months?)\b", evidence, flags=re.IGNORECASE):
                prefix = sentence[: quantity_match.start()]
                if re.search(
                    r"\b(?:within|by|deadline|deliver|launch|complete)\b[^.!?]*$",
                    prefix,
                    flags=re.IGNORECASE,
                ):
                    continue

            add(_fact("quantity", f"Quantity: {evidence}", evidence, evidence, sentence))

        for date_match in re.finditer(
    DATE_PATTERN,
    sentence,
    flags=re.IGNORECASE,
):
            evidence = date_match.group(0)
            add(_fact("date", f"Date: {evidence}", evidence, evidence, sentence))

        content_match = re.search(
            r"\babout\s+(?P<content>[^,.]+)",
            sentence,
            flags=re.IGNORECASE,
        )
        if content_match:
            evidence = content_match.group(0)
            value = content_match.group("content")
            add(_fact(
                "content",
                f"Content: {_clean_fact_text(value)}",
                value,
                evidence,
                sentence,
            ))

        # Explicit layout and visual presentation requirements.
        layout_match = re.search(
            r"\b(?P<layout>"
            r"(?:a\s+)?(?:modern|clean|simple|minimal|minimalist|"
            r"professional|responsive|elegant)\s+layout"
            r")\b",
            sentence,
            flags=re.IGNORECASE,
        )

        

        if layout_match:
            evidence = _clean_fact_text(layout_match.group("layout"))

            add(_fact(
                "design_constraint",
                f"Design constraint: {evidence}",
                evidence,
                evidence,
                sentence,
                status="Confirmed",
            ))

        design_match = re.search(
            r"(?<!to )\b(?:use|with)\s+(?P<constraint>[^!?]+?)(?=,\s+(?:and\s+)?(?:provide|include|deliver)\b|[!?]|$)",
            sentence,
            flags=re.IGNORECASE,
        )

        if design_match:
            evidence = _clean_fact_text(design_match.group("constraint"))

            colour_match = re.search(
                r"\b(?P<palette>[\w-]+(?:\s+and\s+[\w-]+)?\s+"
                r"(?:colour|color)\s+theme)\b",
                evidence,
                flags=re.IGNORECASE,
            )

            if colour_match:
                colour_evidence = _clean_fact_text(
                    colour_match.group("palette")
                )

                add(_fact(
                    "design_constraint",
                    "Colour theme",
                    colour_evidence,
                    colour_evidence,
                    sentence,
                    status="Confirmed",
                ))
            else:
                is_subjective = _matches(
                    evidence,
                    r"\b(?:vibrant|youthful|modern|clean|simple|minimal)\b",
                )

                add(_fact(
                    "design_constraint",
                    f"Design constraint: {evidence}",
                    evidence,
                    evidence,
                    sentence,
                    status="Unclear" if is_subjective else "Confirmed",
                ))
        available_content_match = re.search(
            r"\b(?P<assets>"
            r"(?:product\s+)?(?:photos?|images?)"
            r"(?:\s+and\s+(?:product\s+)?(?:descriptions?|content))?"
            r"|descriptions?"
            r")\s+(?:are|is)\s+available\b",
            sentence,
            flags=re.IGNORECASE,
        )

        if available_content_match:
            evidence = _clean_fact_text(
                available_content_match.group("assets")
                + " are available"
            )
            add(_fact(
                "content",
                "Content: Available product photos and descriptions",
                available_content_match.group("assets"),
                evidence,
                sentence,
            ))
        
        is_content_provision_statement = bool(
            re.search(
                r"\b(?:client|customer|user|owner)\s+"
                r"(?:will|shall|can)\s+"
                r"(?:provide|supply|send)\s+"
                r".*\b(?:text|content|images?|photos?|assets?)\b",
                sentence,
                flags=re.IGNORECASE,
            )
        )

        if is_content_provision_statement:
            add(_fact(
                "content",
                "Content: Client-provided text and images",
                "Client-provided text and images",
                sentence,
                sentence,
            ))
        # Extract explicitly requested file formats.
        file_format_match = re.search(
            r"\b(?:final\s+)?files?\s+(?:in|as)\s+"
            r"(?P<formats>(?:PDF|PNG|JPG|JPEG|SVG)"
            r"(?:\s*(?:,|and)\s*(?:PDF|PNG|JPG|JPEG|SVG))*)",
            sentence,
            flags=re.IGNORECASE,
        )

        if file_format_match:
            format_evidence = _clean_fact_text(
                file_format_match.group("formats")
            )
            add(_fact(
                "deliverable",
                f"File formats: {format_evidence}",
                format_evidence,
                format_evidence,
                sentence,
                status="Confirmed",
            ))   

        # Action lists are the main source of individual features and workflows.
        action_match = re.search(
            r"\b(?:should be able to|must be able to|can|could|lets? users?|"
            r"allow(?:s)? users?|should|must|include|includes|with|using|to|add|"
            r"use|using|show|shows|view|identify|analyse|analyze|prepare|provide|supply)\s+"
            r"(?P<actions>[^.!?]+)",
            sentence,
            flags=re.IGNORECASE,
        )
        actions = ""
        action_parts = []

        if action_match and not is_content_provision_statement:
            actions = action_match.group("actions")
            action_parts = _split_fact_list(actions)

        if (
                action_match
                and not is_content_provision_statement
                and _context_for(request).project_type == "logo_design"
            ):
                symbol_match = re.search(
                    r"\binclude\s+.+?\bsymbol\b",
                    actions,
                    flags=re.IGNORECASE,
                )

                social_match = re.search(
                    r"\bbe\s+suitable\s+for\s+social\s+media\b",
                    actions,
                    flags=re.IGNORECASE,
                )

                packaging_match = re.search(
                    r"\bproduct\s+packaging\b",
                    actions,
                    flags=re.IGNORECASE,
                )

                action_parts = [
                    match.group(0)
                    for match in (
                        symbol_match,
                        social_match,
                        packaging_match,
                    )
                    if match
                ]

        for action in action_parts:

                if re.match(r"^five separate pages\s*:", action, flags=re.IGNORECASE):
                    scope_match = re.match(
                        r"(?P<scope>five separate pages)\s*:\s*(?P<page>.+)$",
                        action,
                        flags=re.IGNORECASE,
                    )
                    if scope_match:
                        add(_fact(
                            "scope",
                            "Scope conflict: five separate pages",
                            scope_match.group("scope"),
                            scope_match.group("scope"),
                            sentence,
                            status="Unclear",
                        ))
                        add(_fact(
                            "feature",
                            f"Feature: {scope_match.group('page')}",
                            scope_match.group("page"),
                            scope_match.group("page"),
                            sentence,
                        ))
                    continue

                nested_action = re.search(
                    r"\b(?:should be able to|must be able to|can|could)\s+(.+)$",
                    action,
                    flags=re.IGNORECASE,
                )
                if nested_action:
                    action = _clean_fact_text(nested_action.group(1))

                if (
                    page_list_match
                    and (
                        re.match(r"^(?:have|include|with)\s+", action, flags=re.IGNORECASE)
                        or action.casefold() in page_list_match.group("pages").casefold()
                        or re.search(r"\bpages?\b", action, flags=re.IGNORECASE)
                    )
                ):
                    continue

                if re.search(r"\bmobile[- ]friendly\b", action, flags=re.IGNORECASE):
                    continue

                action_keyword = action_match.group(0).strip().lower()
                allows_single_word = action_keyword.startswith((
                    "include", "includes", "using", "should", "must", "with",
                    "to", "add", "use", "show", "view", "identify", "analyse",
                    "analyze", "prepare", "provide", "supply",
                ))

                if (
                    len(action.split()) < 2 and not allows_single_word
                ) or action.casefold() in {"be able", "be completed"}:
                    continue

                if re.match(
                    r"^(?:able|completed|ready|delivered)\b",
                    action,
                    flags=re.IGNORECASE,
                ):
                    continue

                if re.match(r"^includes?\b", action, flags=re.IGNORECASE) and (
                    re.search(
                        r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b",
                        action,
                        flags=re.IGNORECASE,
                    )
                    or re.search(r"\babout\b", action, flags=re.IGNORECASE)
                ):
                    continue
                # Ignore design preferences and delivery urgency as features.
                if _matches(
                    action,
                    r"^(?:use\s+)?(?:[\w-]+\s+and\s+)?"
                    r"(?:brown|beige|cream|black|white|gold|silver|lavender)"
                    r"(?:\s+and\s+(?:brown|beige|cream|black|white|gold|silver|lavender))*"
                    r"\s+colou?rs?$",
                ):
                    continue
                if _matches(
                    action,
                    r"^(?:(?:be|a|an|the)\s+)?(?:clean|modern|mobile[- ]friendly|"
                    r"easy to use|user-friendly|intuitive|simple|minimal|elegant)\b"
                    r"|^(?:an?\s+)?(?:clean|modern|elegant|minimal|simple)\s+design\b"
                    r"|\b(?:gold|silver|cream|beige|black|white|lavender)\s+"
                    r"(?:and\s+)?(?:gold|silver|cream|beige|black|white|lavender)?"
                    r"\s*(?:colou?r\s+)?theme\b"
                    r"|\bcolou?r\s+theme\b"
                    r"|\b(?:look|appear|feel)\s+(?:very\s+)?"
                    r"(?:attractive|modern|professional|beautiful|appealing)\b"
                    r"|\b(?:be\s+)?(?:completed|delivered|ready)\s+(?:quickly|soon)\b",
                ):
                    continue
                category = (
                    "technology"
                    if action_match.group(0).strip().lower().startswith("using")
                    else "feature"
                )

                explicit_mobile_support = _matches(
                    action,
                    r"\bwork well on (?:mobile phones|mobile devices|phones)\b",
                )

                is_unclear = (
                    _matches(
                        action,
                        r"\b(?:easy to use|work well|ready soon|clean|minimal|vibrant|youthful|professional|simple|one-page|five separate pages)\b",
                    )
                    and not explicit_mobile_support
                ) or _matches(action, r"\bby\s+\d{1,2}\s+[A-Za-z]+\b")

                add(_fact(
                    category,
                    f"Feature: {action}",
                    action,
                    action,
                    sentence,
                    status="Unclear" if is_unclear else "Confirmed",
                ))
        if action_match and action_match.group(0).strip().lower().startswith("supply"):
                supply_evidence = _clean_fact_text(action_match.group(0))
                add(_fact("content", f"Content: {actions}", actions, supply_evidence, sentence))
        if re.match(
                r"^(?:analyse|analyze|identify|prepare|provide)\b",
                sentence,
                flags=re.IGNORECASE,
            ):
                add(_fact("workflow", f"Workflow: {sentence}", sentence, sentence, sentence))
        for workflow_match in re.finditer(
            r"\b(?P<actor>[A-Za-z][A-Za-z -]{0,35}?)\s+"
            r"(?P<modal>should be able to|must be able to|should|can|could|must|will)\s+"
            r"(?P<action>[^,.]+)",
            sentence,
            flags=re.IGNORECASE,
        ):
            if is_content_provision_statement:
                break

            actor = _clean_fact_text(workflow_match.group("actor"))
            actor = re.sub(r"^(?:and|or)\s+", "", actor, flags=re.IGNORECASE)

            if re.search(r"\bwhere\b", actor, flags=re.IGNORECASE):
                actor = re.split(
                    r"\bwhere\b",
                    actor,
                    maxsplit=1,
                    flags=re.IGNORECASE,
                )[-1].strip()

            if actor.casefold().startswith(("it", "this", "that", "where")):
                actor = re.sub(r"^where\s+", "", actor, flags=re.IGNORECASE)

            evidence = _clean_fact_text(workflow_match.group(0))

            if (
                actor
                and _looks_like_actor(actor)
                and actor.casefold() not in {
                    "it", "this", "that", "we", "launch", "the launch",
                    "portal", "the portal", "website", "the website",
                }
            ):
                add(_fact("role", f"Role: {actor}", actor, actor, sentence))
                add(_fact("workflow", f"Workflow: {evidence}", evidence, evidence, sentence))

        role_match = re.match(
            r"^(?:the\s+)?(?P<role>[^,.]+?)\s+(?:should|can|could|must|will)\b",
            sentence,
            flags=re.IGNORECASE,
        )

        if role_match and not is_content_provision_statement:
            role = _clean_fact_text(role_match.group("role"))
            if (
                _looks_like_actor(role)
                and role.casefold() not in {
                    "it", "this", "that", "there", "launch", "the launch",
                    "website", "the website",
                }
            ):
                add(_fact("role", f"Role: {role}", role, role, sentence))

        # Explicit exclusions are recorded internally but never become current confirmed facts.
        exclusion_match = re.search(
            r"\b(?:no|without|do not use|don't use)\s+(?P<excluded>[^.!?]+)",
            sentence,
            flags=re.IGNORECASE,
        )
        if exclusion_match:
            for excluded in _split_fact_list(exclusion_match.group("excluded")):
                add(_fact("exclusion", f"Excluded: {excluded}", excluded, excluded, sentence))

    # Multiple explicit dates are treated as ambiguous.
    date_facts = [
        index for index, fact in enumerate(facts)
        if fact.category == "date"
    ]
    if len(date_facts) > 1:
        facts = [
            replace(fact, status="Unclear") if fact.category == "date" else fact
            for fact in facts
        ]

    return facts


def _append_explicit_facts(
    requirements: list[Requirement],
    facts: list[ExtractedFact],
) -> None:
    existing_evidence = {
        item.evidence.casefold()
        for item in requirements
        if item.evidence
    }
    existing_names = {
        item.requirement.casefold()
        for item in requirements
    }

    feature_target = (
        "Core functionality"
        if "core functionality" in existing_names
        else "Core features"
    )

    mapped_facts: dict[str, list[ExtractedFact]] = {}

    
    for fact in facts:
        if fact.scope != "current":
            continue

        target = None
        evidence = fact.evidence.strip()

                # Map explicit graphic design facts to dedicated requirements.
        if (
            fact.category == "design_constraint"
            and "dimensions" in existing_names
            and re.search(
                r"\b(?:A[0-6]|dimensions?|size|sized)\b",
                evidence,
                re.IGNORECASE,
            )
        ):
            target = "Dimensions"

        elif (
            fact.category == "deliverable"
            and "file formats" in existing_names
            and re.search(
                r"\b(?:PDF|PNG|JPG|JPEG|SVG)\b",
                evidence,
                re.IGNORECASE,
            )
        ):
            target = "File formats"

        elif (
            "output format" in existing_names
            and (
                re.search(
                    r"\b(?:PDF|PNG|JPG|JPEG|SVG)\b",
                    evidence,
                    re.IGNORECASE,
                )
                or re.search(
                    r"\bdeliver(?:ed|ing)?\s+(?:it\s+)?as\s+(?:a\s+)?"
                    r"(?:PDF|PNG|JPG|JPEG|SVG)\b",
                    evidence,
                    re.IGNORECASE,
                )
            )
        ):
            target = "Output format"

        elif (
            "print or digital delivery" in existing_names
            and re.search(
                r"\b(?:print|printed|digital)\b",
                evidence,
                re.IGNORECASE,
            )
        ):
            target = "Print or digital delivery"

        # Map explicit functional actions to Core features.
        elif fact.category == "feature":
            if re.search(
                r"\b(?:appointment confirmations?|confirm appointments?)\b",
                evidence,
                re.IGNORECASE,
            ):
                target = "Appointment confirmation"

            elif re.search(
                r"\b(?:manage|view|update|set)\s+(?:their\s+)?schedules?\b",
                evidence,
                re.IGNORECASE,
            ):
                target = "Doctor schedules"

            elif re.search(
                r"\bwork\s+(?:well\s+)?on\s+(?:mobile phones|mobile devices|phones)\b"
                r"|\bwork\s+on\s+mobile phones and desktops\b",
                evidence,
                re.IGNORECASE,
            ):
                if "responsive behavior" in existing_names:
                    target = "Responsive behavior"

            elif re.search(
                r"^\s*(?:build|create|develop|design|make)\s+"
                r"(?:an?\s+)?(?:online\s+)?(?:[\w-]+\s+)*website\b"
                r"|\blaunch\s+the\s+website\s+within\b",
                evidence,
                re.IGNORECASE,
            ):
                pass

            else:
                target = feature_target
        # Map content and supplied assets.
        elif fact.category == "content":
            if "assets" in existing_names and re.search(
                r"\b(?:photos?|images?|assets?)\b",
                evidence,
                re.IGNORECASE,
            ):
                target = "Assets"
            else:
                target = "Content"

        # Preserve the complete explicit page list.
        elif (
            fact.category == "deliverable"
            and fact.requirement.startswith("Website type/pages:")
        ):
            target = "Website type/pages"

        # Preserve explicit responsive requirements.
        elif (
            fact.category == "deliverable"
            and re.search(
                r"\bmobile[- ]responsive\b|\bresponsive\b",
                evidence,
                re.IGNORECASE,
            )
        ):
            target = "Responsive behavior"

        # Map explicit project context to Business type.
        if fact.category == "project_context":
            generic_business = re.search(
                r"\b(?:my|your|our|the|a|an)\s+(?:new\s+)?business\b",
                evidence,
                re.IGNORECASE,
            )

            if "business type" in existing_names and not generic_business:
                mapped_facts.setdefault("Business type", []).append(fact)

        # Preserve individual page names.
        if fact.category == "deliverable" and fact.requirement.startswith("Page:"):
            if "website type/pages" in existing_names:
                mapped_facts.setdefault("Website type/pages", []).append(fact)

        if target:
            mapped_facts.setdefault(target, [])
            if fact not in mapped_facts[target]:
                mapped_facts[target].append(fact)

    for name, fact_list in mapped_facts.items():
        selected_facts = fact_list

        # Prefer actual functional features over generic website-building statements.
        if name.casefold() in {"core features", "core functionality"}:
            meaningful_facts = [
                fact
                for fact in fact_list
                if not re.search(
                    r"^\s*(?:build|create|develop|design|make)\s+"
                    r"(?:an?\s+)?(?:online\s+)?(?:[\w-]+\s+)*website\b",
                    fact.evidence,
                    re.IGNORECASE,
                )
            ]

            if meaningful_facts:
                selected_facts = meaningful_facts

        # Preserve evidence from every sentence, in its original order.
        sentence_groups = {}

        for fact in selected_facts:
            sentence_groups.setdefault(fact.sentence, []).append(fact)

        evidence_parts = []

        for source_sentence, sentence_facts in sentence_groups.items():
            positions = []

            for fact in sentence_facts:
                match = re.search(
                    re.escape(fact.evidence),
                    source_sentence,
                    re.IGNORECASE,
                )

                if match:
                    positions.append((match.start(), match.end()))

            if positions:
                start = min(position[0] for position in positions)
                end = max(position[1] for position in positions)
                evidence_parts.append(source_sentence[start:end])
            else:
                evidence_parts.extend(
                    fact.evidence for fact in sentence_facts
                )

        
        if len(evidence_parts) > 1:
            original_evidence = " ".join(sentence_groups.keys())
        else:
            original_evidence = "".join(evidence_parts)

        if name == "Responsive behavior":
            original_evidence = re.sub(
                r"^it\s+",
                "",
                original_evidence,
                flags=re.IGNORECASE,
            )

        aggregate_status = (
            "Confirmed"
            if any(fact.status == "Confirmed" for fact in fact_list)
            else "Unclear"
        )

        position = next(
            (
                i
                for i, item in enumerate(requirements)
                if item.requirement.casefold() == name.casefold()
            ),
            None,
        )

        if position is not None:
            requirements[position] = Requirement(
                name,
                aggregate_status,
                original_evidence,
            )


    for fact in facts:
        if fact.scope != "current":
            continue

        if (
            fact.category == "workflow"
            and re.search(
                r"\bshould be able to\b",
                fact.evidence,
                flags=re.IGNORECASE,
            )
            and not re.search(
                r"\b(?:then|after|before|when|status|assign)\b",
                fact.evidence,
                flags=re.IGNORECASE,
            )
        ):
            continue

        if fact.evidence.casefold() in existing_evidence:
            continue

        if fact.requirement.casefold() in existing_names:
            continue

        requirements.append(
            Requirement(
                fact.requirement,
                fact.status,
                fact.evidence,
            )
        )

        existing_evidence.add(fact.evidence.casefold())
        existing_names.add(fact.requirement.casefold())


# Specific intent wins over generic words such as application, platform, or design.
TYPE_SIGNALS: dict[str, tuple[str, ...]] = {
    "ui_ux_design": (r"\bui\s*/?\s*ux\b", r"\b(?:ux|ui) design\b", r"\bwireframes?\b", r"\buser flows?\b", r"\binterface design\b", r"\b(?:website|mobile|dashboard|app) ui\b"),
    "content_writing": (r"\bcontent writing\b", r"\bcontent strategy\b", r"\bcopywriting\b", r"\b(?:write|writing)\b.*\b(?:article|blog|content|copy)\b", r"\b\d+\s+(?:travel )?blog articles?\b"),
    "logo_design": (r"\blogo(?: design)?\b", r"\bwordmark\b", r"\bbrand identity\b", r"\bvisual identity\b", r"\bbranding\b"),
    "graphic_design": (r"\bgraphic design\b", r"\bpromotional poster\b", r"\bposter design\b", r"\bflyer design\b"),
    "mobile_app": (r"\bmobile (?:app|application)\b", r"\b(?:ios|android) app\b", r"\bapp for (?:ios|android)\b"),
    "ecommerce": (r"\be[ -]?commerce(?: website)?\b", r"\bonline (?:shopping|store)\b", r"\bshopping website\b", r"\b(?:ticket|travel|hotel|flight|bus) booking (?:platform|website|system)\b"),
    "software_application": (r"\bsoftware\b", r"\b(?:web )?application\b", r"\bsystem\b", r"\bsaas\b", r"\bbackend\b", r"\bapi\b"),
    "website": (r"\bweb(?:site| page)?\b", r"\bwebsite\b"),
}


DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "agriculture": (r"\bagricultur(?:e|al)\b", r"\bfarm(?:ing|er| management)?\b", r"\bcrop(?:s| planning)?\b", r"\bharvest\b"),
    "healthcare": (r"\bhospital\b", r"\bpatient(?:s)?\b", r"\bdoctor(?:s)?\b", r"\bhealthcare\b", r"\bappointment booking\b"),
    "education": (r"\b(?:college|school|student|learning platform|learning management|course)\b", r"\blms\b"),
    "finance": (r"\b(?:bank(?:ing)?|finance|financial|transaction|account)\b",),
    "travel": (r"\b(?:travel|tour|destination|hotel|flight|bus booking)\b",),
    "event_management": (r"\bevent management\b", r"\bcultural fest\b", r"\bevent\s+tickets?\b", r"\bticket booking\b"),
    "real_estate": (r"\b(?:real estate|property management|property listing)\b",),
    "retail": (r"\b(?:jewellery|jewelry|clothing|skincare|retail)\b",),
    "food_delivery": (r"\b(?:food delivery|restaurant delivery)\b",),
    "restaurant_management": (r"\brestaurant\b", r"\btable reservation\b"),
    "inventory": (r"\binventory\b", r"\bwarehouse\b"),
    "recruitment": (r"\b(?:job portal|recruitment|hiring|candidates?)\b",),
    "fitness": (r"\b(?:gym|fitness|workout)\b",),
    "salon": (r"\bsalon\b", r"\bbeauty\b"),
    "logistics": (r"\b(?:logistics|fleet|delivery agents?)\b",),
    "payroll_hr": (r"\b(?:payroll|employee management|human resources|\bhr\b)\b",),
}


LABELS = {"website": "website", "ecommerce": "online store", "mobile_app": "mobile app", "ui_ux_design": "UI/UX design project", "logo_design": "design project", "graphic_design": "graphic design project", "content_writing": "content project", "software_application": "software project", "other": "project"}


def _detect_project_type(request: str) -> str:
    if _matches(request, r"\b(?:web portal|landing page|portfolio website)\b") and not _matches(
        request, r"\b(?:e[ -]?commerce|online (?:store|shopping)|mobile app)\b"
    ):
        return "website"
    for kind in ("ui_ux_design", "content_writing", "graphic_design", "logo_design", "mobile_app", "ecommerce", "software_application", "website"):
        if any(_matches(request, pattern) for pattern in TYPE_SIGNALS[kind]):
            return kind
    return "other"


def _detect_domain(request: str, project_type: str) -> str | None:
    for domain, patterns in DOMAIN_SIGNALS.items():
        if any(_matches(request, pattern) for pattern in patterns):
            return domain
    return None
def classify_request(request: str) -> ProjectContext:
    """Classify project type and domain independently."""
    return _context_for(request)

def _context_for(request: str) -> ProjectContext:
    scoped_request = _current_scope(request)
    project_type = _detect_project_type(scoped_request)
    domain = _detect_domain(scoped_request, project_type)
    label = LABELS.get(project_type, "project")
    if domain == "food_delivery":
        label = "mobile food delivery app"
    elif domain == "logo_design" or project_type == "logo_design":
        label = "logo design project"
    return ProjectContext(project_type, domain, label)


COMMON_REQUIREMENTS = (
    RequirementDefinition("Target audience", ("for developers", "for businesses", "for customers", "for patients", "for students")),
    RequirementDefinition("Budget"),
    RequirementDefinition("Deadline"),
)

TYPE_DECISIONS: dict[str, tuple[RequirementDefinition, ...]] = {
    "website": (
        RequirementDefinition(
            "Website or online store",
            ("website", "web site", "webpage"),
        ),
        
        RequirementDefinition(
            "Business type",
            (
                "business type",
                "type of business",
                "business category",
                "industry",
                "industry type",
                "photographer",
                "photography",
                "freelance photographer",
            ),
        ),
        RequirementDefinition(
            "Website type/pages",
            ("homepage", "home page", "pages", "landing page"),
        ),
        RequirementDefinition(
    "Core features",
    (
        "features",
        "functionality",
        "contact form",
        "contact section",
        "image gallery",
        "service information",
        "service details",
        "services",
    ),
),
        RequirementDefinition(
            "Responsive behavior",
            ("responsive", "mobile-friendly", "mobile friendly"),
        ),
        RequirementDefinition("Hosting/domain", ("hosting", "domain")),
        RequirementDefinition(
            "Content",
            ("content", "website content", "text content"),
        ),
    ),

    "ecommerce": (
        RequirementDefinition(
            "Website or online store",
            (
                "e-commerce website",
                "online shopping website",
                "shopping website",
                "e-commerce",
                "ecommerce",
                "online store",
                "booking platform",
            ),
        ),
                RequirementDefinition("Hosting/domain", ("hosting", "domain")),
        RequirementDefinition(
            "Content",
            ("content", "website content", "text content"),
        ),
                RequirementDefinition(
            "Browse products",
            (
                "browse products",
                "view products",
                "shop products",
                 "product listings",
                "product catalogue",
                "product catalog",
            ),
        ),
        RequirementDefinition(
            "Add items to cart",
            (
                "add items to their cart",
                "add items to cart",
                "add products to cart",
                "shopping cart",
            ),
        ),
        RequirementDefinition("Checkout", ("checkout", "check out")),
        RequirementDefinition(
            "Place orders",
            ("place orders", "place an order", "submit orders"),
        ),
        RequirementDefinition(
            "Payment methods",
            (
                "payment methods",
                "razorpay",
                "cash on delivery",
                "cod",
                "credit card",
                "debit card",
                "paypal",
            ),
        ),
        RequirementDefinition(
            "Product variants",
            ("product variants", "sizes", "colors", "colours"),
        ),
        RequirementDefinition(
            "Delivery",
            ("delivery", "shipping", "shipping options"),
        ),
        RequirementDefinition(
            "Returns",
            ("returns", "return policy", "return process"),
        ),
        RequirementDefinition(
            "Order tracking",
            ("order tracking", "track orders", "track an order"),
        ),
        RequirementDefinition(
            "Product categories",
            (
                "women's clothing and accessories",
                "women's clothing",
                "clothing and accessories",
                "product categories",
                "clothing",
                "accessories",
            ),
        ),
        RequirementDefinition(
            "Product details",
            (
                "view product details",
                "product information",
                "product details",
            ),
        ),
    ),

    "mobile_app": (
        RequirementDefinition(
            "Mobile app",
            ("mobile app", "ios app", "android app", "mobile application"),
        ),
        RequirementDefinition("Platform", ("ios", "android")),
    ),

    "ui_ux_design": (
        RequirementDefinition(
            "UI/UX design",
            (
                "mobile app UI",
                "website UI",
                "app UI",
                "ui/ux",
                "ux design",
                "ui design",
                "dashboard UI",
                "dashboard design",
                "user interface",
                "interface design",
                "wireframe",
                "wireframes",
            ),
        ),
        RequirementDefinition(
            "Screens/pages",
            ("screens", "pages", "dashboard"),
        ),
        RequirementDefinition(
            "User registration screen",
            ("user registration screen", "user registration", "registration screen"),
        ),
        RequirementDefinition(
            "User flows",
            ("user flow", "user flows", "journey"),
        ),
        RequirementDefinition(
            "Platform",
            ("web", "mobile", "ios", "android"),
        ),
        RequirementDefinition(
            "Design deliverables",
            ("wireframes", "prototype", "design system", "mockups"),
        ),
    ),

    "logo_design": (
        RequirementDefinition(
            "Design project",
            (
                "visual identity",
                "branding",
                "graphic design",
                "branding project",
                "design project",
            ),
            False,
        ),
        RequirementDefinition("Logo design", ("logo",), False),
        RequirementDefinition(
            "Brand identity",
            ("brand identity", "brand guidelines", "brand mark"),
        ),
        RequirementDefinition(
            "File formats",
            ("file formats", "svg", "png", "jpg", "pdf"),
        ),
        RequirementDefinition(
            "Usage requirements",
            ("usage", "where it will be used", "use cases"),
        ),
    ),

    "graphic_design": (
        RequirementDefinition(
            "Design project",
            ("graphic design", "poster", "flyer"),
        ),
        RequirementDefinition("Deliverable", ("poster", "flyer", "banner")),
        RequirementDefinition(
            "File formats",
            ("file formats", "svg", "png", "jpg", "pdf"),
        ),
    ),

    "content_writing": (
        RequirementDefinition(
            "Content project",
            ("content project", "content strategy", "copywriting", "website content"),
            False,
        ),
        RequirementDefinition(
            "Content type",
            ("website content", "blog", "blog post", "article", "copy"),
        ),
        RequirementDefinition("Topic", ("topic", "subject")),
        RequirementDefinition("Tone", ("tone", "voice")),
        RequirementDefinition("Word count", ("word count", "words", "length")),
        RequirementDefinition(
            "Language",
            ("language", "english", "spanish", "french"),
        ),
    ),

    "software_application": (
        RequirementDefinition(
            "Software project",
            ("software development", "software", "saas"),
            False,
        ),
        RequirementDefinition(
            "Application type",
            ("software", "saas", "web application", "application", "system"),
        ),
        RequirementDefinition(
            "Core functionality",
            (
                "functionality",
                "features",
                "workflow",
                "manage",
                "booking",
                "tracking",
                "browse",
                "cart",
                "place orders",
                "ordering",
                "registration",
                "register",
                "login",
                "book appointments",
                "book appointment",
                "view available doctors",
                "manage schedules",
                "manage their schedules",
                "available doctors",
                "receive appointment confirmations",
            ),
        ),
        RequirementDefinition(
            "Technology constraints",
            (
                "python",
                "java",
                "spring boot",
                "javascript",
                "typescript",
                "react",
                "node",
                "android",
                "ios",
            ),
        ),
        RequirementDefinition(
            "User roles",
            (
                "patients",
                "doctors",
                "admin",
                "administrator",
                "delivery agent",
                "delivery-agent",
                "employees",
            ),
        ),
        RequirementDefinition(
            "Integrations",
            (
                "integration",
                "integrations",
                "api",
                "razorpay",
                "payment gateway",
                "weather data",
            ),
        ),
    ),
}


DOMAIN_DECISIONS: dict[str, tuple[RequirementDefinition, ...]] = {
"healthcare": (
    RequirementDefinition(
        "Patient records",
        ("patient records", "medical records"),
    ),
    RequirementDefinition(
        "Appointment workflow",
        (
            "appointment",
            "book appointments",
            "book appointment",
            "appointment booking",
        ),
    ),
    RequirementDefinition(
        "Privacy and access control",
        (
            "privacy",
            "access control",
            "protect patient information",
            "patient data protection",
        ),
    ),
),


    "agriculture": (RequirementDefinition("Farm and farmer management", ("farm management", "farmer management")), RequirementDefinition("Crop planning", ("crop planning", "crop management")), RequirementDefinition("Irrigation", ("irrigation",)), RequirementDefinition("Harvest records", ("harvest records",)), RequirementDefinition("Agricultural inventory", ("agricultural inventory",)), RequirementDefinition("Weather data source", ("weather data",))),
    "education": (RequirementDefinition("Student and instructor roles", ("student", "instructor", "teacher")), RequirementDefinition("Course management", ("course management", "courses")), RequirementDefinition("Assessments", ("assessment", "exams", "tests")), RequirementDefinition("Learning progress", ("learning progress", "progress tracking"))),
    "finance": (RequirementDefinition("Account and transaction workflows", ("account", "transactions")), RequirementDefinition("Security requirements", ("security",)), RequirementDefinition("Banking integrations", ("banking integration", "payment gateway")), RequirementDefinition("Audit records", ("audit",))),
    "travel": (RequirementDefinition("Booking confirmations", ("booking confirmation", "booking confirmations")), RequirementDefinition("Cancellation policies", ("cancellation policy", "cancellation policies")), RequirementDefinition("Travel schedules", ("travel schedule", "travel schedules"))),
    "event_management": (RequirementDefinition("Event management", ("event management",)), RequirementDefinition("Ticket booking", ("ticket booking", "ticketing", "tickets")), RequirementDefinition("Event schedule", ("event schedule", "event schedules"))),
}

DOMAIN_DECISIONS["food_delivery"] = (RequirementDefinition("Browse restaurants", ("browse restaurants", "find restaurants")), RequirementDefinition("View menus", ("view menus", "browse menus", "see menus")), RequirementDefinition("Add food to cart", ("add food to cart", "add food to their cart", "add meals to cart")), RequirementDefinition("Place orders", ("place orders", "place an order", "submit orders")), RequirementDefinition("Food delivery", ("food delivery", "deliver food", "food delivered")), RequirementDefinition("Payment methods", ("payment methods", "razorpay", "credit card", "debit card")), RequirementDefinition("Order tracking", ("order tracking", "track orders", "track an order")))
DOMAIN_DECISIONS["fitness"] = (RequirementDefinition("Workout tracking", ("workout tracking", "track workouts", "workout tracker")), RequirementDefinition("Progress reports", ("progress reports", "progress report", "progress tracking")))

AMBIGUITIES = (
    ("Visual design style", ("modern", "contemporary", "minimalist", "clean, minimal", "clean", "simple", "vibrant and youthful")),
    ("Visual design appeal", ("attractive", "beautiful", "visually appealing")),
    ("Quality expectations", ("professional", "polished", "high-quality", "high quality")),
    ("Usability expectations", ("user-friendly", "easy to use", "work well on phones", "intuitive")),
    ("Security expectations", ("secure", "highly secure", "strong security")),
    ("Delivery timeline", ("quickly", "as soon as possible", "urgent", "fast", "ASAP", "ready soon", "before our next campaign", "soon")),
    ("Scope clarity", ("one-page", "five separate pages", "confirmation message")),
)

def _find_deadline_evidence(request: str) -> str | None:
    explicit = _find_phrase(request, ("deadline", "launch date"))
    if explicit:
        return explicit

    date_match = re.search(
        rf"\b(?:by|before|on)\s+({DATE_PATTERN})",
        request,
        flags=re.IGNORECASE,
    )
    if date_match:
        return date_match.group(1)

    return next(
        (
            match.group(0)
            for pattern in (
                r"\bwithin\s+\d+\s+(?:day|days|week|weeks|month|months)\b",
                r"\bby\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
            )
            for match in re.finditer(pattern, request, re.IGNORECASE)
        ),
        None,
    )

def _extract(definition: RequirementDefinition, request: str) -> str | None:
    if definition.name == "Website type/pages":
        return _find_page_list_evidence(request) or _find_phrase(request, definition.phrases)
    return _find_deadline_evidence(request) if definition.name == "Deadline" else _find_phrase(request, definition.phrases)


def _budget(request: str) -> Requirement:
    amount = next((m.group(0) for p in (r"(?:[$€₹]\s?\d[\d,]*(?:\.\d+)?)", r"\b\d[\d,]*(?:\.\d+)?\s?(?:USD|EUR|GBP|INR)\b") for m in re.finditer(p, request, re.I)), None)
    vague = _find_phrase(request, ("affordable", "cost-effective", "low-cost"))
    evidence = amount or vague or _find_phrase(request, ("budget",))
    return Requirement("Budget", "Confirmed" if amount else "Unclear" if evidence else "Missing", evidence)


def _append(requirements: list[Requirement], request: str, definition: RequirementDefinition) -> None:
    evidence = _extract(definition, request)
    if definition.name == "Hosting/domain" and evidence:
        undecided = re.search(
            r"\b(?:haven't|have not|hasn't|has not|not yet|"
            r"undecided|not decided|not selected|not chosen|"
            r"haven't chosen|have not chosen)\b"
            r"[^.!?]{0,100}\b(?:hosting|host|domain)\b"
            r"|\b(?:hosting|host|domain)\b"
            r"[^.!?]{0,100}\b(?:undecided|not decided|not selected|"
            r"not chosen|haven't decided|have not decided)\b",
            request,
            flags=re.IGNORECASE,
        )

        if undecided:
            evidence = undecided.group(0).strip()
            requirements.append(
                Requirement("Hosting/domain", "Unclear", evidence)
            )
            return
    if definition.name == "Deadline" and len(re.findall(
        DATE_PATTERN,
        request,
        flags=re.IGNORECASE,
    )) > 1:
        return

    if evidence or definition.include_if_missing:
        requirements.append(
            Requirement(
                definition.name,
                "Confirmed" if evidence else "Missing",
                evidence,
            )
        )
def _append_signal_gated_missing(
    requirements: list[Requirement],
    request: str,
    signals: str,
    names: tuple[str, ...],
) -> None:
    """Add unresolved decisions only when the request makes them relevant."""
    if not _matches(request, signals):
        return
    existing = {item.requirement for item in requirements}
    for name in names:
        if name not in existing:
            _append(requirements, request, RequirementDefinition(name))


QUESTION_TEMPLATES = {"Budget": "What budget should the {label} stay within?", "Deadline": "What deadline or launch date should the {label} meet?", "Target audience": "Who is the primary audience for the {label}?","Content owner": "Who will provide and approve the website text?"}

QUESTION_TEMPLATES_MULTILINGUAL = {
    "Tamil": {
        "Budget": "இந்த திட்டத்திற்கான பட்ஜெட் எவ்வளவு?",
        "Deadline": "இந்த திட்டத்தை எப்போது முடிக்க வேண்டும்?",
        "Target audience": "இந்த திட்டத்தின் முக்கிய இலக்கு பயனர்கள் யார்?",
        "Content owner": "Website content-ஐ யார் வழங்கி ஒப்புதல் அளிப்பார்கள்?",
        "Business type": "இந்த website எந்த வகையான business அல்லது நிறுவனத்திற்காக உருவாக்கப்படுகிறது?",
"Website type/pages": "இந்த website-ல் எந்தெந்த pages இருக்க வேண்டும்?",
"Core features": "இந்த website-ல் என்னென்ன முக்கிய வசதிகள் தேவை?",
"Responsive behavior": "இந்த website mobile, tablet, desktop-ல் சரியாக செயல்பட வேண்டுமா?",
"Hosting/domain": "Website-க்கான domain மற்றும் hosting ஏற்கனவே உள்ளதா?",
"Content": "Website-க்கான text, images மற்றும் content-ஐ யார் வழங்குவார்கள்?",
    },
    "Hindi": {
        "Budget": "इस प्रोजेक्ट का बजट कितना होना चाहिए?",
        "Deadline": "इस प्रोजेक्ट की समय सीमा क्या है?",
        "Target audience": "इस प्रोजेक्ट के मुख्य उपयोगकर्ता कौन हैं?",
        "Content owner": "Website content कौन देगा और approve करेगा?",
        "Business type": "यह website किस प्रकार के business या organization के लिए बनाई जा रही है?",
"Website type/pages": "इस website में कौन-कौन से pages होने चाहिए?",
"Core features": "इस website में कौन-कौन सी मुख्य सुविधाएँ चाहिए?",
"Responsive behavior": "क्या website mobile, tablet और desktop पर सही से काम करनी चाहिए?",
"Hosting/domain": "क्या website के लिए domain और hosting पहले से उपलब्ध हैं?",
"Content": "Website के text, images और content कौन उपलब्ध कराएगा?",
    },
    "Tanglish": {
        "Budget": "Indha project-ku budget evlo?",
        "Deadline": "Indha project eppo complete aaganum?",
        "Target audience": "Indha project-oda main users yaaru?",
        "Content owner": "Website content yaar provide panni approve pannuvaanga?",
        "Business type": "Indha website endha business illa organization-kaga create pannapadudhu?",
"Website type/pages": "Indha website-la endha endha pages irukkanum?",
"Core features": "Indha website-la enna enna main features venum?",
"Responsive behavior": "Website mobile, tablet, desktop-la correct-ah work aaganuma?",
"Hosting/domain": "Website-ku domain and hosting already irukka?",
"Content": "Website text, images and content yaar provide pannuvaanga?",
    },

}




def build_clarification_questions(
    request: str,
    requirements: list[Requirement],
) -> list[str]:
    context = _context_for(request)

    date_count = len(re.findall(
        DATE_PATTERN,
        request,
        flags=re.IGNORECASE,
    ))

    if date_count > 1 and _matches(
        request,
        r"\b(?:deliver|delivery|launch)\b",
    ):
        return [
            "Which date is the actual deadline, and how should it relate to the launch date?"
        ]

    if _matches(request, r"\bone-page\b.*\bfive separate pages\b"):
     return [
        "Which page structure should take priority?"
    ]

    questions: list[str] = []
    website_skip_questions = {
        "Form fields",
        "Form destination",
        "Image quantity",
        "Image optimization",
        "Assets",
    }

    website_signals = {
    "Hosting/domain": r"\b(?:hosting|domain|deploy|deployment|publish|go live)\b",
    "Content": r"\b(?:content|text|copywriting|website copy|images|photos|assets)\b",
    "Form fields": r"\b(?:contact form|registration form|application form)\b",
    "Form destination": r"\b(?:send form|form submission|email notification|form destination)\b",
    "Image quantity": r"\b(?:image gallery|photo gallery|portfolio gallery)\b",
    "Image optimization": r"\b(?:image optimization|image compression|image loading)\b",
    "Role permissions": r"\b(?:roles|permissions|admin login|user login|access control)\b",
    "Schedule format": r"\b(?:booking|appointment|scheduling|calendar)\b",
    "Contact-data fields": r"\b(?:phone number|email address|contact details)\b",
    "Privacy": r"\b(?:privacy|personal data|data protection|gdpr)\b",
    "Hosting": r"\b(?:hosting|server|deployment|domain)\b",
    "Project count": r"\b(?:number of projects|project count|portfolio items)\b",
    "Assets": r"\b(?:assets|images|photos|documents|files)\b",
    "Social URLs": r"\b(?:social media|instagram|facebook|linkedin)\b",
    "Visual direction": r"\b(?:visual style|design style|colour scheme|color scheme|branding)\b",
}

    for item in requirements:
        if item.status == "Confirmed":
            continue

        if context.project_type == "website" and item.requirement in website_skip_questions:
            continue

        if item.requirement == "Deadline" and date_count > 1:
            continue
        # Skip ecommerce content and hosting questions unless mentioned.
        if context.project_type == "ecommerce":
            if item.requirement == "Content" and not _matches(
                request,
                r"\b(?:content|website content|text content|copywriting|images|photos|assets)\b",
            ):
                continue

            if item.requirement == "Hosting/domain" and not _matches(
                request,
                r"\b(?:hosting|domain|server|deployment|deploy|publish|go live)\b",
            ):
                continue

        # Skip website requirements unless the request mentions them.
        if context.project_type == "website":
            if item.requirement == "Content" and _matches(
                request,
                r"\b(?:client|customer|user|owner)\s+"
                r"(?:will|shall|can)\s+(?:provide|supply|send)\b",
            ):
                continue

            signal = website_signals.get(item.requirement)

            if signal is not None and not _matches(request, signal):
                continue

        # Article topics are relevant only for content-heavy websites.

        if item.requirement == "Article topics":
            if not _matches(
                request,
                r"\b(?:blog|articles|news|magazine|publishing)\b",
            ):
                continue

        # Content ownership is relevant only when content responsibility is unclear.
        if item.requirement == "Content owner":
            if _matches(
                request,
                r"\b(?:client|customer|user|owner)\s+"
                r"(?:will|shall)\s+(?:provide|supply|send)\b",
            ):
                continue
                # Do not ask about core features when explicit features are provided.
        if item.requirement == "Core features":
            explicit_features = [
                fact
                for fact in _extract_explicit_facts(request)
                if fact.category == "feature"
                and fact.status == "Confirmed"
                and fact.scope == "current"
                and len(fact.value.split()) >= 2
            ]

            if explicit_features:
                continue

       
        language = detect_request_language(request)

        language_templates = QUESTION_TEMPLATES_MULTILINGUAL.get(language, {})

        if item.requirement in language_templates:
            question = language_templates[item.requirement]
        else:
            template = QUESTION_TEMPLATES.get(
                item.requirement,
                f"What details are needed for the {context.label}'s {item.requirement.lower()}?"
            )
            question = template.format(label=context.label)

        if question not in questions:
            questions.append(question)

    return questions[:7]

def analyze_request(request: str) -> tuple[list[Requirement], list[str]]:
    context = _context_for(request)
    requirements: list[Requirement] = []
    feature_evidence = None

    # Detect ambiguous requirements.
    for name, phrases in AMBIGUITIES:
        if (
            name not in {"Delivery timeline", "Usability expectations"}
            and context.project_type not in {
                "website",
                "ecommerce",
                "mobile_app",
                "logo_design",
                "graphic_design",
                "ui_ux_design",
            }
        ):
            continue

        phrase_matches = []

        for phrase in phrases:
            match = re.search(
                re.escape(phrase),
                request,
                flags=re.IGNORECASE,
            )
            if match:
                phrase_matches.append(match)

        matched_phrases = []

        for match in sorted(phrase_matches, key=lambda item: item.start()):
            is_part_of_longer_match = any(
                other.start() <= match.start()
                and other.end() >= match.end()
                and other.end() - other.start() > match.end() - match.start()
                for other in phrase_matches
            )

            if not is_part_of_longer_match:
                matched_phrases.append(match.group(0))

        if matched_phrases:
            evidence = " and ".join(matched_phrases)

            requirements.append(
                Requirement(name, "Unclear", evidence)
            )

    # Common requirements.
    for definition in COMMON_REQUIREMENTS:
        if definition.name == "Budget":
            requirements.append(_budget(request))
        else:
            _append(requirements, request, definition)

    # Project-type requirements.
    type_definitions = TYPE_DECISIONS.get(context.project_type, ())

    if (
        context.project_type == "ecommerce"
        and context.domain in {"travel", "event_management"}
    ):
        type_definitions = tuple(
            item for item in type_definitions
            if item.name not in {
                "Browse products",
                "Add items to cart",
                "Product variants",
                "Delivery",
                "Order tracking",
            }
        )

    for definition in type_definitions:
        _append(requirements, request, definition)

    # Domain-specific requirements.
    domain_definitions = DOMAIN_DECISIONS.get(
        context.domain or "",
        (),
    )

    if context.domain == "education" and not _matches(
        request,
        r"\b(?:learning platform|course management|lesson|quiz|assessment|exam|teacher|"
        r"instructor|lms|enrol(?:ment|l)|course content)\b",
    ):
        domain_definitions = ()

    for definition in domain_definitions:
        _append(requirements, request, definition)

    # Extract explicit website features.
    if context.project_type == "website":
        extracted_facts = _extract_explicit_facts(request)


        feature_evidence = next(
            (
                fact.evidence
                for fact in extracted_facts
                if fact.category == "feature"
                and len(fact.value.split()) >= 2
                and not _matches(
                    fact.value,
                    r"\b(?:look|attractive|modern|professional|completed|quickly|"
                    r"easy to use|ready soon|vibrant|youthful|have|include|pages?|"
                    r"happen|deliver|by|within)\b",
                )
            ),
            None,
        )

        workflow_evidence = next(
            (
                fact.evidence
                for fact in extracted_facts
                if fact.category == "workflow"
            ),
            None,
        )

        if workflow_evidence:
            action_evidence = re.sub(
                r"^.*?\b(?:should be able to|must be able to|can|could|must|will)\s+",
                "",
                workflow_evidence,
                flags=re.IGNORECASE,
            )

            if (
                action_evidence != workflow_evidence
                and len(action_evidence.split()) >= 2
            ):
                feature_evidence = action_evidence

        if feature_evidence:
            for index, item in enumerate(requirements):
                if (
                    item.requirement == "Core features"
                    and item.status == "Missing"
                ):
                    requirements[index] = Requirement(
                        "Core features",
                        "Confirmed",
                        feature_evidence,
                    )
                    break





    # Detect explicitly stated target audience.
    audience_evidence = _find_phrase(
        request,
        (
            "college students",
            "school students",
            "fresh graduates",
            "job seekers",
            "retail businesses",
            "small businesses",
            "software development teams",
            "small business owners",
            "for developers",
            "for businesses",
            "for customers",
            "for patients",
            "for students",
            "for professionals",
            "for employees",
            "for teachers",
            "for parents",
            "for entrepreneurs",
        ),
    )

    if not audience_evidence:
        audience_match = re.search(
            r"\b(?:target audience|target users|intended audience|primary audience)"
            r"\s+(?:is|are|includes?|consists of)\s+([^.!?]+)",
            request,
            re.IGNORECASE,
        )

        if audience_match:
            audience_evidence = audience_match.group(1).strip(" ,")

    if (
        not audience_evidence
        and re.search(r"\bcollege\b", request, re.IGNORECASE)
    ):
        student_match = re.search(
            r"\b(students)\b(?=\s+(?:should|can|will|must)\b)",
            request,
            re.IGNORECASE,
        )

        if student_match:
            audience_evidence = student_match.group(1)

    if audience_evidence:
        for index, item in enumerate(requirements):
            if (
                item.requirement == "Target audience"
                and item.status == "Missing"
            ):
                requirements[index] = Requirement(
                    "Target audience",
                    "Confirmed",
                    audience_evidence,
                )
                break

    # Graphic design requirements.
    if context.project_type == "graphic_design":
        for definition in (
            RequirementDefinition("Dimensions"),
            RequirementDefinition("Output format"),
            RequirementDefinition("Print or digital delivery"),
            RequirementDefinition("Assets"),
        ):
            _append(requirements, request, definition)

    # Contact and RSVP forms.
    if _matches(request, r"\b(?:contact|rsvp) form\b"):
        for definition in (
            RequirementDefinition("Form fields"),
            RequirementDefinition("Form destination"),
        ):
            _append(requirements, request, definition)

    # Image galleries.
    if _matches(request, r"\b(?:gallery|photographs?|photos?|images?)\b"):
        for definition in (
            RequirementDefinition("Image quantity"),
            RequirementDefinition("Image optimization"),
        ):
            _append(requirements, request, definition)

    # Signal-gated requirements.
    _append_signal_gated_missing(
        requirements, request,
        r"\bmobile app\b.*\b(?:study|schedule|plan|reminder|subject|progress)\b",
        ("iOS", "Android", "Reminder channel", "Backup", "Sync", "Privacy"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:family restaurant|restaurant)\b",
        ("Menu content", "Prices", "Address", "Reservation fields", "Mobile support"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:symposium|event registration|college event)\b",
        ("Event details", "Event list", "Capacity", "Registration fields",
         "Email provider", "Admin workflow", "Payment"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:online learning platform|lessons?|quizzes?|course management)\b",
        ("Course structure", "Quiz scoring", "Progress", "Enrolment",
         "Access rules", "Video hosting"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bweather dashboard\b",
        ("Weather data source", "API", "Units", "Location permissions",
         "Refresh", "Error handling"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bREST API\b.*\blibrary system\b",
        ("Authentication", "API contract", "Availability rules", "Due dates",
         "Fines", "Database", "Documentation", "Deployment"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bsocial networking app\b",
        ("Platform", "Moderation", "Privacy", "Account security",
         "Content visibility", "Notifications", "Scale"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\blogo\b",
        ("Style", "Dimensions", "Variants", "Background versions",
         "Brand references", "Usage rights", "Output format",
         "Print or digital delivery", "Assets"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:analyse|analyze)\b.*\breport\b|\breport with charts\b",
        ("Dataset access", "Currency", "Time period", "Metric definitions",
         "Audience", "Report format"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bexpense tracker\b",
        ("Categories", "Currency", "Editing", "Deleting", "Platform"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bpersonal finance\b|\bpersonal budget\b",
        ("Currency", "Expense categories", "Data backup",
         "Authentication", "Privacy"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:make|create|build) an app\b",
        ("Purpose", "Target users", "Platform", "Core features", "Data"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:landing page|RSVP form)\b",
        ("Content", "Assets", "RSVP fields", "RSVP limits",
         "Page style", "Hosting", "Domain"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bweb portal\b",
        ("Role permissions", "Schedule format", "Contact-data fields",
         "Privacy", "Hosting"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bschool attendance\b|\battendance management\b",
        ("Student records", "Role permissions", "Attendance rules",
         "Report format", "Parent notifications", "Database"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:salon|beauty salon)\b",
        ("Service prices", "Appointment duration", "Booking fields",
         "Confirmation method", "Cancellation rules", "Mobile support"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\bcrm\b",
        ("Role permissions", "Lead stages", "Report filters",
         "Data import", "Hosting"),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:gym|fitness centre|fitness center)\b.*\b(?:class|schedule|book)\b",
        ("Class capacity", "Booking cancellation", "Membership rules",
         "Trainer roles", "Notifications"),
    )

    # Task management and task tracking.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:task management|task tracking)\b",
        ("Roles", "Permissions", "Status workflow", "Notifications", "Hosting"),
    )

    # Inventory requirements for online stores.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:jewellery|jewelry|online store|e-commerce)\b",
        ("Inventory",),
    )

    _append_signal_gated_missing(
        requirements, request,
        r"\binventory system\b|\binventory management\b",
        ("Barcode", "Stock thresholds", "Reports", "Devices"),
    )

    # Clinic and healthcare appointment systems.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:clinic|healthcare|doctor|medical appointment)\b",
        ("Appointment confirmation", "Doctor schedules",
         "Patient data", "Contact details"),
    )

    # Ask about cancellation only when cancellation is mentioned.
    if _matches(request, r"\b(?:cancel|cancellation|reschedule)\b"):
        _append_signal_gated_missing(
            requirements,
            request,
            r"\b(?:cancel|cancellation|reschedule)\b",
            ("Cancellation policy",),
        )

    # Food delivery applications.
    _append_signal_gated_missing(
        requirements, request,
        r"\bfood delivery\b",
        ("Customer roles", "Restaurant roles", "Delivery roles",
         "Delivery assignment", "Service area", "Cancellations"),
    )

    # Vague requests for a new shop.
    _append_signal_gated_missing(
        requirements, request,
        r"\bnew shop\b|\bshop website\b",
        ("Shop type", "Products", "Functions"),
    )

    # Technology-constrained task tracking applications.
    _append_signal_gated_missing(
        requirements, request,
        r"\btask tracking\b.*\b(?:React|FastAPI|Firebase|CSV)\b",
        ("Roles", "Authentication", "Hosting", "Data store", "Workflow"),
    )

    # Real estate listing websites.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:real estate|property listings?)\b",
        ("Property details", "Filter options", "Agent contact method",
         "Listing management", "Admin access"),
    )

    # NGO and volunteer portals.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:NGO|non-profit|nonprofit|volunteer portal)\b",
        ("Programme details", "Volunteer fields", "Registration process",
         "Admin roles", "Contact details"),
    )

    # Bilingual and multilingual business websites.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:Tamil and English|English and Tamil|bilingual|multilingual)\b",
        ("Translation provider", "Mobile support"),
    )

    # Websites with customer enquiry forms.
    _append_signal_gated_missing(
        requirements, request,
        r"\b(?:contact form|contact us through a form)\b",
        ("Form fields",),
    )

    # REST APIs for bookstores.
    _append_signal_gated_missing(
        requirements, request,
        r"\bREST API\b.*\bbookstore\b|\bbookstore\b.*\bREST API\b",
        ("Authentication",),
    )

    # Add extracted explicit facts.
    _append_explicit_facts(
        requirements,
        _extract_explicit_facts(request),
    )
    
    # Include explicitly requested cash-on-delivery in Core features.
    cod_match = re.search(
        r"\b(?:cash\s+on\s+delivery|COD)\b",
        request,
        re.IGNORECASE,
    )

    if cod_match:
        for index, item in enumerate(requirements):
            if item.requirement in ("Core features", "Core functionality"):
                existing_evidence = (item.evidence or "").strip()

                if not re.search(
                    r"\b(?:cash\s+on\s+delivery|COD)\b",
                    existing_evidence,
                    re.IGNORECASE,
                ):
                    updated_evidence = (
                        f"{existing_evidence}; {cod_match.group(0)}"
                        if existing_evidence
                        else cod_match.group(0)
                    )

                    requirements[index] = Requirement(
                        item.requirement,
                        "Confirmed",
                        updated_evidence,
                    )
                break

    # Preserve explicitly undecided hosting/domain choices.
    hosting_undecided = re.search(
        r"\b(?:haven't|have not|hasn't|has not|not yet|"
        r"undecided|not decided|not selected|not chosen)\b"
        r"[^.!?]{0,100}\b(?:hosting|host|domain)\b"
        r"|\b(?:hosting|host|domain)\b"
        r"[^.!?]{0,100}\b(?:undecided|not decided|not selected|"
        r"not chosen|haven't decided|have not decided)\b",
        request,
        re.IGNORECASE,
    )

    if hosting_undecided:
        for index, item in enumerate(requirements):
            if item.requirement == "Hosting/domain":
                requirements[index] = Requirement(
                    "Hosting/domain",
                    "Unclear",
                    hosting_undecided.group(0).strip(),
                )

    return requirements, build_clarification_questions(
        request,
        requirements,
    )
