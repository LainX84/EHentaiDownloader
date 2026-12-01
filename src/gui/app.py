"""Main application window (EHentaiGUI), assembled from the mixins of src/gui/."""

# pylint: disable=protected-access,too-many-lines
from __future__ import annotations

import atexit
import json
import logging
import os
import queue
import re
import threading
import time
from collections import deque
from pathlib import Path
from tkinter import (
    END,
    messagebox,
)
import tkinter as tk

from src import config
from src.config import (
    AUTOSAVE_INTERVAL,
    DEFAULT_SPEED,
    SESSION_LOG,
    SETTINGS_FILE,
)
from src import gui_dialogs, image_formats, paths, stats, tags as tag_utils, throttle, ui_theme
from src.downloader.cbz_archive import set_comic_info
from src.file_utils import append_session_banner, append_session_log, prune_empty_folders

from src.gui.layout import LayoutMixin
from src.gui.queue_view import QueueViewMixin
from src.gui.stats_tab import StatsTabMixin
from src.gui.tray import TrayMixin
from src.gui.url_list import UrlListMixin
from src.gui.link_intake import LinkIntakeMixin
from src.gui.updates import UpdatesMixin
from src.gui.workers import WorkersMixin
from src.gui.when_done import WhenDoneMixin
from src.gui.live_manager import QueueLogHandler
from src.gui import style
from src.gui.style import (
    DIALOG_FONTS, PAD, open_with_system, ts as _ts,
)


_URL_RE = re.compile(r"https?://[^\s<>\"']+[^\s<>\"'.,;:!?)]")  # links in log lines
POLL_BUDGET_S = 0.04        # longest time one _poll_queue() call spends on messages
LOG_BOX_MAX_LINES = 5000    # lines kept in the log box (session.log keeps everything)


class EHentaiGUI(  # pylint: disable=too-many-ancestors,too-many-instance-attributes
    LayoutMixin, UrlListMixin, QueueViewMixin, StatsTabMixin, LinkIntakeMixin, WorkersMixin, WhenDoneMixin,
    UpdatesMixin, TrayMixin, tk.Tk,
):
    """Main application window: header, three tabs (Single / Batch / Retry), progress bars and log."""

    def __init__(self) -> None:
        """Create the window, build the widgets and start polling the worker queue."""
        super().__init__()

        self.title("EHentai Downloader")
        try:  # window / taskbar icon: the system picks the size (16/32 px = "EHD" letters)
            self._icons = [tk.PhotoImage(file=str(paths.resource(f"assets/{name}")))
                           for name in ("icon.png", "icon_32.png", "icon_16.png")]
            self.iconphoto(True, *self._icons)
        except (tk.TclError, OSError):
            pass
        self.configure(bg=style.BG)
        self.minsize(760, 520)
        self.resizable(True, True)

        # Centre on screen
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        # Taller than before: the batch list shows one list per site, one under the other
        w, h = 920, max(660, min(860, sh - 100))
        self._initial_h = h
        self.geometry(f"{w}x{h}+{(sw - w)//2}+{(sh - h)//2}")

        # Thread communication
        self._q: queue.Queue = queue.Queue()
        self._running = False  # True while a download is in progress
        self._closed = False
        self._run_mode = ""              # single / batch / retry / verify while running
        self._stop_requested = False     # Stop: finish the galleries in progress, start no new one
        self._cancel_requested = False   # Cancel: stop now, then delete temp/ and empty both lists

        # Batch download with a live queue (links can be added while it runs).
        # Every claimed editor line carries a "task_<id>" tag, so it can be found again even
        # when lines above it are added or removed.
        self._batch_lock = threading.Lock()
        # tasks waiting for the downloader, one queue (lane) per site: they download in parallel
        self._batch_queues: dict[str, deque] = {}
        self._lane_running: dict[str, bool] = {}           # lane -> its worker thread is running
        self._batch_result: dict = {"started": 0, "success": True, "failed": {}}
        self._batch_options: tuple = ()                   # (image format, rename, cbz) of the batch
        self._batch_progress = None
        self._active_tasks: dict[int, str] = {}           # GUI thread: id -> label of lines downloading
        self._verify_queue: queue.Queue = queue.Queue()   # tasks waiting for the link check
        self._batch_stop = threading.Event()
        self._batch_accepting = False   # GUI may still hand new lines to the running batch
        self._batch_seq = 0             # last task id
        self._batch_total = 0           # tasks claimed in the current batch
        self._batch_keys: dict[str, bool] = {}   # gallery key -> claimed link is valid
        self._task_state: dict[int, str] = {}    # id -> queued / active / done
        self._verify_bad: set[int] = set()       # ids found BAD by the parallel link check
        self._failed_task_ids: list[int] = []    # ids that failed (removed when the batch ends)
        self._pending_removals: dict[int, str] = {}  # id -> after() handle of green lines

        # Images really downloaded since the program was opened (starts from 0 every time)
        self._session_images = 0
        self._estimate_text = ""

        # Clipboard watcher (Settings → Watch clipboard for links)
        self._clipboard_seen = ""
        self._clipboard_job = None

        # GUI choices saved at the last run (format, Auto Rename, CBZ archive)
        self._settings = self._load_settings()
        self._apply_download_folder(self._settings.get("download_folder") or "", initial=True)
        tag_utils.set_favorites(self._settings.get("favorite_tags") or [])
        tag_utils.set_folders_enabled(bool(self._settings.get("tag_folders", False)))
        tag_utils.set_nested_folders(bool(self._settings.get("tag_folders_nested", False)))
        stats.load()
        atexit.register(stats.save, True)

        # Download speed (slider) and temporary IP-ban pause, shared with the worker threads
        try:
            throttle.set_speed(int(self._settings.get("speed", DEFAULT_SPEED)))
        except (TypeError, ValueError):
            throttle.set_speed(DEFAULT_SPEED)
        self._ban_until = 0.0        # monotonic end of the current ban (0 = not banned)
        self._ban_tick_job = None
        throttle.add_ban_listener(lambda until: self._q.put(("BAN", until)))
        throttle.add_network_listener(lambda online: self._q.put(("NETWORK", online)))

        # Theme: "auto" (follow the system), "light" or "dark"
        self._theme_choice = tk.StringVar(
            value=self._settings.get("theme") if self._settings.get("theme") in ui_theme.THEME_CHOICES
            else ui_theme.THEME_AUTO
        )
        self._theme_active = ui_theme.THEME_LIGHT   # palette the widgets are drawn with

        self._setup_styles()
        self._build_menu()
        self._build_ui()
        self._set_menu_options_state("normal")
        self._refresh_speed_label()
        self._apply_theme(ui_theme.resolve(self._theme_choice.get()), initial=True)
        self.after(60_000, self._follow_system_theme)
        self._install_logging()
        self._poll_queue()
        self.after(AUTOSAVE_INTERVAL * 1000, self._autosave_tick)
        self._estimate_tick()
        self._stats_tick()
        if not self._setup_drag_and_drop():
            logging.info("Drag and drop is off (tkinterdnd2 not installed or not supported here).")
        if self._watch_clipboard_var.get():
            self._clipboard_seen = self._clipboard_text()
            self._clipboard_job = self.after(1000, self._clipboard_tick)
        self.bind("<Configure>", self._on_window_resize)
        self._tray_init()
        self.protocol("WM_DELETE_WINDOW", self._on_window_close)
        atexit.register(self._on_exit)

    def request_show(self) -> None:
        """Another start of the program (any thread): bring this window to the front."""
        self._q.put(("INSTANCE", "show"))

    def _open_account_dialog(self) -> None:
        """File → Account & cookies…"""
        gui_dialogs.AccountDialog(self, self._palette(), DIALOG_FONTS, self._on_cookies_saved)

    def _on_cookies_saved(self) -> None:
        """cookies.json changed: make the next requests use the new values."""
        from src.cli import downloader as cli_downloader  # pylint: disable=import-outside-toplevel
        from src import general_utils  # pylint: disable=import-outside-toplevel

        general_utils._cached_cookies = None  # pylint: disable=protected-access
        cli_downloader._nhentai_session = None  # pylint: disable=protected-access
        self._append_log(_ts(), "Account", "cookies.json saved: the new values are used from the next gallery.")

    def show_startup_notice(self) -> bool:
        """Show the disclaimer unless it was snoozed; False when the user declines."""
        if not gui_dialogs.disclaimer_needed(self._settings):
            return True
        return gui_dialogs.show_disclaimer(
            self, self._palette(), DIALOG_FONTS, self._settings, self._save_settings, startup=True,
        )

    def _install_logging(self) -> None:
        """Redirect Python logging to the GUI log box, suppressing external debug spam."""
        for noisy in (
            "urllib3",
            "urllib3.connectionpool",
            "requests",
            "PIL",
            "PIL.Image",
            "PIL.PngImagePlugin",
        ):
            logging.getLogger(noisy).setLevel(logging.WARNING)

        handler = QueueLogHandler(self._q)
        handler.setFormatter(logging.Formatter("%(message)s"))
        root_logger = logging.getLogger()
        root_logger.addHandler(handler)
        root_logger.setLevel(logging.INFO)
        append_session_banner("GUI APPLICATION START")
        # Only one copy runs (EHentaiDownloader.pyw) and nothing downloads yet: safe to tidy temp/
        pruned = prune_empty_folders(config.TEMP_FOLDER)
        if pruned:
            logging.info("Cleanup: removed %d empty folder(s) left in temp/.", pruned)

    def _poll_queue(self) -> None:
        """Drain the inter-thread queue and update widgets. Called every 100 ms.

        At most POLL_BUDGET_S seconds of messages are handled per call: during a fast
        download the workers send many messages, and a window that never gets back to its
        event loop does not answer clicks, redraws and drag and drop. What is left is
        handled 10 ms later.
        """
        deadline = time.monotonic() + POLL_BUDGET_S
        images_saved = 0
        try:
            while time.monotonic() < deadline:
                msg = self._q.get_nowait()
                msg_type = msg[0]

                if msg_type == "LOG":
                    _, ts, event, details = msg
                    self._append_log(ts, event, details)
                elif msg_type == "UPDATE_BAR1":
                    _, val, txt = msg
                    self._bar1["value"] = val * 100
                    self._bar1_pct.configure(text=txt)
                elif msg_type == "LANE_BAR":
                    # Bar of one site: page in progress (single) or album in progress (batch / retry)
                    _, lane, val, txt = msg
                    self._set_lane_bar(lane, val, txt)
                elif msg_type == "BATCH_HIGHLIGHT":
                    _, line_no, cur_idx, total_cnt, url = msg
                    self._batch_editor.tag_remove("active_batch_line", "1.0", END)
                    self._batch_editor.tag_add("active_batch_line", f"{line_no}.0", f"{line_no}.end")
                    self._batch_editor.see(f"{line_no}.0")
                    self._status_var.set(f"[{cur_idx}/{total_cnt}] Line {line_no}: {url}")
                elif msg_type == "BATCH_ANNOTATE":
                    # Replace a batch line with "URL  # Gallery name"
                    _, line_no, text = msg
                    self._replace_editor_line(line_no, text)
                elif msg_type == "RELOAD_LISTS":
                    # Worker threads must not touch widgets: they ask the GUI thread to do it
                    self._load_retry_list()
                    self._load_urls_txt()
                elif msg_type == "VERIFY_DONE":
                    self._on_verify_done(*msg[1:])
                elif msg_type == "BATCH_SCAN":
                    self._scan_batch_editor()
                    self._sync_batch_order()
                    msg[1].set()  # the lane that asked is waiting for this scan
                elif msg_type == "TASK_ACTIVE":
                    _, task_id, cur_idx, total_cnt, label = msg
                    self._on_task_active(task_id, cur_idx, total_cnt, label)
                elif msg_type == "TASK_ANNOTATE":
                    _, task_id, text = msg
                    line_no = self._task_line(task_id)
                    if line_no:
                        self._replace_editor_line(line_no, text)
                elif msg_type == "TASK_DONE":
                    _, task_id, is_ok = msg
                    self._on_task_done(task_id, is_ok)
                elif msg_type == "TASK_VERIFIED_BAD":
                    line_no = self._task_line(msg[1])
                    if line_no:
                        self._batch_editor.tag_add("fail_batch_line", f"{line_no}.0", f"{line_no}.end")
                elif msg_type == "BATCH_FINISHED":
                    self._on_batch_finished()
                elif msg_type == "BATCH_LINE_DONE":
                    _, line_no, is_ok = msg
                    self._batch_editor.tag_remove("active_batch_line", f"{line_no}.0", f"{line_no}.end")
                    tag = "done_batch_line" if is_ok else "fail_batch_line"
                    self._batch_editor.tag_add(tag, f"{line_no}.0", f"{line_no}.end")
                elif msg_type == "RETRY_HIGHLIGHT":
                    _, line_no, cur_idx, total_cnt, url = msg
                    self._retry_list.configure(state="normal")
                    # Several lines can be active at once (one per site): the old one is
                    # cleared by RETRY_LINE_DONE
                    self._retry_list.tag_add("active_batch_line", f"{line_no}.0", f"{line_no}.end")
                    self._retry_list.see(f"{line_no}.0")
                    self._retry_list.configure(state="disabled")
                    self._status_var.set(f"[{cur_idx}/{total_cnt}] Retrying line {line_no}: {url}")
                elif msg_type == "RETRY_LINE_DONE":
                    _, line_no, is_ok = msg
                    self._retry_list.configure(state="normal")
                    self._retry_list.tag_remove("active_batch_line", f"{line_no}.0", f"{line_no}.end")
                    tag = "done_batch_line" if is_ok else "fail_batch_line"
                    self._retry_list.tag_add(tag, f"{line_no}.0", f"{line_no}.end")
                    self._retry_list.configure(state="disabled")
                elif msg_type == "DONE":
                    success = msg[1]
                    failed = msg[2] if len(msg) > 2 else []
                    self._on_download_done(success, failed)
                elif msg_type == "STATUS":
                    self._status_var.set(msg[1])
                elif msg_type == "BAN":
                    self._on_ban_changed(msg[1])
                elif msg_type == "NETWORK":
                    # Internet connection lost (False) / back (True): the downloads wait meanwhile
                    self._status_var.set("▶ Internet connection back: downloads resumed." if msg[1] else
                                         "📡 Internet connection lost: downloads wait until it is back "
                                         f"(checked every {throttle.NETWORK_CHECK_INTERVAL} s).")
                    self._status_lbl.configure(foreground=style.TEXT_SEC if msg[1] else style.WARNING)
                elif msg_type == "IMAGE_SAVED":
                    images_saved += 1  # the counter is redrawn once, below
                elif msg_type == "UPDATE":
                    self._on_update_result(msg[1], msg[2], msg[3])
                elif msg_type == "TRAY":
                    self._on_tray_action(msg[1])
                elif msg_type == "INSTANCE":
                    self._bring_to_front()
                    self._append_log(_ts(), "App", "The program is already open: this window was "
                                                   "brought to the front instead of opening a second one.")
        except queue.Empty:
            pass
        if images_saved:
            self._session_images += images_saved
            self._refresh_session_counter()
        # While a batch runs, hand newly added lines to it (about twice a second)
        if self._batch_accepting:
            now = time.monotonic()
            if now - getattr(self, "_last_live_scan", 0.0) >= 0.5:
                self._last_live_scan = now
                self._scan_batch_editor()
        self.after(10 if not self._q.empty() else 100, self._poll_queue)

    def _append_log(self, ts: str, event: str, details: str) -> None:
        """Write one line to the log box (and session.log), coloured by its severity keywords."""
        append_session_log(event, details)
        self._log_box.configure(state="normal")
        self._log_box.insert(END, f"[{ts}] ", "ts")
        self._log_box.insert(END, f"{event}: ", "event")
        # colour the detail line by severity keyword
        tag = "INFO"
        low = (event + " " + details).lower()
        if any(w in low for w in ("error", "fail", "exception", "critical")):
            tag = "ERROR"
        elif any(w in low for w in ("warn", "notice", "skip", "already present", "pause", "rate limit", "waiting",
                                    "limit", "cancel", "stop")):
            tag = "WARNING"
        elif any(w in low for w in ("success", "complete", "downloaded", "renamed", "created", "ok")):
            tag = "ok"
        # Links become clickable (tag "link", see _on_log_link)
        pos = 0
        for match in _URL_RE.finditer(details):
            self._log_box.insert(END, details[pos:match.start()], tag)
            self._log_box.insert(END, match.group(0), (tag, "link"))
            pos = match.end()
        self._log_box.insert(END, f"{details[pos:]}\n", tag)
        # A very long log makes every insert slower: keep the last LOG_BOX_MAX_LINES lines
        # (session.log keeps everything)
        lines = int(self._log_box.index("end-1c").split(".", maxsplit=1)[0])
        if lines > LOG_BOX_MAX_LINES + 500:
            self._log_box.delete("1.0", f"{lines - LOG_BOX_MAX_LINES}.0")
        self._log_box.see(END)
        self._log_box.configure(state="disabled")

    def _on_log_link(self, event) -> None:
        """Click on a link of the log: open it (Microsoft Store pages open the Store install window)."""
        index = self._log_box.index(f"@{event.x},{event.y}")
        span = self._log_box.tag_prevrange("link", f"{index}+1c")
        if span:
            gui_dialogs.open_link(self._log_box.get(*span))

    def _on_format_changed(self, _event=None) -> None:
        """Tell the user what the chosen format implies (lost animations, codecs needed to view it).

        The reminder always goes to the log (with the install link); the window can be snoozed
        for FORMAT_NOTICE_SNOOZE_DAYS days for each format.
        """
        label = self._format_var.get()
        name = image_formats.name_from_label(label)
        line = image_formats.log_line(name)
        if line:
            self._append_log(_ts(), "Image Format notice", line)
        text = image_formats.notice(name)
        if text and not image_formats.notice_hidden(self._settings, name):
            if gui_dialogs.show_format_notice(self, self._palette(), DIALOG_FONTS, f"Image Format: {label}", text,
                                              image_formats.windows_extension(name)):
                image_formats.hide_notice(self._settings, name)
        self._save_settings()

    def _on_speed_changed(self, _value=None) -> None:
        """Speed chosen in the menu: apply it at once (parallel downloads from the next album)."""
        level = int(self._speed_var.get())
        if level == throttle.get_speed():
            return
        throttle.set_speed(level)
        self._refresh_speed_label()
        self._save_settings()
        if self._running:
            self._append_log(
                _ts(), "Speed",
                f"Speed set to {throttle.speed_name(level)}: request pace changes now, "
                "parallel downloads from the next album.",
            )

    def _refresh_speed_label(self) -> None:
        """Show the speed name, in orange when it is risky for an IP ban."""
        level = throttle.get_speed()
        workers = throttle.SPEED_LEVELS[level][2]
        if not hasattr(self, "_speed_lbl"):
            return
        self._speed_lbl.configure(
            text=f"Speed: {level}x {throttle.speed_name(level)} ({workers} parallel)",
            fg=style.WARNING if level >= 5 else style.TEXT_SEC, bg=style.BG,
        )

    def _on_ban_changed(self, until: float) -> None:
        """A worker reported an IP ban (until > 0) or the ban was cleared (until == 0)."""
        self._ban_until = until
        if until > 0:
            if getattr(self, "_tray_hidden", False):  # window in the tray: tell the user anyway
                sites = throttle.banned_sites()
                if sites:
                    site, left = max(sites, key=lambda item: item[1])
                    self._tray_notify(f"{self._ban_label(site)}: {site} downloads paused for "
                                      f"{int(left) // 60}:{int(left) % 60:02d}, then they resume by themselves.")
            self._resume_btn.pack(side="right", padx=(0, PAD), before=self._status_lbl)
            self._status_lbl.configure(foreground=style.WARNING)
            if self._ban_tick_job is None:
                self._ban_tick()
        else:
            self._end_ban_display("▶ Downloads resumed.")

    def _ban_tick(self) -> None:
        """Update the ban countdown in the status bar once per second."""
        self._ban_tick_job = None
        remaining = int(throttle.ban_remaining())
        if throttle.is_paused() and remaining > 0:
            self._ban_tick_job = self.after(1000, self._ban_tick)
            return
        if remaining <= 0:
            self._end_ban_display("▶ Ban expired: downloads resumed.")
            return
        parts = []
        for site, left in throttle.banned_sites():
            left = int(left)
            parts.append(f"{self._ban_label(site)}: {site} paused, resuming in {left // 60}:{left % 60:02d}")
        self._status_var.set(
            f"⏸ {' · '.join(parts)} (changed IP with a VPN? press Resume now)"
        )
        self._ban_tick_job = self.after(1000, self._ban_tick)

    @staticmethod
    def _ban_label(site: str) -> str:
        """How the pause of a site is called in the status bar and in the notifications."""
        if site == throttle.SITE_EH:
            return "IP banned by E-Hentai"
        if site == throttle.SITE_HI:
            return "Soft ban by hitomi (too many requests)"
        return f"Blocked by {site} (too many requests)"

    def _end_ban_display(self, message: str) -> None:
        """Hide the ban countdown and the 'Resume now' button."""
        if self._ban_tick_job is not None:
            self.after_cancel(self._ban_tick_job)
            self._ban_tick_job = None
        self._ban_until = 0.0
        self._resume_btn.pack_forget()
        self._status_lbl.configure(foreground=style.TEXT_SEC)
        if self._running:
            self._status_var.set(message)

    def _toggle_pause(self) -> None:
        """Pause or resume the running download; on pause the batch list is saved to disk."""
        if not self._running:
            return
        if not throttle.is_paused():
            throttle.set_paused(True)
            self._save_urls_txt(quiet=True)
            append_session_banner("DOWNLOAD PAUSED BY THE USER")
            self._pause_btn.configure(text="▶  Resume")
            self._status_var.set(
                "⏸ Paused: list and partial album saved. Press Resume, or close the program "
                "and press Start Batch next time."
            )
            self._append_log(
                _ts(), "Pause",
                "Downloads paused (images already being received finish first). URLs.txt is "
                "saved and the albums in progress stay in temp/: you can close the program, "
                "the next Start Batch resumes from them skipping the pages already on disk.",
            )
        else:
            throttle.set_paused(False)
            append_session_banner("DOWNLOAD RESUMED BY THE USER")
            self._pause_btn.configure(text="⏸  Pause")
            self._status_var.set("▶ Downloads resumed.")
            self._append_log(_ts(), "Resume", "Downloads resumed.")

    def _request_stop(self) -> None:
        """'Stop': the galleries already downloading finish, then nothing new starts.

        The links not started yet stay in the batch list (and in Retry Failed for a retry),
        so the next Start Batch / Retry Failed goes on from there.
        """
        if not self._running or self._stop_requested or self._cancel_requested:
            return
        self._stop_requested = True
        with self._batch_lock:
            self._batch_accepting = False   # lines added from now on wait for the next batch
        self._stop_btn.configure(state="disabled")
        append_session_banner("STOP REQUESTED BY THE USER")
        if throttle.is_paused():  # a paused gallery could never finish: resume it
            throttle.set_paused(False)
            self._pause_btn.configure(text="⏸  Pause")
        if self._run_mode == "verify":
            what = "the link being checked finishes, then the check stops."
        elif self._run_mode == "single":
            what = "the gallery in progress finishes, then the download ends."
        else:
            what = ("the galleries in progress finish, then the download ends: the ones not started yet stay in "
                    + ("the retry queue." if self._run_mode == "retry" else "the list for the next Start Batch."))
        self._status_var.set("⏹ Stopping: " + what)
        self._append_log(_ts(), "Stop", "Stop requested: " + what)

    def _request_cancel(self) -> None:
        """'Cancel' (after a confirmation): stop every download now, delete temp/ and empty both lists."""
        if not self._running or self._cancel_requested or self._run_mode == "verify":
            return
        if not messagebox.askyesno(
            "Cancel all downloads",
            "Stop every download now?\n\n"
            "• the galleries in progress are interrupted and their partial files deleted\n"
            "• the temp folder is emptied, partial galleries of earlier sessions included\n"
            "• the batch list (URLs.txt) and the Retry Failed list are emptied\n\n"
            "Galleries already completed stay in the download folder. This cannot be undone.",
            icon="warning",
            default="no",
            parent=self,
        ):
            return
        if not self._running:  # the download ended while the question was open
            return
        self._cancel_requested = True
        throttle.request_cancel()   # waiting threads wake up and stop at once
        with self._batch_lock:
            self._batch_accepting = False
            for lane_queue in self._batch_queues.values():
                for task in lane_queue:
                    self._task_state[task["id"]] = "cancelled"
                lane_queue.clear()
        for btn in (self._pause_btn, self._stop_btn, self._cancel_btn):
            btn.configure(state="disabled")
        self._pause_btn.configure(text="⏸  Pause")
        append_session_banner("CANCEL REQUESTED BY THE USER")
        self._status_var.set("✖ Cancelling: waiting for the images being received to end…")
        self._append_log(_ts(), "Cancel",
                         "Cancel requested: the downloads stop as soon as the images being received end.")

    def _finish_cancel(self) -> None:
        """GUI thread, after a cancelled download ended: delete temp/ and empty both lists."""
        from src.cli.downloader import save_failed_urls  # pylint: disable=import-outside-toplevel
        from src.file_utils import clear_folder  # pylint: disable=import-outside-toplevel

        throttle.clear_cancel()
        self._pending_removals_cancel()
        self._active_tasks = {}
        self._failed_task_ids = []
        self._clear_batch_marks()
        self._editor_edit(lambda: self._batch_editor.delete("1.0", END))
        self._save_urls_txt(quiet=True)
        save_failed_urls([])
        self._load_retry_list()
        removed, errors = clear_folder(config.TEMP_FOLDER)
        self._bar1["value"] = 0
        self._bar1_pct.configure(text="0%")
        self._reset_lane_bars()
        append_session_banner("DOWNLOAD CANCELLED BY THE USER")
        details = (f"Downloads cancelled: temp emptied ({removed} item(s) deleted), the batch list and "
                   "the retry queue are empty now.")
        if errors:
            details += f" {len(errors)} item(s) could not be deleted (in use?): {', '.join(errors[:3])}"
        self._append_log(_ts(), "Cancelled", details)
        self._status_var.set("✖ Downloads cancelled: temp, batch list and Retry Failed emptied.")

    def _pending_removals_cancel(self) -> None:
        """Forget the timers that remove downloaded lines (the whole list is emptied anyway)."""
        for handle in list(getattr(self, "_pending_removals", {}).values()):
            try:
                self.after_cancel(handle)
            except Exception:  # pylint: disable=broad-except
                pass
        self._pending_removals = {}

    def _resume_after_ban(self) -> None:
        """'Resume now': stop waiting (useful after switching IP). If the ban is still on,
        the next request detects it again and the pause restarts."""
        throttle.clear_ban()

    @staticmethod
    def _load_settings() -> dict:
        """Read the GUI choices saved by the last run (empty dict if missing or unreadable)."""
        try:
            data = json.loads(Path(SETTINGS_FILE).read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_settings(self) -> None:
        """Save the current GUI choices so they are restored at the next start."""
        data = self._settings  # keeps the other keys too (theme, start-up notice, ...)
        if hasattr(self, "_format_var"):
            data["image_format"] = self._format_var.get()
        data.update({
            "auto_rename": bool(self._rename_var.get()),
            "cbz_archive": bool(self._cbz_var.get()),
            "speed": int(self._speed_var.get()),
            "theme": self._theme_choice.get(),
            "comic_info": bool(self._comic_info_var.get()),
            "watch_clipboard": bool(self._watch_clipboard_var.get()),
            "check_updates": bool(self._check_updates_var.get()),
            "tag_folders": bool(self._tag_folders_var.get()),
            "tag_folders_nested": tag_utils.nested_folders(),
            "minimize_to_tray": bool(self._minimize_to_tray_var.get()),
            "favorite_tags": tag_utils.get_favorites(),
        })
        path = Path(SETTINGS_FILE)
        tmp = path.with_name(f"{path.name}.part")
        try:
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError as err:
            logging.warning(f"Could not save {SETTINGS_FILE}: {err}")

    def _on_rename_changed(self) -> None:
        """Settings → Auto Rename toggled."""
        self._save_settings()
        state = "ON" if self._rename_var.get() else "OFF"
        self._append_log(_ts(), "Settings", f"Auto Rename {state}: images renamed 01…N when an album is complete."
                         if state == "ON" else "Auto Rename OFF: images keep their download names.")

    def _on_cbz_changed(self) -> None:
        """Settings → CBZ archive toggled."""
        self._save_settings()
        self._append_log(_ts(), "Settings", "CBZ archive ON: each completed album is saved as a .cbz file."
                         if self._cbz_var.get() else "CBZ archive OFF: albums are saved as folders of images.")

    def _on_comic_info_changed(self) -> None:
        """Settings → ComicInfo.xml in CBZ toggled."""
        set_comic_info(self._comic_info_var.get())
        self._save_settings()
        self._append_log(_ts(), "Settings", "ComicInfo.xml ON: new CBZ archives include title, tags and source link."
                         if self._comic_info_var.get() else "ComicInfo.xml OFF: new CBZ archives hold only the images.")

    # ------------------------------------------------------------------ download folder

    def _apply_download_folder(self, folder: str, initial: bool = False) -> bool:
        """Use folder for the finished albums ('' = the default "Downloads" of the program folder)."""
        if folder:
            path = Path(folder).expanduser()
            try:
                path.mkdir(parents=True, exist_ok=True)
            except OSError as err:
                message = f"The download folder {path} can't be used ({err}): the default one is used."
                if initial:
                    logging.warning(message)
                else:
                    messagebox.showerror("Download folder", message)
                folder = ""
            else:
                folder = str(path)
        config.DOWNLOAD_FOLDER = folder or self._default_download_folder()
        return bool(folder)

    @staticmethod
    def _default_download_folder() -> str:
        """The "Downloads" folder of the program (next to URLs.txt)."""
        return "Downloads"

    def _choose_download_folder(self) -> None:
        """Settings → Download folder…"""
        if self._guard_running():
            return
        from tkinter import filedialog  # pylint: disable=import-outside-toplevel
        current = Path(config.DOWNLOAD_FOLDER).resolve()
        chosen = filedialog.askdirectory(parent=self, title="Folder of the downloaded galleries",
                                         initialdir=str(current if current.exists() else Path.cwd()),
                                         mustexist=False)
        if not chosen:
            return
        if self._apply_download_folder(chosen):
            self._settings["download_folder"] = config.DOWNLOAD_FOLDER
            self._save_settings()
            self._set_menu_options_state("normal")
            self._append_log(_ts(), "Settings",
                             f"Download folder: {config.DOWNLOAD_FOLDER} (E-Hentai/, nhentai/ and hitomi/ are made inside it). "
                             "Albums in progress stay in temp/ until they are complete.")

    def _reset_download_folder(self) -> None:
        """Settings → Use the default download folder."""
        if self._guard_running():
            return
        self._settings.pop("download_folder", None)
        self._apply_download_folder("")
        self._save_settings()
        self._set_menu_options_state("normal")
        self._append_log(_ts(), "Settings", f"Download folder: {Path(config.DOWNLOAD_FOLDER).resolve()} (default).")

    # ------------------------------------------------------------------ favorite tags

    def _open_favorite_tags(self) -> None:
        """Settings → Favorite tags…"""
        if self._guard_running():
            return
        gui_dialogs.FavoriteTagsDialog(self, self._palette(), DIALOG_FONTS, tag_utils.get_favorites(),
                                       bool(self._tag_folders_var.get()), self._on_favorite_tags_saved,
                                       nested=tag_utils.nested_folders())

    def _on_favorite_tags_saved(self, favorites: list[dict], folders: bool, nested: bool = False) -> None:
        """The favorite tags window was saved."""
        tag_utils.set_favorites(favorites)
        changed_folders = folders != bool(self._tag_folders_var.get())
        changed_nested = nested != tag_utils.nested_folders()
        self._tag_folders_var.set(folders)
        tag_utils.set_folders_enabled(folders)
        tag_utils.set_nested_folders(nested)
        self._save_settings()
        self._append_log(_ts(), "Settings", f"Favorite tags: {tag_utils.favorites_summary(favorites)}.")
        if changed_nested and folders:
            self._append_log(_ts(), "Settings", tag_utils.nested_log_line(nested))
        if changed_folders:
            self._on_tag_folders_changed(save=False)
        self._redecorate_batch()

    def _on_tag_folders_changed(self, save: bool = True) -> None:
        """Settings → Sort downloads into folders by favorite tag."""
        tag_utils.set_folders_enabled(bool(self._tag_folders_var.get()))
        if save:
            self._save_settings()
        if self._tag_folders_var.get():
            text = ("Folders by favorite tag ON: a gallery with a favorite tag goes into "
                    "<site>/<label>/ (for example E-Hentai/Netorare/).")
            if tag_utils.nested_folders():
                text += " " + tag_utils.nested_log_line(True)
            if not tag_utils.get_favorites():
                text += " No favorite tag is set yet: add them in Settings → Favorite tags…"
        else:
            text = "Folders by favorite tag OFF: every gallery goes into E-Hentai/, nhentai/ or hitomi/."
        self._append_log(_ts(), "Settings", text)

    def _get_selected_format(self) -> str:
        """Internal format name of the chosen label (original / webp / jpg / jxl / png / avif)."""
        return image_formats.name_from_label(self._format_var.get())

    def _set_buttons_state(self, state: str, editor_editable: bool = False) -> None:
        """Enable or disable every control that must not change during a download.

        editor_editable keeps the batch list editable (batch download: new links can be added).
        """
        for btn in (
            self._single_btn, self._single_paste_btn, self._batch_btn, self._retry_btn,
            self._verify_btn, self._dedupe_btn, self._reload_btn, self._clear_btn,
        ):
            btn.configure(state=state)
        for btn in self._queue_buttons:  # ▲ ▼ ✖ work whenever the list can be edited
            btn.configure(state="normal" if editor_editable else state)
        # Verify / retry follow lines by number: the list must not change while they run
        self._batch_editor.configure(state="normal" if editor_editable else state)
        self._format_cb.configure(state="readonly" if state == "normal" else "disabled")
        # Auto Rename / CBZ are read when a download starts: lock them while one is running
        self._set_menu_options_state(state)

    def _clear_log(self) -> None:
        """Empty the log box (session.log is not touched)."""
        self._log_box.configure(state="normal")
        self._log_box.delete("1.0", END)
        self._log_box.configure(state="disabled")

    def _open_downloads_folder(self) -> None:
        """Open the Downloads folder in the system file manager."""
        folder = Path(config.DOWNLOAD_FOLDER)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            open_with_system(folder.resolve())
        except Exception as err:
            messagebox.showerror("Error", f"Could not open the Downloads folder:\n{err}")

    def _open_session_log(self) -> None:
        """Open the session.log file in the default system text viewer."""
        log_path = Path(SESSION_LOG).resolve()
        if not log_path.exists():
            log_path.touch()
        try:
            open_with_system(log_path)
        except Exception as err:
            messagebox.showerror("Error", f"Could not open the log file:\n{err}")

    def _guard_running(self) -> bool:
        """Return True (blocked) if a download is already in progress."""
        if self._running:
            messagebox.showwarning(
                "Busy",
                "A download is already in progress.\nWait for it to finish first.",
            )
            return True
        return False

    def _start_single(self) -> None:
        """Validate the URL and start a single-album download in a background thread."""
        if self._guard_running():
            return
        url = self._single_url.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Please enter a gallery URL.")
            return
        from src.general_utils import validate_gallery_url
        url_error = validate_gallery_url(url)
        if url_error:
            messagebox.showerror("Invalid link", url_error)
            return

        fmt = self._get_selected_format()
        self._begin_download()
        self._bar1_lbl.configure(text="Album Total:")
        self._status_var.set(f"Download [{fmt}]: {url}")
        threading.Thread(
            target=self._run_single, args=(url, fmt, self._rename_var.get(), self._cbz_var.get()), daemon=True,
        ).start()

    def _start_batch(self) -> None:
        """Save URLs.txt and start downloading every non-comment line in a background thread."""
        if self._guard_running():
            return
        self._save_urls_txt()
        self._clear_batch_marks()

        if not self._editor_entries():
            messagebox.showwarning(
                "No URLs",
                "URLs.txt is empty.\nAdd at least one URL before starting.",
            )
            return
        # 1) duplicates (with confirmation)  2) malformed links (offline check)
        if self._offer_duplicate_cleanup() == "cancel":
            return
        tasks = self._editor_entries()
        if not self._confirm_invalid_links(tasks, "Start the download"):
            return
        self._sort_batch_list()  # by site, then size: the site lanes go down the list in order

        fmt = self._get_selected_format()
        self._begin_download(editor_editable=True, mode="batch")
        self._bar1_lbl.configure(text="Batch Total:")
        self._clear_batch_marks()

        # Fresh live queue; the first scan claims every link currently in the list
        from src.gui.workers import BatchProgress
        self._batch_options = (fmt, self._rename_var.get(), self._cbz_var.get())
        self._batch_progress = BatchProgress(self._q, lambda: self._batch_total)
        self._active_tasks = {}
        with self._batch_lock:
            self._batch_queues = {lane: deque() for lane in throttle.SITES}
            self._lane_running = {lane: False for lane in throttle.SITES}
            self._batch_result = {"started": 0, "success": True, "failed": {}}
            self._verify_queue = queue.Queue()
            self._batch_total = 0
            self._batch_keys = {}
            self._task_state = {}
            self._verify_bad = set()
            self._failed_task_ids = []
            self._batch_accepting = True
        self._batch_stop.clear()
        # The scan queues every link and starts the lane (worker) of each site that has some
        self._scan_batch_editor(live=False)
        to_check = self._verify_queue.qsize()
        with self._batch_lock:
            nothing_to_do = not any(self._lane_running.values())
            if nothing_to_do:
                self._batch_accepting = False

        self._status_var.set(f"Batch download [{fmt}]: {self._batch_total} URL(s)")
        if to_check:
            self._q.put(("LOG", _ts(), "Verify",
                         f"{to_check} link(s) not verified yet: checking them in parallel with the download."))
            threading.Thread(target=self._run_batch_verify, daemon=True).start()
        if nothing_to_do:
            threading.Thread(target=self._finish_batch, daemon=True).start()

    def _start_verify(self) -> None:
        """'Verify Links' button: check every link online without downloading anything."""
        if self._guard_running():
            return
        self._save_urls_txt()
        self._clear_batch_marks()
        if not self._editor_entries():
            messagebox.showwarning("No URLs", "The list is empty.")
            return
        if self._offer_duplicate_cleanup() == "cancel":
            return
        entries = self._editor_entries()
        self._begin_download(mode="verify")
        self._bar1_lbl.configure(text="Verified:")
        self._status_var.set(f"Verifying {len(entries)} link(s)…")
        threading.Thread(target=self._run_verify, args=(entries,), daemon=True).start()

    def _start_retry(self) -> None:
        """Start re-downloading every album in the failed queue in a background thread."""
        if self._guard_running():
            return
        from src.cli.retry import collect_retry_urls
        urls = collect_retry_urls()
        if not urls:
            messagebox.showinfo(
                "Nothing to Retry",
                "No failed URLs found in the queue.",
            )
            return

        fmt = self._get_selected_format()
        self._begin_download(mode="retry")
        self._bar1_lbl.configure(text="Retry Total:")
        self._retry_list.configure(state="normal")
        self._retry_list.tag_remove("active_batch_line", "1.0", END)
        self._retry_list.tag_remove("done_batch_line", "1.0", END)
        self._retry_list.tag_remove("fail_batch_line", "1.0", END)
        self._retry_list.configure(state="disabled")
        self._status_var.set(f"Retrying [{fmt}] {len(urls)} failed URL(s)…")
        threading.Thread(
            target=self._run_retry, args=(fmt, self._rename_var.get(), self._cbz_var.get()), daemon=True,
        ).start()
