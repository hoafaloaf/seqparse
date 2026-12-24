"""Storage for the sorted frame numbers of a frame sequence (private)."""

from __future__ import annotations

import array
import bisect
from collections.abc import (
    Collection,
    Iterable,
    Iterator,
    MutableSequence,
    Sequence,
)
import itertools
from typing import overload, TypeAlias

# Frames are stored as a sorted array of 64-bit ints (8 bytes per frame, no
# int objects); frame numbers too big for that fall back to a list.
FrameStore: TypeAlias = MutableSequence[int]

# invert() creates the missing frames unless there are more than LAZY_MIN of
# them plus LAZY_RATIO for each frame present: below that, creating them is
# cheaper than indexing the gaps.
LAZY_MIN = 65536
LAZY_RATIO = 8


def compact(values: list[int]) -> FrameStore:
    """Store sorted, unique frames as compactly as their size allows."""
    try:
        return array.array("q", values)
    except OverflowError:
        return values


def missing(frames: Sequence[int]) -> Sequence[int]:
    """
    The frame store of the numbers missing from a frame store.

    It is independent of frames, so later changes don't show in it.
    """
    if isinstance(frames, Gaps):
        return frames.present()
    if not frames:
        return array.array("q")
    count = frames[-1] - frames[0] + 1 - len(frames)
    if count > LAZY_MIN + LAZY_RATIO * len(frames):
        return Gaps(frames[:])  # a copy, which must not change
    # Gaps between consecutive sorted frames are already sorted and unique, so
    # they go straight into the store (the same kind as frames, so anything
    # that fits frames fits it).
    found = frames[:0]
    assert isinstance(found, MutableSequence)
    for low, high in itertools.pairwise(frames):
        if high - low > 1:
            found.extend(range(low + 1, high))
    return found


def writable(frames: Sequence[int]) -> FrameStore:
    """The frame store itself, or a changeable copy if it is read-only."""
    if isinstance(frames, Gaps):
        return frames.materialize()
    assert isinstance(frames, MutableSequence)
    return frames


def candidates(frames: Sequence[int], wanted: Collection[int]) -> Iterable[int]:
    """
    Frames to look at when only the wanted ones matter: all of them, or (if
    there may be billions) those of wanted that are in the store.
    """
    if isinstance(frames, Gaps):
        return filter(frames.__contains__, wanted)
    return frames


class Gaps(Sequence[int]):
    """
    The frames missing from some sorted frames, without creating them.

    A read-only frame store: it keeps only the ends of each gap. A sequence
    that has to change its frames turns it into a real one first.
    """

    __slots__ = ("_highs", "_lows", "_totals", "source")

    def __init__(self, source: Sequence[int]) -> None:
        """Index the gaps of source, which must not change afterwards."""
        self.source = source
        lows, highs, totals = [], [], []
        total = 0
        for before, after in itertools.pairwise(source):
            if after - before > 1:
                total += after - before - 1
                lows.append(before + 1)
                highs.append(after)
                totals.append(total)
        self._lows = compact(lows)
        self._highs = compact(highs)
        self._totals = compact(totals)

    def __len__(self) -> int:
        """Return the number of missing frames (up to sys.maxsize)."""
        return self._count()

    def __bool__(self) -> bool:
        """Whether any frame is missing, however many."""
        return bool(self._totals)

    def _count(self) -> int:
        """The number of missing frames, which len() may not be able to."""
        return self._totals[-1] if self._totals else 0

    def __contains__(self, number: object) -> bool:
        """Whether the frame number is missing."""
        if not isinstance(number, int):
            return False
        gap = bisect.bisect_right(self._lows, number) - 1
        return gap >= 0 and number < self._highs[gap]

    @overload
    def __getitem__(self, index: int) -> int: ...
    @overload
    def __getitem__(self, index: slice) -> Sequence[int]: ...
    def __getitem__(self, index: int | slice) -> int | Sequence[int]:
        """The missing frame(s) at the given position(s)."""
        if isinstance(index, slice):
            if index == slice(None):
                return self  # read-only, so it is its own copy
            return [self[i] for i in range(*index.indices(self._count()))]
        position = range(self._count())[index]  # negative and out of range
        gap = bisect.bisect_right(self._totals, position)
        return self._highs[gap] - (self._totals[gap] - position)

    def __iter__(self) -> Iterator[int]:
        """Iterate over the missing frames."""
        return itertools.chain.from_iterable(
            map(range, self._lows, self._highs)
        )

    def __reversed__(self) -> Iterator[int]:
        """Iterate over the missing frames, last first."""
        ranges = map(range, reversed(self._lows), reversed(self._highs))
        return itertools.chain.from_iterable(map(reversed, ranges))

    def present(self) -> FrameStore:
        """The frames between the gaps: what is missing from the missing."""
        start = bisect.bisect_left(self.source, self._lows[0])
        stop = bisect.bisect_left(self.source, self._highs[-1])
        frames = self.source[start:stop]
        assert isinstance(frames, MutableSequence)
        return frames

    def __reduce__(self) -> tuple[type[Gaps], tuple[Sequence[int]]]:
        """Pickle only the source frames."""
        return type(self), (self.source,)

    def materialize(self) -> FrameStore:
        """The missing frames as an ordinary frame store."""
        frames = self.source[:0]  # the same kind, so everything fits
        assert isinstance(frames, MutableSequence)
        frames.extend(self)
        return frames
