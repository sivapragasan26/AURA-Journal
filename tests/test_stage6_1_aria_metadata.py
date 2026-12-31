"""Stage 6.1 regression tests: live DOM extraction of aria-haspopup and aria-expanded through BrowserAgent."""
from aura.agents.browser_agent import BrowserAgent
from aura.analyzers.dom_analyzer import DOMAnalyzer
from aura.findings.aggregation import FindingsAggregator


def test_live_dom_extraction_and_browser_agent_capture_aria_attributes():
    html = """
    <html><body>
      <div id="menu-box">
        <button id="aria-haspopup-btn" aria-haspopup="true" aria-expanded="false">Account</button>
        <button id="aria-expanded-btn" aria-expanded="true">Filters</button>
        <button id="ordinary-btn">Options</button>
        <button id="glyph-btn">Settings ▾</button>
      </div>
    </body></html>
    """
    manager = BrowserAgent(headless=True)
    manager.start(viewport={"width": 1280, "height": 800})
    try:
        page = manager.browser_manager.page
        page.set_content(html)
        dom = DOMAnalyzer().analyze(page)
        by_id = {e.get("id"): e for e in dom["all_elements"]}

        assert by_id["aria-haspopup-btn"]["aria_haspopup"] == "true"
        assert by_id["aria-haspopup-btn"]["aria_expanded"] == "false"
        assert by_id["aria-expanded-btn"]["aria_haspopup"] is None
        assert by_id["aria-expanded-btn"]["aria_expanded"] == "true"
        assert by_id["ordinary-btn"]["aria_haspopup"] is None
        assert by_id["ordinary-btn"]["aria_expanded"] is None

        # Verify BrowserAgent._perform forwards live DOM attributes into interaction_log
        entry_popup = manager._perform(page, "click", "#aria-haspopup-btn", by_id["aria-haspopup-btn"], "test", page.url, "planned")
        entry_exp = manager._perform(page, "click", "#aria-expanded-btn", by_id["aria-expanded-btn"], "test", page.url, "planned")
        entry_ord = manager._perform(page, "click", "#ordinary-btn", by_id["ordinary-btn"], "test", page.url, "planned")
        entry_glyph = manager._perform(page, "click", "#glyph-btn", by_id["glyph-btn"], "test", page.url, "planned")

        assert entry_popup["aria_haspopup"] == "true"
        assert entry_popup["aria_expanded"] == "false"
        assert entry_exp["aria_expanded"] == "true"
        assert entry_ord["aria_haspopup"] is None and entry_ord["aria_expanded"] is None

        out = FindingsAggregator.convert_interaction_outcomes([entry_popup, entry_exp, entry_ord, entry_glyph])
        rules = {f.affected_element.selector: f.raw_rule for f in out}
        assert rules["#aria-haspopup-btn"] == "broken_menu"
        assert rules["#aria-expanded-btn"] == "broken_menu"
        assert rules["#glyph-btn"] == "broken_menu"
        # Ordinary button inside #menu-box without ARIA dropdown attrs or glyph is NOT broken_menu
        assert rules["#ordinary-btn"] == "non_responsive_control"
    finally:
        manager.stop()
