from types import SimpleNamespace

import flet as ft

import main


class FakePage:
    def __init__(self):
        self.route = "/"
        self.views = [ft.View(route="/")]
        self.window = SimpleNamespace()
        self.on_route_change = None

    def navigate(self, route):
        if route != self.route:
            self.route = route
            self.on_route_change(None)

    def update(self):
        pass


def test_initial_route_renders_start_screen(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: None)
    monkeypatch.setattr(main, "init_schema", lambda: None)
    page = FakePage()

    main.main(page)

    assert len(page.views) == 1
    assert page.views[0].route == "/"
    assert len(page.views[0].controls) == 1
