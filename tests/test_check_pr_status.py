from scripts.check_pr_status import parse_tables

README = """
## `$ git log --author=aniket --merged upstream`

| repo | merged contribution |
| :--- | :--- |
| **[a/b](https://github.com/a/b)** | [#1](https://github.com/a/b/pull/1) · a merged fix |

## `$ git log --author=aniket --status=open`

| repo | contribution under review |
| :--- | :--- |
| **[c/d](https://github.com/c/d)** | [#2](https://github.com/c/d/pull/2) · a fix under review |
"""


def test_parse_tables_splits_sections_by_heading() -> None:
    tables = parse_tables(README)
    assert tables["merged"] == [("a", "b", 1)]
    assert tables["open"] == [("c", "d", 2)]


def test_parse_tables_ignores_repo_links_and_duplicates() -> None:
    row = "| **[a/b](https://github.com/a/b)** | [#1](https://github.com/a/b/pull/1) · [#1](https://github.com/a/b/pull/1) |"
    tables = parse_tables("## merged upstream\n" + row + "\n## status=open\n| x | y |\n")
    assert tables["merged"] == [("a", "b", 1)]
    assert tables["open"] == []


def test_parse_tables_handles_crlf_readme() -> None:
    tables = parse_tables(README.replace("\n", "\r\n"))
    assert tables["merged"] == [("a", "b", 1)]
    assert tables["open"] == [("c", "d", 2)]


def test_parse_tables_stops_at_next_unrelated_heading() -> None:
    text = "## status=open\n| **[c/d](https://github.com/c/d)** | [#2](https://github.com/c/d/pull/2) |\n## `$ cat ~/.achievements`\n| **[e/f](https://github.com/e/f)** | [#3](https://github.com/e/f/pull/3) |\n"
    tables = parse_tables(text)
    assert tables["open"] == [("c", "d", 2)]
    assert tables["merged"] == []
