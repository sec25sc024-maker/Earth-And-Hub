import re
from urllib.parse import urlparse


# ==========================================================
# 1. TEXT CLEANING
# ==========================================================

def clean_text(text):

    if not text:
        return ""

    text = str(text)

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    text = text.replace("\xa0", " ")
    text = text.replace("\u200b", "")

    lines = []

    for line in text.split("\n"):

        line = re.sub(r"[ \t]+", " ", line)
        line = line.strip()

        if line:
            lines.append(line)

    return "\n".join(lines)


def normalize_for_matching(text):

    return re.sub(r"\s+", " ", text).strip()


# ==========================================================
# 2. SECTION DETECTION
# ==========================================================

SECTION_HEADINGS = [

    "eligibility",
    "eligibility criteria",
    "eligibility conditions",
    "who can apply",
    "conditions for eligibility",

    "required documents",
    "documents required",
    "list of documents",
    "supporting documents",

    "how to apply",
    "application process",
    "application procedure",
    "procedure for application",
    "mode of application",

    "selection process",
    "selection criteria",

    "contact person",
    "contact details",
    "contact information",
    "helpline",

    "benefits",
    "scholarship benefits",
    "scheme benefits",
    "financial benefits",
    "financial assistance",
    "amount of scholarship",

    "about the scheme",
    "scheme details",
    "objective",
    "objectives",

    "important instructions",
    "terms and conditions",
    "last date",
    "important dates"
]


def is_heading(line, heading_names):

    cleaned = line.strip().lower()
    cleaned = cleaned.strip(" :-.\t")

    for heading in heading_names:

        heading = heading.lower().strip()

        if cleaned == heading:
            return True

        if cleaned.startswith(heading + ":"):
            return True

        if cleaned.startswith(heading + " -"):
            return True

    return False


def find_section(text, heading_names, stop_headings=None):

    if stop_headings is None:
        stop_headings = SECTION_HEADINGS

    lines = text.split("\n")

    collecting = False
    collected = []

    for line in lines:

        cleaned = line.strip()

        if not cleaned:
            continue

        lower = cleaned.lower().strip(" :.-")

        if not collecting:

            if is_heading(cleaned, heading_names):

                collecting = True

                for heading in heading_names:

                    heading_lower = heading.lower()

                    if lower.startswith(heading_lower):

                        remaining = cleaned[len(heading):]
                        remaining = remaining.strip(" :-.")

                        if remaining:
                            collected.append(remaining)

                        break

                continue

        else:

            if is_heading(cleaned, stop_headings):
                break

            collected.append(cleaned)

    return "\n".join(collected).strip()


# ==========================================================
# 3. MONEY PATTERN
# ==========================================================

MONEY_PATTERN = (

    r"(?:₹|Rs\.?|INR)\s*"

    r"[\d,]+(?:\.\d+)?"

    r"(?:\s*(?:lakh|lakhs|lac|lacs|crore|crores))?"

)


def extract_money_matches(text):

    return list(
        re.finditer(
            MONEY_PATTERN,
            text,
            re.IGNORECASE
        )
    )


# ==========================================================
# 4. SCHOLARSHIP AMOUNT
# ==========================================================

def extract_scholarship_amount(content):

    if not content:
        return None

    lines = content.split("\n")

    benefit_keywords = [

        "scholarship amount",
        "amount of scholarship",
        "financial assistance",
        "annual stipend",
        "monthly stipend",
        "maintenance allowance",
        "tuition fee assistance",
        "stipend amount",
        "scholarship benefit",
        "educational assistance",
        "fellowship amount",
        "scholarship is",
        "amount payable",
        "scholarship support",
        "financial support",
        "financial benefit",
        "education assistance",
        "tuition assistance",
        "maintenance support"
    ]

    unwanted_keywords = [

        "family income",
        "parental income",
        "parents income",
        "parent's income",
        "parent / guardian",
        "parent/guardian",
        "household income",
        "annual income",
        "income ceiling",
        "income limit",
        "income criteria"
    ]

    results = []

    for line in lines:

        cleaned = line.strip()
        lower = cleaned.lower()

        if not cleaned:
            continue

        # Avoid extracting income conditions as benefits.
        if any(
            keyword in lower
            for keyword in unwanted_keywords
        ):
            continue

        # Require an explicit benefit description.
        if not any(
            keyword in lower
            for keyword in benefit_keywords
        ):
            continue

        if extract_money_matches(cleaned):

            results.append(cleaned)

    results = list(dict.fromkeys(results))

    if results:

        return " | ".join(results)[:2000]

    return None


# ==========================================================
# 5. ELIGIBILITY
# ==========================================================

def extract_eligibility(content):

    eligibility_headings = [

        "eligibility conditions",
        "eligibility criteria",
        "eligibility",
        "who can apply",
        "conditions for eligibility"
    ]

    section = find_section(
        content,
        eligibility_headings
    )

    if section:

        section = normalize_for_matching(section)

        if len(section) > 20:

            return section[:2000]

    # ------------------------------------------------------
    # FALLBACK: SEARCH ELIGIBILITY SENTENCES
    # ------------------------------------------------------

    sentences = re.split(
        r"(?<=[.!?])\s+|\n+",
        content
    )

    eligibility_keywords = [

        "eligible students",
        "students must",
        "students should",
        "applicants must",
        "applicants should",
        "candidates must",
        "candidate must",

        "belongs to",
        "belong to",
        "scheduled caste",
        "scheduled tribe",
        "other backward classes",
        "minority students",
        "adi dravidar",
        "tribal students",

        "studying in",
        "studying class",
        "studying at",
        "enrolled in",
        "admitted to",
        "recognized institution",
        "recognized university",
        "full-time student",

        "annual income",
        "family income",
        "parental income",
        "no income limit",
        "income ceiling",

        "minimum marks",
        "at least",
        "minimum percentage",

        "only students",
        "must be a",
        "should be a",
        "must have",
        "should have",

        # Research and PhD conditions
        "full-time phd scholar",
        "full time phd scholar",
        "registered as a phd scholar",
        "phd registration",
        "ph.d. registration",
        "ph.d scholar",
        "phd scholar",
        "research scholar",
        "registered for phd",
        "registered for ph.d",
        "full-time research",
        "full time research"
    ]

    unwanted_keywords = [

        "required documents",
        "documents required",
        "contact person",
        "contact details",
        "helpline",
        "how to apply",
        "application process",
        "privacy policy",
        "copyright",
        "login",
        "register",
        "download application",
        "click here"
    ]

    results = []

    for sentence in sentences:

        sentence = sentence.strip()
        lower = sentence.lower()

        if len(sentence) < 15:
            continue

        if any(
            word in lower
            for word in unwanted_keywords
        ):
            continue

        if any(
            word in lower
            for word in eligibility_keywords
        ):

            results.append(sentence)

    if results:

        unique_results = list(
            dict.fromkeys(results)
        )

        return normalize_for_matching(
            " ".join(unique_results)
        )[:2000]

    return None


# ==========================================================
# 6. FAMILY INCOME LIMIT
# ==========================================================

def extract_income_limit(content):

    if not content:
        return None

    lines = content.splitlines()

    results = []

    income_keywords = [

        "family income",
        "household income",
        "parental income",
        "parent / guardian",
        "parent/guardian",
        "parents income",
        "parent's income",
        "parent's annual income",
        "income ceiling",
        "income limit",
        "annual income"
    ]

    # Lines that indicate a scholarship benefit,
    # rather than an income condition.

    benefit_keywords = [

        "scholarship support",
        "scholarship amount",
        "financial assistance",
        "financial support",
        "stipend",
        "maintenance allowance",
        "tuition fee assistance",
        "educational assistance"
    ]

    continuation_starters = (

        "and ",
        "or ",
        "up to ",
        "above ",
        "below ",
        "less than ",
        "more than ",
        "not exceeding ",
        "but "
    )

    for index, line in enumerate(lines):

        cleaned = line.strip()

        if not cleaned:
            continue

        lower = cleaned.lower()

        # Find a line that introduces an income condition.
        if not any(
            keyword in lower
            for keyword in income_keywords
        ):
            continue

        clause = cleaned

        # Include following lines only when they continue
        # the same income condition.

        for next_index in range(
            index + 1,
            min(index + 3, len(lines))
        ):

            next_line = lines[next_index].strip()

            if not next_line:
                continue

            next_lower = next_line.lower()

            # Stop before scholarship benefit descriptions.
            if any(
                keyword in next_lower
                for keyword in benefit_keywords
            ):
                break

            # Stop if another income condition begins.
            if any(
                keyword in next_lower
                for keyword in income_keywords
            ):
                break

            # Include only likely continuation lines.
            if next_lower.startswith(continuation_starters):

                clause += " " + next_line

            else:

                break

        # Keep only the income description and its
        # monetary conditions, not unrelated text.

        money_matches = extract_money_matches(clause)

        if money_matches:

            last_match = money_matches[-1]

            clause = clause[:last_match.end()]

            results.append(clause.strip())

    # Remove duplicate conditions while preserving order.

    unique_results = []
    seen = set()

    for result in results:

        normalized = normalize_for_matching(
            result
        ).lower()

        if normalized not in seen:

            seen.add(normalized)
            unique_results.append(result)

    if unique_results:

        return " | ".join(unique_results)[:2000]

    return None


# ==========================================================
# 7. MINIMUM MARKS
# ==========================================================

def extract_minimum_marks(content):

    patterns = [

        r"(?:minimum|at least|not less than)"
        r"\s+(\d+(?:\.\d+)?)\s*(?:%|percent)",

        r"(\d+(?:\.\d+)?)\s*(?:%|percent)"
        r"\s*(?:or more|minimum|marks)",

        r"(?:minimum|at least|not less than)"
        r"\s+(\d+(?:\.\d+)?)\s*CGPA",

        r"(\d+(?:\.\d+)?)\s*CGPA"
        r"\s*(?:or above|or more|minimum)"
    ]

    results = []

    for pattern in patterns:

        matches = re.finditer(
            pattern,
            content,
            re.IGNORECASE
        )

        for match in matches:

            value = match.group(1).strip()

            if "cgpa" in pattern.lower():

                value += " CGPA"

            else:

                value += "%"

            results.append(value)

    results = list(dict.fromkeys(results))

    if results:

        return " | ".join(results)

    return None


# ==========================================================
# 8. APPLICATION DEADLINE
# ==========================================================

def extract_application_deadline(content):

    deadline_keywords = (

        r"(?:last date|deadline|applications close|"
        r"closing date|due date|last date to apply|"
        r"application closes|apply before)"
    )

    date_patterns = [

        # DD/MM/YYYY or DD-MM-YYYY
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",

        # 31 March 2027
        r"\b\d{1,2}\s+"
        r"(?:January|February|March|April|May|June|"
        r"July|August|September|October|November|December)"
        r"\s+\d{4}\b",

        # 31st March 2027
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|"
        r"Sept|Oct|Nov|Dec)\w*\s+\d{4}\b",

        # March 31, 2027
        r"\b(?:January|February|March|April|May|June|"
        r"July|August|September|October|November|December)"
        r"\s+\d{1,2},?\s+\d{4}\b"
    ]

    for date_pattern in date_patterns:

        pattern = (
            deadline_keywords
            + r"[^.\n]{0,100}?"
            + date_pattern
        )

        match = re.search(
            pattern,
            content,
            re.IGNORECASE
        )

        if match:

            return match.group(0).strip()

    return None


# ==========================================================
# 9. PROVIDER IDENTIFICATION
# ==========================================================

def extract_provider(title, content, source_url):

    hostname = urlparse(
        source_url
    ).hostname or ""

    hostname = hostname.lower()

    if hostname == "tnadw.tn.gov.in":

        return "Government of Tamil Nadu"

    combined_text = (
        title + " " + content
    ).lower()

    provider_names = [

        "Ministry of Social Justice and Empowerment",

        "Ministry of Minority Affairs",

        "Ministry of Education",

        "Government of Tamil Nadu",

        "Government of India",

        "Government Scholarship Department",

        "University Grants Commission",

        "All India Council for Technical Education",

        "Department of Adi Dravidar and Tribal Welfare",

        "Ministry of Tribal Affairs",

        "Ministry of Labour and Employment",

        "Department of Higher Education",

        "National Council of Educational Research and Training"
    ]

    for name in provider_names:

        if name.lower() in combined_text:

            return name

    return None


# ==========================================================
# 10. MAIN EXTRACTION FUNCTION
# ==========================================================

def extract_scholarship_data(title, content, source_url):

    title = normalize_for_matching(
        clean_text(title)
    )

    content = clean_text(content)

    matching_content = normalize_for_matching(
        content
    )

    scholarship_amount = extract_scholarship_amount(
        content
    )

    eligibility = extract_eligibility(
        content
    )

    income_limit = extract_income_limit(
        content
    )

    minimum_marks = extract_minimum_marks(
        matching_content
    )

    application_deadline = extract_application_deadline(
        matching_content
    )

    provider = extract_provider(
        title,
        matching_content,
        source_url
    )

    scholarship_data = {

        "scholarship_name": title or None,

        "provider": provider,

        "scholarship_amount": scholarship_amount,

        "eligibility": eligibility,

        "income_limit": income_limit,

        "minimum_marks": minimum_marks,

        "application_deadline": application_deadline,

        "official_url": source_url,

        "verification_status": "Pending",

        "raw_data": content
    }

    return scholarship_data


# ==========================================================
# 11. TEST THE EXTRACTOR
# ==========================================================

if __name__ == "__main__":

    test_cases = [

        {
            "title": "Post Matric Scholarship",

            "content": """
            Post Matric Scholarship.
            Government of Tamil Nadu.

            Eligibility Conditions:

            Studying recognized courses beyond Class 10th
            in recognized institutions.

            Parent / Guardian's annual income ceiling
            up to Rs.2.50 lakh.

            Adi Dravidar students only.

            Required Documents:
            Community Certificate.
            Income Certificate.

            Scholarship amount: Rs.13,500 per year.

            Students must have at least 60% marks
            in the previous examination.

            Last date to apply: 31 March 2027.
            """,

            "url": "https://tnadw.tn.gov.in/scholarships/postmatric"
        },

        {
            "title": "Multiple Income Slab Scholarship TEST",

            "content": """
            Overseas Higher Education Scholarship.
            Government Scholarship Department.

            Eligibility Conditions:

            Students must have completed an undergraduate degree.

            Students must have admission to a recognized foreign university.

            Family annual income up to Rs.8 lakh:
            Scholarship support up to Rs.36 lakh.

            Family annual income above Rs.8 lakh
            and up to Rs.12 lakh:
            Scholarship support up to Rs.24 lakh.

            Students must have at least 70% marks
            in their previous examination.

            Application deadline: 30 June 2027.
            """,

            "url": "https://example.com/test-scholarship"
        }
    ]

    for index, test in enumerate(test_cases, start=1):

        result = extract_scholarship_data(
            test["title"],
            test["content"],
            test["url"]
        )

        print("\n" + "=" * 65)
        print(f"EARTH AND HUB - EXTRACTION TEST {index}")
        print("=" * 65)

        for key, value in result.items():

            if key != "raw_data":

                print(f"\n{key}: {value}")

        print("\n" + "=" * 65)