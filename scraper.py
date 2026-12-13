import argparse
import re
import time
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote_plus

import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

console = Console()

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
IGNORED_EMAIL_DOMAINS = (
    "example.com",
    "sentry.io",
    "wixpress.com",
    "googleapis.com",
    "w3.org",
    "schema.org",
)


def extract_emails_from_url(page: Page, url: str, timeout_ms: int = 8000) -> str:
    """Visit a business website and extract unique valid-looking email addresses."""
    if not url or not url.startswith(("http://", "https://")):
        return ""
    try:
        page.goto(url, timeout=timeout_ms, wait_until="domcontentloaded")
        html = page.content()
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(" ", strip=True)
        # Also check mailto: links
        mailto_emails = [
            a["href"].replace("mailto:", "").split("?")[0].strip()
            for a in soup.find_all("a", href=True)
            if a["href"].startswith("mailto:")
        ]
        found = set(EMAIL_REGEX.findall(text) + mailto_emails)
        cleaned = [
            e.lower()
            for e in found
            if not any(bad in e.lower() for bad in IGNORED_EMAIL_DOMAINS)
            and not e.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"))
        ]
        return ", ".join(sorted(set(cleaned)))
    except Exception:
        return ""


def scroll_results_panel(page: Page, max_results: int) -> List[str]:
    """Scroll the Google Maps results feed and collect unique place URLs."""
    feed_selector = 'div[role="feed"]'
    page.wait_for_selector(feed_selector, timeout=15000)

    place_urls: List[str] = []
    seen = set()
    stale_rounds = 0

    while len(place_urls) < max_results and stale_rounds < 5:
        links = page.locator(f'{feed_selector} a[href*="/maps/place/"]').all()
        prev_count = len(place_urls)

        for link in links:
            href = link.get_attribute("href")
            if href and href not in seen:
                seen.add(href)
                place_urls.append(href)
                if len(place_urls) >= max_results:
                    break

        if len(place_urls) == prev_count:
            stale_rounds += 1
        else:
            stale_rounds = 0

        # Check if end of list reached
        end_marker = page.locator("text=You've reached the end of the list.").count()
        if end_marker > 0:
            break

        page.locator(feed_selector).evaluate("el => el.scrollBy(0, 1200)")
        time.sleep(1.2)

    return place_urls[:max_results]


def scrape_place_details(page: Page, url: str, fetch_email: bool) -> Dict[str, str]:
    """Open a Google Maps place URL and extract business details."""
    data = {
        "name": "",
        "category": "",
        "rating": "",
        "reviews": "",
        "phone": "",
        "website": "",
        "email": "",
        "address": "",
        "gmaps_url": url,
    }

    try:
        page.goto(url, timeout=15000, wait_until="domcontentloaded")
        page.wait_for_selector("h1", timeout=8000)
        time.sleep(0.8)

        # Business Name
        h1 = page.locator("h1").first
        if h1.count() > 0:
            data["name"] = h1.inner_text().strip()

        # Category
        cat_btn = page.locator('button[jsaction*="category"]').first
        if cat_btn.count() > 0:
            data["category"] = cat_btn.inner_text().strip()

        # Rating & Reviews
        rating_el = page.locator('div.F7nice span[aria-hidden="true"]').first
        if rating_el.count() > 0:
            data["rating"] = rating_el.inner_text().strip()

        reviews_el = page.locator('div.F7nice span[aria-label*="reviews"], div.F7nice span[aria-label*="ulasan"]').first
        if reviews_el.count() > 0:
            raw_rev = reviews_el.inner_text().strip()
            data["reviews"] = re.sub(r"[^\d]", "", raw_rev)

        # Address
        addr_btn = page.locator('button[data-item-id="address"]').first
        if addr_btn.count() > 0:
            data["address"] = addr_btn.inner_text().strip()

        # Phone
        phone_btn = page.locator('button[data-item-id^="phone:tel:"]').first
        if phone_btn.count() > 0:
            data["phone"] = phone_btn.inner_text().strip()

        # Website
        web_link = page.locator('a[data-item-id="authority"]').first
        if web_link.count() > 0:
            data["website"] = web_link.get_attribute("href") or ""

        # Optional Email Extraction from Website
        if fetch_email and data["website"]:
            data["email"] = extract_emails_from_url(page, data["website"])

    except Exception as e:
        console.print(f"[yellow]Warning: Gagal mengambil detail untuk {url[:50]}... ({e})[/yellow]")

    return data


def save_results(records: List[Dict[str, str]], output_path: Path) -> None:
    """Save scraped records to CSV or Excel (.xlsx)."""
    df = pd.DataFrame(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if output_path.suffix.lower() == ".xlsx":
        df.to_excel(output_path, index=False, engine="openpyxl")
    else:
        df.to_csv(output_path, index=False, encoding="utf-8-sig")


def run_scraper(
    query: str,
    max_results: int,
    output: str,
    fetch_email: bool,
    headless: bool,
) -> None:
    search_url = f"https://www.google.com/maps/search/{quote_plus(query)}"
    results: List[Dict[str, str]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            locale="id-ID",
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        console.print(f"[bold cyan]Mencari:[/bold cyan] {query}")
        page.goto(search_url, timeout=30000, wait_until="domcontentloaded")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task_scroll = progress.add_task("Mengumpulkan daftar bisnis...", total=None)
            place_urls = scroll_results_panel(page, max_results)
            progress.update(task_scroll, completed=True, description=f"Ditemukan {len(place_urls)} bisnis.")

            task_detail = progress.add_task("Mengambil detail bisnis...", total=len(place_urls))
            for idx, url in enumerate(place_urls, start=1):
                progress.update(
                    task_detail,
                    description=f"Scraping {idx}/{len(place_urls)}...",
                )
                detail = scrape_place_details(page, url, fetch_email=fetch_email)
                if detail["name"]:
                    results.append(detail)
                progress.advance(task_detail)

        browser.close()

    if not results:
        console.print("[red]Tidak ada data bisnis yang berhasil diambil.[/red]")
        return

    out_path = Path(output)
    save_results(results, out_path)

    # Show summary table
    table = Table(title=f"Hasil Scraping ({len(results)} Bisnis)")
    table.add_column("Nama Bisnis", style="cyan", no_wrap=True)
    table.add_column("Telepon", style="green")
    table.add_column("Email", style="magenta")
    table.add_column("Rating", style="yellow")

    for row in results[:10]:
        table.add_row(
            row["name"][:35],
            row["phone"] or "-",
            row["email"][:30] or "-",
            row["rating"] or "-",
        )

    console.print(table)
    if len(results) > 10:
        console.print(f"[dim]...dan {len(results) - 10} bisnis lainnya.[/dim]")
    console.print(f"[bold green]Selesai! Data disimpan ke:[/bold green] {out_path.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Google Maps Business Lead Scraper (Nama, Telepon, Email, Website, Alamat)"
    )
    parser.add_argument(
        "-q", "--query",
        required=True,
        help='Kata kunci pencarian, contoh: "Klinik Gigi Jakarta Selatan"',
    )
    parser.add_argument(
        "-n", "--max-results",
        type=int,
        default=20,
        help="Jumlah maksimal bisnis yang diambil (default: 20)",
    )
    parser.add_argument(
        "-o", "--output",
        default="output/leads.xlsx",
        help="Path file output (.xlsx atau .csv, default: output/leads.xlsx)",
    )
    parser.add_argument(
        "--email",
        action="store_true",
        help="Kunjungi website bisnis untuk mengekstrak alamat email (lebih lambat)",
    )
    parser.add_argument(
        "--show-browser",
        action="store_true",
        help="Tampilkan jendela browser saat scraping berjalan",
    )

    args = parser.parse_args()
    run_scraper(
        query=args.query,
        max_results=args.max_results,
        output=args.output,
        fetch_email=args.email,
        headless=not args.show_browser,
    )


if __name__ == "__main__":
    main()
