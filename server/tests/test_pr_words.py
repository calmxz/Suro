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
    # These lines show 16 words. A comparison is no tag, and code shows its angle brackets.
    text = (
        "word " * (words - 16)
        + "\n![The quiz](./after.png) ![](./a.png)\n"
        + 'Under < 5 s now, and > 1 before. <img src="./b.png" width="400">\n'
        + "Run `pause <id> <hours>`. The `<details>` tag\n"
    )
    file.write_text(HIDDEN + text + HIDDEN, encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["pr_words.py", str(file)])

    assert pr_words.main() == code
