"""The batch list split by site: one pane per download lane, used like a single Text widget.

The Batch Download tab shows three lists, one under the other:

    E-Hentai / ExHentai   (EHENTAI and EXHENTAI links)
    nhentai
    hitomi

Each site downloads on its own lane at the same time as the others (see src.gui.workers), so
each pane is the queue of one lane. URLs.txt stays one file: the lines of the first pane,
then those of the second, then those of the third.

SplitEditor gives the rest of the program the methods of a tk.Text it already used on the
single list ("<line>.<column>" indexes, tags, images, insert / delete...): line numbers count
the lines of the panes one after the other, so "5.0" may be the 2nd line of the nhentai pane.
An empty pane has no lines. A link inserted at "end" (paste, drag and drop, Reload) goes to
the pane of its site; a link typed in the wrong pane is moved to the right one (route()).
"""

from __future__ import annotations

import re
import tkinter as tk

from src import throttle

LANES = (throttle.SITE_EH, throttle.SITE_NH, throttle.SITE_HI)
_INDEX_RE = re.compile(r"^(\d+)\.(\d+|end)$")


def lane_of_line(text: str) -> str:
    """Lane (pane) of a list line: the site of its link; '' for a blank, comment or non-link line."""
    from src.cli.downloader import parse_url_line  # pylint: disable=import-outside-toplevel
    from src.gui.workers import site_lane  # pylint: disable=import-outside-toplevel
    url, _ = parse_url_line(text)
    if not url or "://" not in url and not url.lower().startswith(("e-hentai", "exhentai", "nhentai", "hitomi")):
        return ""
    return site_lane(url)


class SplitEditor:  # pylint: disable=too-many-public-methods,missing-function-docstring  # tk.Text methods
    """Three tk.Text panes (one per lane) seen as one list."""

    def __init__(self, panes: dict[str, tk.Text]) -> None:
        self.panes = panes
        self.order = [lane for lane in LANES if lane in panes]
        self.focused = self.order[0]
        self._last_insert = self.order[0]
        for lane in self.order:
            panes[lane].bind("<FocusIn>", lambda _e, lane=lane: self._set_focus(lane), add="+")

    def _set_focus(self, lane: str) -> None:
        self.focused = lane

    # ------------------------------------------------------------ line mapping

    def pane_lines(self, lane: str) -> int:
        """Lines of a pane (0 when it is empty)."""
        pane = self.panes[lane]
        last = int(pane.index("end-1c").split(".", maxsplit=1)[0])
        if last == 1 and not pane.get("1.0", "1.end"):
            return 0
        return last

    def offsets(self) -> dict[str, int]:
        """Global number of the line before the first line of each pane."""
        result, total = {}, 0
        for lane in self.order:
            result[lane] = total
            total += self.pane_lines(lane)
        return result

    def total_lines(self) -> int:
        return sum(self.pane_lines(lane) for lane in self.order)

    def locate(self, line: int) -> tuple[str, int] | None:
        """(lane, line in that pane) of a global line number; None when there is no such line."""
        if line < 1:
            return None
        for lane in self.order:
            count = self.pane_lines(lane)
            if line <= count:
                return lane, line
            line -= count
        return None

    def global_line(self, lane: str, local: int) -> int:
        return self.offsets()[lane] + local

    def lane_range(self, lane: str) -> tuple[int, int]:
        """First and last global line of a pane (first > last when it is empty)."""
        first = self.offsets()[lane] + 1
        return first, first + self.pane_lines(lane) - 1

    def _split(self, index) -> tuple[str, str] | None:
        """(lane, local index) of a "<line>.<column>" index; None when it is outside the list."""
        match = _INDEX_RE.match(str(index))
        if not match:
            raise ValueError(f"SplitEditor: unsupported index {index!r}")
        where = self.locate(int(match.group(1)))
        if where is None:
            return None
        lane, local = where
        return lane, f"{local}.{match.group(2)}"

    def _to_global(self, lane: str, local_index) -> str:
        line, col = str(local_index).split(".", maxsplit=1)
        return f"{self.offsets()[lane] + int(line)}.{col}"

    @staticmethod
    def _is_all(first, last) -> bool:
        return str(first) == "1.0" and str(last) in ("end", "end-1c")

    # ------------------------------------------------------------ text

    def get(self, first, last=None):
        """Text of the whole list ("1.0", "end"/"end-1c") or of a part of one line."""
        if self._is_all(first, last):
            text = "\n".join(self.panes[lane].get("1.0", "end-1c") for lane in self.order
                             if self.pane_lines(lane))
            return text + "\n" if str(last) == "end" else text
        start = self._split(first)
        if start is None:
            return ""
        if last is None:
            return self.panes[start[0]].get(start[1])
        end = self._split(last)
        if end is None or end[0] != start[0]:
            end = (start[0], f"{start[1].split('.')[0]}.end")
        return self.panes[start[0]].get(start[1], end[1])

    def insert(self, index, text: str, *args) -> None:
        """At "end" (or "1.0" of an empty list) every line goes to the pane of its site;
        elsewhere the text goes in at that place."""
        if str(index) == "end" or (str(index) == "1.0" and not self.total_lines()):
            self._append_routed(text)
            return
        where = self._split(index)
        if where is None:
            self._append_routed(text)
            return
        self.panes[where[0]].insert(where[1], text, *args)

    def _append_routed(self, text: str) -> None:
        """Append lines at the end of the pane of their site. A line without a link goes with
        the link before it (the focused pane when there is none)."""
        lane = None
        batches: dict[str, list[str]] = {}
        for line in text.split("\n"):
            if not line.strip():
                continue
            lane = lane_of_line(line) or lane or self.focused
            batches.setdefault(lane, []).append(line)
        for lane, lines in batches.items():
            self.append_lines(lane, lines)
            self._last_insert = lane

    def append_lines(self, lane: str, lines: list[str]) -> int:
        """Append lines at the bottom of one pane; return the pane line of the first one."""
        pane = self.panes[lane]
        content = pane.get("1.0", "end-1c")
        # An empty last line is used (no blank line is left in the middle)
        if content and not content.endswith("\n"):
            pane.insert("end", "\n")
        first = int(pane.index("end-1c").split(".", maxsplit=1)[0])
        pane.insert("end", "\n".join(lines))
        return first

    def delete(self, first, last=None) -> None:
        """Delete everything, one character, part of a line, or whole lines ("N.0" to "N+1.0")."""
        if self._is_all(first, last):
            for lane in self.order:
                self.panes[lane].delete("1.0", "end")
            return
        start = self._split(first)
        if start is None:
            return
        lane, local = start
        pane = self.panes[lane]
        if last is None:
            pane.delete(local)
            return
        line = int(local.split(".", maxsplit=1)[0])
        match = _INDEX_RE.match(str(last))
        if match and match.group(2) == "0" and int(match.group(1)) == int(str(first).split(".", maxsplit=1)[0]) + 1:
            # A whole line: the last line of a pane takes the newline before it away
            if line >= self.pane_lines(lane) and line > 1:
                pane.delete(f"{line - 1}.end", "end-1c")
            else:
                pane.delete(f"{line}.0", f"{line + 1}.0")
            return
        end = self._split(last)
        pane.delete(local, end[1] if end and end[0] == lane else f"{line}.end")

    def index(self, index) -> str:
        """"insert" (focused pane) or "end-1c" (last line of the list) as a global index."""
        if str(index) == "insert":
            lane = self.focused
            if not self.pane_lines(lane):
                return "0.0"
            return self._to_global(lane, self.panes[lane].index("insert"))
        if str(index) in ("end-1c", "end"):
            total = self.total_lines()
            if not total:
                return "1.0"
            last_lane = [lane for lane in self.order if self.pane_lines(lane)][-1]
            col = self.panes[last_lane].index("end-1c").split(".", maxsplit=1)[1]
            return f"{total}.{col}"
        where = self._split(index)
        return self._to_global(where[0], self.panes[where[0]].index(where[1])) if where else "1.0"

    def mark_set(self, name: str, index) -> None:
        where = self._split(index)
        if where is None:
            return
        self.focused = where[0]
        self.panes[where[0]].mark_set(name, where[1])
        if name == "insert":
            self.panes[where[0]].focus_set()

    def see(self, index) -> None:
        if str(index) == "end":
            self.panes[self._last_insert].see("end")
            return
        where = self._split(index)
        if where is not None:
            self.panes[where[0]].see(where[1])

    def bbox(self, index):
        where = self._split(index)
        return self.panes[where[0]].bbox(where[1]) if where else None

    def dump(self, first, last, **kwargs) -> list:
        start = self._split(first)
        if start is None:
            return []
        end = self._split(last)
        items = self.panes[start[0]].dump(start[1], end[1] if end and end[0] == start[0] else "end", **kwargs)
        return [(kind, value, self._to_global(start[0], idx)) for kind, value, idx in items]

    def image_create(self, index, **kwargs):
        where = self._split(index)
        if where is not None:
            return self.panes[where[0]].image_create(where[1], **kwargs)
        return None

    # ------------------------------------------------------------ tags

    def tag_add(self, tag: str, first, last=None) -> None:
        start = self._split(first)
        if start is None:
            return
        end = self._split(last) if last is not None else None
        if last is not None and (end is None or end[0] != start[0]):
            end = (start[0], f"{start[1].split('.')[0]}.end")
        self.panes[start[0]].tag_add(tag, start[1], *(() if end is None else (end[1],)))

    def tag_remove(self, tag: str, first, last=None) -> None:
        if self._is_all(first, last):
            for lane in self.order:
                self.panes[lane].tag_remove(tag, "1.0", "end")
            return
        start = self._split(first)
        if start is None:
            return
        end = self._split(last) if last is not None else None
        if last is not None and (end is None or end[0] != start[0]):
            end = (start[0], f"{start[1].split('.')[0]}.end")
        self.panes[start[0]].tag_remove(tag, start[1], *(() if end is None else (end[1],)))

    def tag_names(self, index=None):
        if index is None:
            names: list[str] = []
            for lane in self.order:
                names.extend(name for name in self.panes[lane].tag_names() if name not in names)
            return tuple(names)
        where = self._split(index)
        return self.panes[where[0]].tag_names(where[1]) if where else ()

    def tag_ranges(self, tag: str) -> tuple:
        result: list[str] = []
        for lane in self.order:
            result.extend(self._to_global(lane, idx) for idx in self.panes[lane].tag_ranges(tag))
        return tuple(result)

    def tag_delete(self, *tags: str) -> None:
        for lane in self.order:
            self.panes[lane].tag_delete(*tags)

    def tag_configure(self, tag: str, **kwargs) -> None:
        for lane in self.order:
            self.panes[lane].tag_configure(tag, **kwargs)

    def tag_raise(self, tag: str, above=None) -> None:
        for lane in self.order:
            if above is None:
                self.panes[lane].tag_raise(tag)
            else:
                self.panes[lane].tag_raise(tag, above)

    # ------------------------------------------------------------ widget

    def configure(self, **kwargs) -> None:
        for lane in self.order:
            self.panes[lane].configure(**kwargs)

    config = configure

    def cget(self, option: str):
        return self.panes[self.order[0]].cget(option)

    def bind(self, sequence: str, func, add=None) -> None:
        for lane in self.order:
            self.panes[lane].bind(sequence, func, add)

    def edit_reset(self) -> None:
        for lane in self.order:
            self.panes[lane].edit_reset()

    def edit_modified(self, value=None):
        if value is None:
            return any(self.panes[lane].edit_modified() for lane in self.order)
        for lane in self.order:
            self.panes[lane].edit_modified(value)
        return None

    def focus_set(self) -> None:
        self.panes[self.focused].focus_set()

    # ------------------------------------------------------------ routing

    def misplaced(self, skip_lines: set[int] | None = None) -> list[tuple[int, str]]:
        """(global line, right lane) of the link lines that sit in the pane of another site."""
        found = []
        offsets = self.offsets()
        for lane in self.order:
            pane = self.panes[lane]
            for local in range(1, self.pane_lines(lane) + 1):
                line = offsets[lane] + local
                if skip_lines and line in skip_lines:
                    continue
                right = lane_of_line(pane.get(f"{local}.0", f"{local}.end"))
                if right and right != lane and right in self.panes:
                    found.append((line, right))
        return found
