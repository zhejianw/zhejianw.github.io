"""Regression checks for the public profile and its generated exports."""

import copy
import json
import unittest
from unittest.mock import patch

import yaml

import render_public_ai as renderer


class PublicAIExportTests(unittest.TestCase):
    def render(self, person):
        load_yaml = renderer.load_yaml
        outputs = {}

        def load_source(path):
            return person if path == "_data/person.yml" else load_yaml(path)

        with patch.object(renderer, "load_yaml", side_effect=load_source), \
                patch.object(renderer, "write_or_check", side_effect=lambda path, text, check: outputs.update({path: text})), \
                patch("sys.argv", ["render_public_ai.py"]):
            renderer.main()
        return outputs

    def test_current_title_matches_both_site_versions(self):
        person = renderer.load_yaml("_data/person.yml")
        config = renderer.load_yaml("_config.yml")
        title = person["title"]
        self.assertEqual(person["appointments"][0]["title"], title)
        for text in (
            person["short_bio"], person["sidebar_bio"], person["about_paragraphs"][0],
            config["description"], config["og_description"], config["author"]["bio"],
        ):
            self.assertIn(title, text)
        for page in (
            "_pages/about.md", "_pages/modern-home.md", "classic/index.md",
            "_pages/cv.md", "classic/cv/index.md",
        ):
            with self.subTest(page=page):
                source = (renderer.ROOT / page).read_text(encoding="utf-8")
                front_matter = yaml.safe_load(source.split("---", 2)[1])
                self.assertIn(title, front_matter["excerpt"])
        outputs = self.render(person)
        self.assertEqual(json.loads(outputs["ai/context.json"])["identity"]["title"], title)
        self.assertEqual(json.loads(outputs["ai/profile.json"])["person"]["academic_status"]["title"], title)
        for path in ("ai/context.txt", "ai/context.md"):
            self.assertIn(title, outputs[path])

    def test_homepage_paragraph_count_does_not_control_exports(self):
        original = renderer.load_yaml("_data/person.yml")
        expected = self.render(original)
        for paragraphs in ([], ["A separate homepage introduction."], ["First paragraph.", "Second paragraph."]):
            with self.subTest(paragraphs=paragraphs):
                person = copy.deepcopy(original)
                person["about_paragraphs"] = paragraphs
                self.assertEqual(self.render(person), expected)
        self.assertEqual(json.loads(expected["ai/context.json"])["research"]["developing_direction"], original["developing_direction"])

    def test_optional_direction_is_omitted_when_missing_or_blank(self):
        original = renderer.load_yaml("_data/person.yml")
        for value in (None, "", "  ", "missing"):
            with self.subTest(value=value):
                person = copy.deepcopy(original)
                if value == "missing":
                    person.pop("developing_direction", None)
                else:
                    person["developing_direction"] = value
                outputs = self.render(person)
                self.assertNotIn("developing_direction", json.loads(outputs["ai/context.json"])["research"])
                self.assertNotIn("developing_direction", json.loads(outputs["ai/profile.json"])["research_profile"])
                self.assertNotIn("Developing research direction:", outputs["ai/context.txt"])
                self.assertNotIn("**Developing direction:**", outputs["ai/context.md"])
                self.assertEqual(len(json.loads(outputs["ai/context.json"])["confirmed_publications"]), 2)


if __name__ == "__main__":
    unittest.main()
