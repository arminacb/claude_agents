""" Stage 4 support: the parsing bits of WebSession, offline.

``open()`` needs the network so it isn't unit-tested here - the end-to-end run covers it.
These tests poke ``_html`` / ``_url`` directly and exercise the pure-ish helpers. If this
parsing ever needed to be sturdier, the move would be to pull it out into a plain function.
"""

from claude_agents.acceptance.web_session import WebSession

_LOGIN_HTML = """
<html><body>
  <h1>Login</h1>
  <form name="login" action="/authenticate" method="post">
    <input type="text" name="username" id="username">
    <input type="password" name="password" id="password">
    <input type="hidden" name="csrf" value="abc123">
    <button type="submit">Login</button>
  </form>
  <script>console.log('ignored')</script>
</body></html>
"""


def session_on(html: str, url: str = "https://site.test/login") -> WebSession:
    s = WebSession()
    s._url = url
    s._html = html
    s._parse_first_form()
    return s


def test_parses_the_form_action_method_and_fields():
    s = session_on(_LOGIN_HTML)
    assert s._form_action == "https://site.test/authenticate"  # resolved against the page URL
    assert s._form_method == "post"
    assert set(s._fields) == {"username", "password", "csrf"}   # hidden field included


def test_fill_matches_a_label_to_the_field_name():
    s = session_on(_LOGIN_HTML)
    s.fill("Username", "tomsmith")   # "Username" -> the "username" field
    s.fill("#password", "secret")    # selector-ish -> "password"
    assert s._fields["username"] == "tomsmith"
    assert s._fields["password"] == "secret"


def test_fill_with_no_matching_field_raises():
    s = session_on(_LOGIN_HTML)
    try:
        s.fill("email address", "x")
    except RuntimeError as exc:
        assert "no form field matches" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")


def test_page_text_strips_tags_and_scripts():
    text = session_on(_LOGIN_HTML).page_text()
    assert "Login" in text
    assert "console.log" not in text
    assert "<form" not in text


def test_click_without_a_form_raises():
    s = session_on("<html><body>no form here</body></html>")
    try:
        s.click("submit")
    except RuntimeError as exc:
        assert "no form" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")
