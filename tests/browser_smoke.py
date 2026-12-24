"""Run against a local app: python tests/browser_smoke.py."""
import io
import os
import zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE=os.getenv("BASE_URL","http://127.0.0.1:8765")
OUT=Path(os.getenv("SMOKE_ARTIFACTS","test-results"))
OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    options={"headless":True,"args":["--no-sandbox"]}
    if not os.path.exists(p.chromium.executable_path) and os.path.isfile("/usr/lib/chromium/chromium"):
        options["executable_path"]="/usr/bin/chromium"
    browser=p.chromium.launch(**options)
    page=browser.new_page(viewport={"width":1440,"height":900})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(BASE)
    page.wait_for_load_state("networkidle")
    expect(page.locator("#repoName")).to_have_text("CartPilot / demo")
    expect(page.locator("#files")).to_have_text("6")
    page.screenshot(path=str(OUT/"desktop.png"),full_page=True)
    page.get_by_role("button",name="Diagnose a crash").click()
    expect(page.locator(".message.assistant")).to_contain_text("cartpilot/pricing.py")
    expect(page.locator("#sourceCount")).not_to_have_text("0")
    page.locator(".citation").first.click()
    expect(page.locator("#preview")).to_be_visible()
    expect(page.locator(".code-row.highlight").first).to_be_visible()
    page.screenshot(path=str(OUT/"citation.png"),full_page=True)
    page.locator("#question").fill("How could we fix it?")
    page.locator("#send").click()
    expect(page.locator(".message.assistant")).to_have_count(2)
    expect(page.locator(".message.assistant").last).to_contain_text("pricing.py")
    page.get_by_role("tab",name="Bug scan").click()
    expect(page.locator("#findings")).to_contain_text("Mutable default argument")
    page.locator("#scanRefresh").click()
    expect(page.locator("#scanStatus")).to_contain_text("Scan complete")
    page.locator("#severity").select_option("high")
    expect(page.locator("#findings")).not_to_contain_text("Mutable default argument")
    page.locator("#severity").select_option("all")
    page.screenshot(path=str(OUT/"scanner.png"),full_page=True)
    page.locator("#settings").click()
    expect(page.locator("#modelDialog")).to_be_visible()
    page.locator("#useAI").check()
    page.get_by_role("button",name="Apply settings").click()
    page.get_by_role("tab",name="Ask code").click()
    expect(page.locator("#generationMode")).to_have_text("Groq enabled")
    # ZIP import must reset active providers to avoid sending private code automatically.
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as z:z.writestr("example/calc.py","def average(data):\n    return sum(data)/len(data)")
    page.locator("#zip").set_input_files({"name":"sample.zip","mimeType":"application/zip","buffer":buf.getvalue()})
    expect(page.locator("#repoName")).to_have_text("Uploaded repository")
    expect(page.locator("#files")).to_have_text("1")
    expect(page.locator("#generationMode")).to_have_text("Evidence-only mode")
    page.locator("#settings").click()
    expect(page.locator("#useAI")).not_to_be_checked()
    page.locator("#closeSettings").click()
    page.get_by_role("tab",name="Bug scan").click()
    expect(page.locator("#findings")).to_contain_text("Possible zero division")
    page.locator("#fileSearch").fill("calc")
    page.get_by_role("button",name="PY calc.py").click()
    expect(page.locator("#previewPath")).to_have_text("calc.py")
    assert not errors,errors
    page.set_viewport_size({"width":390,"height":844})
    page.get_by_role("tab",name="Ask code").click()
    page.screenshot(path=str(OUT/"mobile.png"),full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile horizontal overflow"
    browser.close()
print("PASS: browser demo, cited evidence, follow-up, bug scan, filters, settings, ZIP import, file explorer, responsive mobile; no JS errors.")
