"""Exercise the grammar, XML mapping and command-line contract."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from translator import TranslationError, translate


class LanguageTests(unittest.TestCase):
    """Check all constructs and their combinations."""

    def test_comments_and_strings(self):
        source = '* line\n(comment\nblock\n)\n"* (comment) < & >"'
        xml = translate(source)
        self.assertIn("&lt; &amp; &gt;", xml)
        self.assertEqual(ET.fromstring(xml)[0].text, "* (comment) < & >")

    def test_numbers_keep_spelling(self):
        root = ET.fromstring(translate("+3.E-2 -0002e+1 5e0"))
        self.assertEqual([node.tag for node in root], ["number"] * 3)
        self.assertEqual([node.text for node in root],
                         ["+3.E-2", "-0002e+1", "5e0"])

    def test_nested_containers_and_constants(self):
        source = """
        ratio: 1e-1;
        catalog: begin nested := { ![ratio]. {}. begin end. }; end;
        alias: ![catalog];
        { ![catalog]. ![alias]. }
        """
        root = ET.fromstring(translate(source))
        self.assertEqual(len(root), 1)
        dictionaries = root.findall("array/dictionary")
        self.assertEqual(len(dictionaries), 2)
        for dictionary in dictionaries:
            entry = dictionary.find("entry")
            self.assertEqual(entry.attrib, {"name": "nested"})
            self.assertEqual(
                [child.tag for child in entry[0]],
                ["number", "array", "dictionary"],
            )
            self.assertEqual(entry[0][0].text, "1e-1")

    def test_names_use_the_documented_alphabet(self):
        root = ET.fromstring(translate('begin end := ""; _x := 1e0; end'))
        names = [entry.get("name") for entry in root[0]]
        self.assertEqual(names, ["end", "_x"])

    def test_invalid_syntax(self):
        samples = (
            "12", "1.2", "beginend", "{ 1e0 }", "begin x := 1e0 end",
            "begin x1 := 1e0; end", '"open', "(comment\nopen",
            "begin\nx := 1e0;",
        )
        for source in samples:
            with self.subTest(source=source):
                with self.assertRaisesRegex(
                    TranslationError, r"Строка \d+, столбец \d+"
                ):
                    translate(source)

    def test_undefined_and_duplicate_constants(self):
        for source, diagnostic in (
            ("{ ![x]. } x: 1e0;", "не объявлена"),
            ("x: 1e0; x: 2e0;", "уже объявлена"),
        ):
            with self.subTest(source=source):
                with self.assertRaisesRegex(TranslationError, diagnostic):
                    translate(source)

    def test_unrepresentable_xml_character(self):
        with self.assertRaisesRegex(TranslationError, "символ XML"):
            translate('"a\x00b"')


class CommandLineTests(unittest.TestCase):
    """Use the entry point with real files and inspect both streams."""

    def run_cli(self, *args):
        """Launch the translator using the same Python as the tests."""
        return subprocess.run(
            [sys.executable, str(ROOT / "src" / "main.py"), *args],
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

    def test_two_examples(self):
        examples = {
            "greenhouse": ("dictionary/entry[@name='controller']/string",
                           "Полив & климат"),
            "library": ("dictionary/entry[@name='branch']/string",
                        "Центральная библиотека"),
        }
        for name, (xpath, expected) in examples.items():
            with self.subTest(name=name):
                path = ROOT / "examples" / f"{name}.cfg"
                result = self.run_cli("--input", str(path))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, b"")
                self.assertEqual(ET.fromstring(result.stdout).findtext(xpath),
                                 expected)

    def test_bad_config_and_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.cfg"
            path.write_text("begin", encoding="utf-8")
            broken = self.run_cli("-i", str(path))
            missing = self.run_cli("-i", str(path.with_name("missing.cfg")))
        for result in (broken, missing):
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
        self.assertIn("Неожиданный конец файла", broken.stderr.decode())

    def test_requires_input_option(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

