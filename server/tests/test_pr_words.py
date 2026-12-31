"""The word check of a pull request text."""

from pathlib import Path

import pytest

import pr_words

HIDDEN = f"""
<!-- {"note " * 50} -->
```mermaid
{"node " * 50}
```
<details>
<summary>Acceptance criteria</summary>

{"row " * 50}
</details>
| --- | --- |
"""


@pytest.mark.parametrize(("words", "code"), [(300, 0), (301, 1)])
def test_only_the_words_that_show_count_toward_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, words: int, code: int
) -> None:
    file = tmp_path / "body.md"
    # The picture adds two words, and its address none.
    text = "word " * (words - 2) + "\n![The quiz](./after.png)\n"
    file.write_text(HIDDEN + text + HIDDEN, encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["pr_words.py", str(file)])

    assert pr_words.main() == code
