"""Test the FrameSequence class."""

import operator
import os
import unittest

from seqparse import sequences

###############################################################################
# class: TestFrameSequences


class TestFrameSequences(unittest.TestCase):
    """Test basic functionality on the FrameSequence class."""

    _test_ext = "exr"
    _test_name = "cat"
    _test_path = "/pretty/kitty".replace("/", os.sep)

    def test_initialization(self):
        """FrameSequence: Test initialization of an instance."""
        # Tuples indicate "frames" and "pad"; complex data types don't need a
        # specified pad.
        data = [
            ("wow", ValueError, 1),
            ("4", "4", 1),
            (3, "3", 1),
            (sequences.FrameChunk(first=2, pad=4), "0002", None),
            (
                sequences.FrameSequence(list(range(30, 41, 2)), pad=2),
                "30-40x2",
                None,
            ),
        ]

        print("\n\n  INPUT ARGUMENTS\n  ---------------")

        for datum in data:
            iterable, expected, pad = datum

            print(f"  o iterable: {iterable!r}", end=" ")
            print("" if pad is None else f"pad: {pad:d}")

            if expected is ValueError:
                with self.assertRaises(ValueError) as cm:
                    sequences.FrameSequence(frames=iterable, pad=pad)
                print(f"    - EXPECTED ERROR: {iterable} --> {cm.exception}")
                continue

            seq = sequences.FrameSequence(frames=iterable, pad=pad)
            print(f"    - GOOD: {seq}")
            self.assertEqual(str(seq), expected)

    def test_basic_containment(self):
        """FrameSequence: Test basic containment of sequences."""
        chunk1 = sequences.FrameChunk(first=1, last=11, step=1, pad=1)
        frames1 = [str(x) for x in range(1, 12)]
        str_frames1 = "1-11"

        seq = sequences.FrameSequence(frames1, pad=1)
        self.assertEqual(str(chunk1), str(seq))
        self.assertEqual(set(chunk1), set(seq))
        self.assertEqual(set(frames1), set(seq))
        self.assertEqual(str_frames1, str(seq))

        seq = sequences.FrameSequence()
        seq.pad = 1
        seq.add(frames1)
        self.assertEqual(str(chunk1), str(seq))
        self.assertEqual(set(chunk1), set(seq))
        self.assertEqual(set(frames1), set(seq))
        self.assertEqual(str_frames1, str(seq))

        seq = sequences.FrameSequence()
        seq.pad = 1
        for frame in frames1:
            seq.add(frame)
        self.assertEqual(str(chunk1), str(seq))
        self.assertEqual(set(chunk1), set(seq))
        self.assertEqual(set(frames1), set(seq))
        self.assertEqual(str_frames1, str(seq))

        seq = sequences.FrameSequence(str_frames1)
        self.assertEqual(str(chunk1), str(seq))
        self.assertEqual(set(chunk1), set(seq))
        self.assertEqual(set(frames1), set(seq))
        self.assertEqual(str_frames1, str(seq))

        for frame in range(1, 12):
            self.assertIn(frame, seq)
            self.assertIn(str(frame), seq)
            self.assertNotIn(f"{frame:04d}", seq)

        self.assertNotIn(13, seq)
        self.assertNotIn("13", seq)
        self.assertNotIn("0013", seq)

        seq1 = sequences.FrameSequence(chunk1)
        self.assertEqual(str(chunk1), str(seq1))

        seq2 = sequences.FrameSequence(seq1)
        self.assertEqual(str(seq1), str(seq2))

        # Empty FrameSequence ...
        self.assertEqual(str(sequences.FrameSequence()), "")

    def test_complex_containment(self):
        """FrameSequence: Test containment of complex sequences."""
        frames1 = [1, 3, 4, 5]
        str_frames1 = "1,3-5"
        frames2 = [1, 2, 4, 5, 6]
        str_frames2 = "1,2,4-6"
        chunk3 = sequences.FrameChunk(first=1, last=11, step=1, pad=4)
        frames3 = [f"{x:04d}" for x in range(1, 12)]
        str_frames3 = "0001-0011"
        chunk4 = sequences.FrameChunk(first=91, last=101, step=2, pad=4)
        frames4 = [f"{x:04d}" for x in range(91, 103, 2)]
        str_frames4 = "0091-0101x2"

        seq = sequences.FrameSequence(frames1)
        self.assertEqual(str(seq), str_frames1)

        seq = sequences.FrameSequence(frames2)
        self.assertEqual(str(seq), str_frames2)

        seq = sequences.FrameSequence(frames3, pad=4)
        self.assertEqual(str(chunk3), str(seq))
        self.assertEqual(set(chunk3), set(seq))
        self.assertEqual(set(frames3), set(seq))
        self.assertEqual(str_frames3, str(seq))

        seq = sequences.FrameSequence(str_frames3)
        self.assertEqual(str(chunk3), str(seq))
        self.assertEqual(set(chunk3), set(seq))
        self.assertEqual(set(frames3), set(seq))
        self.assertEqual(str_frames3, str(seq))

        seq = sequences.FrameSequence(frames4, pad=4)
        self.assertEqual(str(chunk4), str(seq))
        self.assertEqual(set(chunk4), set(seq))
        self.assertEqual(set(frames4), set(seq))
        self.assertEqual(str_frames4, str(seq))

        seq = sequences.FrameSequence(str_frames4)
        self.assertEqual(str(chunk4), str(seq))
        self.assertEqual(set(chunk4), set(seq))
        self.assertEqual(set(frames4), set(seq))
        self.assertEqual(str_frames4, str(seq))

    def test_frame_add(self):
        """FrameSequence: Test the addition of frames of various types."""
        chunk3 = sequences.FrameChunk(first=91, last=102, step=2, pad=4)
        frames3 = [f"{x:04d}" for x in range(91, 103, 2)]

        seq = sequences.FrameSequence(frames3, pad=4)
        self.assertEqual(str(chunk3), str(seq))
        self.assertEqual(set(chunk3), set(seq))
        self.assertEqual(set(frames3), set(seq))

        # Add additional data types: these must all be accepted ...
        accepted = [
            "4",
            3,
            "0010,,0020",
            sequences.FrameChunk(first=2, pad=4),
            sequences.FrameChunk(first=10, last=20, step=2, pad=4),
            sequences.FrameSequence([1], pad=4),
            sequences.FrameSequence(list(range(30, 41, 2)), pad=4),
        ]
        # ... and these must all be rejected (the wrong kind of data, or a
        # pad that disagrees with the sequence's).
        rejected = [
            ("wow", ValueError),
            ("05", sequences.SeqparsePadError),
            ("010-020x2", sequences.SeqparsePadError),
            ("010,,020", sequences.SeqparsePadError),
            (
                sequences.FrameChunk(first=10, last=20, step=2, pad=2),
                sequences.SeqparsePadError,
            ),
            (
                sequences.FrameSequence(list(range(30, 41, 2)), pad=2),
                sequences.SeqparsePadError,
            ),
        ]

        print("")
        for item in accepted:
            print(f"  o Testing {type(item).__name__}: {item}")
            seq.add(item)

        for item, error_type in rejected:
            print(f"  o Testing {type(item).__name__}: {item}")
            with self.assertRaises(error_type) as cm:
                seq.add(item)
            print(f"    - EXPECTED ERROR: {item} --> {cm.exception}")

        self.assertEqual(
            str(seq), "0001-0004,0010-0020x2,0030-0040x2,0091-0101x2"
        )

    def test_setlike_methods(self):
        """FrameSequence: Test set-like methods."""
        frames = [1, 2, 3, 4, 11, 12, 13, 14]
        pad_frames = [f"{x:04d}" for x in frames]

        seq = sequences.FrameSequence(frames, pad=4)
        self.assertEqual(set(pad_frames), set(seq))

        seq = sequences.FrameSequence(frames, pad=4)
        seq.discard(pad_frames[-1])
        self.assertEqual(set(pad_frames[:-1]), set(seq))

        seq = sequences.FrameSequence(frames, pad=4)
        pad_frames2 = [f"{x:04d}" for x in [21, 22, 23, 24]]
        seq.update(pad_frames2)
        self.assertEqual(set(pad_frames + pad_frames2), set(seq))

        seq = sequences.FrameSequence(frames, pad=4)
        with self.assertRaises(sequences.SeqparsePadError):
            seq.discard("014")

        # Not really a set-like method, but I need to test it ...
        seq = sequences.FrameSequence(frames, pad=1)
        self.assertFalse(seq.is_padded)
        seq = sequences.FrameSequence(frames, pad=4)
        self.assertTrue(seq.is_padded)

    def test_iteration(self):
        """FrameSequence: Test iteration over an instance."""
        frames = [f"{x:04d}" for x in range(1, 6)]
        seq = sequences.FrameSequence(frames, pad=4)

        print("\n\n  INPUT FRAMES\n  ------------")
        print(" ", frames)

        print("\n\n  ITERATION\n  ---------")
        print("  o forward: ", ", ".join(x for x in seq))
        print("  o backward:", ", ".join(list(reversed(seq))))

        self.assertEqual(set(frames), set(seq))

        frames = [str(x) for x in range(1, 21, 2)]
        frames += [str(x) for x in range(100, 105)]
        seq = sequences.FrameSequence(frames, pad=1)

        print("\n\n  INPUT FRAMES\n  ------------")
        print(" ", frames)

        print("\n\n  ITERATION\n  ---------")
        print("  o forward: ", ", ".join(x for x in seq))
        print("  o backward:", ", ".join(list(reversed(seq))))

        self.assertEqual(set(frames), set(seq))

    def test_inversion(self):
        """FrameSequence: Test frame inversion (ie, report missing frames)."""
        chunk = sequences.FrameChunk(first=1, last=11, step=2, pad=4)
        seq = sequences.FrameSequence(chunk)
        expected = sequences.FrameChunk(first=2, last=10, step=2, pad=4)
        inverted = seq.invert()

        print("\n\n  SEQUENCE\n  --------")
        print("  input frames:   ", seq)
        print("  expected frames:", expected)
        print("  returned frames:", inverted)

        self.assertEqual(str(inverted), str(expected))

        chunk1 = sequences.FrameChunk(first=1, last=9, step=2, pad=4)
        chunk2 = sequences.FrameChunk(first=10, last=20, step=5, pad=4)
        seq = sequences.FrameSequence(chunk1)
        seq.add(chunk2)
        seq.add("0021")

        expected = sequences.FrameSequence(pad=4)
        expected.add(chunk1.invert())
        expected.add(chunk2.invert())
        inverted = seq.invert()

        print("\n  COMPLEX FRAME\n  ------------")
        print("  input frames:   ", seq)
        print("  expected frames:", expected)
        print("  returned frames:", inverted)
        print("")

        self.assertEqual(str(inverted), str(expected))

    def test_equality(self):
        """FrameSequence: Test the equality of instances."""
        seq1 = sequences.FrameSequence(list(range(1, 11)), pad=4)
        seq2 = sequences.FrameSequence(list(range(1, 11)), pad=4)
        seq3 = sequences.FrameSequence(list(range(1, 11)), pad=3)
        seq4 = sequences.FrameSequence(list(range(1, 10)), pad=4)
        seq5 = sequences.FrameSequence("0001-0010")
        seq6 = sequences.FrameSequence("0001-0010")
        seq7 = sequences.FrameSequence("001-010")
        seq8 = sequences.FrameSequence("0001-0009")

        self.assertEqual(seq1, seq2)
        self.assertNotEqual(seq1, seq3)
        self.assertNotEqual(seq1, seq4)
        self.assertEqual(seq1, seq5)
        self.assertEqual(seq3, seq7)
        self.assertEqual(seq4, seq8)
        self.assertEqual(seq5, seq6)
        self.assertNotEqual(seq5, seq7)
        self.assertNotEqual(seq5, seq8)

        file_path = os.path.join(self._test_path, self._test_name)
        fseq1 = sequences.FileSequence(
            name=file_path, ext=self._test_ext, frames=list(range(1, 11)), pad=4
        )

        self.assertNotEqual(seq1, fseq1)


###############################################################################
# class: TestFrameSequenceSetOperators


def _padded(frames):
    """The pad 4 strings for frame numbers, as iterating a sequence gives."""
    return [f"{number:04d}" for number in frames]


class TestFrameSequenceSetOperators(unittest.TestCase):
    """Set operators, clear() and pop() on a FrameSequence of pad 4."""

    def make(self, frames=(1, 2, 3, 4)):
        """A pad 4 FrameSequence holding the frames."""
        return sequences.FrameSequence(list(frames), pad=4)

    def assertResult(self, result, frames):
        """result is a pad 4 FrameSequence holding exactly the frames."""
        self.assertIs(type(result), sequences.FrameSequence)
        self.assertEqual(result.pad, 4)
        self.assertEqual(list(result), _padded(frames))

    def test_binary_operators_with_each_kind_of_operand(self):
        """Each binary operator takes frames from any kind of operand."""
        operands = [
            ("sequence", sequences.FrameSequence([3, 4, 5], pad=4)),
            ("ints", {3, 4, 5}),
            ("padded strings", {"0003", "0004", "0005"}),
        ]
        cases = [
            (operator.or_, [1, 2, 3, 4, 5]),
            (operator.and_, [3, 4]),
            (operator.sub, [1, 2]),
            (operator.xor, [1, 2, 5]),
        ]
        for label, other in operands:
            before = list(other)
            for op, frames in cases:
                with self.subTest(operand=label, op=op.__name__):
                    seq = self.make()
                    self.assertResult(op(seq, other), frames)
                    self.assertEqual(list(seq), _padded([1, 2, 3, 4]))
            self.assertEqual(list(other), before)

    def test_reflected_operators_with_sets(self):
        """A set on the left gives the frames of the mirrored call."""
        cases = [
            (operator.or_, {1, 2}, [1, 2, 3, 4]),
            (operator.and_, {1, 9}, [1]),
            (operator.sub, {1, 9}, [9]),
            (operator.xor, {1, 9}, [2, 3, 4, 9]),
            (operator.sub, {"0001", "0009"}, [9]),
            (operator.or_, {"0001", "0009"}, [1, 2, 3, 4, 9]),
        ]
        for op, other, frames in cases:
            with self.subTest(op=op.__name__, other=other):
                seq = self.make()
                self.assertResult(op(other, seq), frames)
                self.assertEqual(list(seq), _padded([1, 2, 3, 4]))

    def test_in_place_operators_change_the_same_object(self):
        """&=, |=, -=, ^= change the sequence itself and return it."""
        cases = [
            (operator.iand, [3, 4, 5], [3, 4]),
            (operator.ior, [5], [1, 2, 3, 4, 5]),
            (operator.isub, [1], [2, 3, 4]),
            (operator.ixor, [4, 5], [1, 2, 3, 5]),
        ]
        for op, numbers, frames in cases:
            operands = [
                ("ints", set(numbers)),
                ("padded strings", {f"{number:04d}" for number in numbers}),
                ("sequence", sequences.FrameSequence(numbers, pad=4)),
            ]
            for label, other in operands:
                with self.subTest(op=op.__name__, operand=label):
                    seq = self.make()
                    result = op(seq, other)
                    self.assertIs(result, seq)
                    self.assertResult(seq, frames)

    def test_self_operand_in_place(self):
        """seq ^= seq and seq -= seq both leave an empty sequence."""
        seq = self.make()
        same = seq
        seq ^= seq
        self.assertIs(seq, same)
        self.assertResult(seq, [])

        seq = self.make()
        same = seq
        seq -= seq
        self.assertIs(seq, same)
        self.assertResult(seq, [])

    def test_in_place_union_accepts_a_range_in_a_set(self):
        """|= takes a frame range given as a string inside a set."""
        seq = self.make([5])
        seq |= {"0001-0003"}
        self.assertResult(seq, [1, 2, 3, 5])

    def test_wrong_width_strings_are_ignored_by_and_and_minus(self):
        """A pad 4 sequence skips "01" in & and -, without an error."""
        seq = self.make()
        self.assertResult(seq & {"01", "0003"}, [3])
        self.assertResult(seq - {"01", "0003"}, [1, 2, 4])
        self.assertResult(seq - {"01"}, [1, 2, 3, 4])
        self.assertResult(seq & {"01"}, [])

    def test_wrong_width_strings_raise_for_union(self):
        """A pad 4 sequence refuses "01" in | and |=, and is left as it was."""
        seq = self.make()
        with self.assertRaises(sequences.SeqparsePadError):
            operator.or_(seq, {"01"})
        with self.assertRaises(sequences.SeqparsePadError):
            operator.ior(seq, {"01"})
        self.assertResult(seq, [1, 2, 3, 4])

    def test_wrong_width_strings_raise_for_reflected_minus(self):
        """Its result holds the left side's frames, so they must be valid."""
        with self.assertRaises(sequences.SeqparsePadError):
            operator.sub({"01"}, self.make())

    def test_sequences_with_different_pads(self):
        """Frames match unless they are zero-padded to another width."""
        wide = sequences.FrameSequence([1, 1000, 1001], pad=4)
        narrow = sequences.FrameSequence([1, 1000], pad=2)
        self.assertResult(wide & narrow, [1000])
        self.assertResult(wide - narrow, [1, 1001])
        self.assertResult(
            wide | sequences.FrameSequence([1002], pad=2),
            [1, 1000, 1001, 1002],
        )
        with self.assertRaises(sequences.SeqparsePadError):
            operator.or_(wide, narrow)

    def test_non_collection_operands_raise_type_error(self):
        """An int or a bare string is not a set operand, on either side."""
        seq = self.make()
        binary = [operator.or_, operator.and_, operator.sub, operator.xor]
        inplace = [operator.ior, operator.iand, operator.isub, operator.ixor]
        for other in (5, "0001"):
            for op in binary + inplace:
                with (
                    self.subTest(op=op.__name__, other=other),
                    self.assertRaises(TypeError),
                ):
                    op(seq, other)
            for op in binary:
                with (
                    self.subTest(reflected=op.__name__, other=other),
                    self.assertRaises(TypeError),
                ):
                    op(other, seq)
        self.assertResult(seq, [1, 2, 3, 4])

    def test_negative_frames_work_in_operators(self):
        """Negative frame numbers are ordinary frames for the operators."""
        seq = self.make([-2, -1, 1])
        self.assertIn(-1, seq)
        self.assertResult(seq | {-5}, [-5, -2, -1, 1])
        self.assertResult(seq & {-1, 5}, [-1])
        self.assertResult(seq - {-2}, [-1, 1])
        self.assertResult({-1, 2} ^ seq, [-2, 1, 2])

    def test_frame_of_two_to_the_70_works(self):
        """A frame too big for the 64-bit store is kept like any other."""
        big = 2**70
        seq = self.make([1, 2])
        seq.add(big)
        self.assertIn(big, seq)
        self.assertResult(seq & {big, 5}, [big])
        self.assertResult(seq - {big}, [1, 2])
        self.assertResult(seq | {3}, [1, 2, 3, big])
        self.assertResult(seq ^ sequences.FrameSequence([big], pad=4), [1, 2])

    def test_clear_empties_and_adding_works_afterwards(self):
        """clear() removes every frame, queued ones included."""
        seq = self.make([1, 2, 3])
        seq.add(9)
        seq.add(2)
        seq.clear()
        self.assertEqual(len(seq), 0)
        self.assertEqual(str(seq), "")
        self.assertEqual(list(seq), [])

        seq.add(7)
        seq |= {"0005"}
        self.assertResult(seq, [5, 7])

    def test_clear_never_discards_one_frame_at_a_time(self):
        """clear() drops the store in one step: discard() is not called."""

        class CountingDiscards(sequences.FrameSequence):
            """A FrameSequence that counts its discard() calls."""

            discards = 0

            def discard(self, value):
                """Count the call, then discard as usual."""
                self.discards += 1
                super().discard(value)

        seq = CountingDiscards(list(range(1, 1001)), pad=4)
        seq.clear()
        self.assertEqual(seq.discards, 0)
        self.assertEqual(len(seq), 0)
        seq.add(3)
        self.assertEqual(list(seq), ["0003"])

    def test_pop_returns_the_first_frame_as_padded_string(self):
        """pop() removes the lowest frame and returns it padded."""
        seq = self.make([3, 1, 2])
        self.assertEqual(seq.pop(), "0001")
        self.assertEqual(list(seq), ["0002", "0003"])
        self.assertEqual(seq.pop(), "0002")
        self.assertEqual(list(seq), ["0003"])

    def test_pop_on_an_empty_sequence_raises_key_error(self):
        """pop() with no frames left raises KeyError."""
        with self.assertRaises(KeyError):
            self.make([]).pop()

        seq = self.make([1])
        seq.pop()
        with self.assertRaises(KeyError):
            seq.pop()
