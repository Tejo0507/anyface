import pytest

from anyface import App


def test_one_reserved_name():
    app = App()

    with pytest.raises(ValueError, match="help_text") as error:

        @app
        def res(help: str):
            return help

    message = str(error.value)
    assert "parameter name help is reserved" in message
    assert "--help" in message
    assert "['help']" not in message


def test_two_reserved_names():
    app = App()

    with pytest.raises(ValueError) as error:

        @app
        def res(help: str, web: str):
            return help + web

    message = str(error.value)
    assert "parameter names help and web are reserved" in message
    assert "help_text and web_option" in message


def test_the_suggestion_is_not_already_used():
    app = App()

    with pytest.raises(ValueError, match="help_text_2"):

        @app
        def res(help: str, help_text: str):
            return help + help_text
