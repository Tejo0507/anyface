import pytest

from anyface import App
from anyface.output import to_json, to_text
from anyface.web import WebApp
from web_helpers import post_form

MESSAGE = "the number is too long to show"


def tool():
    app = App()

    @app
    def power(n: int) -> int:
        return 10**n

    @app
    def listed(n: int) -> list[int]:
        return [10**n]

    @app
    def mapped(n: int) -> dict[str, int]:
        return {"value": 10**n}

    return app


def test_output_helpers_say_the_number_is_too_long():
    with pytest.raises(ValueError, match=MESSAGE):
        to_text(10**5000)
    with pytest.raises(ValueError, match=MESSAGE):
        to_json([10**5000])
    assert to_text(10**100) == "1" + "0" * 100


@pytest.mark.parametrize("command", ["power", "listed", "mapped"])
def test_the_command_line_says_the_number_is_too_long(command, capsys):
    with pytest.raises(SystemExit):
        tool().run([command, "5000"], prog="tool")
    shown = capsys.readouterr()
    assert MESSAGE in shown.out + shown.err
    assert "integer string conversion" not in shown.out + shown.err


def test_the_web_page_says_the_number_is_too_long():
    _, _, page = post_form(WebApp(tool()), "/run/power", {"n": "5000"})
    assert MESSAGE in page
    assert "integer string conversion" not in page


def test_the_rest_api_says_the_number_is_too_long():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from anyface.rest import RestApp

    client = TestClient(RestApp(tool()), raise_server_exceptions=False)
    response = client.post("/power", json={"n": 5000})
    assert response.status_code == 500
    assert MESSAGE in response.text
    assert "integer string conversion" not in response.text
