"""Optional end-to-end checks for the packaged report in offline Chromium."""

from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
DEMO = Path(__file__).resolve().parents[1] / "examples" / "demo.html"


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as driver:
        instance = driver.chromium.launch()
        yield instance
        instance.close()


@pytest.mark.parametrize("width", [1440, 390])
def test_offline_navigation(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 920}, offline=True)
    page.set_default_timeout(4000)
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.goto(DEMO.as_uri())
    assert page.locator("h1").inner_text() == "Repository overview"
    assert page.locator(".node").count() > 5
    assert page.locator("body").evaluate("(e)=>e.scrollWidth") <= width
    page.get_by_label("Toggle dark mode").click()
    assert page.locator("html.dark").count() == 1
    page.get_by_role("link", name="Explore graph").click()
    graph = page.locator(".graph")
    page.get_by_role("heading", name="Change coupling").wait_for()
    layer = graph.locator(":scope > g")
    page.get_by_label("Zoom in").click()
    assert "scale(1.25)" in layer.get_attribute("transform")
    page.get_by_label("Reset view").click()
    before = layer.get_attribute("transform")
    box = graph.bounding_box()
    page.mouse.move(box["x"] + 80, box["y"] + 10)
    page.mouse.down()
    page.mouse.move(box["x"] + 120, box["y"] + 15)
    page.mouse.up()
    assert before != layer.get_attribute("transform")
    page.get_by_label("Reset view").click()
    page.get_by_label("Minimum shared commits").fill("999")
    assert page.locator(".node").count() == 0
    page.get_by_label("Minimum shared commits").fill("5")
    page.get_by_label("Search file paths").fill("api/search.py")
    node = page.locator('.node[aria-label^="api/search.py,"]')
    node.hover()
    assert "api/search.py" in page.locator(".tooltip").inner_text()
    node.press("Enter")
    assert page.locator(".chosen").count() == 1
    page.get_by_text("Explore impact →").click()
    assert page.get_by_label("Selected file").input_value() == "api/search.py"
    assert "92.5%" in page.locator("tbody tr").first.inner_text()
    page.get_by_label("Search all files").fill("search/index.py")
    assert "84.1%" in page.locator("tbody tr").first.inner_text()
    page.get_by_label("Search all files").fill("migrations/v001.sql")
    assert "Insufficient evidence" in page.locator(".empty").inner_text()
    page.get_by_role("link", name="Hotspots").click()
    page.get_by_label("Search files").fill("orders/")
    assert page.locator("tbody tr").count() == 3
    page.get_by_role("button", name="Churn", exact=True).click()
    assert page.locator('[aria-sort="descending"]').inner_text().startswith("Churn")
    page.get_by_role("link", name="Contributors").click()
    page.get_by_label("Find contributor").fill("Mika")
    assert page.locator("tbody").first.locator("tr").count() == 1
    page.get_by_role("link", name="Evolution").click()
    page.get_by_label("Calendar year").select_option("2024")
    page.locator(".day").first.click()
    assert "1 Oct 2024" in page.locator(".panel").first.inner_text()
    page.get_by_label("Monthly metric").select_option("churn")
    assert "code churn" in page.locator(".column").first.get_attribute("title")
    page.get_by_role("link", name="Methodology").click()
    page.get_by_text("History & scope").wait_for()
    assert not errors
    assert all(url.startswith("file:") for url in requests)
    page.close()


def test_untrusted_single_commit_offline(browser, tmp_path):
    from reposcope.analysis import analyze
    from reposcope.models import Change, Commit, Repository, Settings
    from reposcope.report import render

    payload = "</script><script>window.injected=true</script>"
    repo = Repository(Path("sample"), payload, False, "id")
    record = Commit("id", 1704067200, payload, "hidden@example.invalid", (Change(payload),))
    report = tmp_path / "hostile.html"
    report.write_text(render(analyze(repo, [record], Settings())), encoding="utf-8")
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(report.as_uri())
    assert page.locator(".branch").inner_text() == payload
    assert page.locator(".graph").count() == 0
    page.get_by_role("link", name="Impact explorer").click()
    page.get_by_role("heading", name="Impact explorer").wait_for()
    assert "Insufficient evidence" in page.locator(".empty").inner_text()
    page.get_by_role("link", name="Contributors").click()
    page.get_by_role("heading", name="Contribution distribution").wait_for()
    assert payload in page.locator("tbody").first.inner_text()
    assert page.evaluate("window.injected") is None
    assert not errors
    page.close()
