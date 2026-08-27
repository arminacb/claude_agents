""" Test doubles for the acceptance pipeline. """

from __future__ import annotations

from typing import Callable


class FakeSession:
    """ A ``Session`` with no network. Pages are canned; ``on_click`` simulates a transition.

    Small because the interface is small - that's the point of the ``Session`` Protocol.
    """

    def __init__(
        self,
        pages: dict[str, str] | None = None,
        *,
        on_click: Callable[["FakeSession"], None] | None = None,
        fail_on: str | None = None,  # "open" / "fill" / "click" -> raise instead of act
    ) -> None:
        self._pages = pages or {"*": ""}
        self._on_click = on_click
        self._fail_on = fail_on
        self._url = ""
        self.fields: dict[str, str] = {}
        self.calls: list[tuple] = []

    def open(self, url: str) -> None:
        self._guard("open")
        self.calls.append(("open", url))
        self._url = url

    def fill(self, target: str, value: str) -> None:
        self._guard("fill")
        self.calls.append(("fill", target, value))
        self.fields[target] = value

    def click(self, target: str) -> None:
        self._guard("click")
        self.calls.append(("click", target))
        if self._on_click:
            self._on_click(self)

    def page_text(self) -> str:
        return self._pages.get(self._url, self._pages.get("*", ""))

    def current_url(self) -> str:
        return self._url

    def _guard(self, action: str) -> None:
        if self._fail_on == action:
            raise RuntimeError(f"injected failure on {action}")
