"""Kiwix 3.8.2 compares library versions using integer st_mtime."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from core import downloads


class LibraryReloadTests(unittest.TestCase):
    def test_fast_add_remove_restore_advances_reader_timestamp(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "library.xml"
            empty = '<library><book id="other" path="other.zim"/></library>'
            added = empty.replace("</library>", '<book id="a" path="a.zim"/></library>')
            library.write_text(empty)
            stamp = 1700000000
            os.utime(library, (stamp, stamp))

            def manage(command, cwd, **kwargs):
                pending = cwd / command[1]
                pending.write_text(added if command[2] == "add" else empty)
                # Simulate several native edits within the same second.
                os.utime(pending, (stamp, stamp))

            with patch.object(downloads.subprocess, "run", manage):
                previous = stamp
                for operation, count in [(downloads.index_archive, 2),
                                         (downloads.unindex_archive, 1),
                                         (downloads.index_archive, 2)]:
                    operation(root, "a.zim")
                    self.assertEqual(len(downloads.indexed_books(root)), count)
                    current = int(library.stat().st_mtime)
                    self.assertGreater(current, previous)
                    previous = current

    def test_newer_native_timestamp_is_preserved(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "library.xml"
            pending = root / ".library.pending.xml"
            library.write_text("<library/>")
            pending.write_text("<library/>")
            os.utime(library, (1000000000, 1000000000))
            os.utime(pending, (1000000100, 1000000100))
            downloads._publish_library(pending, library)
            self.assertEqual(library.stat().st_mtime, 1000000100)
            self.assertFalse(pending.exists())
