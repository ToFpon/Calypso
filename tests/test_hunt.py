"""Chasse de décembre 2026 : chaque cas échouait sur la 1.x d'avant."""

import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import samples  # noqa: E402
from calypso.backend import pdftools as T  # noqa: E402
from calypso.backend.document import Document, PasswordNeeded  # noqa: E402
from calypso.backend.history import History  # noqa: E402
from calypso.backend.jobs import Job  # noqa: E402

RED = (1.0, 0.0, 0.0)


def job():
    return Job("t", lambda j: None)


class HuntTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.book = os.path.join(self.d, "livre.pdf")
        samples.make_book(self.book, 5)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_arrange_keeps_password(self):
        f = os.path.join(self.d, "secret.pdf")
        samples.make_encrypted(self.book, f, "abc")
        T.arrange(job(), f, [(1, 0), (0, 90)], f, "abc", replace=True)
        with self.assertRaises(PasswordNeeded):
            Document.open(f)
        self.assertEqual(Document.open(f, "abc").n_pages, 2)

    def test_arrange_keeps_outline_and_title(self):
        before = Document.open(self.book)
        after = Document.open(T.arrange(job(), self.book, [(i, 0) for i in (0, 1, 2, 4)],
                                        os.path.join(self.d, "o.pdf")))
        self.assertEqual(after.title, before.title)
        self.assertEqual(len(after.outline()), len(before.outline()))

    def test_saved_through_symlink(self):
        link = os.path.join(self.d, "lien.pdf")
        os.symlink(self.book, link)
        doc = Document.open(link)
        doc.add_note(0, 10, 10, "x", RED)
        doc.save(link)
        self.assertFalse(doc.dirty)
        self.assertTrue(os.path.islink(link))

    def test_change_during_save_stays_dirty(self):
        doc = Document.open(self.book)
        doc.add_note(0, 10, 10, "avant", RED)
        real, here = os.fsync, threading.get_ident()

        def fsync(fd):
            if threading.get_ident() == here and not fsync.done:
                fsync.done = True
                doc.add_note(1, 10, 10, "pendant", RED)
            real(fd)
        fsync.done = False
        os.fsync = fsync
        try:
            doc.save(self.book)
        finally:
            os.fsync = real
        self.assertTrue(doc.dirty, "la note posée pendant l'écriture serait perdue sans question")
        doc.save(self.book)
        self.assertFalse(doc.dirty)

    def test_long_name_saved(self):
        f = os.path.join(self.d, "a" * 245 + ".pdf")
        shutil.copy(self.book, f)
        doc = Document.open(f)
        doc.add_note(0, 10, 10, "x", RED)
        doc.save(f)
        self.assertEqual(len(Document.open(f).annots(0)), 1)

    def test_password_starting_with_dash(self):
        for user, owner in (("-abc", ""), ("abc", "--xyz")):
            out = T.protect(job(), self.book, os.path.join(self.d, "p.pdf"), user, owner)
            self.assertEqual(Document.open(out, user).n_pages, 5)

    def test_missing_extension_never_overwrites(self):
        self.assertEqual(T.with_ext(os.path.join(self.d, "livre")), os.path.join(self.d, "livre (2).pdf"))
        self.assertEqual(T.with_ext(os.path.join(self.d, "neuf")), os.path.join(self.d, "neuf.pdf"))
        self.assertEqual(T.with_ext(self.book), self.book)

    def test_history_non_utf8_and_bad_time(self):
        f = os.path.join(self.d, "h.json")
        with open(f, "w") as fh:
            json.dump({self.book: {"time": "hier"}}, fh)
        h = History(f)
        self.assertEqual([p for p, _e in h.recent()], [os.path.realpath(self.book)])
        bad = os.path.join(self.d, os.fsdecode(b"caf\xe9.pdf"))
        shutil.copy(self.book, bad)
        h.remember(bad, {"page": 3})
        self.assertEqual(History(f).state(bad).get("page"), 3)


if __name__ == "__main__":
    unittest.main()
