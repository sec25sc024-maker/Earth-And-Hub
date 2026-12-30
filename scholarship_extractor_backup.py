import re


def extract_scholarship_data(title, content, source_url):

    # 1. Extract scholarship amount
    amount_match = re.search(
        r"(?:₹|Rs\.?\s*)[\d,]+(?:\s*(?:to|-)\s*(?:₹|Rs\.?\s*)?[\d,]+)?",
        content,
        re.IGNORECASE
    )

    scholarship_amount = amount_match.group(0) if amount_match else None

    # 2. Extract eligibility
    eligibility_keywords = [
        "eligible",
        "eligibility",
        "students must",
        "students should",
        "applicants must",
        "applicants should",
        "who can apply"
    ]

    sentences = re.split(r'[.!?\n]+', content)
    eligibility_sentences = []

    for sentence in sentences:
        sentence = sentence.strip()

        if any(keyword in sentence.lower() for keyword in eligibility_keywords):
            eligibility_sentences.append(sentence)

    eligibility = (
        " ".join(eligibility_sentences)
        if eligibility_sentences else None
    )

    # 3. Extract family income limit
    income_patterns = [
        r"(?:annual\s+)?(?:family|parental|parents?|household)\s+income.{0,80}?(?:₹|Rs\.?\s*)[\d,]+",
        r"(?:income|earnings).{0,80}?(?:₹|Rs\.?\s*)[\d,]+",
        r"(?:₹|Rs\.?\s*)[\d,]+.{0,80}?(?:annual\s+)?(?:family|parental|household)?\s*income"
    ]

    income_limit = None

    for pattern in income_patterns:
        income_match = re.search(pattern, content, re.IGNORECASE)

        if income_match:
            income_limit = income_match.group(0).strip()
            break

    # 4. Extract minimum marks
    marks_patterns = [
        r"(?:minimum|at least|above|more than)\s+\d+(?:\.\d+)?\s*%",
        r"\d+(?:\.\d+)?\s*%\s*(?:or more|minimum|marks)",
        r"(?:minimum|at least)\s+\d+(?:\.\d+)?\s*CGPA"
    ]

    minimum_marks = None

    for pattern in marks_patterns:
        marks_match = re.search(pattern, content, re.IGNORECASE)

        if marks_match:
            minimum_marks = marks_match.group(0).strip()
            break

    # 5. Extract application deadline
    deadline_patterns = [
        r"(?:last date|deadline|applications close|closing date|due date)"
        r".{0,40}?\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",

        r"(?:last date|deadline|applications close|closing date|due date)"
        r".{0,40}?\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",

        r"(?:last date|deadline|applications close|closing date|due date)"
        r".{0,40}?\b\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\w*\s+\d{4}\b"
    ]

    application_deadline = None

    for pattern in deadline_patterns:
        deadline_match = re.search(pattern, content, re.IGNORECASE)

        if deadline_match:
            application_deadline = deadline_match.group(0).strip()
            break

    # 6. Extract provider
    provider_names = [
        "Government of India",
        "Government of Tamil Nadu",
        "Ministry of Education",
        "Ministry of Social Justice and Empowerment",
        "Ministry of Minority Affairs",
        "Department of Adi Dravidar and Tribal Welfare",
        "University Grants Commission",
        "All India Council for Technical Education"
    ]

    provider = None

    for name in provider_names:
        if name.lower() in content.lower():
            provider = name
            break

    # 7. Store scholarship information
    scholarship_data = {
        "scholarship_name": title,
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


if __name__ == "__main__":

    sample_title = "Post Matric Scholarship"

    sample_content = """
    Post Matric Scholarship.
    Government of Tamil Nadu.
    Eligible students can receive financial assistance.
    Students must belong to the eligible category.
    Scholarship amount: Rs. 13,500 per year.
    Annual family income should not exceed Rs. 2,00,000.
    Students must have at least 60% marks in the previous examination.
    Last date to apply: 31 March 2027.
    """

    sample_url = "https://example.com/scholarship"

    result = extract_scholarship_data(
        sample_title,
        sample_content,
        sample_url
    )

    print("\nEXTRACTED SCHOLARSHIP DATA")
    print("--------------------------")

    for key, value in result.items():
        print(f"{key}: {value}")