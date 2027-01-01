"""The one line that can stand above the text of a source ``article.md``.

An article.md is never edited after publication (docs/ERRATA.md), and GitHub shows it
as a page of its own, without the correction that the website puts before the text.
Where the correction is about something a reader may copy (a command, a program to
install, a setting or a key), one line directly after the front matter points to
``errata.md``. It is a sign beside the article, not a part of it, so every program
that reads the text takes the line out first.
"""
SIGN = ("> **This article has a published correction. Do not run its commands before you "
        "have read [errata.md](errata.md) in this folder.**")


def without_sign(md_text):
    """``md_text`` as it was published. A text without the sign comes back unchanged."""
    return md_text.replace(f"\n---\n{SIGN}\n\n", "\n---\n", 1)
