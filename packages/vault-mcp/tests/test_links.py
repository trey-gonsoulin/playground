"""Wikilink resolution: Obsidian's rules, and a cost that doesn't grow as links x notes."""

import pytest
from vault_mcp import mcp_server as t
from vault_mcp._vault import Note


def _note(path: str, links: list[str] | None = None) -> Note:
    return Note(path, 0.0, 0, {}, True, links or [], [])


@pytest.mark.parametrize(
    ("target", "path"),
    [
        ("Ideas", "Ideas.md"),  # the root note is the exact path
        ("ideas.MD", "Ideas.md"),
        (" Home/Ideas ", "Home/Ideas.md"),
        ("Rugs/Ideas", "Home/Rugs/Ideas.md"),  # a partial path
        ("Plan", "B/Plan.md"),  # ambiguous: the shallowest
        ("Twin", "A/Twin.md"),  # then the first by path
        ("deas", None),  # only whole path parts count
        ("/Ideas", None),
        ("Missing", None),
        ("", None),
    ],
)
def test_link_resolver_follows_obsidian(vault, target, path):
    notes = [
        _note(p)
        for p in (
            "A/Deep/Plan.md",
            "B/Plan.md",
            "B/Twin.md",
            "A/Twin.md",
            "Home/Ideas.md",
            "Home/Rugs/Ideas.md",
            "Ideas.md",
        )
    ]
    hit = t._vault().link_resolver(notes)(target)
    assert (hit.path if hit else None) == path


def test_read_note_does_not_scan_the_vault_per_link(vault, monkeypatch):
    # The live vault has ~5,500 notes and ~93,000 links. Scanning every note for
    # every link took minutes per read_note and hung the server (2026-12-27).
    count = 60
    for i in range(count):
        links = " ".join(f"[[N{j}]]" for j in range(count) if j != i)
        (vault / f"N{i}.md").write_text(f"{links} [[Nowhere {i}]]\n")
    n_notes = len(t._vault().notes())

    lowered = 0

    class CountingPath(str):
        def lower(self) -> str:
            nonlocal lowered
            lowered += 1
            return super().lower()

    for n in t._vault()._cache.values():
        n.path = CountingPath(n.path)

    out = t.read_note("N0")
    assert len(out["links"]) == len(out["backlinks"]) == count - 1
    assert out["unresolved_links"] == ["Nowhere 0"]
    # A few passes over the notes, not one per link (3,600 links here).
    assert lowered <= 10 * n_notes
