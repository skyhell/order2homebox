import io
import re

import pytest

from tests.conftest import TEST_PASSWORD


def test_unauthenticated_redirects_to_login(client):
    response = client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_htmx_request_gets_hx_redirect(client):
    response = client.post("/print", headers={"HX-Request": "true"})
    assert response.status_code == 401
    assert response.headers["HX-Redirect"] == "/login"


def test_login_wrong_password(client):
    response = client.post("/login", data={"username": "admin", "password": "wrong"})
    assert response.status_code == 200
    assert "falsch" in response.text  # German default


def test_login_and_index(logged_in):
    response = logged_in.get("/")
    assert response.status_code == 200
    assert "Bestellung erfassen" in response.text


def test_language_toggle(logged_in):
    response = logged_in.get("/lang/en", headers={"referer": "/"})
    assert response.status_code == 303
    response = logged_in.get("/")
    assert "Capture an order" in response.text
    logged_in.get("/lang/de", headers={"referer": "/"})


def test_health_needs_no_auth(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_label_preview_requires_valid_asset_id(logged_in):
    ok = logged_in.get("/label/000-123.png")
    assert ok.status_code == 200
    assert ok.headers["content-type"] == "image/png"
    bad = logged_in.get("/label/../../etc.png")
    assert bad.status_code in (404, 422)


def test_label_preview_drops_the_id_at_three_per_row(logged_in, monkeypatch):
    """The preview and /print resolve the same request into the same label: at
    three per row there is no room for the id, whatever text= asks for."""
    import app.main as main

    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append({"show_asset_id": show_asset_id, "qr_per_row": qr_per_row})
        return b"PNG"

    monkeypatch.setattr(main, "render_label_png", fake_render)
    logged_in.get("/label/000-123.png?text=1&count=3")
    assert captured == [{"show_asset_id": False, "qr_per_row": 3}]


def test_login_page_available(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "order2homebox" in response.text


def test_create_single_item_returns_result_fragment(logged_in, monkeypatch):
    """Per-item button: creates one item in Homebox, prints, swaps in result card."""
    import app.main as main

    created_with = {}

    async def fake_create_item(draft, order, location_id, label_ids):
        created_with.update(
            name=draft.name, price=draft.unit_price, location=location_id,
            labels=label_ids, order_no=order.order_no,
        )
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        created_with["printed_copies"] = copies
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    response = logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2",
        "item-1-name": "USB Hub", "item-1-quantity": "1", "item-1-price": "16,27",
        "item-1-location": "loc1", "item-1-labels": "lab1", "item-1-print": "on",
    })
    assert response.status_code == 200
    assert 'id="item-card-1"' in response.text
    assert "000-007" in response.text
    assert created_with == {
        "name": "USB Hub", "price": 16.27, "location": "loc1",
        "labels": ["lab1"], "order_no": "028-111", "printed_copies": 1,
    }


def _stub_create_and_print(monkeypatch, rendered):
    """Homebox + printer stubbed out; records how the label was rendered."""
    import app.main as main

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        rendered["show_asset_id"] = show_asset_id
        return b"PNG"

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    monkeypatch.setattr(main, "render_label_png", fake_render)


def test_item_card_asset_id_checkbox_controls_the_printed_label(logged_in, monkeypatch):
    """Per item: unticking the asset-ID box must print a bare QR code, and the
    result card must then show that same label — not the configured default."""
    rendered = {}
    _stub_create_and_print(monkeypatch, rendered)

    data = {
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "USB Hub", "item-1-quantity": "1",
        "item-1-print": "on",
    }
    response = logged_in.post("/create-item", data=data)  # no item-1-showid
    assert rendered["show_asset_id"] is False
    assert "?text=0" in response.text
    assert 'id="showid-1" checked' not in response.text

    response = logged_in.post("/create-item", data={**data, "item-1-showid": "on"})
    assert rendered["show_asset_id"] is True
    assert "?text=1" in response.text
    assert 'id="showid-1" checked' in response.text


def _stub_create_and_capture(monkeypatch, captured):
    """Records how each label was rendered, per item."""
    import app.main as main

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append({"show_asset_id": show_asset_id, "qr_per_row": qr_per_row})
        return b"PNG"

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    monkeypatch.setattr(main, "render_label_png", fake_render)


def test_item_card_three_up_checkbox_prints_three_codes(logged_in, monkeypatch):
    """Small parts you have several of: three codes across the width."""
    captured = []
    _stub_create_and_capture(monkeypatch, captured)
    logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "O-Ring", "item-1-quantity": "1",
        "item-1-print": "on", "item-1-qr3": "on",
    })
    assert captured == [{"show_asset_id": False, "qr_per_row": 3}]


def test_three_up_wins_over_the_asset_id_checkbox(logged_in, monkeypatch):
    """A three-up cell is 102 px and an asset id can be 121 px — printing both
    would lay the text across the neighbouring code. The form cannot ask for
    the combination even if the checkbox is somehow submitted."""
    captured = []
    _stub_create_and_capture(monkeypatch, captured)
    logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "O-Ring", "item-1-quantity": "1",
        "item-1-print": "on", "item-1-qr3": "on", "item-1-showid": "on",
    })
    assert captured == [{"show_asset_id": False, "qr_per_row": 3}]


def test_without_the_checkbox_the_configured_count_is_used(logged_in, monkeypatch):
    captured = []
    _stub_create_and_capture(monkeypatch, captured)
    logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "USB Hub", "item-1-quantity": "1",
        "item-1-print": "on", "item-1-showid": "on",
    })
    from app.config import settings

    assert captured == [
        {"show_asset_id": True, "qr_per_row": settings.label_qr_per_row}
    ]


def test_three_up_travels_into_the_result_card(logged_in, monkeypatch):
    """The result card must reprint what was printed, not the default."""
    _stub_create_and_capture(monkeypatch, [])
    body = logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "O-Ring", "item-1-quantity": "1",
        "item-1-print": "on", "item-1-qr3": "on",
    }).text
    assert "count=3" in body  # preview
    assert 'id="qr3-1" checked' in body  # and the box the reprint reads
    assert 'document.getElementById("qr3-1").checked ? 3 : 0' in body
    assert 'id="showid-1" checked' not in body  # no room for the id at three


def test_result_card_lets_the_count_be_changed(logged_in, monkeypatch):
    """Two or three is decided again after looking at the label that came out.
    The card used to bake the count into its hx-vals, so the only way to change
    it was to go to the reprint page with the asset id."""
    _stub_create_and_capture(monkeypatch, [])
    body = logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "USB Hub", "item-1-quantity": "1",
        "item-1-print": "on",
    }).text  # no item-1-qr3: printed two up
    assert 'id="qr3-1"' in body
    assert 'id="qr3-1" checked' not in body  # offered, not preselected
    assert 'document.getElementById("qr3-1").checked ? 3 : 0' in body


def test_reprinting_three_up_never_adds_the_asset_id(logged_in, monkeypatch):
    """Even if the POST asks for both — the print route is reachable directly."""
    import app.main as main

    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append({"show_asset_id": show_asset_id, "qr_per_row": qr_per_row})
        return b"PNG"

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main, "render_label_png", fake_render)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "show_text": "true", "qr_per_row": "3",
    })
    assert captured == [{"show_asset_id": False, "qr_per_row": 3}]


def test_reprinting_without_a_count_uses_the_configured_one(logged_in, monkeypatch):
    """An unticked three-up box sends 0, from the result card as from the
    reprint page — that must mean the configured count, not a hardcoded two.
    Configured to one here, so a hardcoded two cannot pass as the default."""
    import app.main as main
    from app.config import settings

    monkeypatch.setattr(settings, "label_qr_per_row", 1)
    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append(qr_per_row)
        return b"PNG"

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main, "render_label_png", fake_render)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "qr_per_row": "0",
    })
    assert captured == [1]


def test_an_installation_that_defaults_to_three_can_still_untick_the_box(
    logged_in, monkeypatch
):
    """0 means "the configured count" — but where that is three, the three-up
    box would be one that cannot be turned off. Off then means two codes."""
    import app.main as main
    from app.config import settings

    monkeypatch.setattr(settings, "label_qr_per_row", 3)
    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append(qr_per_row)
        return b"PNG"

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main, "render_label_png", fake_render)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "qr_per_row": "0",
    })
    assert captured == [2]


def test_ticking_three_up_hides_the_id_choice_instead_of_erasing_it(logged_in, monkeypatch):
    """The box is disabled at three per row, and a disabled checkbox is not
    submitted at all — so the answer travels in the hidden field beside it.
    Without that the result card would have nothing to give back."""
    captured = []
    _stub_create_and_capture(monkeypatch, captured)
    body = logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "O-Ring", "item-1-quantity": "1",
        "item-1-print": "on", "item-1-qr3": "on", "item-1-showid-want": "1",
    }).text

    assert captured == [{"show_asset_id": False, "qr_per_row": 3}]  # not printed
    assert not _is_checked(body, "showid-1")  # and not offered on the card
    assert _remembers_choice(body, "showid-1")  # but not forgotten either
    # and the reprint button sends the answer, not the box that overrode it
    assert 'show_text: wantsAssetId(document.getElementById("showid-1"))' in body


def test_a_reload_gives_back_the_id_choice_the_count_hid(logged_in, monkeypatch):
    """The point of keeping the answer: /edit is left and come back to, and
    unticking three-up has to restore the box afterwards as well as before.
    The card is rendered from the draft file then, not from the DOM."""
    import app.main as main
    from app import draft

    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    _stub_create_and_capture(monkeypatch, [])
    logged_in.post("/create-item", data=dict(
        _draft_form(), idx="0", **{"item-0-qr3": "on", "item-0-showid-want": "1"}
    ))

    entry = draft.load()["created"]["0"]
    assert entry["show_asset_id"] is False  # three codes left it no room
    assert entry["want_asset_id"] is True  # what was asked for, all the same

    body = logged_in.get("/edit").text
    assert not _is_checked(body, "showid-0") and _remembers_choice(body, "showid-0")
    assert "?text=0&count=3" in body  # the preview still shows what was printed
    _clear_draft()
    assert main  # imported for the stubs above


def test_an_uncreated_card_comes_back_with_the_choice_too(logged_in, monkeypatch):
    """Same for a card that is still an input: the edit page is rebuilt from
    the stored form, where only the hidden field speaks for a disabled box."""
    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    form = _draft_form()  # item-1 has the three-up box ticked
    form["item-1-showid-want"] = "1"
    logged_in.post("/draft", data=form)

    body = logged_in.get("/edit").text
    assert not _is_checked(body, "showid-1") and _remembers_choice(body, "showid-1")
    assert 'value="1"' in _input_tag(body, "showid-want-1")  # ready to travel again
    _clear_draft()


def test_a_reprint_keeps_the_choice_the_count_overrode(logged_in, monkeypatch):
    """The reprint button sends the answer and /print applies the rule to it,
    so the draft ends up with both: the label that came out, and the box to
    offer once the count comes down."""
    import app.main as main
    from app import draft

    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    _stub_create_and_capture(monkeypatch, [])
    logged_in.post("/create-item", data=dict(
        _draft_form(), idx="0", **{"item-0-showid": "on"}
    ))
    assert draft.load()["created"]["0"]["want_asset_id"] is True

    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "show_text": "true",
        "qr_per_row": "3", "card_idx": "0",
    })
    entry = draft.load()["created"]["0"]
    assert entry["show_asset_id"] is False and entry["want_asset_id"] is True

    body = logged_in.get("/edit").text
    assert not _is_checked(body, "showid-0") and _remembers_choice(body, "showid-0")
    _clear_draft()
    assert main


def test_a_count_above_three_cannot_smuggle_the_asset_id_back(logged_in, monkeypatch):
    """The renderer draws three codes at most. A route that still reads the 4 it
    was handed decides the id has room — and the label comes out with the id
    squeezed under three codes, the one combination that is never printed."""
    import app.main as main

    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append({"show_asset_id": show_asset_id, "qr_per_row": qr_per_row})
        return b"PNG"

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main, "render_label_png", fake_render)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.get("/label/000-007.png?text=1&count=4")
    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "show_text": "true", "qr_per_row": "9",
    })
    assert captured == [{"show_asset_id": False, "qr_per_row": 3}] * 2


def test_a_configured_count_above_three_falls_back_like_three_does(logged_in, monkeypatch):
    """.env is not validated. Four per row is three once drawn, so an unticked
    box means two — the same answer the box gets where three is configured."""
    import app.main as main
    from app.config import settings

    monkeypatch.setattr(settings, "label_qr_per_row", 4)
    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append({"show_asset_id": show_asset_id, "qr_per_row": qr_per_row})
        return b"PNG"

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main, "render_label_png", fake_render)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "show_text": "true", "qr_per_row": "0",
    })
    assert captured == [{"show_asset_id": True, "qr_per_row": 2}]


def test_the_test_print_prints_what_an_unticked_box_prints(logged_in, monkeypatch):
    """It is there to show what comes out of the printer, so it may not be the
    one label the rest of the app can no longer produce: three codes with the
    asset ID crammed under each, where three per row is configured."""
    import app.main as main
    from app import agents
    from app.config import settings

    monkeypatch.setattr(settings, "label_qr_per_row", 3)
    captured = []

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        captured.append({"show_asset_id": show_asset_id, "qr_per_row": qr_per_row})
        return b"PNG"

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main, "render_label_png", fake_render)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.post(f"/settings/printers/{agents.load()[0].id}/test-print")
    assert captured == [{"show_asset_id": True, "qr_per_row": 2}]


def test_a_configured_count_above_three_starts_the_card_ticked(logged_in, monkeypatch):
    """The same clamp on the way in. Read untrimmed, a configured 4 failed the
    "is this three?" test, so the box came up unticked and the card printed two
    codes — while the very same 4 sent to /label or /print draws three."""
    _clear_manual()  # a fresh card, not the last series
    import app.main as main
    from app.config import settings

    async def fake_empty():
        return []

    monkeypatch.setattr(settings, "label_qr_per_row", 4)
    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    assert _is_checked(logged_in.get("/manual").text, "qr3-0")


def test_create_all_items_prints_each_with_its_own_asset_id_choice(logged_in, monkeypatch):
    calls = []
    import app.main as main

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-00%d" % len(calls)}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    def fake_render(asset_id, url, show_asset_id=True, qr_per_row=2):
        calls.append(show_asset_id)
        return b"PNG"

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    monkeypatch.setattr(main, "render_label_png", fake_render)

    logged_in.post("/create", data={
        "shop": "amazon", "order_no": "028-111", "order_date": "", "item_count": "2",
        "item-0-name": "With id", "item-0-quantity": "1",
        "item-0-print": "on", "item-0-showid": "on",
        "item-1-name": "Without id", "item-1-quantity": "1", "item-1-print": "on",
    })
    assert calls == [True, False]


def test_a_result_card_keeps_the_index_the_draft_is_keyed_by(logged_in, monkeypatch):
    """A card created by its own button has no fields left in the form, so
    "create all" skips it — and the result page is then one card shorter than
    the form is wide. Numbering the cards by their place in that list would
    point the print button at another card's draft entry, where the asset-ID
    guard drops the write and a reload shows the status from creation time."""
    import app.main as main

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-009"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    body = logged_in.post("/create", data={
        "shop": "amazon", "order_no": "028-111", "order_date": "", "item_count": "2",
        # item 0 sends nothing at all: its card is already a result card
        "item-1-name": "Second", "item-1-quantity": "1",
    }).text
    assert 'id="item-card-1"' in body
    assert "card_idx: 1}" in body
    _clear_draft()


def test_edit_page_offers_the_asset_id_checkbox_per_item(logged_in, monkeypatch):
    _clear_manual()  # a fresh card, not the last series
    import app.main as main

    async def fake_empty():
        return []

    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    body = logged_in.get("/manual").text
    assert 'name="item-0-print"' in body
    assert 'name="item-0-showid"' in body
    # follows LABEL_SHOW_ASSET_ID, which is off by default — the QR code
    # carries the id anyway, printing it as text only costs tape
    assert not _is_checked(body, "showid-0")
    assert 'name="item-0-print" checked' in body  # printing itself stays on


def test_item_card_wires_quantity_to_the_price(logged_in, monkeypatch):
    """The re-split happens in the browser, so the card has to carry the hooks
    app.js looks for — an id per field and the two handlers."""
    _clear_manual()  # a fresh card, not the last series
    import app.main as main

    async def fake_empty():
        return []

    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    body = logged_in.get("/manual").text
    assert 'id="qty-0"' in body and 'id="price-0"' in body
    assert "repriceItem('0')" in body  # quantity changed -> re-split
    assert "rebaseItemTotal('0')" in body  # price edited -> new sum
    assert 'id="total-0"' in body  # and the sum is shown, not silent


def test_item_name_is_a_growing_text_box(logged_in, monkeypatch):
    """Marketplace names run to 200 characters; in a one-line input the end can
    only be reached by scrolling inside the line. The field is a textarea that
    app.js grows — the class is the hook it looks for."""
    _clear_manual()  # a fresh card, not the last series
    import app.main as main

    async def fake_empty():
        return []

    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    body = logged_in.get("/manual").text
    assert '<textarea class="input autogrow" name="item-0-name"' in body
    assert '<textarea class="input autogrow" name="item-0-description"' in body


def test_a_line_break_in_the_name_does_not_reach_homebox(logged_in, monkeypatch):
    """The name field takes line breaks now (typed or pasted); an item title in
    Homebox is a single line."""
    import app.main as main

    created_with = {}

    async def fake_create_item(draft, order, location_id, label_ids):
        created_with["name"] = draft.name
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    response = logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "USB Hub\r\nmit 4K HDMI  ",
        "item-1-quantity": "1",
    })
    assert response.status_code == 200
    assert created_with["name"] == "USB Hub mit 4K HDMI"


def test_result_card_print_controls_carry_no_form_field_names(logged_in, monkeypatch):
    """The result card is swapped into #create-form, and htmx adds the enclosing
    form's fields to every POST — they even override hx-include. Named inputs
    would collide across cards, so each card's button printed the LAST card's
    asset id. Values must travel via hx-vals instead."""
    import app.main as main

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    response = logged_in.post("/create-item", data={
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "USB Hub", "item-1-quantity": "1",
    })
    body = response.text
    for name in ("asset_id", "copies", "show_text", "qr_per_row"):
        assert f'name="{name}"' not in body
    assert 'id="copies-1"' in body and 'id="showid-1"' in body
    assert 'asset_id: "000-007"' in body  # the card's own id, not a shared field
    # the preview must follow both checkboxes, else it shows a label that is not
    # printed
    assert 'id="preview-1"' in body
    assert body.count("refreshResultControls('1', '000-007')") == 2


def test_create_single_item_without_name_keeps_card(logged_in, monkeypatch):
    import app.main as main

    async def fake_empty():
        return []

    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    response = logged_in.post("/create-item", data={
        "idx": "0", "shop": "amazon", "order_no": "", "order_date": "",
        "item_count": "1", "item-0-name": "  ", "item-0-quantity": "1",
    })
    assert response.status_code == 200
    assert 'id="item-card-0"' in response.text
    assert 'name="item-0-name"' in response.text  # still editable
    assert "Namen" in response.text  # German error message


def test_manual_edit_page_renders_item_card(logged_in, monkeypatch):
    _clear_manual()
    import app.main as main

    async def fake_locations():
        return [{"id": "loc1", "name": "Büro"}]

    async def fake_labels():
        return [{"id": "lab1", "name": "Elektronik"}]

    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)
    monkeypatch.setattr(main.homebox, "get_labels", fake_labels)

    response = logged_in.get("/manual")
    assert response.status_code == 200
    assert 'id="item-card-0"' in response.text
    assert 'hx-post="/create-item"' in response.text  # per-item button present
    assert "Büro" in response.text and "Elektronik" in response.text


def test_a_custom_shop_survives_a_reload_and_is_used_for_purchase_from(
    logged_in, monkeypatch
):
    """A shop that is not one of the four known ones is stored as typed, shown
    back pre-filled with "Sonstiges" picked, and reaches Homebox verbatim."""
    import app.main as main

    captured = {}

    async def fake_create_item(draft, order, location_id, label_ids):
        captured["shop"] = order.shop
        captured["display"] = order.shop_display_name
        return {"id": "item1", "assetId": "000-007"}

    async def fake_empty():
        return []

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    response = logged_in.post("/create-item", data={
        "idx": "0", "shop": main.SHOP_OTHER, "shop_custom": "Kleinanzeigen",
        "order_no": "", "order_date": "",
        "item_count": "1", "item-0-name": "Thing", "item-0-quantity": "1",
        "item-0-location": "loc1",
    })
    assert response.status_code == 200
    assert captured["shop"] == "Kleinanzeigen"
    assert captured["display"] == "Kleinanzeigen"

    page = logged_in.get("/edit").text
    assert '<option value="__other__" selected>' in page
    assert 'value="Kleinanzeigen"' in page


def test_a_custom_shop_left_empty_falls_back_to_amazon(logged_in, monkeypatch):
    """Picking "Sonstiges" but typing nothing must not store the sentinel
    itself as the shop name."""
    import app.main as main

    captured = {}

    async def fake_create_item(draft, order, location_id, label_ids):
        captured["shop"] = order.shop
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    logged_in.post("/create-item", data={
        "idx": "0", "shop": main.SHOP_OTHER, "shop_custom": "   ",
        "order_no": "", "order_date": "",
        "item_count": "1", "item-0-name": "Thing", "item-0-quantity": "1",
        "item-0-location": "loc1",
    })
    assert captured["shop"] == "amazon"


def test_the_shop_picked_on_the_edit_page_is_what_gets_created(logged_in, monkeypatch):
    """Regression guard: _order_from_form must keep reading the plain "shop"
    field now that it comes from a <select> instead of a hidden input."""
    import app.main as main

    captured = {}

    async def fake_create_item(draft, order, location_id, label_ids):
        captured["shop"] = order.shop
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    logged_in.post("/create-item", data={
        "idx": "0", "shop": "banggood", "order_no": "", "order_date": "",
        "item_count": "1", "item-0-name": "Thing", "item-0-quantity": "1",
        "item-0-location": "loc1",
    })
    assert captured["shop"] == "banggood"


def test_the_subtitle_can_follow_the_shop_field(logged_in, monkeypatch):
    """The shop is editable on this page, so the line naming it must not keep
    naming the one the page was opened with. The sentence stays in the locale
    file — app.js only fills its %SHOP% hole."""
    _clear_draft()
    import app.main as main

    _stub_homebox_lists(monkeypatch)
    logged_in.post("/draft", data=_draft_form(shop="temu"))
    page = logged_in.get("/edit").text
    assert 'id="order-subtitle"' in page
    assert 'data-subtitle="Bestellung 028-111 bei %SHOP%"' in page
    assert "bei Temu" in page  # still server-rendered for the initial paint

    script = (main.BASE_DIR / "static" / "app.js").read_text(encoding="utf-8")
    assert "function refreshOrderSubtitle" in script
    _clear_draft()


def test_every_page_carries_a_tab_icon(logged_in, client):
    """The tab showed the browser's blank symbol because nothing was declared."""
    import re

    body = logged_in.get("/").text
    assert re.search(r'rel="icon" href="/static/favicon\.svg\?v=\d+"', body)
    assert re.search(r'href="/static/favicon\.ico\?v=\d+"', body)
    assert "apple-touch-icon.png" in body

    # the login page shows it too, so the files must be reachable without login
    icon = client.get("/static/favicon.svg")
    assert icon.status_code == 200 and "svg" in icon.headers["content-type"]
    # and the request every browser makes on its own must not 404
    ico = client.get("/favicon.ico")
    assert ico.status_code == 200 and ico.headers["content-type"].startswith("image/")


def test_static_assets_are_stamped_so_an_update_reaches_the_browser(logged_in):
    """Without a stamp the browser may keep the old app.js for hours after an
    update — and the app version cannot serve as one, fixes ship between
    releases."""
    import re

    import app.main as main

    body = logged_in.get("/").text
    for name in ("app.css", "app.js", "htmx.min.js"):
        assert re.search(rf"/static/{re.escape(name)}\?v=\d+", body), name

    js = main.asset_url("app.js")
    (main.BASE_DIR / "static" / "app.js").touch()
    assert main.asset_url("app.js") != js  # a changed file gets a new URL
    assert main.asset_url("does-not-exist.js") == "/static/does-not-exist.js"


def test_footer_shows_version_and_docs_link(logged_in):
    import app

    response = logged_in.get("/")
    assert f"v{app.__version__}" in response.text
    assert "github.com/skyhell/order2homebox" in response.text
    assert 'class="footer"' in response.text


def test_footer_present_on_login_page(client):
    import app

    response = client.get("/login")
    assert 'class="footer"' in response.text
    assert f"v{app.__version__}" in response.text


def test_label_tool_page_renders(logged_in):
    response = logged_in.get("/label")
    assert response.status_code == 200
    assert 'hx-post="/label/resolve"' in response.text
    assert 'name="link"' in response.text


def test_label_resolve_from_asset_deep_link(logged_in):
    response = logged_in.post(
        "/label/resolve", data={"link": "https://box.example.com/a/000-629"}
    )
    assert response.status_code == 200
    assert "000-629" in response.text
    assert 'hx-post="/print"' in response.text  # ready-to-print controls
    assert "/label/000-629.png" in response.text  # preview image


def test_label_reprint_offers_three_up(logged_in):
    """Same choice as on an item card. The count rides along as a plain form
    value, so hx-include carries it without any JS."""
    body = logged_in.post("/label/resolve", data={"link": "000-629"}).text
    assert 'name="qr_per_row" value="3"' in body
    assert 'id="label-qr3"' in body and 'id="label-show-text"' in body
    # both boxes drive the same refresh, so the preview follows either
    assert body.count("refreshLabelControls('000-629')") == 2


def test_label_resolve_from_bare_asset_id(logged_in):
    response = logged_in.post("/label/resolve", data={"link": "000-629"})
    assert response.status_code == 200
    assert 'value="000-629"' in response.text


def test_label_resolve_from_item_url_looks_up_asset(logged_in, monkeypatch):
    import app.main as main

    captured = {}

    async def fake_get_item(item_id):
        captured["id"] = item_id
        return {"id": item_id, "assetId": "000-042"}

    monkeypatch.setattr(main.homebox, "get_item", fake_get_item)
    uuid = "a23e834c-861a-42c4-b57c-59aa607e78c3"
    response = logged_in.post(
        "/label/resolve", data={"link": f"https://box.example.com/item/{uuid}"}
    )
    assert response.status_code == 200
    assert captured["id"] == uuid
    assert "000-042" in response.text


def test_label_resolve_item_without_asset_id_shows_error(logged_in, monkeypatch):
    import app.main as main

    async def fake_get_item(item_id):
        return {"id": item_id, "assetId": "000-000"}  # unassigned

    monkeypatch.setattr(main.homebox, "get_item", fake_get_item)
    uuid = "a23e834c-861a-42c4-b57c-59aa607e78c3"
    response = logged_in.post("/label/resolve", data={"link": f"/item/{uuid}"})
    assert response.status_code == 200
    assert "banner-error" in response.text
    assert "Asset-ID" in response.text  # German default


@pytest.mark.parametrize("asset_id", ["000-629", "12345-678", "000-001"])
def test_label_resolve_accepts_ids_homebox_hands_out(logged_in, asset_id):
    response = logged_in.post("/label/resolve", data={"link": asset_id})
    assert f'value="{asset_id}"' in response.text


@pytest.mark.parametrize("typo", ["000-62", "000-6290", "00-629", "0-1"])
def test_label_resolve_rejects_a_mistyped_asset_id(logged_in, typo):
    """Homebox always pads to {3+}-{3}. A label printed from a shorter or
    longer id carries a QR code that resolves to nothing, so the typo has to
    surface here rather than on the tape."""
    response = logged_in.post("/label/resolve", data={"link": typo})
    assert "banner-error" in response.text


def test_label_resolve_rejects_a_deep_link_with_a_mistyped_id(logged_in):
    """The link must not be trimmed down to the part that happens to look
    valid — that would print 000-629 for a scan of 000-6290."""
    response = logged_in.post(
        "/label/resolve", data={"link": "https://box.example.com/a/000-6290"}
    )
    assert "banner-error" in response.text
    # the trimmed id must not come back as something ready to print
    assert 'value="000-629"' not in response.text
    assert 'hx-post="/print"' not in response.text


def test_label_preview_rejects_a_mistyped_asset_id(logged_in):
    assert logged_in.get("/label/000-62.png").status_code == 404


def test_label_resolve_unrecognized_input_shows_error(logged_in):
    response = logged_in.post("/label/resolve", data={"link": "not a link"})
    assert response.status_code == 200
    assert "banner-error" in response.text


def test_label_resolve_requires_login(client):
    response = client.post(
        "/label/resolve",
        data={"link": "000-1"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 401
    assert response.headers["HX-Redirect"] == "/login"


# -- text-only labels ---------------------------------------------------------


def _clear_text_prefs():
    """Reset everything the text page remembers, so tests do not inherit the
    history or the height mode from whichever ran before them."""
    from app import prefs

    data = prefs._read()
    keys = (prefs.TEXT_LABELS, prefs.TEXT_HEIGHT_MODE, prefs.TEXT_KEEP_HEIGHT)
    for key in keys + prefs.TEXT_LINES:
        data.pop(key, None)
    prefs._write(data)


def _clear_prefs(*keys):
    """Drop single preference keys, so a history test starts from nothing."""
    from app import prefs

    data = prefs._read()
    for key in keys:
        data.pop(key, None)
    prefs._write(data)


def _input_tag(page: str, element_id: str) -> str:
    tag = re.search(r'<input[^>]*id="%s"[^>]*>' % re.escape(element_id), page)
    return tag.group(0) if tag else ""


def _is_checked(page: str, element_id: str) -> bool:
    """Whether that one input carries `checked` — not just the page somewhere,
    and not the `data-was-checked` that spells the word again."""
    tag = _input_tag(page, element_id)
    return re.search(r'(?<![-\w])checked(?![-\w=])', tag) is not None



def _remembers_choice(page: str, element_id: str) -> bool:
    """Whether the box carries the answer three per row has switched off."""
    return 'data-was-checked="1"' in _input_tag(page, element_id)


def _stub_printer(monkeypatch):
    import app.main as main

    printed = []

    async def fake_print(agent, png, copies=1):
        printed.append((png, copies))

    monkeypatch.setattr(main.printer, "print_png", fake_print)
    return printed


def test_text_label_page_renders(logged_in):
    response = logged_in.get("/text")
    assert response.status_code == 200
    assert 'hx-post="/text/print"' in response.text
    assert 'id="text-line1"' in response.text
    assert 'id="text-line2"' in response.text


def test_text_preview_renders_a_png(logged_in):
    response = logged_in.get("/text.png", params={"line1": "Schrauben", "line2": "M4"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_text_preview_without_text_is_not_an_error_image(logged_in):
    """An empty form must not render a blank label — there is nothing to show."""
    assert logged_in.get("/text.png").status_code == 404
    assert logged_in.get("/text.png", params={"line1": "   "}).status_code == 404


def test_text_print_sends_the_label_and_remembers_it(logged_in, monkeypatch):
    _clear_text_prefs()
    printed = _stub_printer(monkeypatch)

    response = logged_in.post(
        "/text/print", data={"line1": "Schrauben", "line2": "M4 x 20", "copies": "2"}
    )
    assert response.status_code == 200
    assert "ok-text" in response.text
    assert len(printed) == 1 and printed[0][1] == 2
    assert printed[0][0].startswith(b"\x89PNG")

    from app import prefs

    assert prefs.get_text_labels()[0] == ["Schrauben", "M4 x 20"]
    # the fresh history rides along, so the chip appears without a reload
    assert 'hx-swap-oob="outerHTML"' in response.text
    assert "Schrauben" in response.text


def test_text_print_history_shows_up_on_the_page(logged_in, monkeypatch):
    _clear_text_prefs()
    _stub_printer(monkeypatch)
    logged_in.post("/text/print", data={"line1": "Kabel", "line2": "USB-C"})

    response = logged_in.get("/text")
    assert 'data-line1="Kabel"' in response.text
    assert 'data-line2="USB-C"' in response.text


def test_text_print_remembers_a_label_the_printer_refused(logged_in, monkeypatch):
    """A label that did not come out is the one that gets typed again, so it is
    remembered before the print — and the lists come back with the error."""
    import app.main as main

    _clear_text_prefs()

    async def fake_print(agent, png, copies=1):
        raise main.printer.PrintError("agent unreachable")

    monkeypatch.setattr(main.printer, "print_png", fake_print)
    response = logged_in.post("/text/print", data={"line1": "Fehldruck"})
    assert "error-text" in response.text

    from app import prefs

    assert prefs.get_text_labels() == [["Fehldruck"]]
    assert prefs.get_text_line_history(0) == ["Fehldruck"]
    # without the out-of-band lists the text would only appear after a reload
    assert 'id="history-text-line1" hx-swap-oob="outerHTML"' in response.text
    assert 'data-value="Fehldruck"' in response.text
    _clear_text_prefs()


def test_text_print_without_text_is_refused(logged_in, monkeypatch):
    printed = _stub_printer(monkeypatch)
    response = logged_in.post("/text/print", data={"line1": "  ", "line2": ""})
    assert "error-text" in response.text
    assert printed == []


def test_text_history_keeps_a_repeat_once_and_first(logged_in, monkeypatch):
    _clear_text_prefs()
    _stub_printer(monkeypatch)
    for line1 in ("Kabel", "Schrauben", "Kabel"):
        logged_in.post("/text/print", data={"line1": line1})

    from app import prefs

    assert prefs.get_text_labels() == [["Kabel"], ["Schrauben"]]


def _png_height(content):
    from PIL import Image

    return Image.open(io.BytesIO(content)).height


def test_text_page_offers_both_height_checkboxes(logged_in):
    response = logged_in.get("/text")
    assert 'id="text-keep-height"' in response.text
    assert 'id="text-force-height"' in response.text


def test_text_preview_follows_every_height_mode(logged_in):
    """The preview must show what would be printed, so the mode has to reach
    the renderer — not just the print route."""
    text = {"line1": "Werkstatt", "line2": "Regal 3"}
    heights = {}
    for mode in ("grow", "keep", "force"):
        response = logged_in.get("/text.png", params={**text, "height": mode})
        assert response.status_code == 200
        heights[mode] = _png_height(response.content)
    assert heights["force"] < heights["keep"] < heights["grow"]


def test_text_preview_ignores_a_bogus_height_mode(logged_in):
    """A hand-edited URL must not print something nobody chose."""
    text = {"line1": "Werkstatt", "line2": "Regal 3"}
    bogus = logged_in.get("/text.png", params={**text, "height": "../etc"})
    plain = logged_in.get("/text.png", params=text)
    assert bogus.status_code == 200
    assert bogus.content == plain.content


@pytest.mark.parametrize("mode", ["keep", "force"])
def test_text_print_uses_the_height_mode_and_remembers_it(logged_in, monkeypatch, mode):
    _clear_text_prefs()
    printed = _stub_printer(monkeypatch)

    from app import prefs
    from app.labels import render_text_label_png

    logged_in.post(
        "/text/print",
        data={"line1": "Werkstatt", "line2": "Regal 3", "height_mode": mode},
    )
    assert printed[0][0] == render_text_label_png(["Werkstatt", "Regal 3"], mode)
    assert prefs.get_text_height_mode() == mode

    page = logged_in.get("/text").text
    assert _is_checked(page, "text-keep-height")
    assert _is_checked(page, "text-force-height") is (mode == "force")


def test_text_print_without_a_mode_goes_back_to_growing(logged_in, monkeypatch):
    """The remembered mode follows the label that was actually printed, so
    unticking has to stick as well."""
    _clear_text_prefs()
    _stub_printer(monkeypatch)

    from app import prefs

    logged_in.post("/text/print", data={"line1": "a", "line2": "b", "height_mode": "force"})
    assert prefs.get_text_height_mode() == "force"
    logged_in.post("/text/print", data={"line1": "a", "line2": "b"})
    assert prefs.get_text_height_mode() == "grow"


def test_the_old_two_state_preference_still_reads(logged_in):
    """Anyone who printed with the previous version has text_keep_height in
    prefs.json; that must not silently reset their choice on update."""
    from app import prefs

    _clear_text_prefs()
    data = prefs._read()
    data[prefs.TEXT_KEEP_HEIGHT] = True
    prefs._write(data)
    try:
        assert prefs.get_text_height_mode() == "keep"
        assert _is_checked(logged_in.get("/text").text, "text-keep-height")
    finally:
        _clear_text_prefs()


def test_the_force_row_is_hidden_until_the_box_above_is_ticked(logged_in):
    """It refines the checkbox above it, so on its own it means nothing."""
    _clear_text_prefs()
    assert 'class="force-height-row hidden"' in logged_in.get("/text").text


def test_text_print_requires_login(client):
    response = client.post(
        "/text/print", data={"line1": "x"}, headers={"HX-Request": "true"}
    )
    assert response.status_code == 401
    assert response.headers["HX-Redirect"] == "/login"


# -- the edit page survives a page change -------------------------------------


def _clear_draft():
    from app import draft

    draft.clear()


def _draft_form(**overrides):
    """A filled edit form, the way the browser posts it to /draft."""
    data = {
        "shop": "amazon", "order_no": "028-111", "order_date": "2026-05-20",
        "item_count": "2",
        "item-0-name": "USB Hub", "item-0-description": "7 ports",
        "item-0-quantity": "2", "item-0-price": "16,27",
        "item-0-url": "https://example.com/hub", "item-0-location": "loc1",
        "item-0-labels": ["lab1", "lab2"], "item-0-print": "on",
        "item-1-name": "O-Ring", "item-1-quantity": "1", "item-1-location": "loc2",
        "item-1-qr3": "on",
    }
    data.update(overrides)
    return data


def _stub_homebox_lists(monkeypatch):
    import app.main as main

    async def fake_locations():
        return [{"id": "loc1", "name": "Büro"}, {"id": "loc2", "name": "Keller"}]

    async def fake_labels():
        return [{"id": "lab1", "name": "Elektronik"}, {"id": "lab2", "name": "Klein"}]

    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)
    monkeypatch.setattr(main.homebox, "get_labels", fake_labels)


def test_the_edit_page_comes_back_as_it_was_left(logged_in, monkeypatch):
    """Switching pages used to throw the fetched order away — it only existed
    as the answer to POST /fetch."""
    _clear_draft()
    _stub_homebox_lists(monkeypatch)

    assert logged_in.post("/draft", data=_draft_form()).status_code == 204
    body = logged_in.get("/edit").text

    assert 'value="028-111"' in body and 'value="2026-05-20"' in body
    assert "USB Hub" in body and "7 ports" in body
    assert 'value="2" min="1"' in body  # the corrected quantity
    assert 'value="16.27"' in body
    # per card: its own location, both labels and the checkboxes as they were
    assert '<option value="loc1" selected>Büro</option>' in body
    assert '<option value="loc2" selected>Keller</option>' in body
    assert '<option value="lab1" selected>' in body
    assert '<option value="lab2" selected>' in body
    assert _is_checked(body, "qr3-1") and not _is_checked(body, "qr3-0")
    assert 'name="item-0-print" checked' in body
    assert 'name="item-1-print" checked' not in body  # was not ticked
    _clear_draft()


def test_a_removed_card_stays_removed_without_shifting_the_others(logged_in, monkeypatch):
    """The index is the card's identity in the form, so the gap has to stay."""
    _clear_draft()
    _stub_homebox_lists(monkeypatch)

    form = _draft_form(item_count="3")
    form.pop("item-1-name")  # card 1 was removed in the UI
    form.pop("item-1-location")
    form.pop("item-1-qr3")
    form["item-2-name"] = "Screws"
    logged_in.post("/draft", data=form)

    body = logged_in.get("/edit").text
    assert 'id="item-card-0"' in body and 'id="item-card-2"' in body
    assert 'id="item-card-1"' not in body
    assert 'name="item_count" id="item-count" value="3"' in body
    _clear_draft()


def test_a_created_item_comes_back_as_a_result_card(logged_in, monkeypatch):
    """Otherwise the card would offer itself for creating a second time."""
    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    import app.main as main

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    logged_in.post("/create-item", data=dict(_draft_form(), idx="0"))
    body = logged_in.get("/edit").text
    assert "000-007" in body and 'hx-post="/print"' in body
    assert 'name="item-0-name"' not in body  # not an input card any more
    assert 'name="item-1-name"' in body  # the other one still is

    # a late auto-save (the beacon from the page being left) must not undo it
    logged_in.post("/draft", data=_draft_form())
    body = logged_in.get("/edit").text
    assert "000-007" in body and 'name="item-0-name"' not in body
    _clear_draft()


LP0_MISSING = (
    'Print agent error (HTTP 502): {"detail":"printer error: '
    "[Errno 2] No such file or directory: '/dev/usb/lp0'\"}"
)


def _create_item_with_failing_printer(logged_in, monkeypatch, message=LP0_MISSING):
    """Card 0 created while the printer refuses — the state this all starts in."""
    import app.main as main

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        raise main.printer.PrintError(message)

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    return logged_in.post("/create-item", data=dict(_draft_form(), idx="0")).text


def _status_line(body: str, idx: int = 0) -> str:
    match = re.search(
        rf'<p class="print-status-line" id="print-status-{idx}">(.*?)</p>', body, re.S
    )
    assert match, "the card has no status line"
    return match.group(1)


def test_the_card_has_a_single_place_for_what_printing_did(logged_in, monkeypatch):
    """The automatic print wrote its answer above the controls, a reprint into a
    span behind the button — so a failure and the retry that worked stood on the
    card at the same time. Both belong in the same box."""
    _clear_draft()
    body = _create_item_with_failing_printer(logged_in, monkeypatch)

    assert body.count('id="print-status-0"') == 1
    assert "Druck fehlgeschlagen" in _status_line(body)
    assert body.count("error-text") == 1  # nothing outside that one line
    _clear_draft()


def test_a_reprint_that_worked_replaces_the_failure_for_good(logged_in, monkeypatch):
    """Not only on screen: the failed attempt is in the draft file and would come
    back with the next visit to /edit."""
    import app.main as main
    from app import draft

    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    _create_item_with_failing_printer(logged_in, monkeypatch)
    assert draft.load()["created"]["0"]["print_error"]

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.printer, "print_png", fake_print)
    response = logged_in.post(
        "/print", data={"asset_id": "000-007", "copies": "1", "card_idx": "0"}
    )
    assert "ok-text" in response.text and "error-text" not in response.text

    entry = draft.load()["created"]["0"]
    assert entry["print_error"] == "" and entry["printed"] is True
    body = logged_in.get("/edit").text
    assert "Druck fehlgeschlagen" not in body
    assert "Etikett wurde gedruckt" in _status_line(body)
    _clear_draft()


def test_a_reprint_that_failed_is_remembered_too(logged_in, monkeypatch):
    import app.main as main
    from app import draft

    _clear_draft()
    _stub_homebox_lists(monkeypatch)

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    logged_in.post("/create-item", data=dict(_draft_form(), idx="0"))
    assert draft.load()["created"]["0"]["printed"] is True

    async def failing_print(agent, png, copies=1):
        raise main.printer.PrintError("out of tape")

    monkeypatch.setattr(main.printer, "print_png", failing_print)
    logged_in.post(
        "/print", data={"asset_id": "000-007", "copies": "1", "card_idx": "0"}
    )

    entry = draft.load()["created"]["0"]
    assert entry["printed"] is False and entry["print_error"] == "out of tape"
    _clear_draft()


def test_a_reprint_remembers_the_layout_it_printed(logged_in, monkeypatch):
    """The result card may change the count before it reprints. Coming back to
    /edit with the boxes of the first label would leave "Etikett wurde gedruckt"
    standing next to a label that was never printed."""
    import app.main as main
    from app import draft

    _clear_draft()
    _stub_homebox_lists(monkeypatch)

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    logged_in.post("/create-item", data=dict(_draft_form(), idx="0"))
    assert draft.load()["created"]["0"]["qr_per_row"] == 2

    logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "show_text": "true",
        "qr_per_row": "3", "card_idx": "0",
    })
    entry = draft.load()["created"]["0"]
    # show_text came with it, but three codes leave no room for the id.
    assert entry["qr_per_row"] == 3 and entry["show_asset_id"] is False

    body = logged_in.get("/edit").text
    assert 'id="qr3-0" checked' in body
    assert "?text=0&count=3" in body
    _clear_draft()


def test_a_reprint_with_no_printer_replaces_the_earlier_success(logged_in, monkeypatch):
    """The label came out at creation time; by the time it is reprinted the
    printer is gone. The status line says so, and the draft has to as well —
    otherwise the next reload of /edit brings "Etikett wurde gedruckt" back,
    next to the boxes this attempt has meanwhile changed."""
    import app.main as main
    from app import draft

    _clear_draft()
    _stub_homebox_lists(monkeypatch)

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)
    logged_in.post("/create-item", data=dict(_draft_form(), idx="0"))
    assert draft.load()["created"]["0"]["printed"] is True

    monkeypatch.setattr(main.agents, "selected", lambda request, printers=None: None)
    response = logged_in.post("/print", data={
        "asset_id": "000-007", "copies": "1", "qr_per_row": "3", "card_idx": "0",
    })
    assert "Kein Drucker" in response.text

    entry = draft.load()["created"]["0"]
    assert entry["printed"] is False
    assert entry["print_error"] == main.printer.NO_PRINTER
    body = logged_in.get("/edit").text
    assert "Etikett wurde gedruckt" not in body
    assert 'id="qr3-0" checked' in body  # the layout this attempt asked for
    _clear_draft()


def test_a_card_index_from_a_replaced_page_writes_nowhere(logged_in, monkeypatch):
    """The index only says where the button was, the asset id says which item —
    and only the asset id can be trusted after the page was rebuilt."""
    import app.main as main
    from app import draft

    _clear_draft()
    _create_item_with_failing_printer(logged_in, monkeypatch)

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.printer, "print_png", fake_print)
    logged_in.post(
        "/print", data={"asset_id": "000-999", "copies": "1", "card_idx": "0"}
    )

    assert draft.load()["created"]["0"]["print_error"]  # untouched
    _clear_draft()


def test_a_printer_that_is_not_plugged_in_gets_a_sentence(logged_in, monkeypatch):
    """The agent hands the OS error through verbatim; the everyday cause deserves
    words, with the technical wording kept behind it."""
    _clear_draft()
    body = _status_line(_create_item_with_failing_printer(logged_in, monkeypatch))

    assert "Drucker nicht angeschlossen oder ausgeschaltet" in body
    assert "/dev/usb/lp0" in body  # still there, as the detail
    _clear_draft()


def test_an_unknown_print_error_stays_word_for_word(logged_in, monkeypatch):
    """Guessing wrong is worse than not guessing: an unrecognised message is the
    only clue there is."""
    _clear_draft()
    body = _status_line(
        _create_item_with_failing_printer(logged_in, monkeypatch, "cover is open")
    )

    assert "Druck fehlgeschlagen: cover is open" in body
    assert "hint" not in body  # nothing was moved to the back
    _clear_draft()


def test_a_new_fetch_replaces_the_stored_page(logged_in, monkeypatch):
    import app.main as main
    from app import draft
    from app.models import Order, OrderItemDraft

    _stub_homebox_lists(monkeypatch)
    logged_in.post("/draft", data=_draft_form())
    assert draft.load() is not None

    class FakeScraper:
        async def fetch_order(self, order_no):
            return Order(shop=main.Shop.amazon, order_no=order_no,
                         items=[OrderItemDraft(name="Something else")])

    monkeypatch.setattr(main, "get_scraper", lambda shop: FakeScraper())
    logged_in.post("/fetch", data={"shop": "amazon", "order_no": "028-222"})
    assert draft.load() is None  # the browser writes the new state back on load
    _clear_draft()


def test_the_nav_only_links_to_an_order_being_edited(logged_in, monkeypatch):
    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    assert 'href="/edit"' not in logged_in.get("/").text

    logged_in.post("/draft", data=_draft_form())
    assert 'href="/edit"' in logged_in.get("/").text  # from every page
    assert 'href="/edit"' in logged_in.get("/settings").text
    _clear_draft()
    assert 'href="/edit"' not in logged_in.get("/").text


def test_edit_without_a_stored_page_goes_to_the_start(logged_in):
    _clear_draft()
    response = logged_in.get("/edit")
    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_draft_routes_require_login(client):
    assert client.get("/edit").status_code == 303
    assert client.post("/draft", data={"item_count": "0"}).status_code == 303


# -- entering items by hand, as a series ---------------------------------------


def _clear_manual():
    from app import draft

    draft.clear(draft.MANUAL)


def _manual_form(**overrides):
    """The form of the manual page, the way the browser posts it — the hidden
    mode field is what sends it to its own store."""
    data = {
        "mode": "manual", "shop": "Flohmarkt", "order_no": "", "order_date": "",
        "item_count": "1",
        "item-0-name": "Kugellager 608", "item-0-description": "8x22x7",
        "item-0-quantity": "10", "item-0-price": "0,55",
        "item-0-location": "loc2", "item-0-labels": ["lab1"],
        "item-0-print": "on",
    }
    data.update(overrides)
    return data


def test_manual_entry_has_its_own_nav_entry_after_the_new_order(logged_in):
    """It was a subtle link under the fetch form, reachable only from there."""
    nav = logged_in.get("/").text
    assert nav.index('href="/"') < nav.index('href="/manual"')
    assert nav.index('href="/manual"') < nav.index('href="/label"')
    assert "Manuell" in nav


def test_manual_entry_is_named_in_both_languages():
    import json

    from app.main import BASE_DIR

    for lang in ("de", "en"):
        strings = json.loads((BASE_DIR / "locales" / f"{lang}.json").read_text("utf-8"))
        for key in ("nav_manual", "manual_title", "manual_subtitle", "manual_reset",
                    "manual_continue"):
            assert strings[key]
        assert "manual_link" not in strings  # the old link on the start page


def test_the_start_page_no_longer_links_to_manual_entry(logged_in):
    """The nav entry replaced it, and with it the shop it used to carry over."""
    import app.main as main

    below_the_nav = logged_in.get("/").text.split("</nav>")[1]
    assert 'href="/manual"' not in below_the_nav
    script = (main.BASE_DIR / "static" / "app.js").read_text(encoding="utf-8")
    assert "withSelectedShop" not in script


def test_the_manual_page_types_the_shop_instead_of_picking_it(logged_in, monkeypatch):
    """Nothing was fetched here, so there is no list of shops to choose from —
    and the four the scrapers know are not what a hand-entered item comes
    from."""
    _clear_manual()
    _stub_homebox_lists(monkeypatch)

    body = logged_in.get("/manual").text
    assert 'id="shop-select"' not in body and 'id="shop-custom"' not in body
    assert '<input class="input" type="text" name="shop" id="shop-text"' in body
    # the rest of the order row is the known one
    assert 'name="order_no"' in body and 'name="order_date"' in body
    assert 'name="mode" value="manual"' in body


def test_the_manual_page_comes_back_with_everything_that_was_typed(
    logged_in, monkeypatch
):
    """A series is small changes to the last item, so nothing may be lost by
    leaving the page."""
    _clear_manual()
    _stub_homebox_lists(monkeypatch)

    assert logged_in.post("/draft", data=_manual_form()).status_code == 204
    body = logged_in.get("/manual").text

    assert 'value="Flohmarkt"' in body
    assert "Kugellager 608" in body and "8x22x7" in body
    assert 'value="10" min="1"' in body and 'value="0.55"' in body
    assert '<option value="loc2" selected>Keller</option>' in body
    assert '<option value="lab1" selected>' in body
    _clear_manual()


def test_the_manual_page_and_a_fetched_order_do_not_displace_each_other(
    logged_in, monkeypatch
):
    """One draft for both would mean every fetch throws a half-finished series
    away, and opening the manual page throws the order away."""
    _clear_draft()
    _clear_manual()
    _stub_homebox_lists(monkeypatch)

    logged_in.post("/draft", data=_manual_form())
    # The nav link to an order is offered while there is one, and a series is
    # not one: with only the manual page filled in there is nothing to go back
    # to.
    assert 'href="/edit"' not in logged_in.get("/manual").text

    logged_in.post("/draft", data=_draft_form())
    manual = logged_in.get("/manual").text
    assert "Kugellager 608" in manual and "USB Hub" not in manual

    order = logged_in.get("/edit").text
    assert "USB Hub" in order and "Kugellager 608" not in order
    _clear_draft()
    _clear_manual()


def test_creating_a_manual_item_leaves_the_next_card_filled_in(logged_in, monkeypatch):
    """The point of the page: create one, change what differs, create the next.
    The result card is followed by an input card with the same values, and the
    form has room for it."""
    _clear_manual()
    _stub_homebox_lists(monkeypatch)
    import app.main as main

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    async def fake_print(agent, png, copies=1):
        return {"status": "printed"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    monkeypatch.setattr(main.printer, "print_png", fake_print)

    body = logged_in.post("/create-item", data=dict(_manual_form(), idx="0")).text

    assert 'id="item-card-0"' in body and "000-007" in body  # the result card
    assert 'id="item-card-1"' in body  # and the next one to fill in
    assert "Kugellager 608" in body and 'value="0.55"' in body
    assert '<option value="loc2" selected>Keller</option>' in body
    assert '<option value="lab1" selected>' in body
    assert 'name="item_count" id="item-count" value="2"' in body
    assert 'hx-swap-oob="true"' in body  # it sits outside the swapped card
    _clear_manual()


def test_an_order_item_is_created_without_a_card_for_the_next_one(
    logged_in, monkeypatch
):
    """An order has as many items as it has — only a manual series carries on."""
    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    import app.main as main

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    body = logged_in.post("/create-item", data=dict(_draft_form(), idx="0")).text
    assert "000-007" in body
    assert 'name="item-1-name"' not in body
    _clear_draft()


def test_the_manual_page_offers_a_card_again_after_everything_was_created(
    logged_in, monkeypatch
):
    """Coming back to a series whose last card was created must not leave the
    page with nothing to type into."""
    _clear_manual()
    _stub_homebox_lists(monkeypatch)
    import app.main as main

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    logged_in.post("/create-item", data=dict(_manual_form(), idx="0"))

    body = logged_in.get("/manual").text
    assert 'id="item-card-0"' in body and "000-007" in body  # still the result
    assert 'name="item-1-name"' in body  # the next item, prefilled
    assert "Kugellager 608" in body
    assert 'name="item_count" id="item-count" value="2"' in body
    _clear_manual()


def test_the_next_card_keeps_the_location_the_item_was_filed_under(
    logged_in, monkeypatch
):
    """A location typed into the "+ new location" box is resolved while the
    item is created, and the <select> beside it still says nothing. Rebuilding
    the next card from the stored form alone sent the following item somewhere
    else — so where it really went is remembered."""
    _clear_manual()
    _stub_homebox_lists(monkeypatch)
    import app.main as main

    async def fake_location(name):
        return {"id": "loc9", "name": name}

    async def fake_locations():
        # Homebox knows it from the moment it is created, so the card can
        # offer it — the question is only which one the card picks.
        return [{"id": "loc1", "name": "Büro"}, {"id": "loc2", "name": "Keller"},
                {"id": "loc9", "name": "Regal 7"}]

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "get_or_create_location", fake_location)
    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)
    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    form = _manual_form(idx="0")
    form["item-0-location"] = ""
    form["item-0-newloc"] = "Regal 7"
    logged_in.post("/create-item", data=form)

    body = logged_in.get("/manual").text
    assert 'name="item-1-location"' in body
    assert '<option value="loc9" selected>' in body, "the shelf it actually went to"
    _clear_manual()


def test_a_long_series_only_shows_its_recent_items(logged_in, monkeypatch):
    """Every result card asks the server for its label image again, so a series
    of fifty would grow slower with each item. The recent ones are the receipts
    anyone looks at; the page says how many it is not showing."""
    _clear_manual()
    _stub_homebox_lists(monkeypatch)
    import app.main as main
    from app import draft
    from app.models import OrderItemDraft

    total = 12
    logged_in.post("/draft", data=_manual_form(item_count=str(total)))
    for idx in range(total):
        draft.mark_created(
            idx,
            {"draft": OrderItemDraft(name=f"Teil {idx}"),
             "item": {"id": f"i{idx}", "assetId": f"000-{idx:03d}"},
             "location_id": "loc2"},
            draft.MANUAL,
        )

    body = logged_in.get("/manual").text
    assert body.count('class="card result-card') <= main.MANUAL_RESULTS_SHOWN
    assert "000-011" in body, "the newest is shown"
    assert "000-000" not in body, "the oldest is not"
    assert "ausgeblendet" in body, "and the page says so"
    assert 'name="item-12-name"' in body, "the next item is still there to type"
    _clear_manual()


def test_clearing_the_fields_empties_only_the_manual_page(logged_in, monkeypatch):
    _clear_draft()
    _clear_manual()
    _stub_homebox_lists(monkeypatch)
    logged_in.post("/draft", data=_draft_form())
    logged_in.post("/draft", data=_manual_form())

    response = logged_in.post("/manual/reset")
    assert response.status_code == 303 and response.headers["location"] == "/manual"

    body = logged_in.get("/manual").text
    assert "Kugellager 608" not in body
    assert 'id="item-card-0"' in body  # one empty card to start over with
    assert "USB Hub" in logged_in.get("/edit").text
    _clear_draft()


def test_the_reset_button_is_not_the_forms_default_button(logged_in, monkeypatch):
    """It was the first submit button in the form, and that is the button Enter
    presses — typing a price and hitting Enter cleared the whole series. It
    sends the form from script now, so Enter creates the item instead."""
    import app.main as main

    _stub_homebox_lists(monkeypatch)
    body = logged_in.get("/manual").text
    assert 'type="button" onclick="resetManual()"' in body
    assert "formaction=" not in body, "a second submit button is the trap itself"

    script = (main.BASE_DIR / "static" / "app.js").read_text(encoding="utf-8")
    assert "function resetManual" in script
    # Called off, and only once the save already on its way has arrived — that
    # one would otherwise land after the reset and put the series back.
    assert "saveDraft.off" in script
    assert "saveDraft.sending" in script


def test_a_reprint_from_a_manual_result_page_writes_to_the_manual_draft(
    logged_in, monkeypatch
):
    """The result page has no form around its cards, so the mode the edit page
    carries in a hidden field has to reach /print another way."""
    _clear_draft()
    _clear_manual()
    _stub_homebox_lists(monkeypatch)
    import app.main as main

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    body = logged_in.post("/create", data=_manual_form()).text
    assert """hx-vals='{"mode": "manual"}'""" in body
    assert 'href="/manual"' in body  # back to the series, not on to a new order

    from app import draft

    assert draft.load(draft.MANUAL)["created"]["0"]["asset_id"] == "000-007"
    assert draft.load() is None  # and nothing landed in the order draft
    _clear_manual()


# -- what was typed into a field before ---------------------------------------


def test_a_field_history_keeps_the_newest_first_without_duplicates(tmp_path, monkeypatch):
    from app import prefs
    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    for asset_id in ("000-001", "000-002", "000-001"):
        prefs.remember_asset_ref(asset_id)
    assert _asset_values() == ["000-001", "000-002"]

    for n in range(12):
        prefs.remember_asset_ref(f"000-{n:03d}")
    history = _asset_values()
    assert len(history) == prefs.HISTORY_MAX
    assert history[0] == "000-011"  # the last one entered is on top


def _asset_values() -> list[str]:
    """The stored asset IDs without their notes, newest first."""
    from app import prefs

    return [entry["value"] for entry in prefs.get_asset_refs()]


def _rendered_history(body: str, field: str) -> list[str]:
    """The values of one field's list, in the order the page shows them."""
    import re

    block = body.split(f'id="history-{field}"')[1].split("</div>\n</div>")[0]
    return re.findall(r'data-value="([^"]*)"', block)


def test_the_newest_entry_is_rendered_at_the_top(logged_in):
    """What the list looks like on the page, not just what is stored: the value
    entered last has to be the first one offered."""
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)
    for asset_id in ("000-460", "000-641", "000-632", "000-629"):
        logged_in.post("/label/resolve", data={"link": asset_id})

    shown = _rendered_history(logged_in.get("/label").text, "label-link")
    assert shown == ["000-629", "000-632", "000-641", "000-460"]
    _clear_prefs(prefs.ASSET_REFS)


def test_the_newest_order_number_is_rendered_at_the_top(logged_in, monkeypatch):
    import app.main as main
    from app import prefs
    from app.scrapers.base import ScrapeError

    _clear_prefs(prefs.ORDERS)

    class DeadScraper:  # the numbers are remembered either way now
        async def fetch_order(self, order_no):
            raise ScrapeError("nope")

    monkeypatch.setattr(main, "get_scraper", lambda shop: DeadScraper())
    for number in ("028-111", "028-222", "028-333"):
        logged_in.post("/fetch", data={"shop": "amazon", "order_no": number})

    shown = _rendered_history(logged_in.get("/").text, "order-no")
    assert shown == ["028-333", "028-222", "028-111"]
    _clear_prefs(prefs.ORDERS)


def test_the_shop_starts_where_the_last_order_came_from(logged_in, monkeypatch):
    import app.main as main
    from app import prefs
    from app.scrapers.base import ScrapeError

    _clear_prefs(prefs.ORDERS)
    assert _is_checked(logged_in.get("/").text, "shop-amazon")  # nothing yet

    class DeadScraper:
        async def fetch_order(self, order_no):
            raise ScrapeError("nope")

    monkeypatch.setattr(main, "get_scraper", lambda shop: DeadScraper())
    logged_in.post("/fetch", data={"shop": "banggood", "order_no": "116598360"})

    body = logged_in.get("/").text
    assert _is_checked(body, "shop-banggood")
    assert not _is_checked(body, "shop-amazon")
    _clear_prefs(prefs.ORDERS)


def test_a_reference_homebox_could_not_answer_for_is_remembered_as_typed(
    logged_in, monkeypatch
):
    """The input was usable, only Homebox was not — worth offering again. A
    typo, which the app rejects itself, is not."""
    import app.main as main
    from app import prefs
    from app.homebox import HomeboxError

    _clear_prefs(prefs.ASSET_REFS)

    async def fake_get_item(item_id):
        raise HomeboxError("connection refused")

    monkeypatch.setattr(main.homebox, "get_item", fake_get_item)
    url = "https://box.example.com/item/a23e834c-861a-4b2c-8f0e-1234567890ab"
    response = logged_in.post("/label/resolve", data={"link": url})
    assert "banner-error" in response.text
    assert _asset_values() == [url]
    assert 'id="history-label-link" hx-swap-oob="outerHTML"' in response.text

    logged_in.post("/label/resolve", data={"link": "not an id"})
    assert _asset_values() == [url]  # the typo stayed out
    _clear_prefs(prefs.ASSET_REFS)


def test_the_copy_count_starts_where_it_was_left(logged_in, monkeypatch):
    from app import prefs

    _clear_prefs(prefs.LAST_COPIES)
    _stub_printer(monkeypatch)

    logged_in.post("/text/print", data={"line1": "Kabel", "copies": "4"})
    logged_in.post("/print", data={"asset_id": "000-007", "copies": "2"})

    assert 'id="text-copies" value="4"' in logged_in.get("/text").text
    reprint = logged_in.post("/label/resolve", data={"link": "000-007"}).text
    assert 'name="copies" value="2"' in reprint
    _clear_prefs(prefs.LAST_COPIES)
    _clear_text_prefs()


def test_an_order_number_is_remembered_with_its_shop(tmp_path, monkeypatch):
    """The same number at another shop is a different order, and picking one
    has to bring its shop along."""
    from app import prefs
    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    prefs.remember_order("amazon", "028-111")
    prefs.remember_order("banggood", "028-111")
    assert prefs.get_orders() == [
        {"shop": "banggood", "order_no": "028-111"},
        {"shop": "amazon", "order_no": "028-111"},
    ]


def test_an_unknown_shop_in_prefs_does_not_break_the_start_page(logged_in):
    """A shop dropped from the app must not take the page down with it."""
    from app import prefs

    _clear_prefs(prefs.ORDERS)
    data = prefs._read()
    data[prefs.ORDERS] = [{"shop": "gone", "order_no": "1"}, {"shop": "temu", "order_no": "2"}]
    prefs._write(data)
    try:
        body = logged_in.get("/").text
        assert 'data-shop="temu"' in body
        assert 'data-shop="gone"' not in body
    finally:
        _clear_prefs(prefs.ORDERS)


def test_fetching_an_order_puts_the_number_in_the_history(logged_in, monkeypatch):
    import app.main as main
    from app import prefs
    from app.models import Order, OrderItemDraft

    _clear_prefs(prefs.ORDERS)

    class FakeScraper:
        async def fetch_order(self, order_no):
            return Order(shop=main.Shop.amazon, order_no=order_no,
                         items=[OrderItemDraft(name="Thing")])

    async def fake_empty():
        return []

    monkeypatch.setattr(main, "get_scraper", lambda shop: FakeScraper())
    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    logged_in.post("/fetch", data={"shop": "amazon", "order_no": "028-1674448-8402738"})
    assert prefs.get_orders()[0] == {"shop": "amazon", "order_no": "028-1674448-8402738"}

    body = logged_in.get("/").text
    assert 'data-value="028-1674448-8402738"' in body
    assert 'data-shop="amazon"' in body  # a click sets the shop as well
    _clear_prefs(prefs.ORDERS)


def test_a_failed_fetch_is_remembered_too(logged_in, monkeypatch):
    """Expired cookies are exactly when the same number is needed again right
    away — so it is remembered before the attempt, not after it."""
    import app.main as main
    from app import prefs
    from app.scrapers.base import SessionExpired

    _clear_prefs(prefs.ORDERS)

    class ExpiredScraper:
        async def fetch_order(self, order_no):
            raise SessionExpired(main.Shop.amazon)

    monkeypatch.setattr(main, "get_scraper", lambda shop: ExpiredScraper())
    response = logged_in.post(
        "/fetch", data={"shop": "amazon", "order_no": "028-999"}
    )
    assert "Cookies" in response.text or "cookie" in response.text.lower()
    assert prefs.get_orders()[0] == {"shop": "amazon", "order_no": "028-999"}
    # and the start page offers it straight away
    assert 'data-value="028-999"' in logged_in.get("/").text
    _clear_prefs(prefs.ORDERS)


def test_resolving_a_label_remembers_the_asset_id(logged_in):
    """The resolved ID is kept, not the pasted link — short and re-resolvable.
    The refreshed list rides back out of band, so it is there without a reload."""
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)
    response = logged_in.post(
        "/label/resolve", data={"link": "https://box.example.com/a/000-629"}
    )
    assert _asset_values() == ["000-629"]
    assert 'id="history-label-link" hx-swap-oob="outerHTML"' in response.text
    assert 'data-value="000-629"' in response.text

    assert 'data-target="label-link"' in logged_in.get("/label").text
    _clear_prefs(prefs.ASSET_REFS)


def test_a_rejected_label_reference_is_not_remembered(logged_in):
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)
    logged_in.post("/label/resolve", data={"link": "not an id"})
    assert _asset_values() == []


def test_a_created_item_lands_in_the_reprint_history_with_its_name(
    logged_in, monkeypatch
):
    """The reprint page used to fill only from typing into it, so an ID created
    the normal way never appeared there. Not printing the label right away is
    exactly the case a reprint is for, so it counts too."""
    import app.main as main
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)
    _clear_draft()

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-629"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    logged_in.post("/create-item", data={  # no item-1-print
        "idx": "1", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "2", "item-1-name": "USB-C Kabel 2 m", "item-1-quantity": "1",
    })
    assert prefs.get_asset_refs() == [{"value": "000-629", "note": "USB-C Kabel 2 m"}]

    page = logged_in.get("/label").text
    assert 'data-value="000-629"' in page
    assert "USB-C Kabel 2 m" in page  # the name is what tells the IDs apart
    _clear_prefs(prefs.ASSET_REFS)
    _clear_draft()


def test_a_refused_print_still_remembers_the_asset_id(logged_in, monkeypatch):
    """The attempt, not the success — a label the agent refused is the one that
    gets printed again in a moment."""
    import app.main as main
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)

    async def refuse(agent, png, copies=1):
        raise main.printer.PrintError("agent not reachable")

    monkeypatch.setattr(main.printer, "print_png", refuse)
    response = logged_in.post("/print", data={"asset_id": "000-042", "copies": "1"})
    assert "error-text" in response.text
    assert _asset_values() == ["000-042"]
    _clear_prefs(prefs.ASSET_REFS)


def test_a_reprint_keeps_the_name_and_moves_the_id_up(logged_in, monkeypatch):
    """/print knows only the ID, so it must not wipe the name stored when the
    item was created — and the ID must not end up in the list twice."""
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)
    _stub_printer(monkeypatch)
    prefs.remember_asset_ref("000-629", "USB-C Kabel 2 m")
    prefs.remember_asset_ref("000-630", "Schrumpfschlauch-Set")

    logged_in.post("/print", data={"asset_id": "000-629", "copies": "1"})
    assert prefs.get_asset_refs() == [
        {"value": "000-629", "note": "USB-C Kabel 2 m"},
        {"value": "000-630", "note": "Schrumpfschlauch-Set"},
    ]
    _clear_prefs(prefs.ASSET_REFS)


def test_ids_stored_before_the_names_still_show_up(logged_in):
    """An existing prefs.json holds bare strings — it keeps its list."""
    from app import prefs

    data = prefs._read()
    data[prefs.ASSET_REFS] = ["000-460", "000-641"]
    prefs._write(data)

    shown = _rendered_history(logged_in.get("/label").text, "label-link")
    assert shown == ["000-460", "000-641"]

    prefs.remember_asset_ref("000-641")  # and they take part in the reordering
    assert _asset_values() == ["000-641", "000-460"]
    _clear_prefs(prefs.ASSET_REFS)


def test_creating_a_whole_order_fills_the_list_without_growing_it(
    logged_in, monkeypatch
):
    import app.main as main
    from app import prefs

    _clear_prefs(prefs.ASSET_REFS)
    _clear_draft()
    _stub_homebox_lists(monkeypatch)
    _stub_printer(monkeypatch)
    asset_ids = iter(["000-001", "000-002"])

    async def fake_create_item(item_draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": next(asset_ids)}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    for n in range(9):
        prefs.remember_asset_ref(f"000-9{n:02d}")

    logged_in.post("/create", data=_draft_form())
    history = _asset_values()
    assert history[:2] == ["000-002", "000-001"]  # the last card is on top
    assert len(history) == prefs.HISTORY_MAX
    _clear_prefs(prefs.ASSET_REFS)
    _clear_draft()


def test_printing_text_fills_both_line_histories(logged_in, monkeypatch):
    """Per line, on top of the pair chips: line 1 can then be combined with a
    new second line instead of only reprinting the whole label."""
    _clear_text_prefs()
    _stub_printer(monkeypatch)

    from app import prefs

    logged_in.post("/text/print", data={"line1": "Werkstatt", "line2": "Regal 3"})
    response = logged_in.post("/text/print", data={"line1": "Keller", "line2": "Fach 2"})

    assert prefs.get_text_line_history(0) == ["Keller", "Werkstatt"]
    assert prefs.get_text_line_history(1) == ["Fach 2", "Regal 3"]
    # both lists come back with the print response, so no reload is needed
    assert 'id="history-text-line1" hx-swap-oob="outerHTML"' in response.text
    assert 'id="history-text-line2" hx-swap-oob="outerHTML"' in response.text
    # and the whole-label chips are untouched
    assert prefs.get_text_labels()[0] == ["Keller", "Fach 2"]

    body = logged_in.get("/text").text
    assert 'data-target="text-line1" data-value="Keller"' in body
    assert 'data-target="text-line2" data-value="Fach 2"' in body
    assert 'data-line1="Keller"' in body  # the pair chip is still there
    _clear_text_prefs()


def test_fetch_crash_shows_error_banner_not_500(logged_in, monkeypatch):
    """Unexpected scraper exceptions must render an error banner, not a 500."""
    import app.main as main

    class ExplodingScraper:
        async def fetch_order(self, order_no):
            raise RuntimeError("boom")

    monkeypatch.setattr(main, "get_scraper", lambda shop: ExplodingScraper())
    response = logged_in.post(
        "/fetch", data={"shop": "amazon", "order_no": "028-1674448-8402738"}
    )
    assert response.status_code == 200
    assert "boom" in response.text


def test_shutdown_agent_reports_success(logged_in, monkeypatch):
    """The Pi is headless — the settings page must be able to power it down."""
    import app.main as main

    called = {}

    async def fake_shutdown(agent):
        called["yes"] = True
        return {"status": "shutting_down"}

    monkeypatch.setattr(main.printer, "shutdown", fake_shutdown)
    response = logged_in.post("/settings/printers/default/shutdown")
    assert response.status_code == 200
    assert called == {"yes": True}
    assert "fährt herunter" in response.text  # German default


def test_shutdown_agent_shows_error_instead_of_500(logged_in, monkeypatch):
    import app.main as main

    async def fake_shutdown(agent):
        raise main.printer.PrintError("Print agent unreachable")

    monkeypatch.setattr(main.printer, "shutdown", fake_shutdown)
    response = logged_in.post("/settings/printers/default/shutdown")
    assert response.status_code == 200
    assert "error-text" in response.text
    assert "unreachable" in response.text


def test_shutdown_agent_requires_login(client):
    response = client.post("/settings/printers/default/shutdown", headers={"HX-Request": "true"})
    assert response.status_code == 401
    assert response.headers["HX-Redirect"] == "/login"


def test_settings_page_offers_the_shutdown_button(logged_in, monkeypatch):
    import app.main as main

    async def fake_status():
        return None

    async def fake_health(agent):
        return {"ok": True, "dry_run": False}

    monkeypatch.setattr(main.homebox, "status", fake_status)
    monkeypatch.setattr(main.printer, "health", fake_health)
    response = logged_in.get("/settings")
    assert 'hx-post="/settings/printers/default/shutdown"' in response.text
    assert "hx-confirm=" in response.text  # never power off on a stray click


def test_agent_status_fragment_keeps_polling_itself(logged_in, monkeypatch):
    """The settings page must recover on its own after the Pi is switched back
    on, so the swapped-in fragment has to carry the poll trigger again."""
    import app.main as main

    async def fake_health(agent):
        return {"ok": True, "dry_run": False}

    monkeypatch.setattr(main.printer, "health", fake_health)
    response = logged_in.get("/settings/printers/default/status")
    assert response.status_code == 200
    assert 'hx-get="/settings/printers/default/status"' in response.text
    assert 'hx-trigger="every 10s"' in response.text
    assert "status-dot ok" in response.text


def test_agent_status_fragment_shows_the_pi_as_down(logged_in, monkeypatch):
    import app.main as main

    async def fake_health(agent):
        return {"ok": False, "error": "Connection refused"}

    monkeypatch.setattr(main.printer, "health", fake_health)
    response = logged_in.get("/settings/printers/default/status")
    assert "status-dot err" in response.text
    assert "Connection refused" in response.text


def test_agent_status_fragment_requires_login(client):
    response = client.get("/settings/printers/default/status", headers={"HX-Request": "true"})
    assert response.status_code == 401


def test_agent_status_fragment_is_never_cached(logged_in, monkeypatch):
    """A polled fragment served from the browser cache would show a stale Pi."""
    import app.main as main

    async def fake_health(agent):
        return {"ok": True, "dry_run": False}

    monkeypatch.setattr(main.printer, "health", fake_health)
    response = logged_in.get("/settings/printers/default/status")
    assert response.headers["cache-control"] == "no-store"


def test_settings_page_does_not_wait_for_the_pi(logged_in, monkeypatch):
    """With the Pi off the health check burns its full timeout, so the page
    load must not touch it — the row fetches its own state afterwards."""
    import app.main as main

    async def fake_status():
        return None

    async def exploding_health(agent):
        raise AssertionError("settings page must not block on the print agent")

    monkeypatch.setattr(main.homebox, "status", fake_status)
    monkeypatch.setattr(main.printer, "health", exploding_health)

    response = logged_in.get("/settings")
    assert response.status_code == 200
    assert 'hx-trigger="load, every 10s"' in response.text  # asks right away
    assert "status-dot pending" in response.text


def test_settings_page_waits_for_neither_connection(logged_in, monkeypatch):
    """Both checks talk to hosts that may be down, and a dead host answers with
    nothing — the page must not sit out either timeout."""
    import app.main as main

    async def exploding_status():
        raise AssertionError("settings page must not block on Homebox")

    async def exploding_health(agent):
        raise AssertionError("settings page must not block on the print agent")

    monkeypatch.setattr(main.homebox, "status", exploding_status)
    monkeypatch.setattr(main.printer, "health", exploding_health)

    response = logged_in.get("/settings")
    assert response.status_code == 200
    assert response.text.count("status-dot pending") == 2
    assert 'hx-get="/settings/homebox-status"' in response.text


def test_homebox_status_fragment_keeps_polling_when_connected(logged_in, monkeypatch):
    """A green row that stops asking shows a state that is minutes old. The
    check reuses the cached token, so it is cheap enough to keep running."""
    import app.main as main

    async def fake_status():
        return None

    monkeypatch.setattr(main.homebox, "status", fake_status)
    response = logged_in.get("/settings/homebox-status")
    assert response.status_code == 200
    assert "status-dot ok" in response.text
    assert 'hx-trigger="every 30s"' in response.text
    assert response.headers["cache-control"] == "no-store"


def test_homebox_status_fragment_retries_while_broken(logged_in, monkeypatch):
    import app.main as main

    async def failing_status():
        raise main.HomeboxError("Homebox unreachable: timed out")

    monkeypatch.setattr(main.homebox, "status", failing_status)
    response = logged_in.get("/settings/homebox-status")
    assert "status-dot err" in response.text
    assert "timed out" in response.text
    assert 'hx-trigger="every 30s"' in response.text  # recovers on its own


def test_homebox_status_fragment_requires_login(client):
    response = client.get("/settings/homebox-status", headers={"HX-Request": "true"})
    assert response.status_code == 401


def test_agent_row_clears_the_shutdown_note_once_the_pi_is_down(logged_in, monkeypatch):
    """Otherwise "Pi is shutting down" is still on screen next to a Pi that is
    long back up — the note is only true until the Pi is actually gone."""
    import app.main as main

    async def down(agent):
        return {"ok": False, "error": "Connection refused"}

    async def up(agent):
        return {"ok": True, "dry_run": False}

    monkeypatch.setattr(main.printer, "health", down)
    gone = logged_in.get("/settings/printers/default/status")
    assert 'id="shutdown-status-default" hx-swap-oob="true"' in gone.text

    monkeypatch.setattr(main.printer, "health", up)
    alive = logged_in.get("/settings/printers/default/status")
    # still shutting down: the agent answers, so the note has to stay
    assert "hx-swap-oob" not in alive.text


def test_agent_controls_are_hidden_while_the_pi_does_not_answer(logged_in, monkeypatch):
    """Test print and shutdown can only fail while the agent is unreachable."""
    import app.main as main

    async def down(agent):
        return {"ok": False, "error": "Connection refused"}

    async def up(agent):
        return {"ok": True, "dry_run": False}

    monkeypatch.setattr(main.printer, "health", down)
    assert "agent-offline" in logged_in.get("/settings/printers/default/status").text

    monkeypatch.setattr(main.printer, "health", up)
    assert "agent-offline" not in logged_in.get("/settings/printers/default/status").text

    # unknown state on page load counts as offline — no flash of dead buttons
    async def exploding(agent):
        raise AssertionError("page must not block on the agent")

    async def fake_status():
        return None

    monkeypatch.setattr(main.printer, "health", exploding)
    monkeypatch.setattr(main.homebox, "status", fake_status)
    page = logged_in.get("/settings").text
    assert 'class="status-row agent-offline"' in page
    assert page.count("agent-actions") == 2  # button row + hint follow the rule


# -- shop sessions on their own page -------------------------------------------


def test_the_shop_sessions_have_their_own_page(logged_in):
    page = logged_in.get("/cookies")
    assert page.status_code == 200
    assert 'action="/cookies/amazon"' in page.text
    assert page.text.count("cookies_json") == 4  # one form per shop


def test_the_settings_page_no_longer_holds_the_cookies(logged_in, monkeypatch):
    """Two things that are used at completely different moments: a session
    expires every few weeks, the settings are set up once."""
    import app.main as main

    async def fake_status():
        return None

    monkeypatch.setattr(main.homebox, "status", fake_status)
    page = logged_in.get("/settings").text
    assert "cookies_json" not in page
    assert 'href="/cookies"' in page  # but it is one click away, from every page


def test_the_sessions_entry_sits_before_the_settings(logged_in):
    nav = logged_in.get("/").text
    assert nav.index('href="/cookies"') < nav.index('href="/settings"')
    assert nav.index('href="/text"') < nav.index('href="/cookies"')


def test_importing_cookies_lands_back_on_that_page(logged_in):
    export = '[{"name": "session-id", "value": "abc", "domain": ".amazon.de"}]'
    response = logged_in.post("/cookies/amazon", data={"cookies_json": export})
    assert response.headers["location"] == "/cookies?msg=cookies_saved"
    page = logged_in.get(response.headers["location"]).text
    assert "banner-info" in page and "1 Cookies" in page


def test_a_broken_export_says_so_in_red(logged_in):
    response = logged_in.post("/cookies/temu", data={"cookies_json": "not json"})
    assert response.headers["location"] == "/cookies?msg=cookies_invalid"
    page = logged_in.get(response.headers["location"]).text
    assert "banner-error" in page


def test_the_sessions_page_requires_login(client):
    assert client.get("/cookies").status_code == 303
    assert client.post("/cookies/amazon", data={"cookies_json": "[]"}).status_code == 303


def test_an_expired_session_links_to_where_the_cookies_are_pasted(logged_in, monkeypatch):
    import app.main as main
    from app.scrapers.base import SessionExpired

    class ExpiredScraper:
        async def fetch_order(self, order_no):
            raise SessionExpired(main.Shop.amazon)

    monkeypatch.setattr(main, "get_scraper", lambda shop: ExpiredScraper())
    page = logged_in.post("/fetch", data={"shop": "amazon", "order_no": "028-999"}).text
    assert 'class="banner-link" href="/cookies"' in page


# -- several printers ---------------------------------------------------------


@pytest.fixture()
def two_printers():
    """A second Pi next to the one from .env, and the file gone again
    afterwards — the other tests expect the .env agent to be the whole list."""
    from app import agents

    second = agents.save("", "Büro", "http://pi-buero:8010", "key-2")
    yield agents.load()[0], second
    (agents.settings.data_dir / "agents.json").unlink(missing_ok=True)


@pytest.fixture()
def no_printer():
    """Every printer removed — printing has nowhere to go."""
    from app import agents

    agents._write([])
    yield
    (agents.settings.data_dir / "agents.json").unlink(missing_ok=True)


def _record_prints(monkeypatch):
    import app.main as main

    sent = []

    async def fake_print(agent, png, copies=1):
        sent.append(agent.id)
        return {"status": "printed"}

    monkeypatch.setattr(main.printer, "print_png", fake_print)
    return sent


def test_a_browser_prints_on_the_printer_it_chose(logged_in, monkeypatch, two_printers):
    """The choice belongs to the computer in front of the printer, so it rides
    along in a cookie — not in a setting that would move everyone at once."""
    first, second = two_printers
    sent = _record_prints(monkeypatch)

    logged_in.post("/print", data={"asset_id": "000-007"})
    logged_in.cookies.set("o2h_printer", second.id)
    logged_in.post("/print", data={"asset_id": "000-007"})
    logged_in.post("/text/print", data={"line1": "Schrauben"})
    del logged_in.cookies["o2h_printer"]

    assert sent == [first.id, second.id, second.id]


def test_creating_an_item_prints_on_the_chosen_printer(logged_in, monkeypatch, two_printers):
    """The label at creation time comes out of the same Pi as a reprint would."""
    import app.main as main

    _, second = two_printers
    sent = _record_prints(monkeypatch)

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    logged_in.cookies.set("o2h_printer", second.id)
    logged_in.post("/create-item", data=dict(_draft_form(), idx="0"))
    del logged_in.cookies["o2h_printer"]
    _clear_draft()

    assert sent == [second.id]


def test_a_cookie_naming_a_printer_that_is_gone_prints_anyway(logged_in, monkeypatch, two_printers):
    first, _ = two_printers
    sent = _record_prints(monkeypatch)

    logged_in.cookies.set("o2h_printer", "sold-on-ebay")
    logged_in.post("/print", data={"asset_id": "000-007"})
    del logged_in.cookies["o2h_printer"]

    assert sent == [first.id]


def test_the_settings_page_lists_every_printer_but_never_a_key(logged_in, monkeypatch, two_printers):
    import app.main as main

    first, second = two_printers

    async def fake_status():
        return None

    monkeypatch.setattr(main.homebox, "status", fake_status)
    logged_in.cookies.set("o2h_printer", second.id)
    page = logged_in.get("/settings").text
    del logged_in.cookies["o2h_printer"]

    assert "Büro" in page and first.url in page and second.url in page
    assert "key-2" not in page  # the key leaves the browser once, never comes back
    assert f'/settings/printers/{first.id}/select' in page  # the other one is a click away
    assert page.count("Druckt hier") == 1


def test_choosing_a_printer_is_remembered_by_this_browser(logged_in, two_printers):
    _, second = two_printers
    response = logged_in.post(f"/settings/printers/{second.id}/select")
    assert response.status_code == 303
    assert logged_in.cookies.get("o2h_printer") == second.id
    del logged_in.cookies["o2h_printer"]


def test_the_last_printer_cannot_be_removed_from_the_page(logged_in):
    from app import agents

    response = logged_in.post(f"/settings/printers/{agents.DEFAULT_ID}/remove")
    assert response.status_code == 303
    assert response.headers["location"] == "/settings?msg=err_last_printer"
    assert len(agents.load()) == 1


def test_a_printer_added_on_the_page_can_be_printed_on(logged_in, monkeypatch):
    from app import agents

    sent = _record_prints(monkeypatch)
    response = logged_in.post(
        "/settings/printers",
        data={"agent_id": "", "name": "Werkstatt", "url": "http://pi-w:8010", "api_key": "k"},
    )
    assert response.headers["location"] == "/settings?msg=printer_saved"
    logged_in.cookies.set("o2h_printer", "werkstatt")
    logged_in.post("/print", data={"asset_id": "000-007"})
    del logged_in.cookies["o2h_printer"]
    (agents.settings.data_dir / "agents.json").unlink(missing_ok=True)

    assert sent == ["werkstatt"]


def test_a_printer_address_that_is_no_address_is_refused(logged_in, monkeypatch):
    import app.main as main

    async def fake_status():
        return None

    monkeypatch.setattr(main.homebox, "status", fake_status)
    response = logged_in.post(
        "/settings/printers",
        data={"agent_id": "", "name": "Werkstatt", "url": "pi-w:8010", "api_key": "k"},
    )
    assert response.headers["location"] == "/settings?msg=err_printer_url"
    page = logged_in.get(response.headers["location"]).text
    assert "banner-error" in page  # a refusal is not an info notice
    assert "http:// oder https://" in page


def test_the_pages_name_the_printer_only_when_there_is_a_choice(logged_in, two_printers):
    """With one Pi the sentence would answer a question nobody has."""
    from app import agents

    assert "Druckt auf" in logged_in.get("/text").text
    (agents.settings.data_dir / "agents.json").unlink(missing_ok=True)
    assert "Druckt auf" not in logged_in.get("/text").text


def test_without_a_printer_the_page_says_so_instead_of_breaking(logged_in, no_printer):
    response = logged_in.post("/print", data={"asset_id": "000-007"})
    assert response.status_code == 200
    assert "error-text" in response.text
    assert "Kein Drucker" in response.text


def test_an_item_created_without_a_printer_still_gets_created(logged_in, monkeypatch, no_printer):
    """No label is a reason to say so on the card, not to lose the item."""
    import app.main as main

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    response = logged_in.post("/create-item", data=dict(_draft_form(), idx="0"))
    _clear_draft()

    assert "000-007" in response.text
    assert "Kein Drucker" in response.text


def test_last_location_is_remembered_and_preselected_for_every_item(logged_in, monkeypatch):
    """Most orders go to one and the same place, so the location last used is
    pre-selected — on every card, not just the first."""
    import app.main as main
    from app import prefs
    from app.models import Order, OrderItemDraft, Shop

    async def fake_create_item(draft, order, location_id, label_ids):
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)
    logged_in.post("/create-item", data={
        "idx": "0", "shop": "amazon", "order_no": "028-111", "order_date": "",
        "item_count": "1", "item-0-name": "USB Hub", "item-0-quantity": "1",
        "item-0-location": "loc2",
    })
    assert prefs.get_last_location_id() == "loc2"

    async def fake_locations():
        return [{"id": "loc1", "name": "Büro"}, {"id": "loc2", "name": "Werkstatt"}]

    async def fake_labels():
        return []

    class TwoItemScraper:
        async def fetch_order(self, order_no):
            return Order(
                shop=Shop.amazon, order_no=order_no, order_date="",
                items=[OrderItemDraft(name="A", quantity=1),
                       OrderItemDraft(name="B", quantity=1)],
            )

    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)
    monkeypatch.setattr(main.homebox, "get_labels", fake_labels)
    monkeypatch.setattr(main, "get_scraper", lambda shop: TwoItemScraper())

    page = logged_in.post(
        "/fetch", data={"shop": "amazon", "order_no": "028-1674448-8402738"}
    ).text
    assert page.count('value="loc2" selected') == 2
    assert 'value="loc1" selected' not in page


def test_each_card_offers_applying_its_location_to_all_cards(logged_in, monkeypatch):
    """The button copies this card's location to the others (app.js,
    applyLocationToAllCards). It is hidden until a second card exists, and it
    finds the selects by their loc-select-{idx} id."""
    import app.main as main
    from app.models import Order, OrderItemDraft, Shop

    async def fake_locations():
        return [{"id": "loc1", "name": "Büro"}, {"id": "loc2", "name": "Werkstatt"}]

    async def fake_labels():
        return []

    class TwoItemScraper:
        async def fetch_order(self, order_no):
            return Order(
                shop=Shop.amazon, order_no=order_no, order_date="",
                items=[OrderItemDraft(name="A", quantity=1),
                       OrderItemDraft(name="B", quantity=1)],
            )

    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)
    monkeypatch.setattr(main.homebox, "get_labels", fake_labels)
    monkeypatch.setattr(main, "get_scraper", lambda shop: TwoItemScraper())

    page = logged_in.post(
        "/fetch", data={"shop": "amazon", "order_no": "028-1674448-8402738"}
    ).text
    assert page.count("applyLocationToAllCards(") == 2
    assert 'id="loc-select-0"' in page and 'id="loc-select-1"' in page
    # rendered hidden; app.js reveals it once a second card is there
    assert page.count('class="btn btn-ghost btn-small apply-all hidden"') == 2
    assert "Auf alle Karten übernehmen" in page  # from the locale, German default

    script = (main.BASE_DIR / "static" / "app.js").read_text(encoding="utf-8")
    assert "function applyLocationToAllCards" in script
    assert "function updateApplyAllButtons" in script


def test_apply_location_strings_exist_in_both_languages():
    import json

    from app.main import BASE_DIR

    for lang in ("de", "en"):
        strings = json.loads((BASE_DIR / "locales" / f"{lang}.json").read_text("utf-8"))
        assert strings["apply_location_all"]
        assert strings["apply_location_done"]


def test_a_failed_creation_does_not_change_the_remembered_location(logged_in, monkeypatch):
    import app.main as main
    from app import prefs
    from app.homebox import HomeboxError

    prefs.set_last_location_id("loc-good")

    async def failing_create(draft, order, location_id, label_ids):
        raise HomeboxError("nope")

    async def fake_empty():
        return []

    monkeypatch.setattr(main.homebox, "create_item", failing_create)
    monkeypatch.setattr(main.homebox, "get_locations", fake_empty)
    monkeypatch.setattr(main.homebox, "get_labels", fake_empty)

    logged_in.post("/create-item", data={
        "idx": "0", "shop": "amazon", "order_no": "", "order_date": "",
        "item_count": "1", "item-0-name": "Thing", "item-0-quantity": "1",
        "item-0-location": "loc-bad",
    })
    assert prefs.get_last_location_id() == "loc-good"


def test_create_item_uses_a_typed_new_location_even_without_clicking_create(
    logged_in, monkeypatch
):
    """Typing a name into "+ new location" and going straight to "create item"
    (never clicking the location's own "create" button) must still create the
    item in that location, not silently fall back to whatever the <select>
    already had."""
    import app.main as main
    from app import prefs

    captured = {}

    async def fake_get_or_create(name):
        captured["name"] = name
        return {"id": "loc-new", "name": name}

    async def fake_create_item(draft, order, location_id, label_ids):
        captured["location_id"] = location_id
        return {"id": "item1", "assetId": "000-007"}

    monkeypatch.setattr(main.homebox, "get_or_create_location", fake_get_or_create)
    monkeypatch.setattr(main.homebox, "create_item", fake_create_item)

    logged_in.post("/create-item", data={
        "idx": "0", "shop": "amazon", "order_no": "", "order_date": "",
        "item_count": "1", "item-0-name": "Thing", "item-0-quantity": "1",
        "item-0-location": "loc-stale", "item-0-newloc": "Regal Neu",
    })
    assert captured["name"] == "Regal Neu"
    assert captured["location_id"] == "loc-new"
    assert prefs.get_last_location_id() == "loc-new"


def test_locations_route_reads_the_clicked_cards_own_field(logged_in, monkeypatch):
    """The "create" button next to a new-location box sits inside #create-form,
    so htmx submits every card's fields, not just the one hx-include names.
    Before item-{idx}-newloc existed, every card's box shared name="name" and
    the route read whichever came first — not necessarily the one clicked."""
    import app.main as main

    async def fake_get_or_create(name):
        return {"id": "loc-1", "name": name}

    async def fake_locations():
        return [{"id": "loc-1", "name": "Regal 1"}]

    monkeypatch.setattr(main.homebox, "get_or_create_location", fake_get_or_create)
    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)

    response = logged_in.post("/locations", data={
        "idx": "1",
        "item-0-newloc": "", "item-1-newloc": "Regal 1", "item-2-newloc": "decoy",
    })
    assert response.status_code == 200
    assert 'id="loc-select-1"' in response.text
    assert 'value="loc-1" selected' in response.text


def test_locations_route_keeps_the_select_alive_on_failure(logged_in, monkeypatch):
    """A failed create must not cost the card its location field the way
    replacing the whole <select> with a bare error message once did."""
    import app.main as main
    from app.homebox import HomeboxError

    async def failing_get_or_create(name):
        raise HomeboxError("boom")

    async def fake_locations():
        return [{"id": "loc-1", "name": "Regal 1"}]

    monkeypatch.setattr(main.homebox, "get_or_create_location", failing_get_or_create)
    monkeypatch.setattr(main.homebox, "get_locations", fake_locations)

    response = logged_in.post("/locations", data={
        "idx": "0", "item-0-newloc": "Regal Neu",
    })
    assert response.status_code == 200
    assert '<select name="item-0-location"' in response.text
    assert "boom" in response.text


def test_prefs_survive_a_corrupt_file(tmp_path, monkeypatch):
    """A broken preference file must never take the app down with it."""
    from app import prefs
    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    (tmp_path / "prefs.json").write_text("{not json", encoding="utf-8")
    assert prefs.get_last_location_id() == ""
    prefs.set_last_location_id("loc9")
    assert prefs.get_last_location_id() == "loc9"


def test_every_tooltip_is_used_and_translated():
    """t() answers an unknown key with something, so a typo would only show up
    as a strange tooltip — and one missing language not at all."""
    import json
    import re

    from app.main import BASE_DIR

    used = set()
    for template in (BASE_DIR / "templates").glob("*.html"):
        used |= set(re.findall(r"t\('(tip_\w+)'\)", template.read_text("utf-8")))
    assert used
    for lang in ("de", "en"):
        strings = json.loads((BASE_DIR / "locales" / f"{lang}.json").read_text("utf-8"))
        assert {key for key in strings if key.startswith("tip_")} == used, lang
