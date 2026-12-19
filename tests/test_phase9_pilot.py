"""Pilot checks independent of MySQL and of the demo catalogue."""
from streamlit.testing.v1 import AppTest

from src.ui.language import PAGES
from src.ui.workspace import GROUPS, LABELS


def test_routes_are_unique_and_translated():
    assert sorted(i for _, _, pages in GROUPS for i in pages) == list(range(len(PAGES)))
    assert len(LABELS) == len(PAGES)
    assert all(fr and english for fr, english in LABELS)


def test_priority_search_escapes_imported_text():
    def render():
        from src.ui.dashboard import priorities
        priorities([dict(sku="ART001", name="<script>sample</script>", available=2,
                         empty=None, risk="Élevé", lost=8, order_qty=10)])
    app = AppTest.from_function(render).run()
    assert not app.exception
    assert "&lt;script&gt;" in app.get("html")[-1].proto.body
    app.text_input[0].set_value("missing").run()
    assert not app.exception and app.caption
    app.text_input[0].set_value("art001").run()
    assert "ART001" in app.get("html")[-1].proto.body
