"""Tests for the seqls script (seqparse.cli.seqls)."""

import contextlib
import copy
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from typing import Any
import unittest
from unittest import mock

import seqparse
from seqparse import seqparse as seqparse_module
from seqparse import sequences, test
from seqparse.cli import seqls
from seqparse.test import test_windows_paths


def _debug_main(args, **kwargs) -> Any:
    """Run seqls.main, returning its result (typed loosely for the tests)."""
    return seqls.main(args, _debug=True, **kwargs)


def _posix(text: str) -> str:
    """Path text with the native separators replaced by "/"."""
    return text.replace(os.sep, "/")


###############################################################################
# class: TestFrameSequences


class TestSeqls(unittest.TestCase):
    """Test basic functionality on the seqls script."""

    _test_ext = "exr"
    _test_file_name = "TEST_DIR"
    _test_root = "test_dir"
    _singletons = ("singleton0.jpg", "singleton1.jpg")

    def test_parse_args(self):
        """Seqls: Test seqls argument parsing."""
        defaults = {
            "all": False,
            "empty": False,
            "human_readable": False,
            "json": False,
            "long_format": False,
            "max_levels": [-1],
            "min_levels": [-1],
            "missing": False,
            "search_path": ["."],
            "seqs_only": False,
            "version": False,
        }
        args = vars(seqls.parse_args([]))
        self.assertEqual(args, defaults)

        # fmt: off
        data = [
            (["-laH"], {
                "all": True, "human_readable": True, "long_format": True}),
            (shlex.split("test_dir -l"), {
                "search_path": ["test_dir"], "long_format": True}),
            (shlex.split("--maxdepth 0"), {"max_levels": [0]}),
            (["test_dir"], {"search_path": ["test_dir"]}),
            (shlex.split("--maxdepth 0 --mindepth 2"), {
                "max_levels": [0], "min_levels": [2]}),
            (shlex.split("--maxdepth 1 -S"), {
                "max_levels": [1], "seqs_only": True}),
            (["--empty"], {"empty": True, "seqs_only": True}),
            (["-"], {"search_path": ["-"]}),
            (shlex.split("-m test_dir"), {
                "missing": True, "search_path": ["test_dir"],
                "seqs_only": True})]
        # fmt: on

        for input_args, updated_options in data:
            expected_options = copy.deepcopy(defaults)
            expected_options.update(updated_options)
            self.assertEqual(
                expected_options, vars(seqls.parse_args(input_args))
            )

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_seqls_with_arguments(self, mock_api_call):
        """Seqls: Test seqls with supplied arguments."""
        mock_api_call.side_effect = test.mock_scandir_deep

        args = seqls.parse_args(["--version"])
        version = _debug_main(args)
        self.assertEqual(version, seqparse.get_version(pretty=True))

        print("\n  SEQUENCES\n  ---------")
        test.initialise_mock_scandir_data(
            os.path.join(os.getcwd(), self._test_root)
        )
        args = seqls.parse_args(["test_dir"])
        seqs = list(_debug_main(args))
        for seq in seqs:
            print(" ", seq)

        print("\n  MAX LEVELS\n  ----------")
        for max_levels in range(-1, 4):
            test.initialise_mock_scandir_data(
                os.path.join(os.getcwd(), self._test_root)
            )
            args = seqls.parse_args(
                shlex.split(f"test_dir --maxdepth {max_levels:d}")
            )
            seqs = list(_debug_main(args))

            expected_seqs = max_levels + 2
            if max_levels == -1:
                expected_seqs = 5

            blurb = "  o max_levels == {:d}: {:d} ({:d} expected) entries"
            print(blurb.format(max_levels, len(seqs), expected_seqs))

            for seq in seqs:
                print("    -", seq)
            self.assertEqual(len(seqs), expected_seqs)

        print("\n  MIN LEVELS\n  ----------")
        for min_levels in range(-1, 4):
            test.initialise_mock_scandir_data(
                os.path.join(os.getcwd(), self._test_root)
            )
            args = seqls.parse_args(
                shlex.split(f"test_dir --mindepth {min_levels:d}")
            )
            seqs = list(_debug_main(args))

            # Level 0 holds two sequences, each deeper level holds one.
            expected_seqs = 4 - min_levels
            if min_levels < 1:
                expected_seqs = 5

            blurb = "  o min_levels == {:d}: {:d} ({:d} expected) entries"
            print(blurb.format(min_levels, len(seqs), expected_seqs))

            for seq in seqs:
                print("    -", seq)
            self.assertEqual(len(seqs), expected_seqs)

        print("")

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_singletons(self, mock_api_call):
        """Seqls: Test file singleton discovery from disk location."""
        output = [os.path.join(self._test_root, x) for x in self._singletons]

        entries = []
        for file_name in output:
            entries.append(test.DirEntry(file_name))

        mock_api_call.return_value = iter(entries)

        args = seqls.parse_args(["test_dir"])
        file_names = list(_debug_main(args))
        self.assertEqual(sorted(file_names), output)

        # Test seqs_only option ...
        args = seqls.parse_args(["test_dir", "-S"])
        file_names = list(_debug_main(args))
        self.assertEqual(file_names, [])

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_missing_option(self, mock_api_call):
        """Seqls: Test missing option."""
        file_path = os.path.join(self._test_root, self._test_file_name)

        chunk_in = sequences.FrameChunk(first=1, last=11, step=2, pad=4)
        fseq = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=chunk_in
        )

        input_entries = list(map(test.DirEntry, fseq))

        mock_api_call.return_value = iter(input_entries)

        chunk_out = sequences.FrameChunk(first=2, last=10, step=2, pad=4)
        expected = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=chunk_out
        )

        args = seqls.parse_args(["test_dir", "-m"])
        inverted = _debug_main(args)

        self.assertEqual(len(inverted), 1)

        print("\n\n  SEQUENCE\n  --------")
        print("  input files:   ", fseq)
        print("  expected files:", expected)
        print("  inverted files:", inverted[0])

        self.assertEqual(inverted[0], str(expected))

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_long_format_option(self, mock_api_call):
        """Seqls: Test the long-format option."""
        frames = {4: (1, 2, 3, 4, 6)}
        root_dir = os.path.join(os.getcwd(), self._test_root)
        input_entries = test.generate_entries(
            name="test", ext="py", frames=frames, root=root_dir
        )

        input_entries.extend(
            test.generate_entries(
                name=".test", ext="py", frames=frames, root=self._test_root
            )
        )

        input_entries.append(test.DirEntry(os.path.join(root_dir, "pony.py")))

        file_date = time.strftime("%Y/%m/%d %H:%M", time.localtime(1490997828))
        fseq_date = time.strftime("%Y/%m/%d %H:%M", time.localtime(1490908305))
        opts = {
            "file_date": file_date,
            "fseq_date": fseq_date,
            "root": root_dir,
        }

        mock_api_call.return_value = input_entries

        args = seqls.parse_args(["test_dir", "-l"])
        output = _debug_main(args)
        expected = [
            "36520  {fseq_date}  {root}/test.0001-0004,0006.py",
            "9436   {file_date}  {root}/pony.py",
        ]
        expected = [x.replace("/", os.sep).format(**opts) for x in expected]

        self.assertEqual(len(output), 2)
        self.assertEqual(output, expected)

        args = seqls.parse_args(["test_dir", "-l", "-H"])
        output = _debug_main(args)
        expected = [
            "35.7K  {fseq_date}  {root}/test.0001-0004,0006.py",
            "9.2K   {file_date}  {root}/pony.py",
        ]
        expected = [x.replace("/", os.sep).format(**opts) for x in expected]

        self.assertEqual(len(output), 2)
        self.assertEqual(output, expected)

        args = seqls.parse_args(["test_dir", "-l", "-m"])
        output = _debug_main(args)

        # Missing files have no disk stats: no size, no modification time.
        opts = {"root": root_dir}

        expected = ["----  ----  {root}/test.0005.py"]
        expected = [x.replace("/", os.sep).format(**opts) for x in expected]

        self.assertEqual(len(output), 1)
        self.assertEqual(output, expected)

    @mock.patch("seqparse.seqparse.os.scandir")
    def test_all_option(self, mock_api_call):
        """Seqls: Test the all option."""
        frames = {4: (1, 2, 3, 4, 6)}
        root_dir = os.path.join(os.getcwd(), self._test_root)

        input_entries = test.generate_entries(
            name="test", ext="py", frames=frames, root=root_dir
        )

        input_entries.extend(
            test.generate_entries(
                name=".test", ext="py", frames=frames, root=root_dir
            )
        )

        mock_api_call.return_value = input_entries

        args = seqls.parse_args(["test_dir"])
        output = _debug_main(args)

        expected = [
            os.path.join(root_dir, ".test.0001-0004,0006.py"),
            os.path.join(root_dir, "test.0001-0004,0006.py"),
        ]

        self.assertEqual(len(output), 1)
        self.assertEqual(output[0], expected[1])

        args = seqls.parse_args(["test_dir", "-a"])
        output = _debug_main(args)

        self.assertEqual(len(output), 2)
        self.assertEqual(output, expected)


###############################################################################
# Tests that scan real files


class _RealFilesTestCase(unittest.TestCase):
    """Base class: a temporary directory to fill with real files."""

    def setUp(self):
        """Create the temporary directory."""
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def touch(self, *names, size=0):
        """Create files of the given size in the temporary directory."""
        for name in names:
            with open(os.path.join(self.root, name), "w") as handle:
                handle.write("x" * size)

    def run_seqls(self, *options):
        """Run seqls on the temporary directory; return its text result."""
        args = seqls.parse_args([*options, self.root])
        return _debug_main(args)


class TestJsonOption(_RealFilesTestCase):
    """seqls --json."""

    def setUp(self):
        """Two sequences (one with a gap) and a singleton."""
        super().setUp()
        self.touch("plate.0001.exr", "plate.0002.exr", "plate.0004.exr", size=5)
        self.touch("comp.0001.png", "comp.0002.png", size=7)
        self.touch("notes.txt", size=3)

    def records(self, *options):
        """The parsed JSON records, keyed by name."""
        return {r["name"]: r for r in json.loads(self.run_seqls(*options))}

    def test_describes_sequences_and_files(self):
        """Every field of a sequence and of a singleton."""
        records = self.records("--json")
        self.assertEqual(set(records), {"plate", "comp", "notes.txt"})
        self.assertEqual(
            records["plate"],
            {
                "type": "sequence",
                "path": self.root,
                "name": "plate",
                "ext": "exr",
                "pad": 4,
                "frames": "0001,0002,0004",
                "count": 3,
                "first": 1,
                "last": 4,
                "missing": "0003",
                "empty": None,
                "size": None,
                "mtime": None,
                "string": os.path.join(self.root, "plate.0001,0002,0004.exr"),
            },
        )
        self.assertEqual(records["comp"]["missing"], "")
        self.assertEqual(
            records["notes.txt"],
            {
                "type": "file",
                "path": self.root,
                "name": "notes.txt",
                "size": None,
                "mtime": None,
                "string": os.path.join(self.root, "notes.txt"),
            },
        )

    def test_long_format_adds_sizes_and_times(self):
        """-l fills in size (bytes) and mtime (epoch seconds)."""
        records = self.records("--json", "-l")
        self.assertEqual(records["plate"]["size"], 15)
        self.assertEqual(records["comp"]["size"], 14)
        self.assertEqual(records["notes.txt"]["size"], 3)
        for record in records.values():
            self.assertIsInstance(record["mtime"], float)

    def test_first_and_last_of_an_empty_sequence(self):
        """No frames: the bounds are 0 rather than an error."""
        fseq = sequences.FileSequence(name="x", ext="exr", frames=[], pad=4)
        (record,) = json.loads(seqls.json_output([fseq]))
        self.assertEqual(
            (record["count"], record["first"], record["last"]), (0, 0, 0)
        )

    def test_first_and_last_follow_the_frames(self):
        """Gaps, steps, runs and a single frame."""
        cases = (
            ([1, 2, 4], 1, 4),
            ([10, 20, 30], 10, 30),
            ([7], 7, 7),
            ([3, 4, 5, 9, 12, 15, 18, 40], 3, 40),
            (range(1, 100_001), 1, 100_000),
            ([-5, -3, -1, 2], -5, 2),
            ([-10, -9, -8], -10, -8),
            ([-3, -2, -1, 0, 1], -3, 1),
        )
        for frames, first, last in cases:
            with self.subTest(first=first, last=last):
                fseq = sequences.FileSequence(
                    name="x", ext="exr", frames=frames, pad=4
                )
                (record,) = json.loads(seqls.json_output([fseq]))
                self.assertEqual(
                    (record["first"], record["last"]), (first, last)
                )

    def test_negative_frames_are_read_from_the_notation(self):
        """The fast path must handle them: the slow one would also be right."""

        class Fake:
            def __init__(self, notation):
                self.pretty_frames = notation

            @property
            def frames(self):
                raise AssertionError("the frames must not be walked")

        for notation, bounds in (
            ("-05--01x2,002", (-5, 2)),
            ("-10--08", (-10, -8)),
            ("-03-001", (-3, 1)),
            ("-7", (-7, -7)),
            ("0001-0500,0600-0800,0990-1000x5", (1, 1000)),
        ):
            with self.subTest(notation=notation):
                fake: Any = Fake(notation)  # not a real FileSequence
                self.assertEqual(seqls._frame_bounds(fake), bounds)

    def test_bounds_fall_back_to_the_frames_for_an_unknown_notation(self):
        """Never wrong, only slower."""

        class Odd:
            pretty_frames = "some other notation"
            frames = iter(["0003", "0009", "0005"])

        odd: Any = Odd()  # not a real FileSequence
        self.assertEqual(seqls._frame_bounds(odd), (3, 9))

    def test_seqs_only(self):
        """-S leaves the singletons out."""
        self.assertEqual(set(self.records("--json", "-S")), {"plate", "comp"})

    def test_missing_keeps_only_sequences_with_gaps(self):
        """-m lists the gapped sequences, still with their real frames."""
        records = self.records("--json", "-m")
        self.assertEqual(set(records), {"plate"})
        self.assertEqual(records["plate"]["frames"], "0001,0002,0004")
        self.assertEqual(records["plate"]["missing"], "0003")

    def test_no_results_is_an_empty_array(self):
        """Nothing to report is still valid JSON."""
        with tempfile.TemporaryDirectory() as empty_dir:
            for options in (["--json"], ["--json", "-m"]):
                args = seqls.parse_args([*options, empty_dir])
                self.assertEqual(json.loads(_debug_main(args)), [])
        # A directory with only gap-free sequences has nothing for -m.
        for name in os.listdir(self.root):
            if name.startswith("plate") or name == "notes.txt":
                os.remove(os.path.join(self.root, name))
        self.assertEqual(json.loads(self.run_seqls("--json", "-m")), [])

    def test_printed_output_is_only_json(self):
        """No blank line or other text around the JSON on stdout."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            seqls.main(seqls.parse_args(["--json", self.root]))
        text = out.getvalue()
        self.assertTrue(text.startswith("["), text)
        self.assertEqual(len(json.loads(text)), 3)

    def test_windows_paths_survive_json(self):
        """Backslashes and drive letters round-trip."""
        with test_windows_paths.windows_paths():
            fseq = sequences.FileSequence(
                name="C:\\renders\\plate", ext="exr", frames=[1, 2], pad=4
            )
            record = json.loads(seqls.json_output([fseq]))[0]
        self.assertEqual(record["path"], "C:\\renders")
        self.assertEqual(record["string"], "C:\\renders\\plate.0001,0002.exr")


class TestEmptyOption(_RealFilesTestCase):
    """seqls --empty."""

    def setUp(self):
        """A render that crashed: some frames are zero bytes."""
        super().setUp()
        self.touch("plate.0001.exr", "plate.0002.exr", "plate.0004.exr", size=5)
        self.touch("plate.0003.exr", "plate.0005.exr", size=0)
        self.touch("good.0001.png", "good.0002.png", size=7)
        self.touch("empty_note.txt", size=0)
        self.touch("notes.txt", size=3)

    def test_lists_only_the_zero_byte_frames(self):
        """Sequence notation, like -m; singletons and healthy sequences out."""
        self.assertEqual(
            self.run_seqls("--empty"),
            [os.path.join(self.root, "plate.0003,0005.exr")],
        )

    def test_long_format_reports_the_zero_sizes(self):
        """-l shows size 0 and a modification time."""
        (line,) = self.run_seqls("--empty", "-l")
        size, date, name = line.split("  ", 2)
        self.assertEqual(size, "0")
        self.assertNotEqual(date, "----")
        self.assertEqual(name, os.path.join(self.root, "plate.0003,0005.exr"))

    def test_nothing_empty_prints_nothing(self):
        """No zero-byte frames, no output."""
        os.remove(os.path.join(self.root, "plate.0003.exr"))
        os.remove(os.path.join(self.root, "plate.0005.exr"))
        self.assertEqual(self.run_seqls("--empty"), [])

    def test_implies_seqs_only_and_excludes_missing(self):
        """--empty drops singletons and cannot be combined with -m."""
        self.assertTrue(seqls.parse_args(["--empty"]).seqs_only)
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            seqls.parse_args(["--empty", "-m"])

    def test_json_lists_the_empty_frames(self):
        """--json --empty keeps only sequences that have empty frames."""
        (record,) = json.loads(self.run_seqls("--json", "--empty"))
        self.assertEqual(record["name"], "plate")
        self.assertEqual(record["empty"], "0003,0005")
        # The record still describes the whole sequence.
        self.assertEqual(record["frames"], "0001-0005")
        self.assertEqual(record["size"], 15)

    def test_json_empty_field_needs_disk_stats(self):
        """null without stats (nothing was checked), "" with stats and none."""
        records = {r["name"]: r for r in json.loads(self.run_seqls("--json"))}
        self.assertIsNone(records["plate"]["empty"])
        records = {
            r["name"]: r for r in json.loads(self.run_seqls("--json", "-l"))
        }
        self.assertEqual(records["plate"]["empty"], "0003,0005")
        self.assertEqual(records["good"]["empty"], "")


class TestStdinInput(_RealFilesTestCase):
    """seqls - reads file names from standard input."""

    def run_stdin(self, lines, *options) -> Any:
        """Run seqls on the lines (no scanning); return posix-style text."""
        args = seqls.parse_args([*options, "-"])
        result = _debug_main(args, stdin=lines)
        if isinstance(result, str):
            return result
        return [line.replace(os.sep, "/") for line in result]

    def test_groups_the_names_into_sequences(self):
        """Names need not exist; bare names and directories both work."""
        lines = [
            "/r/plate.0001.exr\n",
            "/r/plate.0002.exr\n",
            "/r/plate.0004.exr\n",
            "/r/other.0001.png\n",
            "readme.txt\n",
        ]
        self.assertEqual(
            self.run_stdin(lines),
            ["readme.txt", "/r/other.0001.png", "/r/plate.0001,0002,0004.exr"],
        )

    def test_blank_lines_and_line_endings_are_ignored(self):
        """Windows line endings, blank lines and the last line's newline."""
        lines = ["\n", "plate.0001.exr\r\n", "   \n", "plate.0002.exr"]
        self.assertEqual(self.run_stdin(lines), ["plate.0001,0002.exr"])

    def test_sequence_notation_is_understood(self):
        """Names may already be sequences (eg, the output of seqls)."""
        self.assertEqual(
            self.run_stdin(["plate.0001-0003.exr\n"]), ["plate.0001-0003.exr"]
        )

    def test_other_options_apply_to_the_names(self):
        """-m reports the gaps of names that are not on disk."""
        lines = ["a.0001.exr\n", "a.0003.exr\n", "b.0001.exr\n"]
        self.assertEqual(self.run_stdin(lines, "-m"), ["a.0002.exr"])
        self.assertEqual(
            self.run_stdin(["x.0001.exr\n", "x.0002.exr\n", "y.txt\n"], "-S"),
            ["x.0001,0002.exr"],
        )

    def test_json(self):
        """--json describes the names; nothing was statted."""
        (record,) = json.loads(
            self.run_stdin(["a.0001.exr\n", "a.0003.exr\n"], "--json")
        )
        self.assertEqual(record["frames"], "0001,0003")
        self.assertEqual(record["missing"], "0002")
        # A bare name has no directory.
        self.assertIsNone(record["path"])
        self.assertIsNone(record["size"])
        self.assertIsNone(record["empty"])

    def test_reads_sys_stdin_by_default(self):
        """No stdin argument: the real standard input."""
        args = seqls.parse_args(["-"])
        with mock.patch("sys.stdin", io.StringIO("a.0001.exr\na.0002.exr\n")):
            result = _debug_main(args)
        self.assertEqual(result, ["a.0001,0002.exr"])

    def test_does_not_scan_disk_unless_asked(self):
        """ "-" alone replaces the default "."; with a path, both are used."""
        with mock.patch.object(seqparse.seqparse.Seqparse, "scan_path") as scan:
            self.run_stdin([])
            scan.assert_not_called()
        self.touch("real.0001.exr", "real.0002.exr")
        args = seqls.parse_args([self.root, "-"])
        result = _debug_main(args, stdin=["other.0001.exr\n"])
        self.assertEqual(
            sorted(os.path.basename(line) for line in result),
            ["other.0001.exr", "real.0001,0002.exr"],
        )

    def test_disk_options_are_rejected(self):
        """-l and --empty need files on disk."""
        for option in ("-l", "--empty"):
            with self.subTest(option=option):
                stderr = io.StringIO()
                with (
                    contextlib.redirect_stderr(stderr),
                    self.assertRaises(SystemExit),
                ):
                    seqls.parse_args([option, "-"])
                self.assertIn("not names from stdin", stderr.getvalue())


class TestMissingAcrossAHugeGap(_RealFilesTestCase):
    """seqls -m with frames 1 and 10**12: the gap is never enumerated."""

    def setUp(self):
        """Two files, a trillion frames apart (one sequence, pad 1)."""
        super().setUp()
        self.touch("log.1.txt", size=2)
        self.touch("log.1000000000000.txt", size=2)
        self.expected = os.path.join(self.root, "log.2-999999999999.txt")

    def test_text_shows_the_gap(self):
        """-m prints the sequence with its missing frames."""
        lines = [_posix(line) for line in self.run_seqls("-m")]
        self.assertEqual(lines, [_posix(self.expected)])

    def test_long_text_lines(self):
        """-m -l has no size or time, only the dashes and the path."""
        lines = [_posix(line) for line in self.run_seqls("-m", "-l")]
        self.assertEqual(lines, ["----  ----  " + _posix(self.expected)])

    def test_json_shows_the_gap(self):
        """--json -m describes the sequence and its gap."""
        (record,) = json.loads(self.run_seqls("--json", "-m"))
        self.assertEqual(record["frames"], "1,1000000000000")
        self.assertEqual(record["count"], 2)
        self.assertEqual((record["first"], record["last"]), (1, 10**12))
        self.assertEqual(record["missing"], "2-999999999999")


class TestDiskStatCalls(_RealFilesTestCase):
    """Only the files whose size or time is shown are statted."""

    def setUp(self):
        """Three frames of a sequence (one gap) and a singleton."""
        super().setUp()
        self.touch("plate.0001.exr", "plate.0002.exr", "plate.0004.exr", size=5)
        self.touch("notes.txt", size=3)

    def count_stats(self, *options):
        """Run seqls; return its result and the number of stat calls."""
        original = seqparse_module._stat
        with mock.patch.object(
            seqparse_module, "_stat", wraps=original
        ) as stat:
            result = self.run_seqls(*options)
        return result, stat.call_count

    def test_missing_text_reads_no_stats(self):
        """-m -l prints no size or time, so nothing is statted."""
        _, calls = self.count_stats("-m", "-l")
        self.assertEqual(calls, 0)

    def test_long_format_stats_each_file_once(self):
        """-l shows every file, so each one is statted once."""
        _, calls = self.count_stats("-l")
        self.assertEqual(calls, 4)

    def test_seqs_only_long_stats_sequence_files_only(self):
        """-S -l leaves the singleton out, so it is not statted."""
        _, calls = self.count_stats("-S", "-l")
        self.assertEqual(calls, 3)

    def test_empty_stats_sequence_files_only(self):
        """--empty only looks inside sequences."""
        _, calls = self.count_stats("--empty")
        self.assertEqual(calls, 3)

    def test_json_missing_long_still_reads_sizes(self):
        """--json -m -l keeps the sizes of the sequences that have gaps."""
        text, calls = self.count_stats("--json", "-m", "-l")
        (record,) = json.loads(text)
        self.assertEqual(calls, 3)
        self.assertIsNotNone(record["size"])
        self.assertEqual(record["size"], 15)


###############################################################################
# class: TestSeqlsErrors


class TestSeqlsErrors(unittest.TestCase):
    """How seqls copes with problems on disk and with its output."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        for name in ("a.0001.exr", "a.0002.exr", "a.0003.exr", "single.txt"):
            with open(os.path.join(self.root, name), "w"):
                pass

    def _scan_without(self, *gone, batched=True):
        """Scan with stats, as if the named files vanished after listing."""
        real_stat = seqparse_module._stat

        def fake_stat(file_name, entry=None):
            if os.path.basename(file_name) in gone:
                raise FileNotFoundError(file_name)
            return real_stat(file_name, entry)

        parser = seqparse_module.Seqparse()
        parser.scan_options["stat"] = True
        with mock.patch.object(seqparse_module, "_stat", fake_stat):
            if batched:
                parser.scan_path(self.root)
            else:
                with os.scandir(self.root) as entries:
                    for entry in sorted(entries, key=lambda x: x.name):
                        parser.add_file(entry)  # type: ignore[arg-type]
        return [os.path.basename(str(x)) for x in parser.output()]

    def test_vanished_files_are_left_out(self):
        for batched in (True, False):
            with self.subTest(batched=batched):
                self.assertEqual(
                    self._scan_without(
                        "a.0002.exr", "single.txt", batched=batched
                    ),
                    ["a.0001,0003.exr"],
                )
                self.assertEqual(
                    self._scan_without(
                        "a.0001.exr",
                        "a.0002.exr",
                        "a.0003.exr",
                        batched=batched,
                    ),
                    ["single.txt"],
                )

    def test_missing_file_named_directly_still_raises(self):
        parser = seqparse_module.Seqparse()
        parser.scan_options["stat"] = True
        with self.assertRaises(FileNotFoundError):
            parser.add_file(os.path.join(self.root, "a.0009.exr"))

    def test_unreadable_path_is_reported(self):
        missing = os.path.join(self.root, "nope")
        for extra in ([], ["--json"]):
            with self.subTest(extra=extra):
                args = seqls.parse_args([*extra, missing, self.root])
                out, err = io.StringIO(), io.StringIO()
                with (
                    contextlib.redirect_stdout(out),
                    contextlib.redirect_stderr(err),
                    self.assertRaises(SystemExit) as caught,
                ):
                    seqls.main(args)
                self.assertEqual(caught.exception.code, 1)
                self.assertIn(f"seqls: {missing}: ", err.getvalue())
                self.assertEqual(len(err.getvalue().splitlines()), 1)
                self.assertIn("a.0001-0003.exr", out.getvalue())

    @unittest.skipIf(os.name == "nt", "Windows reports a closed pipe as EINVAL")
    def test_closed_output_is_quiet(self):
        root = os.path.dirname(os.path.dirname(seqparse.__file__))
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            result = subprocess.run(
                [sys.executable, "-m", "seqparse.cli.seqls", self.root],
                stdout=write_end,
                stderr=subprocess.PIPE,
                env={**os.environ, "PYTHONPATH": root},
                check=False,
            )
        finally:
            os.close(write_end)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, b"")
