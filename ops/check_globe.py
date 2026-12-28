"""Optional read-only Chromium check of the actual observatory and its feeds.

Run on the observer host with Playwright installed. This opens only the
viewer and holds only the browser. It never sends commands to a resident.
"""
import argparse

from playwright.sync_api import sync_playwright


def check(browser, url, live):
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text)
            if msg.type in ("error", "warning") else None)
    page.set_default_timeout(20000)
    try:
        page.goto(url + "#agents")
        page.wait_for_function("() => typeof graph !== 'undefined' && graph && "
                               "(!points.length || Number.isFinite(points[0].screenX))")
        if live:
            initial = page.evaluate("data.events")
            page.wait_for_function("start => data.events > start", arg=initial)
        page.click("#freeze")
        assert page.evaluate("held && graph.total === points.filter(p=>p.kind!=='Input').length"
                             " && graph.edges === edges.length && points.length === byId.size")
        assert page.locator("#map").is_visible() and page.locator("#land").is_visible()
        if page.evaluate("!!data.specialists?.observer"):
            assert page.locator("#council").is_visible()
            assert page.evaluate("""() => {
              const t=data.recent.at(-1)?.routing_trial;
              return !t || (document.querySelector('#firstChoice').textContent.endsWith(t.central)
                && document.querySelector('#secondChoice').textContent.endsWith(t.proposed));
            }""")
        assert page.evaluate("""() => {
          const ids = new Set(Object.values(data.recent.at(-1)?.mixture || {})
            .flatMap(head => head.votes.map(v => 'expert/'+v[0])));
          return ids.size === agentView.paths.size &&
            [...ids].every(id=>agentView.paths.has(id) && byId.has(id));
        }""")
        page.click("#trace")
        assert page.evaluate("""() => {
          const ids = new Set(agentView.paths.keys());
          for (const [id] of data.recent.at(-1)?.signal_forecasts || []) ids.add('expert/'+id);
          if (ids.size !== agentView.connections.size) return false;
          for (const id of ids) for (const parent of graph.nodes[id].parents) ids.add(parent);
          return globe.tracing && ids.size === points.length && [...ids].every(id=>byId.has(id));
        }""")
        if page.evaluate("graph.counts.Specialist"):
            first = page.locator("#agentList button").first
            ident = first.get_attribute("data-agent")
            first.click()
            assert page.evaluate("picked") == ident
            assert page.evaluate("byId.has(picked) && points.every(p=>agentView.highlights.has(p.id))")
            page.click("#clear")
            page.click("#layerButtons button:last-child")
            assert page.evaluate("globe.level > 0 && points.some(p=>globe.agentDepth(p.id)===globe.level)"
                                 " && points.every(p=>p.parents.every(id=>byId.has(id)))")
            page.select_option("#filter", "")
            page.select_option("#filter", "Specialist")
            assert page.evaluate("points.filter(p=>p.kind==='Specialist').length===graph.counts.Specialist")
        page.click("#followLive")
        assert page.evaluate("!globe.tracing && !globe.level && points.length===Object.keys(graph.nodes).length")
        page.click("#plus")
        assert page.evaluate("zoom>1")
        page.click("#fit")
        assert page.evaluate("zoom===1")
        page.click("#expand")
        assert page.locator("#map.wide").is_visible()
        page.keyboard.press("Escape")
        page.click("#overviewTab")
        page.click("#sizeHelp")
        page.click("#closeCount")
        page.click("#agentsTab")
        page.set_viewport_size({"width": 390, "height": 850})
        page.locator("#layerBar").scroll_into_view_if_needed()
        assert page.evaluate("document.documentElement.scrollWidth<=390")
        print(url, page.evaluate("[data.events, graph.total, graph.edges, graph.counts.Specialist || 0]"))
        page.click("#freeze")
        assert not page.evaluate("held")
        assert not errors, errors
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8014")
    parser.add_argument("--chromium", help="Optional path to an installed Chromium executable")
    parser.add_argument("--previous", action="store_true", help="Also check both saved histories")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            for path in ["/", "/farm/"]:
                check(browser, args.base.rstrip("/") + path, True)
                if args.previous:
                    check(browser, args.base.rstrip("/") + "/paused" + path, False)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
