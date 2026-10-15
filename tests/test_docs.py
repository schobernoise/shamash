"""Every described property has a doc page, and no page is orphaned.

A popover links to its page unconditionally, so a description without a
page is a dead link and a page without a description is unreachable. The
pages ship inside the package next to the models they document, which is
what lets this be checked in the same commit as a new `description`.
"""

import re
import unittest
from pathlib import Path

import shamash as sh

DOCS = Path(sh.__file__).parent / "docs" / "properties"


def described_pages() -> set[str]:
    pages = set()
    for type_name, schema in sh.utils.describe_entities()["entities"].items():
        for entry in schema["fields"] + schema["computed"]:
            if entry["description"]:
                pages.add(f"{type_name}/{entry['name']}.md")
    for entry in sh.utils.describe_config()["fields"]:
        if entry["description"]:
            pages.add(f"Settings/{entry['name']}.md")
    return pages


def written_pages() -> set[str]:
    return {p.relative_to(DOCS).as_posix() for p in DOCS.glob("*/*.md")}


class PropertyDocs(unittest.TestCase):
    def test_every_description_has_a_page(self):
        self.assertEqual(described_pages() - written_pages(), set())

    def test_every_page_documents_a_description(self):
        self.assertEqual(written_pages() - described_pages(), set())

    def test_sidebar_links_exactly_the_pages(self):
        sidebar = (DOCS / "_sidebar.md").read_text(encoding="utf-8")
        linked = set(re.findall(r"\(/properties/([^)]+\.md)\)", sidebar))
        self.assertEqual(linked, written_pages())
