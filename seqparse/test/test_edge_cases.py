"""Edge cases of the frame storage, membership, pickling and the CLI."""

import array
import contextlib
import io
import os
import pathlib
import pickle
import random
import tempfile
import unittest
from unittest import mock

import seqparse
from seqparse import files, sequences
from seqparse.cli import seqls

BIG = 2**70  # too big for the compact 64-bit frame store


class TestOversizedFrames(unittest.TestCase):
    """Frames beyond 64 bits fall back to a list wherever they arrive."""

    def test_in_a_frame_sequence_string(self):
        """Parsing a string with a huge frame."""
        seq = sequences.FrameSequence(f"1-3,{BIG}")
        self.assertEqual(str(seq), f"1-3,{BIG}")
        self.assertIn(BIG, seq)

    def test_in_a_bulk_set(self):
        """Building from a set holding a huge frame."""
        self.assertEqual(str(sequences.FrameSequence({BIG, 1})), f"1,{BIG}")

    def test_in_a_bulk_range_after_small_frames(self):
        """A huge range queued after small frames."""
        seq = sequences.FrameSequence([1])
        seq.update([5])
        seq.add(range(BIG, BIG + 2))  # one bulk add
        seq.add(2)
        self.assertEqual(str(seq), f"1,2,5,{BIG},{BIG + 1}")


class TestUncommonInputs(unittest.TestCase):
    """Inputs that skip the fast paths."""

    def test_scalar_frames(self):
        """A single int or a non-int number is one frame."""
        self.assertEqual(str(sequences.FrameSequence(7)), "7")
        seq = sequences.FrameSequence([1])
        seq.add(3.0)
        self.assertEqual(str(seq), "1,3")

    def test_compact_array_input(self):
        """An array of 64-bit ints is taken as frame numbers."""
        self.assertEqual(
            str(sequences.FrameSequence(array.array("q", [5, 3, 4]))), "3-5"
        )

    def test_adding_a_file_sequence_to_frames(self):
        """FileSequence iterates file names, which aren't frames."""
        seq = sequences.FrameSequence([1], pad=4)
        file_seq = sequences.FileSequence(
            name="a", ext="exr", frames=[2], pad=4
        )
        with self.assertRaises(ValueError):
            seq.add(file_seq)

    def test_is_dirty(self):
        """is_dirty reports whether the output needs recalculating."""
        seq = sequences.FrameSequence([1])
        self.assertTrue(seq.is_dirty)
        str(seq)
        self.assertFalse(seq.is_dirty)
        seq.add(2)
        self.assertTrue(seq.is_dirty)


class TestFileSequenceMerging(unittest.TestCase):
    """FileSequence.update() with sequences of a different pad."""

    def test_unpadded_frames_merge(self):
        """Frames without leading zeros are valid at any pad."""
        fseq = sequences.FileSequence(name="a", ext="exr", frames=[1000], pad=4)
        fseq.update(
            sequences.FileSequence(name="a", ext="exr", frames=[1234], pad=3)
        )
        self.assertEqual(str(fseq), "a.1000,1234.exr")

    def test_conflicting_padding_raises(self):
        """Zero-padded frames of another width are rejected."""
        fseq = sequences.FileSequence(name="a", ext="exr", frames=[1, 2], pad=4)
        other = sequences.FileSequence(name="a", ext="exr", frames=[5], pad=2)
        with self.assertRaises(sequences.SeqparsePadError):
            fseq.update(other)


class TestFileNameMembership(unittest.TestCase):
    """Membership tests that aren't plain member file names."""

    def setUp(self):
        """A one-frame sequence."""
        self.fseq = sequences.FileSequence(
            name="a", ext="exr", frames=[1], pad=4
        )

    def test_non_string_items(self):
        """Only ints and digit strings are frames; other objects aren't."""
        self.assertIn(1, self.fseq)
        self.assertNotIn(1.0, self.fseq)
        self.assertNotIn(object(), self.fseq)

    def test_malformed_names(self):
        """Too short to hold a frame, or a non-digit frame."""
        self.assertNotIn("a.exr", self.fseq)
        self.assertNotIn("a.abcd.exr", self.fseq)
        self.assertIn("a.0001.exr", self.fseq)


class TestPickling(unittest.TestCase):
    """Current-version pickles round-trip."""

    def test_file(self):
        """A File with cached stats."""
        file = files.File("/r/a.txt", (0,) * 6 + (7,) + (0,) * 3)
        clone = pickle.loads(pickle.dumps(file))
        self.assertEqual((clone.full_name, clone.size), ("/r/a.txt", 7))


class TestSeqlsPrinting(unittest.TestCase):
    """seqls prints (rather than returns) its output outside debug mode."""

    def _run(self, *argv):
        """Run seqls, returning what it printed."""
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            result = seqls.main(seqls.parse_args(list(argv)))
        self.assertIsNone(result)
        return buffer.getvalue()

    def test_version(self):
        """--version prints the version."""
        self.assertEqual(
            self._run("--version"), seqparse.get_version(pretty=True) + "\n"
        )

    def test_listing(self):
        """A scan prints a blank line, then one line per item."""
        with tempfile.TemporaryDirectory() as root:
            for frame in (1, 2, 3):
                with open(os.path.join(root, f"a.{frame:04d}.exr"), "w"):
                    pass
            printed = self._run(root)
        expected = os.path.join(os.path.abspath(root), "a.0001-0003.exr")
        self.assertEqual(printed, f"\n{expected}\n")


class TestMembershipOfNonFrames(unittest.TestCase):
    """`x in sequence` answers False for numbers that are not frames."""

    def test_nan_and_infinity(self):
        """They used to raise ValueError and OverflowError."""
        for container in (
            sequences.FrameSequence([1, 2, 3]),
            sequences.FrameChunk(1, 5),
            sequences.FileSequence(name="x", ext="exr", frames=[1, 2]),
        ):
            for value in (float("nan"), float("inf"), float("-inf"), 1.5):
                with self.subTest(
                    container=type(container).__name__, value=value
                ):
                    self.assertNotIn(value, container)

    def test_a_bad_frame_string_is_still_an_error(self):
        """Only numbers are quietly not-members."""
        with self.assertRaises(ValueError):
            _ = "not a frame" in sequences.FrameSequence([1])

    def test_discard_agrees_with_membership(self):
        """The same inputs are ignored."""
        seq = sequences.FrameSequence([1, 2, 3])
        for value in (float("nan"), float("inf"), 1.5):
            seq.discard(value)
        self.assertEqual(str(seq), "1-3")


class TestPathLikeNames(unittest.TestCase):
    """A path-like name means its text, exactly like the str (issue review)."""

    def test_a_path_holding_a_sequence_string_parses_like_the_str(self):
        """It used to give no frames and no extension, silently."""
        for text in ("/a/b/foo.1-5.exr", "foo.0001-0003.exr"):
            with self.subTest(text=text):
                from_str = sequences.FileSequence(name=text)
                from_path = sequences.FileSequence(name=pathlib.Path(text))
                self.assertEqual(
                    (from_path.name, from_path.ext, list(from_path.frames)),
                    (from_str.name, from_str.ext, list(from_str.frames)),
                )
                self.assertGreater(len(from_path), 0)

    def test_a_path_name_with_frames_given(self):
        """The usual way: a path for the name, frames and extension apart."""
        fseq = sequences.FileSequence(
            name=pathlib.Path("shots") / "plate",
            ext="exr",
            frames=[1, 2],
            pad=4,
        )
        self.assertEqual(
            str(fseq), os.path.join("shots", "plate.0001,0002.exr")
        )

    def test_the_name_setter_takes_paths_and_directory_entries(self):
        """str() of a DirEntry would be its repr."""

        class Entry:
            def __fspath__(self):
                return os.path.join("x", "y", "plate")

        for value in (pathlib.Path("x") / "y" / "plate", Entry()):
            with self.subTest(value=type(value).__name__):
                fseq = sequences.FileSequence(frames=[1], ext="exr")
                fseq.name = value
                self.assertEqual(
                    (fseq.name, fseq.path), ("plate", os.path.join("x", "y"))
                )


def _stat(size, mtime, ctime):
    """A stat_result with the given size and times."""
    return os.stat_result((0o100644, 1, 2, 1, 0, 0, size, 1, mtime, ctime))


class TestAggregateStats(unittest.TestCase):
    """size, mtime and ctime follow cache_stat without a full recompute."""

    def make(self, frames):
        """A sequence of the given frames."""
        return sequences.FileSequence(name="x", ext="exr", frames=frames, pad=4)

    def test_reading_after_every_cache_stat_does_not_recompute(self):
        """It used to be quadratic: a full recompute per call."""
        real = sequences.FileSequence._aggregate_stats
        seq = self.make(range(1, 201))
        with mock.patch.object(
            sequences.FileSequence,
            "_aggregate_stats",
            autospec=True,
            side_effect=real,
        ) as aggregate:
            for number in range(1, 201):
                seq.cache_stat(number, _stat(number, number, number * 2))
                self.assertEqual(seq.size, number * (number + 1) // 2)
        self.assertLessEqual(aggregate.call_count, 1)
        self.assertEqual((seq.mtime, seq.ctime), (200, 400))

    def test_the_numbers_agree_with_a_full_recompute(self):
        """Seeded random caching, replacing, discarding and adding."""
        rng = random.Random(4)
        for _ in range(60):
            frames = rng.sample(range(40), rng.randint(1, 15))
            seq = self.make(frames)
            cached = {}
            for _ in range(rng.randint(1, 30)):
                number = rng.choice(range(45))  # some are not members
                info = _stat(
                    rng.randint(0, 99), rng.randint(0, 99), rng.randint(0, 99)
                )
                seq.cache_stat(number, info)
                cached[number] = info
                action = rng.random()
                if action < 0.15:
                    seq.discard(number)
                    cached.pop(number, None)
                elif action < 0.3:
                    seq.add(rng.choice(range(45)))
                if rng.random() < 0.5:
                    _ = seq.size  # read in between, as a caller may
            members = {n: i for n, i in cached.items() if n in seq}
            expected = (
                sum(i.st_size for i in members.values()) if members else None,
                max((i.st_mtime for i in members.values()), default=None),
                max((i.st_ctime for i in members.values()), default=None),
            )
            self.assertEqual(
                (seq.size, seq.mtime, seq.ctime), expected, (frames, cached)
            )

    def test_a_replaced_stat_can_lower_the_newest_time(self):
        """The maximum is not a running value once a stat is replaced."""
        seq = self.make([1, 2])
        seq.cache_stat(1, _stat(1, 100, 100))
        seq.cache_stat(2, _stat(1, 50, 50))
        self.assertEqual(seq.mtime, 100)
        seq.cache_stat(1, _stat(1, 10, 10))
        self.assertEqual((seq.mtime, seq.ctime), (50, 50))

    def test_a_stat_cached_before_its_frame_exists_counts_once_added(self):
        """Not a member yet: not counted until it is."""
        seq = self.make([1])
        seq.cache_stat(9, _stat(7, 5, 5))
        self.assertIsNone(seq.size)
        seq.add(9)
        self.assertEqual(seq.size, 7)


def _created(fseq):
    """An equal sequence that holds every frame, to check the shortcuts."""
    return sequences.FrameSequence([int(x) for x in fseq], pad=fseq.pad)


class TestMissingText(unittest.TestCase):
    """_missing_text() and str(invert()) match creating every frame."""

    def assertMatchesInvert(self, fseq, expected=None):
        """The text is the same as invert()'s, and as the expected text."""
        text = fseq._missing_text()
        self.assertEqual(text, str(_created(fseq.invert())))
        if expected is not None:
            self.assertEqual(text, expected)

    def test_random_sequences_match_invert(self):
        """Seeded differential test: dense and sparse, with negatives."""
        rng = random.Random(5)
        mismatches = []
        for _ in range(3000):
            span = rng.choice((12, 30, 100))
            if rng.random() < 0.3:  # some with negative frames
                low = rng.randint(-50, 50)
            else:
                low = rng.randint(0, 50)
            density = rng.choice((0.9, 0.5, 0.1))  # dense ... sparse
            pad = rng.randint(1, 4)
            frames = [
                f for f in range(low, low + span) if rng.random() < density
            ]
            fseq = sequences.FrameSequence(frames, pad=pad)
            text = fseq._missing_text()
            expected = str(_created(fseq.invert()))
            if text != expected:
                mismatches.append((frames, pad, text, expected))
        self.assertEqual(mismatches[:5], [])

    def test_empty_sequence(self):
        """No frames, no gaps."""
        self.assertMatchesInvert(sequences.FrameSequence(), "")

    def test_single_frame(self):
        """One frame has nothing between it and anything."""
        self.assertMatchesInvert(sequences.FrameSequence([5], pad=4), "")

    def test_no_gaps(self):
        """A run of consecutive frames has nothing missing."""
        self.assertMatchesInvert(sequences.FrameSequence([1, 2, 3, 4]), "")

    def test_steps_and_gaps(self):
        """Regular steps in the missing frames are kept as a step."""
        self.assertMatchesInvert(sequences.FrameSequence([1, 3, 5, 7]), "2-6x2")
        self.assertMatchesInvert(
            sequences.FrameSequence([1, 11, 21, 31]), "2-10,12-20,22-30"
        )

    def test_negative_frames(self):
        """Negative frames with padding."""
        self.assertMatchesInvert(
            sequences.FrameSequence([-3, -1, 2], pad=2), "-2,00,01"
        )

    def test_around_2_to_the_63(self):
        """Frames just beyond the 64-bit store, with small gaps."""
        low = 2**63 - 2
        self.assertMatchesInvert(
            sequences.FrameSequence([low, low + 3], pad=1),
            "9223372036854775807,9223372036854775808",
        )

    def test_around_2_to_the_70(self):
        """Frames far beyond the 64-bit store, with a small gap."""
        self.assertMatchesInvert(
            sequences.FrameSequence([BIG, BIG + 2], pad=1), str(BIG + 1)
        )

    def test_huge_gap_is_not_enumerated(self):
        """Almost a trillion missing frames: only the text is built."""
        fseq = sequences.FrameSequence([1, 10**12], pad=1)
        self.assertEqual(fseq._missing_text(), "2-999999999999")


class TestLazyInvert(unittest.TestCase):
    """invert() behaves like a sequence that holds every missing frame."""

    def setUp(self):
        """Use the lazy store however few frames are missing."""
        for name in ("_LAZY_MIN", "_LAZY_RATIO"):
            patcher = mock.patch.object(sequences, name, 0)
            patcher.start()
            self.addCleanup(patcher.stop)

    def pair(self):
        """An inverted sequence and its expected frames."""
        inverted = sequences.FrameSequence([1, 4, 5, 9], pad=2).invert()
        return inverted, ["02", "03", "06", "07", "08"]

    def test_reads(self):
        """Length, membership, iteration and text."""
        inverted, expected = self.pair()
        self.assertEqual(len(inverted), 5)
        self.assertEqual(list(inverted), expected)
        self.assertEqual(list(reversed(inverted)), expected[::-1])
        self.assertIn(7, inverted)
        self.assertNotIn(5, inverted)
        self.assertEqual(str(inverted), "02,03,06-08")
        self.assertTrue(inverted.is_padded)

    def test_changes(self):
        """Every way of changing the frames still works."""
        for change, expected in (
            (lambda x: x.add(5), "02,03,05-08"),
            (lambda x: x.discard(6), "02,03,07,08"),
            (lambda x: x.discard(5), "02,03,06-08"),
            (lambda x: x.pop(), "03,06-08"),
            (lambda x: x.clear(), ""),
            (lambda x: x.__ior__({"10"}), "02,03,06-08,10"),
        ):
            inverted, _ = self.pair()
            change(inverted)
            self.assertEqual(str(inverted), expected)

    def test_store_indexing(self):
        """The lazy store indexes and slices like the list it stands for."""
        store = self.pair()[0]._frames
        self.assertIsInstance(store, sequences._Gaps)
        expected = [2, 3, 6, 7, 8]
        self.assertEqual([store[i] for i in range(-5, 5)], expected * 2)
        self.assertEqual(store[1:4], expected[1:4])
        self.assertRaises(IndexError, store.__getitem__, 5)

    def test_few_missing_frames_are_created(self):
        """Not worth indexing the gaps."""
        with mock.patch.object(sequences, "_LAZY_MIN", 100):
            store = self.pair()[0]._frames
        self.assertEqual(list(store), [2, 3, 6, 7, 8])
        self.assertNotIsInstance(store, sequences._Gaps)

    def test_more_than_len_can_count(self):
        """Only len() fails past sys.maxsize missing frames."""
        inverted = sequences.FrameSequence([1, 2**70]).invert()
        self.assertTrue(inverted)
        self.assertEqual(str(inverted), f"2-{2**70 - 1}")
        self.assertIn(5, inverted)
        self.assertNotIn(1, inverted)
        self.assertEqual(next(reversed(inverted)), str(2**70 - 1))
        self.assertRaises(OverflowError, len, inverted)

    def test_huge_without_walking_the_frames(self):
        """These would take hours if every missing frame were visited."""
        fseq = sequences.FileSequence("a", [1, 10**10], ext="exr")
        inverted = fseq.invert()
        self.assertEqual(str(inverted.invert()), "")
        self.assertEqual(inverted._missing_text(), "")
        self.assertIn("'2-9999999999'", repr(inverted))
        self.assertEqual(next(reversed(inverted)), "a.9999999999.exr")
        inverted.cache_stat(5, os.stat(__file__))
        inverted.calculate(force=True)
        self.assertEqual(inverted.size, os.stat(__file__).st_size)

    def test_inverting_twice(self):
        """The result is the frames between the first and last gap."""
        source = sequences.FrameSequence([1, 2, 5, 6, 7, 11, 12])
        twice = source.invert().invert()
        self.assertEqual([int(x) for x in twice], [5, 6, 7])
        self.assertEqual(source.invert()._missing_text(), "5-7")
        self.assertEqual(
            list(reversed(source.invert())), ["10", "9", "8", "4", "3"]
        )

    def test_source_changes_do_not_show(self):
        """The result is a snapshot."""
        source = sequences.FrameSequence([1, 3])
        inverted = source.invert()
        source.add(2)
        source.add(6)
        self.assertEqual(list(inverted), ["2"])

    def test_copies(self):
        """Pickling, cloning and inverting again."""
        inverted, expected = self.pair()
        for protocol in range(2, pickle.HIGHEST_PROTOCOL + 1):
            copy = pickle.loads(pickle.dumps(inverted, protocol))
            self.assertEqual(list(copy), expected)
        self.assertEqual(str(inverted.invert()), "04,05")
        fseq = sequences.FileSequence("a", [1, 4], ext="exr").invert()
        self.assertEqual(str(sequences.FileSequence(fseq)), "a.2,3.exr")

    def test_huge_gap(self):
        """Billions of missing frames are not created."""
        fseq = sequences.FileSequence("a", [1, 10**10], ext="exr")
        inverted = fseq.invert()
        self.assertEqual(len(inverted), 10**10 - 2)
        self.assertEqual(str(inverted), "a.2-9999999999.exr")
        self.assertIn("a.5000000000.exr", inverted)
        self.assertEqual(next(iter(inverted)), "a.2.exr")

    def test_frames_beyond_64_bits(self):
        """Gaps between frames too big for the compact store."""
        big = 2**70
        inverted = sequences.FrameSequence([big, big + 3]).invert()
        self.assertEqual(list(inverted), [str(big + 1), str(big + 2)])
