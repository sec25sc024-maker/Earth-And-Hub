import requests
from bs4 import BeautifulSoup

urls = [
    "https://tnadw.tn.gov.in/scholarships/postmatric",
    "https://tnadw.tn.gov.in/scholarships/prematric",
    "https://tnadw.tn.gov.in/scholarships/higher-education-special"
]

for url in urls:

    print("\n" + "=" * 65)
    print("URL:", url)
    print("=" * 65)

    response = requests.get(url, timeout=20)

    print("STATUS:", response.status_code)

    soup = BeautifulSoup(response.text, "html.parser")

    card = soup.find(
        "div",
        class_="detail-content-card"
    )

    if card:

        for element in card.find_all(
            ["h2", "h3", "h4", "p", "ul"],
            recursive=True
        ):

            print("\nTAG:", element.name)
            print("CLASS:", element.get("class"))
            print("TEXT:", element.get_text(" ", strip=True)[:300])

    else:

        print("Content card not found.")