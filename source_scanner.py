import sqlite3
import re
import json
import requests

from bs4 import BeautifulSoup
from pathlib import Path
from collections import deque
from urllib.parse import (
    urljoin,
    urlparse,
    urldefrag,
    urlunparse
)
from urllib.robotparser import RobotFileParser

from scholarship_extractor import extract_scholarship_data


# ==================================================
# 1. PROJECT SETTINGS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent

DB_PATH = PROJECT_ROOT / "database" / "scholarships.db"

HEADERS = {
    "User-Agent": "EarthAndHubScholarshipResearch/1.0"
}

MAX_PAGES = 40
REQUEST_TIMEOUT = 20
MAX_RETRIES = 1
MAX_REDIRECTS = 5

ROBOTS_CACHE = {}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ==================================================
# 2. APPROVED SOURCE HOSTNAMES
# ==================================================

NSP_HOST = "scholarships.gov.in"
TNADW_HOST = "tnadw.tn.gov.in"
MINISTRY_HOST = "education.gov.in"

APPROVED_HOSTS = {
    NSP_HOST,
    TNADW_HOST,
    MINISTRY_HOST
}


# ==================================================
# 3. BLOCKED URL PATHS
# ==================================================

BLOCKED_PATH_SEGMENTS = {
    "login",
    "login-page",
    "register",
    "helpdesk",
    "students",
    "institute",
    "officers",
    "applicationform",
    "scholarshipeligibility",
    "contact",
    "privacy",
    "terms",
    "usermanual",
    "copyright-policy",
    "privacy-policy",
    "terms-conditions",
    "disclaimer",
    "nodalofficerlist",
    "nodelofficedetails",
    "districtnodelofficedetails",
    "onlininstitutesearchindex",
    "onlineinstitutesearchindex"
}


# ==================================================
# 4. RELEVANT KEYWORDS
# ==================================================

KEYWORDS = [
    "scholarship",
    "post matric",
    "post-matric",
    "prematric",
    "pre matric",
    "pre-matric",
    "fellowship",
    "financial assistance",
    "student welfare",
    "higher education",
    "overseas",
    "phd",
    "girl child",
    "guideline",
    "guidelines",
    "merit",
    "stipend",
    "education grant",
    "tuition fee",
    "educational assistance"
]


# ==================================================
# 5. DOCUMENT CLASSIFICATION KEYWORDS
# ==================================================

GUIDELINE_MARKERS = [
    "guideline",
    "guidelines",
    "guidlines",
    "guidllines",
    "guidline"
]

PORTAL_DOCUMENT_MARKERS = [
    "usermanual",
    "onboarding",
    "nspfaqsorapplicationusermanul",
    "otrfaq",
    "nspsop",
    "nspinstitutefaq",
    "fellowshipinstituteonboarding"
]


# ==================================================
# 6. DATABASE CONNECTION
# ==================================================

def get_approved_sources():

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    connection = sqlite3.connect(DB_PATH)

    try:

        cursor = connection.execute("""
            SELECT id, source_name, base_url
            FROM approved_sources
            WHERE is_active = 1
        """)

        return cursor.fetchall()

    finally:
        connection.close()


# ==================================================
# 7. URL NORMALIZATION
# ==================================================

def normalize_url(url):

    if not url:
        return ""

    url = url.strip()

    url, _ = urldefrag(url)

    parsed = urlparse(url)

    if parsed.scheme.lower() not in ("http", "https"):
        return ""

    if not parsed.hostname:
        return ""

    if parsed.username or parsed.password:
        return ""

    clean_path = re.sub(
        r";jsessionid=[^/?#]*",
        "",
        parsed.path,
        flags=re.IGNORECASE
    )

    normalized = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        path=clean_path
    )

    return urlunparse(normalized)


# ==================================================
# 8. HOSTNAME NORMALIZATION
# ==================================================

def normalize_hostname(hostname):

    hostname = (
        hostname or ""
    ).lower().strip()

    if hostname.startswith("www."):
        hostname = hostname[4:]

    return hostname


# ==================================================
# 9. URL VALIDATION
# ==================================================

def is_valid_url(url):

    if not url:
        return False

    try:

        parsed = urlparse(url)

        if parsed.scheme.lower() not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        if parsed.username or parsed.password:
            return False

        if parsed.port not in (None, 80, 443):
            return False

        if parsed.path.lower() in (
            "/null",
            "/undefined"
        ):
            return False

        return True

    except ValueError:
        return False


# ==================================================
# 10. APPROVED HOST CHECK
# ==================================================

def is_approved_host(url, expected_host=None):

    if not is_valid_url(url):
        return False

    hostname = normalize_hostname(
        urlparse(url).hostname
    )

    if expected_host:

        return hostname == normalize_hostname(
            expected_host
        )

    return hostname in APPROVED_HOSTS


# ==================================================
# 11. ROBOTS.TXT PERMISSION
# ==================================================

def check_robots_permission(url):

    parsed = urlparse(url)

    origin = (
        f"{parsed.scheme}://{parsed.netloc}"
    )

    if origin not in ROBOTS_CACHE:

        robots_url = origin + "/robots.txt"

        try:

            response = SESSION.get(
                robots_url,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False
            )

            if response.status_code in (404, 410):

                ROBOTS_CACHE[origin] = None

            elif response.status_code == 200:

                robots = RobotFileParser()

                robots.set_url(robots_url)

                robots.parse(
                    response.text.splitlines()
                )

                ROBOTS_CACHE[origin] = robots

            else:

                ROBOTS_CACHE[origin] = False

        except requests.RequestException:

            ROBOTS_CACHE[origin] = False

    rules = ROBOTS_CACHE[origin]

    if rules is None:
        return True

    if rules is False:
        return False

    return rules.can_fetch(
        HEADERS["User-Agent"],
        url
    )


# ==================================================
# 12. PDF DETECTION
# ==================================================

def is_pdf_url(url):

    if not url:
        return False

    parsed = urlparse(url)

    path = (
        parsed.path + parsed.params
    ).lower()

    return path.endswith(".pdf")


# ==================================================
# 13. PLACEHOLDER PDF DETECTION
# ==================================================

def is_placeholder_pdf(url):

    filename = Path(
        urlparse(url).path
    ).name.lower()

    placeholder_names = {
        "not_available.pdf",
        "notavailable.pdf",
        "not_found.pdf",
        "notfound.pdf",
        "not_available",
        "notfound"
    }

    return filename in placeholder_names


# ==================================================
# 14. PORTAL DOCUMENT DETECTION
# ==================================================

def is_portal_document(url):

    filename = Path(
        urlparse(url).path
    ).name.lower()

    compact_name = re.sub(
        r"[^a-z0-9]",
        "",
        filename
    )

    return any(
        marker in compact_name
        for marker in PORTAL_DOCUMENT_MARKERS
    )


# ==================================================
# 15. GUIDELINE DETECTION
# ==================================================

def is_guideline_document(filename):

    filename = filename.lower()

    compact_name = re.sub(
        r"[^a-z0-9]",
        "",
        filename
    )

    if any(
        marker in compact_name
        for marker in GUIDELINE_MARKERS
    ):
        return True

    if filename.endswith((
        "_g.pdf",
        "_gl.pdf"
    )):
        return True

    return False


# ==================================================
# 16. PDF CLASSIFICATION
# ==================================================

def classify_pdf(url):

    parsed = urlparse(url)

    path = parsed.path.lower()

    filename = Path(path).name.lower()

    hostname = normalize_hostname(
        parsed.hostname
    )

    if is_placeholder_pdf(url):
        return "Placeholder - Excluded"

    if is_portal_document(url):
        return "Portal Help Document"

    if (
        "faq" in filename
        or filename.endswith("_f.pdf")
    ):
        return "FAQ"

    if is_guideline_document(filename):
        return "Scholarship Guideline"

    if (
        hostname == NSP_HOST
        and "/schemeguidelines/" in path
    ):
        return "Scheme Document - Needs Review"

    if (
        hostname == NSP_HOST
        and "/faq/" in path
    ):
        return "FAQ"

    if hostname == TNADW_HOST:

        if "go-" in filename:
            return "Scholarship Guideline"

        return "Other Scholarship Document"

    return "Other PDF Document"


# ==================================================
# 17. PDF DISCOVERY FILTER
# ==================================================

def should_discover_pdf(url, link_text):

    if not is_valid_url(url):
        return False

    if not is_pdf_url(url):
        return False

    if is_placeholder_pdf(url):
        return False

    parsed = urlparse(url)

    path = parsed.path.lower()

    hostname = normalize_hostname(
        parsed.hostname
    )

    if hostname == NSP_HOST:

        return (
            "/schemeguidelines/" in path
            or "/faq/" in path
        )

    if hostname == TNADW_HOST:

        filename = Path(path).name

        return is_relevant(
            link_text + " " + filename
        )

    return False


# ==================================================
# 18. HTML URL FILTER
# ==================================================

def should_skip_url(url):

    if not is_valid_url(url):
        return True

    parsed = urlparse(url)

    path = parsed.path.lower()

    segments = {
        segment
        for segment in path.split("/")
        if segment
    }

    if segments.intersection(
        BLOCKED_PATH_SEGMENTS
    ):
        return True

    unwanted_extensions = (
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".svg",
        ".css",
        ".js",
        ".zip",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".mp4",
        ".mp3"
    )

    if path.endswith(unwanted_extensions):
        return True

    return False


# ==================================================
# 19. RELEVANCE CHECK
# ==================================================

def is_relevant(text):

    text = (text or "").lower()

    return any(
        keyword in text
        for keyword in KEYWORDS
    )


# ==================================================
# 20. TN ADW SCHOLARSHIP TERMS
# ==================================================

TNADW_SCHEME_TERMS = [
    "scholarship",
    "fellowship",
    "stipend",
    "educational-assistance",
    "education-assistance",
    "tuition-fee",
    "post-matric",
    "prematric",
    "pre-matric",
    "student-assistance",
    "educational-concession",
    "education-grant",
    "overseas-higher-education"
]


def is_tnadw_scheme_detail(url):

    parsed = urlparse(url)

    path = parsed.path.lower().rstrip("/")

    if not path.startswith("/schemes/"):
        return False

    return any(
        term in path
        for term in TNADW_SCHEME_TERMS
    )


# ==================================================
# 21. SOURCE-SPECIFIC LINK FILTER
# ==================================================

def is_useful_html_link(url, link_text, source_host):

    parsed = urlparse(url)

    path = parsed.path.lower().rstrip("/")

    link_text = (
        link_text or ""
    ).lower().strip()

    source_host = normalize_hostname(
        source_host
    )

    combined_text = (
        link_text + " " + path
    )

    # NATIONAL SCHOLARSHIP PORTAL

    if source_host == NSP_HOST:

        if path == "/all-scholarships":
            return True

        if "/schemeguidelines/" in path:
            return True

        if "/faq/" in path:
            return True

        if should_skip_url(url):
            return False

        return is_relevant(combined_text)

    # TAMIL NADU ADW

    if source_host == TNADW_HOST:

        if path == "/scholarships":
            return True

        if path.startswith("/scholarships/"):
            return True

        if path == "/schemes":
            return True

        if path.startswith("/schemes/"):
            return is_tnadw_scheme_detail(url)

        return False

    # MINISTRY OF EDUCATION

    if source_host == MINISTRY_HOST:

        if should_skip_url(url):
            return False

        return is_relevant(combined_text)

    return False


# ==================================================
# 22. LINK PRIORITY
# ==================================================

def get_link_priority(url):

    parsed = urlparse(url)

    path = parsed.path.lower().rstrip("/")

    hostname = normalize_hostname(
        parsed.hostname
    )

    if (
        hostname == NSP_HOST
        and path == "/all-scholarships"
    ):
        return 0

    if (
        hostname == TNADW_HOST
        and path == "/scholarships"
    ):
        return 0

    if (
        hostname == TNADW_HOST
        and path.startswith("/scholarships/")
    ):
        return 1

    if is_tnadw_scheme_detail(url):
        return 1

    if "scholarship" in path:
        return 2

    if (
        "guideline" in path
        or "scheme" in path
    ):
        return 3

    return 4


# ==================================================
# 23. FETCH WEBPAGE
# ==================================================

def scan_page(url, expected_host):

    if not is_approved_host(url, expected_host):

        print("Skipped: Unapproved hostname.")

        return None

    if not check_robots_permission(url):

        print(
            "Skipped: robots.txt does not permit "
            "or cannot confirm access."
        )

        return None

    current_url = normalize_url(url)

    response = None

    for redirect_number in range(MAX_REDIRECTS + 1):

        if not is_approved_host(
            current_url,
            expected_host
        ):

            print(
                "Skipped: Redirect points outside "
                "the approved hostname."
            )

            return None

        try:

            response = SESSION.get(
                current_url,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False
            )

        except requests.RequestException as error:

            print(
                "Page access failed:",
                error
            )

            return None

        # HANDLE REDIRECTS MANUALLY

        if response.status_code in (
            301,
            302,
            303,
            307,
            308
        ):

            location = response.headers.get(
                "Location"
            )

            if not location:

                print(
                    "Skipped: Redirect has no destination."
                )

                return None

            if redirect_number >= MAX_REDIRECTS:

                print(
                    "Skipped: Maximum redirects reached."
                )

                return None

            next_url = normalize_url(
                urljoin(current_url, location)
            )

            if not is_approved_host(
                next_url,
                expected_host
            ):

                print(
                    "Skipped: Redirect destination "
                    "is not approved."
                )

                return None

            if not check_robots_permission(next_url):

                print(
                    "Skipped: Redirect destination "
                    "is blocked by robots.txt."
                )

                return None

            current_url = next_url

            continue

        break

    if response is None:
        return None

    try:

        response.raise_for_status()

        final_url = normalize_url(
            response.url
        )

        if not is_approved_host(
            final_url,
            expected_host
        ):

            print(
                "Skipped: Final URL is not approved."
            )

            return None

        content_type = response.headers.get(
            "Content-Type",
            ""
        ).lower()

        if "text/html" not in content_type:

            print(
                "Skipped: Response is not HTML."
            )

            print(
                "HTTP status:",
                response.status_code
            )

            print(
                "Content-Type:",
                content_type or "Not provided"
            )

            return None

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        title = (
            soup.title.get_text(
                " ",
                strip=True
            )
            if soup.title
            else "No title found"
        )

        links = []

        pdf_links = []

        # EXTRACT ANCHOR LINKS

        for link in soup.find_all(
            "a",
            href=True
        ):

            link_text = link.get_text(
                " ",
                strip=True
            )

            raw_href = link.get(
                "href",
                ""
            ).strip()

            if not raw_href:
                continue

            if raw_href.lower().startswith((
                "javascript:",
                "mailto:",
                "tel:",
                "data:",
                "#"
            )):
                continue

            link_url = urljoin(
                final_url,
                raw_href
            )

            link_url = normalize_url(
                link_url
            )

            if not is_valid_url(link_url):
                continue

            link_host = normalize_hostname(
                urlparse(link_url).hostname
            )

            if link_host != expected_host:
                continue

            # PDF DISCOVERY

            if is_pdf_url(link_url):

                if should_discover_pdf(
                    link_url,
                    link_text
                ):

                    pdf_links.append({

                        "title": (
                            link_text
                            or Path(
                                urlparse(
                                    link_url
                                ).path
                            ).name
                        ),

                        "url": link_url,

                        "type": classify_pdf(
                            link_url
                        )

                    })

                continue

            # HTML LINK DISCOVERY

            if should_skip_url(link_url):
                continue

            if is_useful_html_link(
                link_url,
                link_text,
                expected_host
            ):
                links.append(link_url)

        unique_links = list(
            dict.fromkeys(links)
        )

        unique_pdfs = {}

        for pdf in pdf_links:

            unique_pdfs[pdf["url"]] = pdf

        # EXTRACT VISIBLE PAGE CONTENT

        for element in soup([
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "noscript"
        ]):
            element.decompose()

        content = soup.get_text(
            separator=" ",
            strip=True
        )

        return {

            "title": title,

            "content": content,

            "links": unique_links,

            "pdf_links": list(
                unique_pdfs.values()
            ),

            "final_url": final_url,

            "http_status": response.status_code,

            "content_type": content_type

        }

    except requests.RequestException as error:

        print(
            "Page processing failed:",
            error
        )

        return None

    except Exception as error:

        print(
            "Unexpected page-processing error:",
            error
        )

        return None


# ==================================================
# 24. SCHOLARSHIP DETAIL PAGE DETECTION
# ==================================================

def is_scholarship_detail_page(url):

    parsed = urlparse(url)

    hostname = normalize_hostname(
        parsed.hostname
    )

    path = parsed.path.rstrip("/").lower()

    # TAMIL NADU ADW

    if hostname == TNADW_HOST:

        if path.startswith("/scholarships/"):
            return True

        if is_tnadw_scheme_detail(url):
            return True

    # NSP INDIVIDUAL DETAIL EXTRACTION
    # IS NOT IMPLEMENTED YET.

    return False


# ==================================================
# 25. DATABASE: SAVE DISCOVERED SCHOLARSHIPS
# ==================================================

def save_scholarship_to_database(
    scholarship,
    source_url
):

    if not isinstance(scholarship, dict):
        return "Skipped"

    name = scholarship.get(
        "scholarship_name"
    )

    if not isinstance(name, str):
        return "Skipped"

    name = name.strip()

    if len(name) < 4:
        return "Skipped"

    source_url = normalize_url(
        source_url
    )

    if not source_url:
        return "Skipped"

    if not is_approved_host(source_url):
        print(
            "Database save rejected: "
            "Unapproved source URL."
        )
        return "Skipped"

    if not DB_PATH.exists():

        print(
            "Database file does not exist."
        )

        return "Error"

    connection = sqlite3.connect(DB_PATH)

    try:

        # CHECK DUPLICATE SOURCE URL

        existing = connection.execute("""
            SELECT id
            FROM scholarships
            WHERE source_url = ?
               OR official_url = ?
        """, (
            source_url,
            source_url
        )).fetchone()

        if existing:
            return "Duplicate"

        # CHECK DUPLICATE SCHOLARSHIP NAME

        existing_name = connection.execute("""
            SELECT id
            FROM scholarships
            WHERE LOWER(TRIM(scholarship_name)) =
                  LOWER(TRIM(?))
        """, (
            name,
        )).fetchone()

        if existing_name:
            return "Possible Duplicate"

        raw_data = scholarship.get(
            "raw_data",
            ""
        )

        if not isinstance(raw_data, str):

            raw_data = json.dumps(
                raw_data,
                ensure_ascii=False
            )

        # IMPORTANT:
        # Income and marks remain NULL.
        # Extracted values must be reviewed
        # before being converted into numeric limits.

        connection.execute("""
            INSERT INTO scholarships (
                scholarship_name,
                provider,
                eligibility,
                income_limit,
                minimum_marks,
                scholarship_amount,
                application_deadline,
                official_url,
                source_url,
                verification_status,
                raw_data
            )
            VALUES (
                ?, ?, ?, NULL, NULL, ?, ?, ?, ?,
                'Pending', ?
            )
        """, (

            name,

            scholarship.get("provider"),

            scholarship.get("eligibility"),

            scholarship.get("scholarship_amount"),

            scholarship.get("application_deadline"),

            source_url,

            source_url,

            raw_data

        ))

        connection.commit()

        return "Inserted"

    except sqlite3.Error as error:

        connection.rollback()

        print(
            "Database insertion error:",
            error
        )

        return "Error"

    finally:

        connection.close()


# ==================================================
# 26. DISPLAY EXTRACTED SCHOLARSHIP DATA
# ==================================================

def display_extracted_data(
    title,
    content,
    url
):

    scholarship = extract_scholarship_data(
        title,
        content,
        url
    )

    print(
        "\nSCHOLARSHIP EXTRACTION RESULTS"
    )

    print("-" * 60)

    if not isinstance(scholarship, dict):

        print(
            "No structured scholarship information extracted."
        )

        return "Skipped"

    for key, value in scholarship.items():

        if key == "raw_data":
            continue

        print(
            f"{key}: {value}"
        )

    print("-" * 60)

    print(
        "Review status: Pending manual verification"
    )

    save_status = save_scholarship_to_database(
        scholarship,
        url
    )

    print(
        "\nDATABASE RESULT:",
        save_status
    )

    return save_status


# ==================================================
# 27. SOURCE SCAN
# ==================================================

def scan_website(source_name, base_url):

    print("\n" + "=" * 65)

    print("SOURCE:", source_name)

    print("URL:", base_url)

    print("=" * 65)

    base_url = normalize_url(base_url)

    if not is_valid_url(base_url):

        print(
            "Invalid approved source URL."
        )

        return

    original_host = normalize_hostname(
        urlparse(base_url).hostname
    )

    if original_host not in APPROVED_HOSTS:

        print(
            "Source hostname is not approved."
        )

        return

    visited = set()

    queued = set()

    pending = deque()

    pending.append(base_url)

    queued.add(base_url)

    # ADD NSP SCHOLARSHIP LISTING DIRECTLY

    if original_host == NSP_HOST:

        nsp_listing = normalize_url(
            "https://scholarships.gov.in/All-Scholarships"
        )

        if nsp_listing not in queued:

            pending.append(nsp_listing)

            queued.add(nsp_listing)

    pages_attempted = 0

    pages_scanned = 0

    scholarships_processed = 0

    inserted_count = 0

    duplicate_count = 0

    possible_duplicate_count = 0

    skipped_count = 0

    error_count = 0

    discovered_pdfs = {}

    failed_pages = 0

    # CRAWLER

    while pending and pages_attempted < MAX_PAGES:

        current_url = normalize_url(
            pending.popleft()
        )

        queued.discard(current_url)

        if not current_url:
            continue

        if current_url in visited:
            continue

        if not is_approved_host(
            current_url,
            original_host
        ):
            continue

        if should_skip_url(current_url):
            continue

        visited.add(current_url)

        pages_attempted += 1

        print("\n" + "-" * 65)

        print(
            "Scanning page:",
            current_url
        )

        result = scan_page(
            current_url,
            original_host
        )

        if result is None:

            failed_pages += 1

            continue

        pages_scanned += 1

        print(
            "\nTitle:",
            result["title"]
        )

        # SCHOLARSHIP DETAIL PAGE EXTRACTION

        if is_scholarship_detail_page(
            result["final_url"]
        ):

            print(
                "\nIndividual scholarship page identified."
            )

            if result["content"].strip():

                try:

                    save_status = display_extracted_data(
                        result["title"],
                        result["content"],
                        result["final_url"]
                    )

                    scholarships_processed += 1

                    if save_status == "Inserted":
                        inserted_count += 1

                    elif save_status == "Duplicate":
                        duplicate_count += 1

                    elif save_status == "Possible Duplicate":
                        possible_duplicate_count += 1

                    elif save_status == "Skipped":
                        skipped_count += 1

                    elif save_status == "Error":
                        error_count += 1

                except Exception as error:

                    error_count += 1

                    print(
                        "Scholarship extraction failed:",
                        error
                    )

            else:

                skipped_count += 1

                print(
                    "Page has no extractable text. "
                    "Manual review required."
                )

        else:

            print(
                "\nDiscovery page only."
                "\nNo scholarship record extracted."
            )

        # PDF DISCOVERY

        for pdf in result["pdf_links"]:

            pdf_url = normalize_url(
                pdf["url"]
            )

            if not pdf_url:
                continue

            if pdf_url not in discovered_pdfs:

                discovered_pdfs[pdf_url] = pdf

                print(
                    "\nPDF DOCUMENT FOUND"
                )

                print(
                    "Title:",
                    pdf["title"]
                )

                print(
                    "Type:",
                    pdf["type"]
                )

                print(
                    "URL:",
                    pdf_url
                )

                print(
                    "Status: Discovered, not downloaded"
                )

        # DISCOVER NEW HTML PAGES

        new_links = []

        for link in result["links"]:

            link = normalize_url(link)

            if not link:
                continue

            if link in visited:
                continue

            if link in queued:
                continue

            if should_skip_url(link):
                continue

            if not is_approved_host(
                link,
                original_host
            ):
                continue

            new_links.append(link)

        # PRIORITIZE DISCOVERED LINKS

        new_links.sort(
            key=get_link_priority
        )

        print(
            "\nRelevant links discovered:"
        )

        for link in new_links:
            print("-", link)

        # ADD LINKS TO QUEUE

        for link in new_links:

            if link not in queued:

                pending.append(link)

                queued.add(link)

    # FINAL SOURCE SUMMARY

    guideline_count = sum(
        1
        for pdf in discovered_pdfs.values()
        if pdf["type"] == "Scholarship Guideline"
    )

    faq_count = sum(
        1
        for pdf in discovered_pdfs.values()
        if pdf["type"] == "FAQ"
    )

    portal_count = sum(
        1
        for pdf in discovered_pdfs.values()
        if pdf["type"] == "Portal Help Document"
    )

    other_count = sum(
        1
        for pdf in discovered_pdfs.values()
        if pdf["type"] not in (
            "Scholarship Guideline",
            "FAQ",
            "Portal Help Document",
            "Placeholder - Excluded"
        )
    )

    print("\n" + "=" * 65)

    print(
        "SOURCE SCAN SUMMARY"
    )

    print(
        "Source:",
        source_name
    )

    print(
        "Pages attempted:",
        pages_attempted
    )

    print(
        "Pages successfully fetched:",
        pages_scanned
    )

    print(
        "Failed or skipped pages:",
        failed_pages
    )

    print(
        "Individual scholarship pages processed:",
        scholarships_processed
    )

    print(
        "New scholarship records inserted:",
        inserted_count
    )

    print(
        "Exact duplicates:",
        duplicate_count
    )

    print(
        "Possible name duplicates:",
        possible_duplicate_count
    )

    print(
        "Skipped records:",
        skipped_count
    )

    print(
        "Database errors:",
        error_count
    )

    print(
        "Total unique PDF documents discovered:",
        len(discovered_pdfs)
    )

    print(
        "Scholarship guidelines:",
        guideline_count
    )

    print(
        "FAQs:",
        faq_count
    )

    print(
        "Portal manuals / FAQs / SOPs:",
        portal_count
    )

    print(
        "Other documents needing review:",
        other_count
    )

    print(
        "PDF documents downloaded: 0"
    )

    print("=" * 65)


# ==================================================
# 28. MAIN PROGRAM
# ==================================================

def main():

    print("\n")

    print("=" * 65)

    print(
        "EARTH AND HUB"
    )

    print(
        "SCHOLARSHIP DISCOVERY ENGINE"
    )

    print("=" * 65)

    try:

        sources = get_approved_sources()

    except (
        sqlite3.Error,
        FileNotFoundError
    ) as error:

        print(
            "\nDatabase error:",
            error
        )

        return

    print(
        "\nApproved sources found:",
        len(sources)
    )

    if not sources:

        print(
            "\nNo active approved sources found."
        )

        return

    total_sources = len(sources)

    for index, (
        source_id,
        source_name,
        base_url
    ) in enumerate(sources, start=1):

        print(
            f"\nProcessing source {index}/{total_sources}"
        )

        try:

            scan_website(
                source_name,
                base_url
            )

        except Exception as error:

            print(
                f"\nSource scan failed for "
                f"{source_name}: {error}"
            )

    print("\n" + "=" * 65)

    print(
        "DISCOVERY PROCESS FINISHED"
    )

    print(
        "New records are stored with Pending verification status."
    )

    print(
        "Manual verification is required before "
        "using newly discovered records as confirmed information."
    )

    print("=" * 65)


# ==================================================
# 29. PROGRAM ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()