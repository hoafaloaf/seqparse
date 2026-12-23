"""Test file sequence discovery on disk."""

import os
import tempfile
from typing import Any, cast
import unittest
from unittest import mock

import seqparse
from seqparse import seqparse as seqparse_module
from seqparse import sequences, test

###############################################################################
# class: TestSeqparseModule


class TestSeqparseModule(unittest.TestCase):
    """Test file discovery on the seqparse module."""

    _test_ext = "exr"
    _test_file_name = "TEST_DIR"
    _test_root = "test_dir"
    _singletons = ("singleton0.jpg", "singleton1.jpg")

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_singletons(self, mock_api_call):
        """Seqparse: Test file singleton discovery from disk location."""
        # Expected outputs ...
        output = [os.path.join(self._test_root, x) for x in self._singletons]

        entries = []
        for file_name in output:
            entries.append(test.DirEntry(file_name))

        mock_api_call.return_value = iter(entries)

        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)

        file_names = parser.singletons

        self.assertIn(self._test_root, file_names)
        self.assertEqual(self._test_root, file_names[self._test_root].path)
        self.assertEqual(len(file_names), 1)
        self.assertEqual(
            len(file_names[self._test_root]), len(self._singletons)
        )
        self.assertEqual(
            sorted(self._singletons), sorted(file_names[self._test_root])
        )

        # Check parser output ...
        self.assertEqual(sorted(map(str, parser.output())), output)

        # Test seqs_only option ...
        self.assertEqual(sorted(parser.output(seqs_only=True)), [])

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_single_padded_file(self, mock_api_call):
        """Seqparse: Test single padded file sequence discovery."""
        frames = {4: [1]}

        # Expected outputs ...
        frame_seq_output = "0001"
        file_seq_output = ".".join(
            (self._test_file_name, frame_seq_output, self._test_ext)
        )
        final_output = os.path.join(self._test_root, file_seq_output)

        input_entries = test.generate_entries(
            ext=self._test_ext,
            frames=frames,
            name=self._test_file_name,
            root=self._test_root,
        )

        mock_api_call.return_value = iter(input_entries)

        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)

        data = parser.sequences

        test_output = list(parser.output())
        self.assertEqual(len(test_output), 1)
        self.assertEqual(str(test_output[0]), final_output)

        # Check the structure of the sequences property.
        self.assertIn(self._test_root, data)
        self.assertEqual(len(data), 1)
        self.assertIn(self._test_file_name, data[self._test_root])
        self.assertEqual(len(data[self._test_root]), 1)

        # Now check the file sequence itself.
        file_seq = data[self._test_root][self._test_file_name]

        test_output = list(file_seq.output())

        self.assertEqual(len(test_output), 1)
        self.assertEqual(str(test_output[0]), final_output)

        self.assertIn(self._test_ext, file_seq)
        self.assertEqual(len(file_seq), 1)
        self.assertTrue(4 in file_seq[self._test_ext])
        self.assertEqual(len(file_seq[self._test_ext]), 1)

        # And finally, the file sequence.
        file_seq = file_seq[self._test_ext][4]

        self.assertEqual(len(file_seq), len(frames[4]))
        self.assertEqual(str(file_seq), final_output)

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_simple_sequence(self, mock_api_call):
        """Seqparse: Test simple file sequence discovery."""
        frames = {4: [0, 1, 2, 3, 4]}

        # Expected outputs ...
        frame_seq_output = "0000-0004"
        file_seq_output = ".".join(
            (self._test_file_name, frame_seq_output, self._test_ext)
        )
        final_output = os.path.join(self._test_root, file_seq_output)

        input_entries = test.generate_entries(
            ext=self._test_ext,
            frames=frames,
            name=self._test_file_name,
            root=self._test_root,
        )

        mock_api_call.return_value = iter(input_entries)

        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)

        data = parser.sequences

        test_output = list(parser.output())
        self.assertEqual(len(test_output), 1)
        self.assertEqual(str(test_output[0]), final_output)

        # Check the structure of the sequences property.
        self.assertIn(self._test_root, data)
        self.assertEqual(len(data), 1)
        self.assertIn(self._test_file_name, data[self._test_root])
        self.assertEqual(len(data[self._test_root]), 1)

        # Now check the file sequence itself.
        file_seq = data[self._test_root][self._test_file_name]

        test_output = list(file_seq.output())

        self.assertEqual(len(test_output), 1)
        self.assertEqual(str(test_output[0]), final_output)

        self.assertIn(self._test_ext, file_seq)
        self.assertEqual(len(file_seq), 1)
        self.assertTrue(4 in file_seq[self._test_ext])
        self.assertEqual(len(file_seq[self._test_ext]), 1)

        # And finally, the file sequence.
        file_seq = file_seq[self._test_ext][4]

        self.assertEqual(len(file_seq), len(frames[4]))
        self.assertEqual(str(file_seq), final_output)

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_complex_sequence(self, mock_api_call):
        """Seqparse: Test complex file sequence discovery."""
        frames = {
            1: [5, 6, 7, 8, 114, 199, 2000],
            3: [8, 9, 10, 12],
            4: [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 101],
        }

        input_entries = test.generate_entries(
            ext=self._test_ext,
            frames=frames,
            name=self._test_file_name,
            root=self._test_root,
        )

        # Expected output frame sequences. Note how frames 114, 199 move to the
        # "pad 3" group and 2000 moves to the "pad 4" group!
        output_seqs = {
            1: "5-8",
            3: "008-010,012,114,199",
            4: "0000-0006,0008-0012x2,0101,2000",
        }

        # Expected final output (where "/" is os.sep):
        # test_dir/TEST_DIR.5-8.exr
        # test_dir/TEST_DIR.008-010,012,114,199.exr
        # test_dir/TEST_DIR.0000-0006,0008-0012x2,0101,2000.exr

        mock_api_call.return_value = iter(input_entries)

        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)

        final_output = []
        for pad, seq_frames in sorted(output_seqs.items()):
            bits = (self._test_file_name, seq_frames, self._test_ext)
            output_seqs[pad] = os.path.join(self._test_root, ".".join(bits))
            final_output.append(output_seqs[pad])

        data = parser.sequences

        # Check the structure of the sequences property.
        self.assertIn(self._test_root, data)
        self.assertEqual(len(data), 1)
        self.assertIn(self._test_file_name, data[self._test_root])
        self.assertEqual(len(data[self._test_root]), 1)

        # Now check the file sequence itself.
        file_seq = data[self._test_root][self._test_file_name]

        test_output = list(file_seq.output())
        self.assertEqual(len(test_output), 3)
        self.assertEqual(list(map(str, test_output)), final_output)

        self.assertIn(self._test_ext, file_seq)
        self.assertEqual(len(file_seq), 1)
        self.assertEqual(set(file_seq[self._test_ext]), set(output_seqs))

        # And finally, the file sequences.
        for pad in sorted(output_seqs):
            self.assertEqual(
                output_seqs[pad], str(file_seq[self._test_ext][pad])
            )

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_nested_sequences(self, mock_api_call):
        """Seqparse: Test file sequence discovery in nested directories."""
        mock_api_call.side_effect = test.mock_scandir_deep

        print("\n\n  SEQUENCES\n  ---------")
        test.initialise_mock_scandir_data(self._test_root)
        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)
        for seq in parser.output():
            print(" ", seq)

        print("\n  MAX LEVELS\n  ----------")
        for max_levels in range(-1, 4):
            test.initialise_mock_scandir_data(self._test_root)
            parser = seqparse.get_parser()
            parser.scan_path(self._test_root, max_levels=max_levels)

            expected_seqs = max_levels + 2
            if max_levels == -1:
                expected_seqs = 5

            seqs = list(parser.output())
            blurb = "  o max_levels == {:d}: {:d} ({:d} expected) entries"
            print(blurb.format(max_levels, len(seqs), expected_seqs))

            for seq in seqs:
                print("    -", seq)
            self.assertEqual(len(seqs), expected_seqs)

        print("\n  MIN LEVELS\n  ----------")
        for min_levels in range(-1, 4):
            test.initialise_mock_scandir_data(self._test_root)
            parser = seqparse.get_parser()
            parser.scan_path(self._test_root, min_levels=min_levels)

            # Level 0 holds two sequences, each deeper level holds one.
            expected_seqs = 4 - min_levels
            if min_levels < 1:
                expected_seqs = 5

            seqs = list(parser.output())
            blurb = "  o min_levels == {:d}: {:d} ({:d} expected) entries"
            print(blurb.format(min_levels, len(seqs), expected_seqs))

            for seq in seqs:
                print("    -", seq)
            self.assertEqual(len(seqs), expected_seqs)

        print("")

    def test_valid_frame_sequences(self):
        """Seqparse: Test validity of simple frame ranges."""
        good_frame_seqs = [
            "0001",
            ",0001",
            "0001,",
            "0001-0001",
            "0001-0001x0",
            "0001-0003x3",
            "0001,0003",
            "0001,,0003",
            "0001-0010",
            "0001-0010x0",
            "0001-0011x2",
            "0001-0012x2",
            "0001-0005,0007-0010",
            "0001-0005x2,0007-0010",
            "0001-0005,0007-0011x2",
            "0001-0005,0006,0008-0012x2",
            "0001,0003-0007,0009-0015x2",
            "3,1,5,7",
            "01-05,03-07",
        ]
        bad_frame_seqs = [
            "-0001",
            "0001-",
            "0001x2",
            "x2",
            "0001,0003x2",
            "0001-0005x",
            "0010-0001",
            "x",
            ",",
            ",,",
            "",
        ]

        print("\n\n  GOOD SEQUENCES\n  --------------")
        for frame_seq in good_frame_seqs:
            output = seqparse.validate_frame_sequence(frame_seq)
            print(f"  o {frame_seq!r} --> {output!r}")
            self.assertTrue(output)

        print("\n  BAD SEQUENCES\n  -------------")
        for frame_seq in bad_frame_seqs:
            print(f"  o {frame_seq!r}")
            self.assertFalse(seqparse.validate_frame_sequence(frame_seq))

        print("")

    def test_add_file_sequence(self):
        """Seqparse: Test file sequence addition via seqparse.add_file."""
        input_file = ".".join((self._test_file_name, "0005", self._test_ext))
        input_file = os.path.join(self._test_root, input_file)

        # Expected outputs ...
        input_frame_seq = "0000-0004"
        output_frame_seq = "0000-0005"
        input_file_seq = ".".join(
            (self._test_file_name, input_frame_seq, self._test_ext)
        )
        input_file_seq = os.path.join(self._test_root, input_file_seq)
        output_file_seq = ".".join(
            (self._test_file_name, output_frame_seq, self._test_ext)
        )
        output_file_seq = os.path.join(self._test_root, output_file_seq)

        print("\n\n  INPUT FILES\n  -----------")
        print("  o", input_file_seq)
        print("  o", input_file)

        parser = seqparse.get_parser()
        parser.add_file(input_file_seq)
        parser.add_file(input_file)

        output = list(parser.output())

        print("\n  OUTPUT FILES\n  ------------")
        for line in output:
            print("  o", line)

        print("\n  EXPECTED OUTPUT\n  ---------------")
        print("  o", output_file_seq)
        print("")

        self.assertEqual(len(output), 1)
        self.assertEqual(str(output[0]), output_file_seq)

        input_frame_seq = "0000-0002,,0003-0005"
        input_file_seq = ".".join(
            (self._test_file_name, input_frame_seq, self._test_ext)
        )
        input_file_seq = os.path.join(self._test_root, input_file_seq)

        print("\n  INPUT FILES\n  -----------")
        print("  o", input_file_seq)
        print("  o", input_file)

        parser = seqparse.get_parser()
        parser.add_file(input_file_seq)
        parser.add_file(input_file)

        output = list(parser.output())

        print("\n  OUTPUT FILES\n  ------------")
        for line in output:
            print("  o", line)

        print("\n  EXPECTED OUTPUT\n  ---------------")
        print("  o", output_file_seq)
        print("")

        self.assertEqual(len(output), 1)
        self.assertEqual(str(output[0]), output_file_seq)

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_inversion(self, mock_api_call):
        """Seqparse: Test usage of the "missing" option in Seqparse.output."""
        file_path = os.path.join(self._test_root, self._test_file_name)
        chunk_in = sequences.FrameChunk(first=1, last=11, step=2, pad=4)
        fseq = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=chunk_in
        )

        input_entries = [test.DirEntry(x) for x in fseq]

        mock_api_call.return_value = input_entries

        chunk_out = sequences.FrameChunk(first=2, last=10, step=2, pad=4)
        expected = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=chunk_out
        )

        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)
        inverted = list(parser.output(missing=True))

        self.assertEqual(len(inverted), 1)

        print("\n\n  SEQUENCE\n  --------")
        print("  input files:   ", fseq)
        print("  expected files:", expected)
        print("  inverted files:", inverted[0])

        self.assertEqual(str(inverted[0]), str(expected))

        fseq = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=[1, 2, 3, 4, 6], pad=4
        )

        input_entries = [test.DirEntry(x) for x in fseq]

        mock_api_call.return_value = input_entries

        expected = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=[5], pad=4
        )

        parser = seqparse.get_parser()
        parser.scan_path(self._test_root)
        inverted = list(parser.output(missing=True))

        self.assertEqual(len(inverted), 1)

        print("\n\n  SEQUENCE\n  --------")
        print("  input files:   ", fseq)
        print("  expected files:", expected)
        print("  inverted files:", inverted[0])

        self.assertEqual(str(inverted[0]), str(expected))

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_scan_options(self, mock_api_call):
        """Seqparse: Make sure scan_options works as expected."""
        frames = {4: (1, 2, 3, 4, 6)}
        input_entries = test.generate_entries(
            name="test", ext="py", frames=frames, root=self._test_root
        )

        input_entries.extend(
            test.generate_entries(
                name=".test", ext="py", frames=frames, root=self._test_root
            )
        )

        input_entries.append(
            test.DirEntry(os.path.join(self._test_root, "pony.py"))
        )

        mock_api_call.return_value = input_entries

        parser = seqparse.get_parser()
        parser.scan_options["stat"] = True
        parser.scan_path(self._test_root)
        output: list[Any] = list(parser.output())
        expected = [
            os.path.join(self._test_root, "test.0001-0004,0006.py"),
            os.path.join(self._test_root, "pony.py"),
        ]

        self.assertEqual(len(output), 2)
        self.assertEqual(list(map(str, output)), expected)
        self.assertEqual(output[0].ctime, 1490908340)
        self.assertEqual(output[0].mtime, 1490908305)
        self.assertEqual(output[0].size, 36520)

        parser = seqparse.get_parser()
        parser.scan_options["all"] = True
        parser.scan_path(self._test_root)
        output = list(parser.output())
        expected = [
            os.path.join(self._test_root, ".test.0001-0004,0006.py"),
            os.path.join(self._test_root, "test.0001-0004,0006.py"),
            os.path.join(self._test_root, "pony.py"),
        ]

        self.assertEqual(len(output), 3)
        self.assertEqual(list(map(str, output)), expected)

    def test_api_calls(self):
        """Seqparse: Test API calls at root of module."""
        chunk = sequences.FrameChunk(first=1, last=7, step=2, pad=4)
        seq = seqparse.get_sequence(list(range(1, 8, 2)), pad=4)
        self.assertTrue(isinstance(seq, sequences.FrameSequence))
        self.assertEqual(str(seq), "0001-0007x2")

        expected = sequences.FrameChunk(first=2, last=6, step=2, pad=4)
        inverted = seqparse.invert(chunk)
        self.assertEqual(str(inverted), str(expected))
        inverted = seqparse.invert(seq)
        self.assertEqual(str(inverted), str(expected))

        with self.assertRaises(TypeError):
            seqparse.invert(seqparse.get_parser())  # pyright: ignore[reportArgumentType]

        self.assertEqual(seqparse.get_version(), seqparse.__version__)


###############################################################################
# class: TestScanPaths

_TREE_FILES = (
    "shot.0001.exr",
    "shot.0002.exr",
    "shot.0003.exr",
    "plate.0101.tif",
    "plate.0102.tif",
    "a.1.x",
    "a.10.x",
    "a.0001.x",
    "0001.exr",
    "0002.exr",
    "foo.1-3.exr",
    "big.1234567890123456789012345.exr",
    "notes.txt",
    "readme",
    os.path.join("sub", "inner.0001.exr"),
    os.path.join("sub", "inner.0002.exr"),
)


def _posix(path):
    """A path with native separators written with "/", for comparisons."""
    return path.replace(os.sep, "/")


def _make_files(root, names):
    """Create files (whose contents are their names) under root."""
    for name in names:
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(name)


def _names(parser):
    """The parser's output as "/"-separated paths."""
    return [_posix(str(x)) for x in parser.output()]


class TestScanPaths(unittest.TestCase):
    """Test the bulk and per-file scan paths on real directories."""

    def setUp(self):
        """Give each test its own temporary root directory."""
        self.root = self.enterContext(tempfile.TemporaryDirectory())

    def test_per_file_path_matches_bulk_path(self):
        """Seqparse: A subclass scanning per file matches the bulk scan."""
        _make_files(self.root, _TREE_FILES)

        class PerFile(seqparse_module.Seqparse):
            """Overrides add_file only to call super, so it scans per file."""

            def add_file(self, file_name):
                super().add_file(file_name)

        for stat in (False, True):
            with self.subTest(stat=stat):
                bulk = seqparse.get_parser()
                per_file = PerFile()
                bulk.scan_options["stat"] = stat
                per_file.scan_options["stat"] = stat
                bulk.scan_path(self.root)
                per_file.scan_path(self.root)

                self.assertFalse(bulk._customized())
                self.assertTrue(per_file._customized())

                names = _names(bulk)
                self.assertEqual(_names(per_file), names)
                self.assertIn(
                    _posix(
                        os.path.join(self.root, "sub", "inner.0001,0002.exr")
                    ),
                    names,
                )
                self.assertIn(
                    _posix(os.path.join(self.root, "foo.1-3.exr")), names
                )
                self.assertEqual(
                    [(x.size, x.mtime) for x in per_file.output()],
                    [(x.size, x.mtime) for x in bulk.output()],
                )

    def test_generator_of_entries_is_accepted(self):
        """Seqparse: _add_from_scan takes a generator of DirEntry objects."""
        flat = os.path.join(self.root, "flat")
        _make_files(flat, ("shot.0001.exr", "shot.0002.exr", "notes.txt"))

        expected = seqparse.get_parser()
        expected.scan_path(flat)

        parser = seqparse.get_parser()
        with os.scandir(flat) as it:
            parser._add_from_scan(entry for entry in it)
        self.assertEqual(_names(parser), _names(expected))
        self.assertEqual(len(_names(parser)), 2)

        empty = os.path.join(self.root, "empty")
        os.makedirs(empty)
        for label in ("list", "iterator", "empty directory"):
            with self.subTest(label):
                parser = seqparse.get_parser()
                if label == "list":
                    parser._add_from_scan([])
                elif label == "iterator":
                    parser._add_from_scan(iter(()))
                else:
                    with os.scandir(empty) as it:
                        parser._add_from_scan(entry for entry in it)
                self.assertEqual(len(parser.locations), 0)
                self.assertEqual(_names(parser), [])

    def test_stat_failure_keeps_files_added_before_it(self):
        """Seqparse: A failing stat keeps earlier files and the failing one."""

        class DirEntry:
            """A stand-in for os.DirEntry whose stat may fail."""

            def __init__(self, path, fail):
                self.name = os.path.basename(path)
                self.path = path
                self._fail = fail

            def stat(self, follow_symlinks=True):
                if self._fail:
                    raise PermissionError(self.path)
                return os.stat(self.path)

        cases = (
            (
                "frame",
                ("shot.0001.exr", "shot.0002.exr", "shot.0003.exr"),
                ["shot.0001,0002.exr"],
            ),
            (
                "singleton",
                ("a.jpg", "b.jpg", "c.jpg"),
                ["a.jpg", "b.jpg"],
            ),
        )
        for label, names, expected in cases:
            with self.subTest(label):
                root = os.path.join(self.root, label)
                _make_files(root, names)
                # The third entry is the one whose stat fails.
                entries = [
                    DirEntry(os.path.join(root, name), index == 2)
                    for index, name in enumerate(names)
                ]

                parser = seqparse.get_parser()
                parser.scan_options["stat"] = True
                with self.assertRaises(PermissionError):
                    parser._add_from_scan(cast(Any, entries))

                self.assertEqual(
                    _names(parser),
                    [_posix(os.path.join(root, name)) for name in expected],
                )

    def test_add_file_override_is_called_per_file(self):
        """Seqparse: An overridden add_file is called once per scanned file."""
        _make_files(self.root, _TREE_FILES)
        seen = []

        class AddFile(seqparse_module.Seqparse):
            """Records each DirEntry passed to add_file."""

            def add_file(self, file_name):
                seen.append(_posix(os.fspath(file_name)))
                super().add_file(file_name)

        parser = AddFile()
        parser.scan_path(self.root)

        expected = sorted(
            _posix(os.path.join(self.root, name)) for name in _TREE_FILES
        )
        self.assertEqual(sorted(seen), expected)
        self.assertEqual(len(_names(parser)), 10)

    def test_add_file_set_on_the_instance_is_called_per_file(self):
        """Seqparse: A hook assigned to one parser is honored too."""
        _make_files(self.root, _TREE_FILES)
        parser = seqparse.get_parser()
        with mock.patch.object(
            parser, "add_file", wraps=parser.add_file
        ) as add_file:
            parser.scan_path(self.root)
        self.assertEqual(add_file.call_count, len(_TREE_FILES))

    def test_parser_state_without_newer_attributes(self):
        """Seqparse: A parser pickled by an older 2.0.0rc still scans."""
        _make_files(self.root, ("notes.txt",))
        parser = seqparse_module.Seqparse.__new__(seqparse_module.Seqparse)
        parser.__dict__.update(
            {
                name: value
                for name, value in vars(seqparse.get_parser()).items()
                if name in ("_locs", "_options")
            }
        )
        parser.scan_options["stat"] = True
        parser.scan_path(self.root)
        self.assertEqual([x.size for x in parser.output()], [len("notes.txt")])

    def test_add_path_override_is_called_per_file(self):
        """Seqparse: An overridden _add_path is called once per scanned file."""
        _make_files(self.root, _TREE_FILES)
        seen = []

        class AddPath(seqparse_module.Seqparse):
            """Records each path passed to _add_path."""

            def _add_path(self, path, on_disk, entry):
                seen.append((_posix(path), on_disk))
                super()._add_path(path, on_disk, entry)

        parser = AddPath()
        parser.scan_path(self.root)

        expected = sorted(
            _posix(os.path.join(self.root, name)) for name in _TREE_FILES
        )
        self.assertEqual(sorted(path for path, _ in seen), expected)
        self.assertTrue(all(on_disk for _, on_disk in seen))

    def test_scandir_walk_override_files_each_under_its_directory(self):
        """Seqparse: Entries from two directories in one list stay separate."""
        one = os.path.join(self.root, "one")
        two = os.path.join(self.root, "two")
        _make_files(one, ("a.0001.exr", "a.0002.exr", "solo.jpg"))
        _make_files(two, ("a.0001.exr", "b.0007.tif"))

        class Walker(seqparse_module.Seqparse):
            """Yields the entries of both directories in a single list."""

            def _scandir_walk(self, *args, **kwargs):
                entries = []
                for path in (one, two):
                    with os.scandir(path) as it:
                        entries.extend(it)
                yield 0, [], entries

        parser = Walker()
        parser.scan_path(self.root)

        self.assertEqual(
            _names(parser),
            [
                _posix(os.path.join(one, "a.0001,0002.exr")),
                _posix(os.path.join(one, "solo.jpg")),
                _posix(os.path.join(two, "a.0001.exr")),
                _posix(os.path.join(two, "b.0007.tif")),
            ],
        )

    def test_scanning_same_directory_twice_adds_no_duplicates(self):
        """Seqparse: A second scan of the same directory adds nothing."""
        _make_files(self.root, _TREE_FILES)

        for stat in (False, True):
            with self.subTest(stat=stat):
                parser = seqparse.get_parser()
                parser.scan_options["stat"] = stat
                parser.scan_path(self.root)
                once = _names(parser)
                parser.scan_path(self.root)
                twice = _names(parser)

                self.assertTrue(once)
                self.assertEqual(twice, once)
                self.assertEqual(len(set(twice)), len(twice))
