"""llms.txt must document the public API that actually shipped.

The version line in llms.txt was fixed upstream (0.5.0 -> 0.8.4) and the
existing tests now guard the version surfaces. But the *API list* was still
three releases behind: attach, attach_async, structured, JsonFormatter,
TextFormatter, new_span_id and new_w3c_trace_id all shipped and none were
listed. llms.txt is the manifest an agent reads to decide what the library
can do for it, so a missing entry is a missing capability.

This checks that every public name defined in the module appears somewhere
in llms.txt. It is derived from the module, not from a hardcoded list, so it
keeps working across future releases - and it fails the moment a new public
function ships without being documented.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import tiny_log

REPO = Path(__file__).resolve().parent
LLMS = (REPO / "llms.txt").read_text(encoding="utf-8")

# Public names that are deliberately not worth an llms.txt line: an alias of
# another name, or an implementation detail rather than module surface.
ALLOWED_ABSENT = {
    "RedactionUnavailable",  # exception, covered in the redaction section
}


def _public_names() -> set:
    """Every top-level name in tiny_log that is not underscore-private."""
    names = set()
    for name in dir(tiny_log):
        if name.startswith("_"):
            continue
        value = getattr(tiny_log, name)
        if not (callable(value) or isinstance(value, type)):
            continue
        if getattr(value, "__module__", None) != tiny_log.__name__:
            continue
        names.add(name)
    return names


class TestLlmsTxtDocumentsPublicApi(unittest.TestCase):
    def test_every_public_name_is_documented(self) -> None:
        missing = sorted(
            name
            for name in _public_names()
            if name not in ALLOWED_ABSENT and name not in LLMS
        )
        self.assertEqual(
            missing,
            [],
            "llms.txt does not document public API: %s" % ", ".join(missing),
        )

    def test_llms_txt_names_the_current_version(self) -> None:
        match = re.search(r"^# Current version: ([0-9]+\.[0-9]+\.[0-9]+)", LLMS, re.M)
        self.assertIsNotNone(match, "llms.txt has no Current version line")
        self.assertEqual(
            match.group(1),
            tiny_log.__version__,
            "llms.txt version does not match the shipped version",
        )


if __name__ == "__main__":
    unittest.main()
