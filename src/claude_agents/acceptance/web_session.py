""" Stage 4 support: a minimal HTTP "browser" the executor drives.

It is NOT a browser - it cannot run JavaScript. It can load a page, find the first
``<form>`` on it, fill that form's fields, and submit it. That is enough to test a
server-rendered login.

The executor only ever calls the five methods in the "interface" section below, so a real
browser (Playwright, Selenium) could replace this class without the executor changing.
"""

from __future__ import annotations

import html as html_module
import logging
import re
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar
from typing import Protocol

log = logging.getLogger(__name__)


class Session(Protocol):
    """ The five things the executor needs. WebSession is one implementation;
        tests use a fake one. A Playwright wrapper would be another. """

    def open(self, url: str) -> None: ...
    def fill(self, target: str, value: str) -> None: ...
    def click(self, target: str) -> None: ...
    def page_text(self) -> str: ...
    def current_url(self) -> str: ...


class WebSession:
    def __init__(self) -> None:
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(CookieJar())  # keep the login cookie
        )
        self._url = ""
        self._html = ""
        self._form_action = ""
        self._form_method = "get"
        self._fields: dict[str, str] = {}  # form field name -> value to submit

    # -- the interface the executor uses ---------------------------------

    def open(self, url: str) -> None:
        self._load(url)

    def fill(self, target: str, value: str) -> None:
        self._fields[self._match_field(target)] = value

    def click(self, target: str) -> None:
        # This HTTP driver has no DOM: it can only submit the first <form> on the page,
        # so `target` is advisory - any click is treated as "submit that form". A plan
        # step like click 'Logout' will re-submit the login form, not follow a link.
        if not self._form_action:
            raise RuntimeError(f"click {target!r}: there is no form on {self._url}")
        body = urllib.parse.urlencode(self._fields)
        if self._form_method == "post":
            self._load(self._form_action, data=body.encode())
        else:
            self._load(f"{self._form_action}?{body}")

    def page_text(self) -> str:
        text = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", self._html, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", html_module.unescape(text)).strip()

    def current_url(self) -> str:
        return self._url

    # -- internals ------------------------------------------------------

    def _load(self, url: str, data: bytes | None = None) -> None:
        log.debug("http: %s %s", "POST" if data else "GET", url)
        resp = self._opener.open(urllib.request.Request(url, data=data), timeout=20)
        self._url = resp.geturl()  # geturl() reflects redirects
        self._html = resp.read().decode("utf-8", errors="replace")
        self._parse_first_form()

    def _parse_first_form(self) -> None:
        self._form_action, self._form_method, self._fields = "", "get", {}
        opening_tag = re.search(r"<form\b[^>]*>", self._html, re.I)
        if not opening_tag:
            return

        tag = opening_tag.group(0)
        action = re.search(r'action\s*=\s*["\']([^"\']*)["\']', tag, re.I)
        method = re.search(r'method\s*=\s*["\']([^"\']*)["\']', tag, re.I)
        self._form_action = urllib.parse.urljoin(self._url, action.group(1) if action else "")
        self._form_method = method.group(1).lower() if method else "get"

        for input_tag in re.findall(r"<input\b[^>]*>", self._html, re.I):
            name = re.search(r'name\s*=\s*["\']([^"\']+)["\']', input_tag, re.I)
            if name:
                self._fields.setdefault(name.group(1), "")  # include hidden fields too

    def _match_field(self, target: str) -> str:
        want = target.lstrip("#").strip().lower()
        for name in self._fields:  # exact name match first
            if name.lower() == want:
                return name
        for name in self._fields:  # then a loose contains-match
            if want in name.lower() or name.lower() in want:
                return name
        raise RuntimeError(f"no form field matches {target!r} (fields: {list(self._fields)})")
