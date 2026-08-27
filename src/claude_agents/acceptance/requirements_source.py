""" Stage 1: fetch the requirements document. """

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass
class RequirementsDoc:
    """ The requirements text, plus where it came from. """

    source_id: str
    content: str


class FileRequirementsSource:
    """ Reads acceptance requirements from a local file. """

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def fetch(self) -> RequirementsDoc:
        log.info("fetch: reading requirements from %s", self._path)
        if not self._path.is_file():
            raise FileNotFoundError(f"Requirements file not found: {self._path}")

        content = self._path.read_text(encoding="utf-8")
        if not content.strip():
            raise ValueError(f"Requirements file is empty: {self._path}")

        log.info("fetch: %s (%d chars)", self._path.name, len(content))
        return RequirementsDoc(source_id=self._path.name, content=content)
