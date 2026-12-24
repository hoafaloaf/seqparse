"""Turning frame numbers into frame sequence strings (private)."""

from __future__ import annotations

from collections.abc import Sequence
import itertools
import operator

from seqparse import _store


def run_text(first: int, last: int, length: int, step: int, spec: str) -> str:
    """Render a run of evenly spaced frames, eg "0001-0009x2"."""
    text = format(first, spec)
    if length == 1:
        return text
    if length == 2:  # noqa: PLR2004 - a pair is written "a,b"
        return f"{text},{format(last, spec)}"
    text = f"{text}-{format(last, spec)}"
    return f"{text}x{step}" if step > 1 else text


def store_text(frames: Sequence[int], pad: int) -> str:
    """The frames of a non-empty frame store as a frame sequence string."""
    if isinstance(frames, _store.Gaps):
        return gap_text(frames.source, pad)
    return frames_text(frames, pad)


def missing_text(frames: Sequence[int], pad: int) -> str:
    """The frames missing from a frame store, without creating them."""
    if isinstance(frames, _store.Gaps):
        present = frames.present()  # may be empty, unlike frames_text()'s
        return frames_text(present, pad) if present else ""
    return gap_text(frames, pad)


def frames_text(frames: Sequence[int], pad: int) -> str:
    """The sorted, unique, non-empty frames as a frame sequence string."""
    spec = f"0{pad}d"
    parts: list[str] = []

    def emit(start: int, end: int, step: int) -> None:
        """Render the run frames[start..end] (indices)."""
        length = end - start + 1
        parts.append(run_text(frames[start], frames[end], length, step, spec))

    # Split the frames into runs with a constant step. A run of exactly two
    # frames followed by a different step gives up its second frame to the
    # next run, so [1, 3, 4, 5] renders as "1,3-5" rather than "1,3,4,5".
    start, step = 0, 0
    for idx, gap in enumerate(
        map(operator.sub, itertools.islice(frames, 1, None), frames)
    ):
        if not step:
            step = gap
        elif gap != step:
            if idx - start == 1:
                emit(start, start, 1)
                start, step = idx, gap
            else:
                emit(start, idx, step)
                start, step = idx + 1, 0
    emit(start, len(frames) - 1, step)
    return ",".join(parts)


def gap_text(frames: Sequence[int], pad: int) -> str:
    """
    The frames missing from the sorted frames, as a frame sequence string.

    Works from the ends of each gap instead of creating every missing frame,
    of which there can be billions (eg when the "frames" are timestamps). The
    runs are split by the same rules as in frames_text().
    """
    spec = f"0{pad}d"
    parts: list[str] = []

    # The current run: its ends, step and number of frames.
    first, last, step, length = 0, 0, 0, 0
    for before, after in itertools.pairwise(frames):
        frame = before + 1
        while frame < after:
            gap = frame - last
            if length > 1 and gap == step == 1:
                # Consecutive: the rest of the gap belongs to the run.
                length += after - frame
                last = after - 1
                break
            if not length:
                first, length = frame, 1
            elif length == 1:
                step, length = gap, 2
            elif gap == step:
                length += 1
            elif length == 2:  # noqa: PLR2004 - the pair is given up
                parts.append(run_text(first, first, 1, 1, spec))
                first, step = last, gap
            else:
                parts.append(run_text(first, last, length, step, spec))
                first, length = frame, 1
            last = frame
            frame += 1
    if length:
        parts.append(run_text(first, last, length, step, spec))
    return ",".join(parts)
