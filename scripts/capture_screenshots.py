"""Capture the real running UI. Never seed the application with fabricated content."""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8501")
    parser.add_argument("--run-id", help="Restore a real previously generated run")
    parser.add_argument("--output", type=Path, default=Path("docs/screenshots"))
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1100})
        page.goto(args.url, wait_until="networkidle")
        page.get_by_role("heading", name="AI Content Studio", exact=True).wait_for()
        page.screenshot(path=str(output / "homepage.png"), full_page=True)
        if args.run_id:
            page.get_by_text("Saved runs", exact=True).click()
            page.get_by_label("Run ID", exact=True).fill(args.run_id)
            page.get_by_role("button", name="Restore checkpoint").click()
            page.locator(".st-key-article-preview h1").wait_for()
            page.screenshot(path=str(output / "article.png"), full_page=True)
            page.get_by_text("Research & exports", exact=True).click()
            for tab, name in [
                ("Research", "research"),
                ("Outline", "outline"),
                ("Fact-checking", "fact-checking"),
                ("SEO", "seo"),
            ]:
                page.get_by_role("tab", name=tab, exact=True).click()
                page.screenshot(path=str(output / f"{name}.png"), full_page=True)
        browser.close()
    print(
        f"Actual screenshots saved in {output}. Capture a running pipeline and LangSmith manually."
    )


if __name__ == "__main__":
    main()
