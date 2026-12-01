"""The batch list split by site: three Text panes used like one list (src.gui.split_editor)."""

import tkinter as tk

import pytest

from src import throttle
from src.gui.split_editor import SplitEditor

EH = "https://e-hentai.org/g/2068624/abcdef0123/"
NH = "https://nhentai.net/g/694850/"
HI = "https://hitomi.la/galleries/3105447.html"


@pytest.fixture(name="editor")
def _editor():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    panes = {lane: tk.Text(root) for lane in (throttle.SITE_EH, throttle.SITE_NH, throttle.SITE_HI)}
    yield SplitEditor(panes)
    root.destroy()


def test_links_go_to_the_list_of_their_site(editor):
    editor.insert("end", f"{HI}\n{NH}\n{EH}\n")
    assert editor.panes[throttle.SITE_EH].get("1.0", "end-1c") == EH
    assert editor.panes[throttle.SITE_NH].get("1.0", "end-1c") == NH
    assert editor.panes[throttle.SITE_HI].get("1.0", "end-1c") == HI
    # one list, in site order: what URLs.txt gets
    assert editor.get("1.0", "end-1c").splitlines() == [EH, NH, HI]
    assert editor.get("2.0", "2.end") == NH
    assert editor.locate(3) == (throttle.SITE_HI, 1)


def test_tags_and_whole_line_delete_use_list_line_numbers(editor):
    editor.insert("end", f"{EH}\n{NH}\n{HI}")
    editor.tag_add("task_1", "3.0", "3.end")
    assert editor.tag_ranges("task_1")[0] == "3.0"
    editor.delete("2.0", "3.0")  # the only nhentai line
    assert editor.pane_lines(throttle.SITE_NH) == 0
    assert editor.get("1.0", "end-1c").splitlines() == [EH, HI]
    assert editor.tag_ranges("task_1")[0] == "2.0"


def test_a_link_typed_in_another_list_is_found(editor):
    editor.panes[throttle.SITE_EH].insert("end", f"{EH}\n{NH}")
    assert editor.misplaced() == [(2, throttle.SITE_NH)]
    assert editor.misplaced(skip_lines={2}) == []
