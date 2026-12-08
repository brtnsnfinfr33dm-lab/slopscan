import os
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import slopscan


def write(root, name, src):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(textwrap.dedent(src))


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def types(self):
        return {f["type"] for f in slopscan.scan(self.tmp)["findings"]}

    def test_unreferenced_private(self):
        write(self.tmp, "a.py", """
            def _helper():
                return 1

            def used():
                return 2
        """)
        self.assertIn("unreferenced_private", self.types())

    def test_public_function_is_not_reported(self):
        write(self.tmp, "a.py", """
            def helper():
                return 1
        """)
        self.assertNotIn("unreferenced_private", self.types())

    def test_duplicate_body(self):
        write(self.tmp, "a.py", """
            def one(x):
                a = x + 1
                b = a * 2
                c = b - 3
                d = c / 4
                e = d ** 2
                return e
        """)
        write(self.tmp, "b.py", """
            def two(x):
                a = x + 1
                b = a * 2
                c = b - 3
                d = c / 4
                e = d ** 2
                return e
        """)
        self.assertIn("duplicate_body", self.types())

    def test_swallowed_exception(self):
        write(self.tmp, "a.py", """
            def go():
                try:
                    pass
                except Exception:
                    pass
        """)
        self.assertIn("swallowed_exception", self.types())

    def test_mutable_default(self):
        write(self.tmp, "a.py", """
            def go(items=[]):
                return items
        """)
        self.assertIn("mutable_default", self.types())

    def test_docstring_bloat(self):
        write(self.tmp, "a.py", '''
            def go(x):
                """One.

                Two.
                Three.
                Four.
                Five.
                Six.
                """
                return x
        ''')
        self.assertIn("docstring_bloat", self.types())

    def test_clean_file_has_no_findings(self):
        write(self.tmp, "a.py", """
            def add(a, b):
                return a + b
        """)
        self.assertEqual(self.types(), set())

    def test_skips_virtualenv_and_git(self):
        write(self.tmp, ".venv/lib/a.py", """
            def _dead():
                return 1
        """)
        self.assertEqual(self.types(), set())


if __name__ == "__main__":
    unittest.main()
