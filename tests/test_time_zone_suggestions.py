from contextlib import closing
from zoneinfo import ZoneInfo

from anyface import App
from anyface import forms
from anyface.web import WebApp


def page(app, name):
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        return web.handle_get(f"/run/{name}").body.decode()


def test_one_zone_field_suggests_names(monkeypatch):
    monkeypatch.setattr(forms, "available_timezones", lambda: {"Asia/Kolkata", "Europe/Paris"})
    app = App()

    @app
    def convert(zone: ZoneInfo):
        return str(zone)

    body = page(app, "convert")
    assert body.count('<datalist id="time-zones">') == 1
    assert '<option value="Asia/Kolkata"></option>' in body
    assert 'list="time-zones"' in body


def test_two_zone_fields_share_one_list(monkeypatch):
    monkeypatch.setattr(forms, "available_timezones", lambda: {"Asia/Kolkata"})
    app = App()

    @app
    def convert(start: ZoneInfo, end: ZoneInfo):
        return str(start)

    body = page(app, "convert")
    assert body.count('<datalist id="time-zones">') == 1
    assert body.count('list="time-zones"') == 2


def test_no_time_zones_keeps_plain_field(monkeypatch):
    monkeypatch.setattr(forms, "available_timezones", set)
    app = App()

    @app
    def convert(zone: ZoneInfo):
        return str(zone)

    body = page(app, "convert")
    assert "<datalist" not in body
    assert 'list="time-zones"' not in body
    assert 'name="zone"' in body


def test_form_without_zone_has_no_list(monkeypatch):
    monkeypatch.setattr(forms, "available_timezones", lambda: {"Asia/Kolkata"})
    app = App()

    @app
    def greet(name: str):
        return name

    assert "<datalist" not in page(app, "greet")
