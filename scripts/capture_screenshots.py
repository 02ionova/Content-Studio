"""Capture the real running UI. Never seed the application with fabricated content."""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8501")
    parser.add_argument("--run-id", help="Restore a real previously generated run")
    parser.add_argument(
        "--topic", help="Populate the brief for the screenshot without submitting it"
    )
    parser.add_argument("--audience", help="Populate the audience without generating an article")
    parser.add_argument("--output", type=Path, default=Path("docs/screenshots"))
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1100})
        page.goto(args.url, wait_until="networkidle")
        page.get_by_role("heading", name="AI Content Studio", exact=True).wait_for()
        if args.topic:
            page.get_by_label("Topic *", exact=True).fill(args.topic)
        if args.audience:
            page.get_by_label("Target audience", exact=True).fill(args.audience)
        page.screenshot(path=str(output / "homepage.png"), full_page=False, animations="disabled")
        if args.run_id:
            page.get_by_text("Saved runs", exact=True).click()
            page.get_by_label("Run ID", exact=True).fill(args.run_id)
            page.get_by_role("button", name="Restore checkpoint").click()
            page.locator(".st-key-article-preview h1").wait_for()
            page.get_by_text("Saved runs", exact=True).click()
            page.screenshot(
                path=str(output / "article.png"), full_page=False, animations="disabled"
            )
            approval = page.get_by_role("button", name="Approve and publish", exact=True)
            if approval.count():
                approval.scroll_into_view_if_needed()
                page.screenshot(
                    path=str(output / "human-approval.png"), full_page=False, animations="disabled"
                )
            page.get_by_text("Research & exports", exact=True).click()
            for tab, name in [
                ("Research", "research"),
                ("Outline", "outline"),
                ("Fact-checking", "fact-checking"),
                ("SEO", "seo"),
                ("Exports", "exports"),
            ]:
                selected = page.get_by_role("tab", name=tab, exact=True)
                selected.click()
                selected.evaluate("""el => {
                    const main = el.closest('[data-testid="stMain"]');
                    main.scrollTop += el.getBoundingClientRect().top
                        - main.getBoundingClientRect().top - 30;
                }""")
                page.screenshot(
                    path=str(output / f"{name}.png"), full_page=False, animations="disabled"
                )
            page.get_by_text("Research & exports", exact=True).click()
            page.locator('[data-testid="stMain"]').evaluate("el => el.scrollTop = 0")
            collapse = page.get_by_role("button", name="Collapse sidebar", exact=True)
            if collapse.is_visible():
                collapse.click()
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_function(
                'document.querySelector("[data-testid=stSidebar]")'
                ".getBoundingClientRect().right <= 1"
            )
            page.screenshot(
                path=str(output / "article-mobile.png"), full_page=False, animations="disabled"
            )
        browser.close()
    print(f"Actual screenshots saved in {output}. No approval or new generation was performed.")


if __name__ == "__main__":
    main()
