"""Version consistency: the published package version must match the code.

A pyproject.toml version that lags the module's __version__ ships a
package that reports the wrong version at runtime, and breaks every
"pip show" / importlib.metadata check a downstream user makes.

This asserts the contract rather than a literal version, so it keeps
working across future bumps instead of breaking on every release.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


def _find_pyproject() -> Path:
    """Walk up from this file until a pyproject.toml shows up."""
    here = Path(__file__).resolve()
    for candidate in [here.parent, *here.parents]:
        pyproject = candidate / "pyproject.toml"
        if pyproject.exists():
            return pyproject
    raise AssertionError("no pyproject.toml found above " + str(here))


PYPROJECT = _find_pyproject()


def _pyproject_version() -> str:
    text = PYPROJECT.read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    assert match, "pyproject.toml has no version field"
    return match.group(1)


class TestVersionConsistency(unittest.TestCase):
    def test_pyproject_matches_module_version(self) -> None:
        import tiny_log

        self.assertEqual(
            _pyproject_version(),
            tiny_log.__version__,
            "pyproject.toml version does not match tiny_log.__version__",
        )

    def test_version_is_semver(self) -> None:
        version = _pyproject_version()
        self.assertRegex(
            version,
            r"^\d+\.\d+\.\d+$",
            "version must be plain semver, got " + version,
        )


def _readme_badge_version() -> str:
    text = (PYPROJECT.parent / "README.md").read_text(encoding="utf-8")
    match = re.search(r"badge/version-(\d+\.\d+\.\d+)-", text)
    assert match, "README.md has no version badge"
    return match.group(1)


def _llms_version() -> str:
    text = (PYPROJECT.parent / "llms.txt").read_text(encoding="utf-8")
    match = re.search(r"^# Current version: (\d+\.\d+\.\d+)", text, re.M)
    assert match, "llms.txt has no version line"
    return match.group(1)


class TestDocumentedVersions(unittest.TestCase):
    """Surfaces that state the version and that no build consumes.

    Both sat four releases behind a working `pyproject`/`__version__` pair:
    the README badge said 0.6.0 and llms.txt said 0.5.0 while the code was
    0.8.3. The existing tests could not see either, because neither file is
    imported, built, or installed - and both are read by someone deciding
    whether to use the library.
    """

    def test_readme_badge_matches_pyproject(self) -> None:
        self.assertEqual(_readme_badge_version(), _pyproject_version())

    def test_llms_txt_matches_pyproject(self) -> None:
        self.assertEqual(_llms_version(), _pyproject_version())

    def test_llms_history_reaches_the_current_minor_line(self) -> None:
        """A history that stops early is how 0.5.0 stayed current."""
        text = (PYPROJECT.parent / "llms.txt").read_text(encoding="utf-8")
        minor = ".".join(_pyproject_version().split(".")[:2])
        self.assertIn("- " + minor, text, "llms.txt history has no entry for " + minor)
