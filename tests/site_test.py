"""Feats & Origins site checks, run by tools/smoke_test.py (STYLE.md 7) with  run(page, base, check)."""
import json
import os
import tempfile
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parents[1] / "site" / "data" / "feats.json").read_text(encoding="utf-8"))


def run(page, base, check):
    def go(q=""):
        page.goto(base + q, wait_until="load")
        page.wait_for_function("document.querySelectorAll('#list .card').length > 0 || !document.querySelector('#empty').hidden", timeout=10000)

    def cards():
        return page.locator("#list .card").count()

    # every tab, both editions, lists entries
    for ed in ("2014", "2024"):
        for tab in ("feats", "species", "backgrounds"):
            go(f"?ed={ed}&tab={tab}")
            check(cards() > 0, f"[feats] {ed} {tab} tab lists entries")
            check(page.locator(f'.tabs [data-tab="{tab}"][aria-selected="true"]').count() == 1, f"[feats] {ed} {tab} tab is marked selected")

    # Sources: core books by default, everything else one click away, default left out of the link
    go("?ed=2024")
    core = cards()
    check("books=" not in page.url, "[feats] default sources are not written into the link")
    check(page.locator("#srcSum").inner_text() == "Books: default", "[feats] Books starts on the default (core books)")
    page.locator("#srcPick summary").click()
    check(page.locator("#srcList .src-group").first.inner_text().lower() == "core rules", "[feats] Sources lists the core rules first")
    check(page.locator('#srcList [data-src="WoW"]').count() == 1 and not page.locator('#srcList [data-src="WoW"]').is_checked(),
          "[feats] partner books are listed but unticked")
    page.locator("#srcAll").click()
    check(cards() > core and "books=all" in page.url, "[feats] Select all adds the other books and goes in the link")
    page.locator("#srcCore").click()
    check(cards() == core and "books=" not in page.url, "[feats] Default returns to the core books")
    page.keyboard.press("Escape")

    # search and filters are kept in the link
    go("?ed=2024&books=all&q=alert&cat=Origin")
    try:   # failed once in about ten local runs with the list not yet filtered; give it a moment
        page.wait_for_function("[...document.querySelectorAll('#list .card h3')].some(h => h.innerText.trim() === 'Alert')", timeout=5000)
    except Exception:
        pass
    names = page.locator("#list .card h3").all_inner_texts()
    check("Alert" in names, f"[feats] search + category from the link finds Alert (listed: {names[:5]}, url {page.url})")
    check(page.locator("#search").input_value() == "alert", "[feats] search box restored from the link")

    # ?id= deep link opens that entry
    go("?id=srd-2024_alert")
    check(page.locator("#detail[open]").count() == 1, "[feats] ?id= opens the detail dialog")
    check(page.locator("#dTitle").inner_text() == "Alert", "[feats] ?id= shows the right entry")
    check(page.locator("#dBody .itext").count() == 1, "[feats] SRD entry shows its rules text")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    check(page.locator("#detail[open]").count() == 0 and "id=" not in page.url, "[feats] Escape closes the dialog and drops id= from the link")
    go("?id=xphb_great-weapon-master")
    check(page.locator("#dBody .note-idx").count() == 1, "[feats] index entry shows the facts-only note, no rules text")

    # character: eligibility, Taken persists, species, sheet summary
    page.evaluate("localStorage.removeItem('dnd.characters')")
    cid = page.evaluate("DndChar.save({name: 'Feat Test', ed: '2024', classes: [{cls: 'fighter', lvl: 4}], ab: [16,13,14,10,12,8]}, 'smoke').id")
    page.evaluate(f"DndChar.setActive('{cid}')")
    go("?ed=2024&books=all&q=actor")
    actor = page.locator("#list .card", has_text="Actor").first
    check(actor.locator(".elig.no").count() == 1, "[feats] Cha 8 character does not qualify for Actor")
    go("?ed=2024&q=alert")
    page.locator('#list [data-mark="taken"][data-id="srd-2024_alert"]').click()
    page.reload(wait_until="load")
    page.wait_for_function("document.querySelectorAll('#list .card').length > 0")
    check(page.locator('#list [data-mark="taken"][data-id="srd-2024_alert"][aria-pressed="true"]').count() == 1, "[feats] Taken mark survives a reload")
    link = page.evaluate(f"DndChar.get('{cid}').links['dnd-feats']")
    check(link and link.get("taken") == ["srd-2024_alert"], "[feats] Taken is stored in links['dnd-feats']")
    sheet = page.evaluate(f"(DndChar.get('{cid}').sheet || {{}})['dnd-feats']")
    check(bool(sheet) and sheet.get("feats") == [{"n": "Alert", "cat": "Origin", "status": "taken"}], "[feats] sheet summary lists the taken feat")
    go("?ed=2024&tab=species&q=dwarf")
    page.locator('#list [data-set="species"][data-id="srd-2024_dwarf"]').click()
    check(page.evaluate(f"DndChar.get('{cid}').links['dnd-feats'].species") == "srd-2024_dwarf", "[feats] species can be set for the character")

    # imported character: offer, matching, nothing changes until chosen
    page.evaluate(f"""DndChar.save({{id: '{cid}', imp: {{v: 1, src: 'ddb', at: '2026-11-19T06:09:16Z', ed: '2024', name: 'Feat Test',
        species: 'Aasimar', background: 'Soldier', feats: ['Alert', 'Great Weapon Master', 'Made Up Feat']}}}}, 'smoke')""")
    go("?ed=2024")
    check(page.locator("#impCard:not([hidden]) #impUse").count() == 1, "[feats] newer import is offered")
    check("Made Up Feat" in page.locator("#impCard").inner_text(), "[feats] import lists names it couldn't match")
    check(page.evaluate(f"DndChar.get('{cid}').links['dnd-feats'].species") == "srd-2024_dwarf", "[feats] import changes nothing before the choice")
    page.locator("#impUse").click()
    after = page.evaluate(f"DndChar.get('{cid}').links['dnd-feats']")
    check(after.get("species") == "xphb_aasimar" and after.get("background") == "srd-2024_soldier"
          and "xphb_great-weapon-master" in after.get("taken", []) and after.get("impAt"), "[feats] using the import sets species, background, feats and impAt")
    go("?ed=2024")
    check(page.locator("#impCard").is_hidden(), "[feats] the same import isn't offered twice")
    page.evaluate("localStorage.removeItem('dnd.characters')")

    # Sources bar (shared sources.js v2.0, STYLE 6n): std + facts on by default; OGL and CC BY third-party opt in
    page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('dnd.lic.')).forEach(k => localStorage.removeItem(k))")
    lic = DATA["lic"]
    n_ogl, n_third = lic["ogl"]["count"], lic["third"]["count"]
    ogl_reqs = []
    page.on("request", lambda r: ogl_reqs.append(r.url) if "lic-ogl" in r.url or "lic-third" in r.url else None)
    go("?ed=2014")
    boxes = dict(page.locator("#licCtl input[data-lic]").evaluate_all("l => l.map(i => [i.dataset.lic, i.checked])"))
    check(boxes == {"std": True, "facts": True, "ogl": False, "third": False}, f"[feats] Sources bar: Standard and facts on, OGL/third-party off by default ({boxes})")
    n_std = sum(1 for k in ("feats", "species", "backgrounds") for r in DATA[k] if r["ed"] == "2014" and r["srd"])
    n_facts = sum(1 for k in ("feats", "species", "backgrounds") for r in DATA[k] if r["ed"] == "2014" and not r["srd"])
    nums = page.locator("#licCtl .lic-n").all_inner_texts()
    check(nums == [str(n_std), str(n_facts), str(n_ogl), str(n_third)], f"[feats] each source class shows its count ({nums} vs {[n_std, n_facts, n_ogl, n_third]})")
    n0 = cards()
    check(page.locator("#list .card .lic-badge.lic-std, #list .card .lic-badge.lic-facts").count() == n0
          and page.locator("#list .card .lic-badge.lic-ogl, #list .card .lic-badge.lic-third").count() == 0, f"[feats] default list: SRD and facts badges only ({n0})")
    page.wait_for_timeout(200)
    check(not ogl_reqs, "[feats] the OGL / CC BY files are not fetched until ticked")
    page.locator("#licCtl input[data-lic=ogl]").check()
    want = lic["ogl"]["n"]["feats"]
    page.wait_for_function(f"document.querySelectorAll('#list .card .lic-badge.lic-ogl').length === {want}", timeout=15000)
    check(cards() == n0 + want and any("lic-ogl" in u for u in ogl_reqs) and "lic=std.facts.ogl" in page.url,
          f"[feats] ticking OGL loads it and adds its {want} feats with the OGL badge ({cards()} cards)")
    page.locator('.tabs [data-tab="species"]').click()
    check(page.locator("#list .card .lic-badge.lic-ogl").count() == lic["ogl"]["n"]["species"], "[feats] the Species tab adds the OGL species")
    page.locator('.tabs [data-tab="feats"]').click()
    page.locator("#licCtl input[data-lic=third]").check()
    want3 = lic["third"]["n"]["feats"]
    page.wait_for_function(f"document.querySelectorAll('#list .card .lic-badge.lic-third').length === {want3}", timeout=15000)
    check(cards() == n0 + want + want3, f"[feats] ticking Third-party (CC BY / ORC) adds its {want3} feats with that badge")
    page.locator("#srcPick summary").click()
    groups = page.locator("#srcList .src-group").all_inner_texts()
    check(groups and groups[-1].lower() == "third-party" and page.locator('#srcList [data-src="o5e-toh"]').is_checked(),
          f"[feats] the Books menu lists the third-party books under Third-party, ticked ({groups})")
    page.keyboard.press("Escape")
    page.locator("#licCtl input[data-lic=std]").uncheck()
    page.locator("#licCtl input[data-lic=facts]").uncheck()
    page.wait_for_timeout(300)
    check(cards() == want + want3 and page.locator("#list .card .lic-badge.lic-std, #list .card .lic-badge.lic-facts").count() == 0,
          "[feats] unticking Standard and facts leaves only the third-party feats")
    page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('dnd.lic.')).forEach(k => localStorage.removeItem(k))")
    # an OGL deep link with OGL unticked: the class loads and the entry opens with its text and OGL credit
    go("?id=ogl-boundless-reserves-toh")
    page.wait_for_selector("#detail[open]", timeout=15000)
    body = page.locator("#dBody").inner_text()
    check(page.locator("#dTitle").inner_text() == "Boundless Reserves" and "replenish your ki" in body and "Open Game License" in body
          and page.locator("#dBody .lic-badge.lic-ogl").count() == 1, "[feats] an OGL ?id= link opens the entry with its full text, badge and OGL credit")
    page.keyboard.press("Escape")
    page.locator("#licCtl [data-lic-credits]").click()
    page.wait_for_selector("dialog.lic-dlg[open]", timeout=3000)
    dlg = page.locator("dialog.lic-dlg").inner_text()
    check("Tome of Heroes" in dlg and "Open Design" in dlg and "Creative Commons" in dlg, "[feats] Credits lists each book's Section 15 / CC BY line")
    page.locator("dialog.lic-dlg summary").click()
    pre = page.locator("dialog.lic-dlg pre").inner_text()
    check("OPEN GAME LICENSE" in pre.upper() and "15. COPYRIGHT NOTICE" in pre, "[feats] Credits carries the full OGL 1.0a with Section 15")
    check(page.locator("#licCtl input[data-lic=private]").count() == 0, "[feats] no Private full text box without a loaded pack")
    # a private pack (a tiny test file): the box appears, and a facts entry shows the pack text, marked private
    fake = os.path.join(tempfile.mkdtemp(), "test-pack.json")
    with open(fake, "w", encoding="utf-8") as f:
        json.dump({"v": 1, "kind": "dnd-private-pack", "built": "test", "texts": {"species": {"aarakocra|DMG": "TEST PACK TEXT for Aarakocra."}}}, f)
    page.locator("dialog.lic-dlg input[data-lic-file]").set_input_files(fake)
    page.wait_for_function("document.querySelector('#licCtl input[data-lic=private]')", timeout=5000)
    page.locator("dialog.lic-dlg [data-lic-close]").click()
    check(not page.locator("#licCtl input[data-lic=private]").is_checked(), "[feats] a loaded pack adds the Private full text box, unticked")
    go("?lic=std.facts.private&id=dmg_aarakocra")
    page.wait_for_selector("#detail[open]", timeout=5000)
    try:  # the pack comes from IndexedDB asynchronously; the card re-renders once it is ready
        page.wait_for_selector("#dBody .lic-text-private", timeout=5000)
    except Exception:
        pass
    check(page.locator("#dBody .lic-text-private").count() == 1 and "TEST PACK TEXT" in page.locator("#dBody .lic-text-private").inner_text(),
          "[feats] with Private ticked, a facts entry shows the pack text, marked private")
    page.keyboard.press("Escape")
    page.evaluate("indexedDB.deleteDatabase('dnd-pack'); Object.keys(localStorage).filter(k => k.startsWith('dnd.lic.')).forEach(k => localStorage.removeItem(k))")
