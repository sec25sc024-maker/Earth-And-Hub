import sqlite3
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

PROJECT_ROOT = Path(__file__).resolve().parent
DB_PATH = PROJECT_ROOT / "database" / "scholarships.db"

HEADERS = {
    "User-Agent": "EarthAndHubScholarshipResearch/1.0"
}

KEYWORDS = [
    "scholarship",
    "student",
    "education",
    "fellowship",
    "financial assistance",
    "post matric",
    "pre matric"
]

MAX_PAGES = 10


def get_approved_sources():

    connection = sqlite3.connect(DB_PATH)

    sources = connection.execute("""
        SELECT id, source_name, base_url
        FROM approved_sources
        WHERE is_active = 1
    """).fetchall()

    connection.close()

    return sources


def check_robots_permission(url):

    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    try:
        response = requests.get(
            robots_url,
            headers=HEADERS,
            timeout=15
        )

        if response.status_code == 404:
            return True

        if response.status_code != 200:
            return False

        robots = RobotFileParser()
        robots.set_url(robots_url)
        robots.parse(response.text.splitlines())

        return robots.can_fetch(HEADERS["User-Agent"], url)

    except requests.RequestException:
        return False


def is_relevant(text):

    text = text.lower()

    return any(keyword in text for keyword in KEYWORDS)


def scan_page(url):

    if not check_robots_permission(url):
        print("Skipped: robots.txt permission not confirmed.")
        return None

    try:

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=20
        )

        response.raise_for_status()

        if "text/html" not in response.headers.get(
            "Content-Type", ""
        ).lower():
            return None

        soup = BeautifulSoup(response.text, "html.parser")

        title = (
            soup.title.get_text(strip=True)
            if soup.title else "No title found"
        )

        for element in soup(["script", "style", "nav", "footer"]):
            element.decompose()

        content = soup.get_text(separator=" ", strip=True)

        links = []

        for link in soup.find_all("a", href=True):

            link_text = link.get_text(" ", strip=True)
            link_url = urljoin(url, link["href"])

            if is_relevant(link_text + " " + link_url):

                links.append(link_url)

        return {
            "title": title,
            "content": content,
            "links": links
        }

    except requests.RequestException as error:

        print("Page access failed:", error)
        return None


def scan_website(source_name, base_url):

    print("\n" + "=" * 60)
    print("SOURCE:", source_name)
    print("URL:", base_url)
    print("=" * 60)

    original_host = urlparse(base_url).hostname

    visited = set()
    pending = [base_url]

    pages_scanned = 0

    while pending and pages_scanned < MAX_PAGES:

        current_url = pending.pop(0)

        if current_url in visited:
            continue

        visited.add(current_url)

        # Do not visit unapproved external hosts.
        if urlparse(current_url).hostname != original_host:
            continue

        print("\nScanning page:", current_url)

        result = scan_page(current_url)

        if result is None:
            continue

        pages_scanned += 1

        print("\nTitle:", result["title"])

        print("\nExtracted content:")
        print(result["content"][:800])

        print("\nRelevant links discovered:")

        for link in result["links"]:

            print("-", link)

            if (
                urlparse(link).hostname == original_host
                and link not in visited
                and link not in pending
            ):
                pending.append(link)

    print("\nPages successfully scanned:", pages_scanned)


def main():

    print("\nEARTH AND HUB")
    print("SCHOLARSHIP LINK DISCOVERY ENGINE")
    print("-" * 60)

    sources = get_approved_sources()

    print("Approved sources:", len(sources))

    for source_id, source_name, base_url in sources:

        scan_website(source_name, base_url)

    print("\nDISCOVERY PROCESS FINISHED")


if __name__ == "__main__":
    main()