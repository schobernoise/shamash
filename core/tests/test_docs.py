import re
import unittest
from pathlib import Path

import shamash as sh

DOCS = sh.utils.docs.properties_directory()


def described_pages() -> set[str]:
    pages = set()
    for type_name, schema in sh.utils.describe_entities()["entities"].items():
        for entry in schema["fields"] + schema["computed"]:
            if entry["description"]:
                pages.add(f"{entry['docs']}.md")
    for entry in sh.utils.describe_config()["fields"]:
        if entry["description"]:
            pages.add(f"{entry['docs']}.md")
    return pages


def written_pages() -> set[str]:
    return {
        p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*.md") if p.name != "index.md"
    }


class PropertyDocs(unittest.TestCase):
    def test_every_description_has_a_page(self):
        self.assertEqual(described_pages() - written_pages(), set())

    def test_every_page_documents_a_description(self):
        self.assertEqual(written_pages() - described_pages(), set())

    def test_the_index_links_exactly_the_pages(self):
        index = (DOCS / "index.md").read_text(encoding="utf-8")
        linked = set(re.findall(r"\[\[([\w-]+)\|", index))
        self.assertEqual(linked, {Path(page).stem for page in written_pages()})


def map_settings():
    for section in sh.services.cartography.SECTIONS:
        for key in sh.services.cartography.PLACEMENTS[section]:
            yield section, key, sh.services.cartography.setting_field(section, key)


class MapSettingDocs(unittest.TestCase):
    def test_every_map_setting_is_described(self):
        undescribed = [
            f"{section}.{key}"
            for section, key, field in map_settings()
            if not sh.utils.field_description(field)
        ]
        self.assertEqual(undescribed, [])

    def test_every_default_lies_in_its_span_and_choices(self):
        for section, key, field in map_settings():
            with self.subTest(setting=f"{section}.{key}"):
                found = sh.utils.field_span(field)
                if found is not None:
                    low, high, scale, _ = found
                    self.assertLess(low, high)
                    self.assertTrue(scale == "linear" or low > 0)
                    self.assertTrue(low <= field.default <= high)
                choices = sh.utils.field_choices(field)
                if choices is not None:
                    self.assertIn(field.default, [value for value, _ in choices])

    def test_presets_are_ordered_whole_cells_in_the_span_and_hold_the_default(self):
        checked = 0
        for section, key, field in map_settings():
            presets = sh.utils.field_presets(field)
            if presets is None:
                continue
            checked += 1
            with self.subTest(setting=f"{section}.{key}"):
                low, high, _, _ = sh.utils.field_span(field)
                self.assertEqual(list(presets), sorted(set(presets)))
                self.assertTrue(low <= presets[0] and presets[-1] <= high)
                self.assertIn(field.default, presets)
                for preset in presets:
                    self.assertAlmostEqual(180 / preset, round(180 / preset))
        self.assertEqual(checked, 3)
