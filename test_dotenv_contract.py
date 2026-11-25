import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ContractTests(unittest.TestCase):
    def test_process_environment_checks_template_without_exposing_extras(self):
        with tempfile.TemporaryDirectory() as directory:
            template = Path(directory) / ".env.example"
            template.write_text("DC_REQUIRED=\nDC_OPTIONAL=\nDC_PRESENT=\n", encoding="utf-8")
            command = [sys.executable, "-m", "dotenv_contract", str(template),
                       "--process-env", "--optional", "DC_OPTIONAL"]
            env = {key: value for key, value in os.environ.items() if not key.startswith("DC_")}
            env.update(DC_PRESENT="", DC_UNRELATED="synthetic-secret")
            for code in (1, 0):
                with self.subTest(code=code):
                    result = subprocess.run(command, env=env, capture_output=True,
                                            text=True, timeout=10)
                    self.assertEqual(result.returncode, code, result.stderr)
                    self.assertEqual(json.loads(result.stdout), {
                        "missing": ["DC_REQUIRED"] if code else [], "unexpected": [],
                    })
                    self.assertEqual(result.stderr, "")
                env["DC_REQUIRED"] = "synthetic-value"

            result = subprocess.run([*command, str(template)], env=env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def run_check(self, template, environment, *options):
        with tempfile.TemporaryDirectory() as directory:
            expected = Path(directory) / ".env.example"
            actual = Path(directory) / ".env"
            expected.write_text(template, encoding="utf-8")
            actual.write_text(environment, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-m", "dotenv_contract", str(expected), str(actual), *options],
                capture_output=True, text=True, timeout=10,
            )

    def test_invalid_utf8_identifies_the_file_without_printing_values(self):
        with tempfile.TemporaryDirectory() as directory:
            template = Path(directory) / ".env.example"
            environment = Path(directory) / ".env"
            for invalid, source in ((template, str(environment)),
                                    (environment, str(environment)),
                                    (template, "--process-env")):
                with self.subTest(invalid=invalid.name, source=source):
                    for path in (template, environment):
                        path.write_bytes(b"TOKEN=synthetic-\xff-value\n" if path == invalid
                                         else b"TOKEN=\n")
                    result = subprocess.run(
                        [sys.executable, "-m", "dotenv_contract", str(template), source],
                        capture_output=True, text=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr.strip(), f"{invalid}: expected UTF-8 text")

    def test_matching_keys_allow_distinct_values_and_export(self):
        result = self.run_check("# defaults\nPORT=80\nTOKEN=\n",
                                "\ufeffexport TOKEN='fake-secret'\nPORT = 8080\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"missing": [], "unexpected": []})
        self.assertNotIn("fake-secret", result.stdout + result.stderr)

    def test_drift_reports_sorted_names_only(self):
        result = self.run_check("Z=\nA=\n", "EXTRA=fake-secret\n")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout),
                         {"missing": ["A", "Z"], "unexpected": ["EXTRA"]})
        self.assertNotIn("fake-secret", result.stdout + result.stderr)

    def test_invalid_and_duplicate_declarations_hide_source_values(self):
        for environment in ("A=fake-secret\nA=again\n", "invalid fake-secret\n"):
            with self.subTest(environment=environment):
                result = self.run_check("A=\n", environment)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("fake-secret", result.stderr)

    def test_multiline_quoted_values_do_not_expose_continuation_text(self):
        for quote in ("'", '"'):
            multiline = f"TOKEN={quote}first\nSECRET_FRAGMENT=last{quote}\n"
            for template, environment in ((multiline, "TOKEN=\n"), ("TOKEN=\n", multiline)):
                with self.subTest(quote=quote, in_template=template == multiline):
                    result = self.run_check(template, environment, "--allow-extra")
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(":1: expected a closing quote on the same line", result.stderr)
                    self.assertNotIn("SECRET_FRAGMENT", result.stderr)

    def test_single_line_quotes_allow_escaped_quotes_and_backslashes(self):
        environment = r"""SINGLE='it\'s set' # comment
DOUBLE="escaped \" quote and trailing backslash \\"
LITERAL=it's unquoted
"""
        result = self.run_check("SINGLE=\nDOUBLE=\nLITERAL=\n", environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"missing": [], "unexpected": []})

    def test_quoted_values_reject_trailing_text_without_echoing_it(self):
        for quote in ("'", '"'):
            malformed = f"TOKEN={quote}sample{quote}synthetic-suffix\n"
            for template, environment in ((malformed, "TOKEN=\n"), ("TOKEN=\n", malformed)):
                with self.subTest(quote=quote, in_template=template == malformed):
                    result = self.run_check(template, environment)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(":1: expected a comment or end of line", result.stderr)
                    self.assertNotIn("sample", result.stderr)
                    self.assertNotIn("synthetic-suffix", result.stderr)

    def test_quoted_values_allow_inline_comments(self):
        result = self.run_check("A=\nB=\n", 'A="sample"# comment\nB=\'sample\'  # comment\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"missing": [], "unexpected": []})

    def test_optional_keys_and_local_overrides(self):
        result = self.run_check("APP_PORT=\nDEBUG=\nTRACE=\n",
                                "APP_PORT=8080\nLOCAL_OVERRIDE=fake-secret\n",
                                "--optional", "DEBUG", "--optional", "TRACE", "--allow-extra")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"missing": [], "unexpected": []})
        self.assertNotIn("fake-secret", result.stdout + result.stderr)

    def test_allow_extra_does_not_hide_missing_required_keys(self):
        result = self.run_check("REQUIRED=\nDEBUG=\n", "LOCAL=1\n",
                                "--optional", "DEBUG", "--allow-extra")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {"missing": ["REQUIRED"], "unexpected": []})

    def test_optional_key_must_exist_in_the_template(self):
        result = self.run_check("DEBUG=\n", "DEBUG=1\n", "--optional", "DEBG")
        self.assertEqual(result.returncode, 2)
        self.assertIn("declared in the template", result.stderr)
