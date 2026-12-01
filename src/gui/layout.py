"""Window layout: ttk styles, menu bar, theme, tabs, progress and log areas."""

# pylint: disable=protected-access,too-many-lines
from __future__ import annotations

import sys
from tkinter import (
    BooleanVar,
    StringVar,
    Text,
)
import tkinter as tk
from tkinter import ttk

from src.config import (
    APP_VERSION,
    CBZ_COMIC_INFO,
    CREATE_CBZ,
    RENAME_SEQUENTIAL,
)
from src.downloader.cbz_archive import set_comic_info
from src import gui_dialogs, image_formats, paths, throttle, ui_theme
from src.config import ISSUES_URL, PROJECT_URL

from src.gui import style
from src.gui.queue_view import _Tooltip
from src.gui.tray import tray_supported
from src.gui.style import (
    DIALOG_FONTS, FONT_BTN, FONT_HEAD, FONT_MONO, FONT_MONO_BOLD, FONT_SMALL, FONT_TITLE,
    FONT_UI, PAD, TAB_WIDTH, WHEN_DONE_NOTHING, WHEN_DONE_OPTIONS, btn as _btn,
    card as _card,
)


class LayoutMixin:  # pylint: disable=too-few-public-methods,no-member
    """Window layout: ttk styles, menu bar, theme, tabs, progress and log areas. Mixed into EHentaiGUI."""

    def _setup_styles(self) -> None:
        """Configure the light ttk theme (colours, fonts, buttons, progress bars)."""
        s = ttk.Style(self)
        s.theme_use("clam")

        # General
        s.configure(".",             background=style.BG, foreground=style.TEXT,
                     font=FONT_UI,  borderwidth=0, relief="flat",
                     bordercolor=style.BORDER, lightcolor=style.BORDER, darkcolor=style.BORDER,
                     troughcolor=style.BORDER, fieldbackground=style.PANEL, insertcolor=style.TEXT,
                     selectbackground=style.ACCENT, selectforeground=style.ON_ACCENT)
        s.configure("TFrame",        background=style.BG)
        s.configure("Card.TFrame",   background=style.PANEL, relief="flat")

        # Notebook / tabs
        s.configure("TNotebook", background=style.BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        # Every tab has the same size, selected or not (clam enlarges the selected one by default):
        # fixed width in characters, centred text, no "expand"; the selected tab is shown by colour.
        s.configure("TNotebook.Tab",
                    background=style.BORDER, foreground=style.TEXT_SEC,
                    padding=(14, 7), font=FONT_UI, width=TAB_WIDTH, anchor="center",
                    bordercolor=style.BORDER, lightcolor=style.BORDER, darkcolor=style.BORDER)
        s.map("TNotebook.Tab",
              expand=[("selected", (0, 0, 0, 0))],
              padding=[("selected", (14, 7))],
              background=[("selected", style.ACCENT), ("active", style.TAB_HOVER)],
              foreground=[("selected", style.ON_ACCENT), ("active", style.ACCENT)],
              lightcolor=[("selected", style.ACCENT)],
              bordercolor=[("selected", style.ACCENT)])
        # Same layout without the dotted focus ring
        s.layout("TNotebook.Tab", [
            ("Notebook.tab", {"sticky": "nswe", "children": [
                ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                    ("Notebook.label", {"side": "top", "sticky": ""}),
                ]}),
            ]}),
        ])

        # Buttons
        s.configure("Accent.TButton",
                    background=style.ACCENT, foreground=style.ON_ACCENT,
                    font=FONT_BTN, padding=(16, 8),
                    relief="flat", borderwidth=0)
        s.map("Accent.TButton",
              background=[("active", style.ACCENT2), ("disabled", style.BORDER)],
              foreground=[("disabled", style.MUTED)])

        s.configure("Ghost.TButton",
                    background=style.PANEL, foreground=style.ACCENT,
                    font=FONT_UI, padding=(10, 6),
                    relief="flat", borderwidth=1)
        s.map("Ghost.TButton",
              background=[("active", style.TAB_HOVER), ("disabled", style.PANEL)],
              foreground=[("disabled", style.MUTED)])

        # Pause / Stop / Cancel next to the progress bars: smaller, they share the bars' height
        s.configure("Control.TButton",
                    background=style.PANEL, foreground=style.ACCENT,
                    font=FONT_SMALL, padding=(8, 1),
                    relief="flat", borderwidth=1)
        s.map("Control.TButton",
              background=[("active", style.TAB_HOVER), ("disabled", style.BG)],
              foreground=[("disabled", style.MUTED)])

        s.configure("Danger.TButton",
                    background=style.ERROR, foreground=style.ON_ACCENT,
                    font=FONT_BTN, padding=(16, 8),
                    relief="flat", borderwidth=0)
        s.map("Danger.TButton",
              background=[("active", style.DANGER_ACTIVE), ("disabled", style.BORDER)])

        # Labels
        s.configure("Title.TLabel",
                    background=style.BG, foreground=style.TEXT,   font=FONT_TITLE)
        s.configure("Head.TLabel",
                    background=style.PANEL, foreground=style.TEXT, font=FONT_HEAD)
        s.configure("Sub.TLabel",
                    background=style.PANEL, foreground=style.TEXT_SEC, font=FONT_SMALL)
        s.configure("Status.TLabel",
                    background=style.BG, foreground=style.TEXT_SEC, font=FONT_SMALL)

        # Entry
        s.configure("TEntry",
                    fieldbackground=style.PANEL, foreground=style.TEXT,
                    insertcolor=style.TEXT, borderwidth=1,
                    relief="solid", padding=(8, 6))

        # Progressbar — copy the qualified horizontal layout before creating a variant
        s.configure("TProgressbar",
                    troughcolor=style.BORDER, background=style.ACCENT,
                    thickness=10, borderwidth=0)
        s.layout("Horizontal.Total.TProgressbar",
                 s.layout("Horizontal.TProgressbar"))
        s.configure("Total.TProgressbar",
                    troughcolor=style.BORDER, background=style.TOTAL_BAR,
                    thickness=10, borderwidth=0)
        s.layout("Horizontal.Task.TProgressbar",
                 s.layout("Horizontal.TProgressbar"))
        s.configure("Task.TProgressbar",
                    troughcolor=style.BORDER, background=style.TASK_BAR,
                    thickness=10, borderwidth=0)
        s.layout("Horizontal.NH.TProgressbar",
                 s.layout("Horizontal.TProgressbar"))
        s.configure("NH.TProgressbar",
                    troughcolor=style.BORDER, background=style.NH_BAR,
                    thickness=10, borderwidth=0)
        s.layout("Horizontal.HI.TProgressbar",
                 s.layout("Horizontal.TProgressbar"))
        s.configure("HI.TProgressbar",
                    troughcolor=style.BORDER, background=style.HI_BAR,
                    thickness=10, borderwidth=0)

        # Separator
        s.configure("TSeparator", background=style.BORDER)

        # Scrollbar
        s.configure("TScrollbar",
                    background=style.BORDER, troughcolor=style.BG, bordercolor=style.BG,
                    lightcolor=style.BORDER, darkcolor=style.BORDER,
                    arrowcolor=style.TEXT_SEC, borderwidth=0)
        s.map("TScrollbar",
              background=[("active", style.MUTED), ("disabled", style.BG)],
              arrowcolor=[("disabled", style.MUTED)])
        for orient in ("Vertical", "Horizontal"):
            s.configure(f"{orient}.TScrollbar", background=style.BORDER, troughcolor=style.BG, bordercolor=style.BG,
                        lightcolor=style.BORDER, darkcolor=style.BORDER, arrowcolor=style.TEXT_SEC, gripcount=0)
            s.map(f"{orient}.TScrollbar", background=[("active", style.MUTED), ("disabled", style.BG)])

        # Combobox (also the read-only look, used by every combobox of the window)
        s.configure("TCombobox",
                    fieldbackground=style.PANEL, background=style.PANEL, foreground=style.TEXT,
                    arrowcolor=style.TEXT, bordercolor=style.BORDER, lightcolor=style.PANEL, darkcolor=style.PANEL,
                    selectbackground=style.PANEL, selectforeground=style.TEXT)
        s.map("TCombobox",
              fieldbackground=[("readonly", style.PANEL), ("disabled", style.BG)],
              foreground=[("readonly", style.TEXT), ("disabled", style.MUTED)],
              background=[("active", style.TAB_HOVER), ("readonly", style.PANEL)],
              selectbackground=[("readonly", style.PANEL)],
              selectforeground=[("readonly", style.TEXT)],
              arrowcolor=[("disabled", style.MUTED)])

        # Check buttons in dialogs
        s.configure("TCheckbutton", background=style.PANEL, foreground=style.TEXT_SEC)

        # Entry: same border as the editors
        s.map("TEntry", bordercolor=[("focus", style.ACCENT)], lightcolor=[("focus", style.ACCENT)])

    def _menu(self, parent) -> tk.Menu:
        """A drop-down menu with the theme colours (Linux / macOS draw them with Tk)."""
        return tk.Menu(
            parent, tearoff=0, bg=style.PANEL, fg=style.TEXT, activebackground=style.ACCENT, activeforeground=style.ON_ACCENT,
            selectcolor=style.ACCENT, disabledforeground=style.MUTED, relief="flat", bd=1,
        )

    def _build_menu(self) -> None:
        """File / Settings / Help menus."""
        self._menubar_frame = None
        if sys.platform != "darwin":
            # Windows draws its own menu bar (always light): use one made of themed buttons
            self._menubar_frame = tk.Frame(self, bg=style.PANEL)
            self._menubar_frame.pack(side="top", fill="x")
            tk.Frame(self, bg=style.BORDER, height=1).pack(side="top", fill="x")
        else:
            self._menubar = self._menu(self)   # macOS: native menu bar at the top of the screen

        file_menu = self._file_menu = self._top_menu("File")
        file_menu.add_command(label="Open Downloads folder", command=self._open_downloads_folder)
        file_menu.add_command(label="Open log file", command=self._open_session_log)
        file_menu.add_separator()
        file_menu.add_command(label="Account & cookies…", command=self._open_account_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_window_close)

        settings = self._settings_menu = self._top_menu("Settings")
        settings.add_checkbutton(label="Auto Rename (01…N when complete)", variable=self._rename_var_init(),
                                 command=self._on_rename_changed)
        settings.add_checkbutton(label="CBZ archive", variable=self._cbz_var_init(),
                                 command=self._on_cbz_changed)
        settings.add_checkbutton(label="ComicInfo.xml in CBZ", variable=self._comic_info_var_init(),
                                 command=self._on_comic_info_changed)
        settings.add_separator()
        # Entries locked while a download runs (read when an album is completed)
        self._locked_menu_entries = [0, 1, 2]
        settings.add_command(label="Download folder…", command=self._choose_download_folder)
        self._locked_menu_entries.append(settings.index("end"))
        settings.add_command(label="Use the default download folder", command=self._reset_download_folder)
        self._locked_menu_entries.append(settings.index("end"))
        settings.add_separator()
        settings.add_command(label="Favorite tags…", command=self._open_favorite_tags)
        self._locked_menu_entries.append(settings.index("end"))
        self._tag_folders_var = BooleanVar(value=bool(self._settings.get("tag_folders", False)))
        settings.add_checkbutton(label="Sort downloads into folders by favorite tag",
                                 variable=self._tag_folders_var, command=self._on_tag_folders_changed)
        self._locked_menu_entries.append(settings.index("end"))
        settings.add_separator()
        self._watch_clipboard_var = BooleanVar(value=bool(self._settings.get("watch_clipboard", False)))
        settings.add_checkbutton(label="Watch clipboard for links", variable=self._watch_clipboard_var,
                                 command=self._on_watch_clipboard_changed)
        self._minimize_to_tray_var = BooleanVar(value=bool(self._settings.get("minimize_to_tray", True)))
        settings.add_checkbutton(label="Minimize to system tray", variable=self._minimize_to_tray_var,
                                 command=self._on_minimize_to_tray_changed)
        if not tray_supported():
            settings.entryconfigure(settings.index("end"), state="disabled")
        settings.add_separator()

        self._speed_var = tk.IntVar(value=throttle.get_speed())
        speed_menu = self._speed_menu = self._menu(settings)
        for level in range(throttle.MIN_SPEED, throttle.MAX_SPEED + 1):
            name, pause, workers = throttle.SPEED_LEVELS[level]
            speed_menu.add_radiobutton(
                label=f"{level}x  {name}  ({workers} parallel, {pause:g} s between pages)",
                variable=self._speed_var, value=level, command=self._on_speed_changed,
            )
        settings.add_cascade(label="Speed", menu=speed_menu)

        self._when_done_var = StringVar(value=WHEN_DONE_NOTHING)
        done_menu = self._menu(settings)
        for choice in WHEN_DONE_OPTIONS:
            done_menu.add_radiobutton(label=choice, variable=self._when_done_var, value=choice,
                                      command=self._on_when_done_changed)
        settings.add_cascade(label="When done", menu=done_menu)
        settings.add_separator()

        theme_menu = self._menu(settings)
        for choice in ui_theme.THEME_CHOICES:
            theme_menu.add_radiobutton(label=ui_theme.THEME_LABELS[choice], variable=self._theme_choice,
                                       value=choice, command=self._on_theme_changed)
        settings.add_cascade(label="Theme", menu=theme_menu)

        help_menu = self._top_menu("Help")
        help_menu.add_command(label="GitHub page", command=lambda: gui_dialogs.open_url(PROJECT_URL))
        help_menu.add_command(label="Report a problem…", command=lambda: gui_dialogs.open_url(ISSUES_URL))
        help_menu.add_separator()
        help_menu.add_command(label="Check for updates now", command=lambda: self.check_for_updates(manual=True))
        self._check_updates_var = BooleanVar(value=bool(self._settings.get("check_updates", True)))
        help_menu.add_checkbutton(label="Check for updates at start-up", variable=self._check_updates_var,
                                  command=self._save_settings)
        help_menu.add_separator()
        help_menu.add_command(label="Disclaimer", command=lambda: gui_dialogs.show_disclaimer(
            self, self._palette(), DIALOG_FONTS, self._settings, self._save_settings, startup=False))
        help_menu.add_command(label="License", command=lambda: gui_dialogs.show_license(
            self, self._palette(), DIALOG_FONTS))
        help_menu.add_command(label="About", command=lambda: gui_dialogs.show_about(
            self, self._palette(), DIALOG_FONTS))
        if self._menubar_frame is None:
            self.configure(menu=self._menubar)

    def _top_menu(self, label: str) -> tk.Menu:
        """One menu of the menu bar (themed button + drop-down, or native on macOS)."""
        if self._menubar_frame is None:
            menu = self._menu(self._menubar)
            self._menubar.add_cascade(label=label, menu=menu)
            return menu
        button = tk.Menubutton(
            self._menubar_frame, text=label, bg=style.PANEL, fg=style.TEXT, font=FONT_SMALL,
            activebackground=style.TAB_HOVER, activeforeground=style.ACCENT, relief="flat", bd=0,
            padx=10, pady=4, cursor="hand2", underline=0,
        )
        menu = self._menu(button)
        button.configure(menu=menu)
        button.pack(side="left")
        # Alt+F / Alt+S / Alt+H open the menus, like a native menu bar
        self.bind_all(f"<Alt-{label[0].lower()}>", lambda _e, b=button, m=menu: m.post(
            b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
        return menu

    def _rename_var_init(self) -> BooleanVar:
        """Create the Auto Rename variable from the saved settings (menu is built first)."""
        self._rename_var = BooleanVar(value=bool(self._settings.get("auto_rename", RENAME_SEQUENTIAL)))
        return self._rename_var

    def _cbz_var_init(self) -> BooleanVar:
        """Create the CBZ archive variable from the saved settings."""
        self._cbz_var = BooleanVar(value=bool(self._settings.get("cbz_archive", CREATE_CBZ)))
        return self._cbz_var

    def _comic_info_var_init(self) -> BooleanVar:
        """Create the 'ComicInfo.xml in CBZ' variable from the saved settings (off by default)."""
        self._comic_info_var = BooleanVar(value=bool(self._settings.get("comic_info", CBZ_COMIC_INFO)))
        set_comic_info(self._comic_info_var.get())
        return self._comic_info_var

    def _set_menu_options_state(self, state: str) -> None:
        """Lock Auto Rename / CBZ / ComicInfo / folders / tags while a download runs (read during it)."""
        for index in getattr(self, "_locked_menu_entries", (0, 1, 2)):
            self._settings_menu.entryconfigure(index, state=state)
        if state == "normal":
            self._settings_menu.entryconfigure(
                "Use the default download folder",
                state="normal" if self._settings.get("download_folder") else "disabled")

    def _palette(self) -> dict:
        """Colours of the theme in use."""
        return ui_theme.PALETTES[self._theme_active]

    def _apply_theme(self, theme: str, initial: bool = False) -> None:
        """Switch every colour of the window (and open dialogs) to the given palette."""
        if theme == self._theme_active and not initial:
            return
        old = self._theme_active
        style.set_palette(theme)   # colours used by widgets created from now on
        self._theme_active = theme
        self._setup_styles()                          # ttk styles
        self.option_add("*TCombobox*Listbox.background", style.PANEL)
        self.option_add("*TCombobox*Listbox.foreground", style.TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", style.ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", style.ON_ACCENT)
        if old != theme:
            ui_theme.recolor_tree(self, ui_theme.color_map(old, theme))
            for combo in (self._format_cb, self._when_done_cb):
                try:  # drop-down list already created: recolour it too
                    popdown = self.tk.eval(f"ttk::combobox::PopdownWindow {combo}")
                    self.tk.eval(f"{popdown}.f.l configure -background {style.PANEL} -foreground {style.TEXT} "
                                 f"-selectbackground {style.ACCENT} -selectforeground {style.ON_ACCENT}")
                except tk.TclError:
                    pass
        self._refresh_speed_label()
        if old != theme and hasattr(self, "_retry_list"):
            self._decorate_all(self._batch_editor)  # favorite-tag pills in the new colours
            self._decorate_all(self._retry_list)
        ui_theme.set_windows_title_bar(self, theme == ui_theme.THEME_DARK)

    def _on_theme_changed(self) -> None:
        """Theme chosen in the menu."""
        self._apply_theme(ui_theme.resolve(self._theme_choice.get()))
        self._save_settings()

    def _follow_system_theme(self) -> None:
        """'Automatic': check the system theme every minute."""
        if self._closed:
            return
        if self._theme_choice.get() == ui_theme.THEME_AUTO:
            self._apply_theme(ui_theme.resolve(ui_theme.THEME_AUTO))
        self.after(60_000, self._follow_system_theme)

    def _build_ui(self) -> None:
        # ── Header bar ──────────────────────────────────────────────────────
        """Build the header bar, status bar, log, progress bars and the tab notebook."""
        hdr = tk.Frame(self, bg=style.PANEL, height=64)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)

        # Small logo next to the title
        try:
            self._header_logo = tk.PhotoImage(file=str(paths.resource("assets/icon_small.png")))
        except (tk.TclError, OSError):
            self._header_logo = None
        tk.Label(hdr, text="  EHentai Downloader", image=self._header_logo, compound="left",
                 bg=style.PANEL, fg=style.TEXT, font=FONT_TITLE).pack(
                     side="left", padx=(PAD*2, 0), pady=8)
        # Version next to the title (also in the title bar and Help → About)
        tk.Label(hdr, text=f"v{APP_VERSION}", bg=style.PANEL, fg=style.TEXT_SEC,
                 font=FONT_SMALL).pack(side="left", padx=(6, 0), pady=(14, 8))

        hdr_right = tk.Frame(hdr, bg=style.PANEL)
        hdr_right.pack(side="right", padx=PAD*2)

        # Global Image Format Selector
        tk.Label(hdr_right, text="Image Format:", bg=style.PANEL, fg=style.TEXT_SEC,
                 font=FONT_SMALL).pack(side="left", padx=(0, 6))

        # Default at the first start: WebP (small files, keeps animations); old saved labels are converted
        self._format_options = list(image_formats.LABELS)
        saved_format = self._settings.get("image_format")
        initial_format = image_formats.normalize_label(saved_format) if saved_format else image_formats.DEFAULT_LABEL
        self._format_var = StringVar(value=initial_format)

        self._format_cb = ttk.Combobox(
            hdr_right,
            textvariable=self._format_var,
            values=self._format_options,
            state="readonly",
            width=18,
            font=FONT_SMALL,
        )
        self._format_cb.pack(side="left", padx=(0, PAD*2))
        self._format_cb.bind("<<ComboboxSelected>>", self._on_format_changed)

        # Auto Rename / CBZ archive / Speed / When done / Theme live in the "Settings" menu

        ttk.Separator(self, orient="horizontal").pack(side="top", fill="x")

        # ── Status bar (pinned to bottom) ───────────────────────────────────
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        sb = tk.Frame(self, bg=style.BG)
        sb.pack(side="bottom", fill="x")
        # What to do when all downloads are finished (far right, like HandBrake)
        done_box = tk.Frame(sb, bg=style.BG)
        done_box.pack(side="right", padx=(0, PAD))
        tk.Label(done_box, text="When done:", bg=style.BG, fg=style.TEXT_SEC, font=FONT_SMALL).pack(side="left")
        self._when_done_cb = ttk.Combobox(
            done_box, textvariable=self._when_done_var, values=WHEN_DONE_OPTIONS,
            state="readonly", width=14, font=FONT_SMALL,
        )
        self._when_done_cb.pack(side="left", padx=(6, 0))
        self._when_done_cb.bind("<<ComboboxSelected>>", self._on_when_done_changed)
        self._when_done_dialog = None

        # Current speed (changed from Settings → Speed): fewer requests = less risk of a ban
        self._speed_lbl = tk.Label(sb, bg=style.BG, fg=style.TEXT, font=FONT_SMALL, anchor="w", cursor="hand2")
        self._speed_lbl.pack(side="right", padx=PAD)
        self._speed_lbl.bind("<Button-1>", lambda e: self._speed_menu.tk_popup(e.x_root, e.y_root))
        self._speed_box = self._speed_lbl

        # Download speed right now (empty when idle)
        self._speed_now_var = StringVar(value="")
        tk.Label(sb, textvariable=self._speed_now_var, bg=style.BG, fg=style.ACCENT,
                 font=FONT_SMALL, anchor="e").pack(side="right", padx=(PAD, 0))

        # Images downloaded since the program was opened (resets at every start)
        self._session_var = StringVar()
        tk.Label(sb, textvariable=self._session_var, bg=style.BG, fg=style.TEXT_SEC,
                 font=FONT_SMALL, anchor="e").pack(side="right", padx=PAD)
        self._refresh_session_counter()

        # Shown only during an IP ban: skip the wait after switching IP (e.g. with a VPN)
        self._resume_btn = tk.Button(
            sb, text="▶  Resume now",
            bg=style.WARNING, fg=style.ON_ACCENT, activebackground=style.ERROR, activeforeground=style.ON_ACCENT,
            font=FONT_SMALL, relief="flat", cursor="hand2", padx=8, pady=0,
            command=self._resume_after_ban,
        )

        # Status text last: the speed controls keep their space, a long message is cut
        self._status_var = StringVar(value="Ready.")
        self._status_lbl = ttk.Label(sb, textvariable=self._status_var, style="Status.TLabel")
        self._status_lbl.pack(side="left", padx=PAD, pady=4)

        # ── Log area (pinned above status bar, expand=True) ─────────────────
        self._build_log_area()

        # ── Progress area (pinned above log area) ───────────────────────────
        self._build_progress_area()

        # ── Tab notebook (top area) ──────────────────────────────────────────
        self._nb = ttk.Notebook(self)
        self._nb.pack(side="top", fill="both", expand=True, padx=PAD, pady=(PAD, 4))

        self._tab_single = ttk.Frame(self._nb, style="TFrame")
        self._tab_batch  = ttk.Frame(self._nb, style="TFrame")
        self._tab_retry  = ttk.Frame(self._nb, style="TFrame")
        self._tab_stats  = ttk.Frame(self._nb, style="TFrame")

        self._nb.add(self._tab_single, text="🔗  Single Download")
        self._nb.add(self._tab_batch,  text="📋  Batch Download")
        self._nb.add(self._tab_retry,  text="🔄  Retry Failed")
        self._nb.add(self._tab_stats,  text="📊  Statistics")

        # "Open Downloads" sits on the tab-bar row, right-aligned: always visible, whatever tab is open
        self._open_downloads_btn = tk.Button(
            self, text="📁  Open Downloads",
            bg=style.ACCENT, fg=style.ON_ACCENT, activebackground=style.ACCENT2, activeforeground=style.ON_ACCENT,
            font=FONT_SMALL, relief="flat", cursor="hand2", padx=10, pady=2,
            command=self._open_downloads_folder,
        )
        self._open_downloads_btn.place(in_=self._nb, relx=1.0, x=-2, y=1, anchor="ne")
        self._open_downloads_btn.lift()

        self._build_single_tab()
        self._build_batch_tab()
        self._build_retry_tab()
        self._build_stats_tab()
        self._nb.bind("<<NotebookTabChanged>>", lambda _e: self._refresh_stats()
                      if self._nb.select() == str(self._tab_stats) else None)

    def _build_single_tab(self) -> None:
        """Build the 'Single Download' tab: one URL field plus Paste / Start buttons."""
        tab = self._tab_single
        tab.columnconfigure(0, weight=1)

        card = _card(tab)
        card.grid(row=0, column=0, padx=PAD, pady=PAD, sticky="nsew")
        tab.rowconfigure(0, weight=1)
        card.columnconfigure(1, weight=1)

        ttk.Label(card, text="Single Album Download",
                  style="Head.TLabel").grid(
                      row=0, column=0, columnspan=3,
                      padx=PAD, pady=(PAD, 4), sticky="w")
        ttk.Label(card, text="Paste an E-Hentai / ExHentai / nhentai / hitomi gallery URL and click Start.",
                  style="Sub.TLabel").grid(
                      row=1, column=0, columnspan=3,
                      padx=PAD, pady=(0, PAD), sticky="w")

        ttk.Label(card, text="Gallery URL", background=style.PANEL,
                  font=FONT_SMALL, foreground=style.TEXT_SEC).grid(
                      row=2, column=0, padx=(PAD, 4), pady=4, sticky="w")

        self._single_url = StringVar()
        entry = ttk.Entry(card, textvariable=self._single_url, font=FONT_UI)
        entry.grid(row=2, column=1, padx=4, pady=4, sticky="ew")
        entry.bind("<Return>", lambda _: self._start_single())

        tk.Button(card, text="✕", bg=style.PANEL, fg=style.MUTED, font=FONT_SMALL,
                  relief="flat", cursor="hand2",
                  command=lambda: self._single_url.set("")).grid(
                      row=2, column=2, padx=(0, 4))

        btn_row = tk.Frame(card, bg=style.PANEL)
        btn_row.grid(row=3, column=0, columnspan=3,
                     padx=PAD, pady=(8, PAD), sticky="e")

        self._single_paste_btn = _btn(btn_row, "📋  Paste", self._paste_single_url,
                                      style="Ghost.TButton")
        self._single_paste_btn.pack(side="left", padx=(0, 8))

        self._single_btn = _btn(btn_row, "▶  Start Download", self._start_single)
        self._single_btn.pack(side="left")

    def _build_batch_tab(self) -> None:
        """Build the 'Batch Download' tab: an editor bound to URLs.txt."""
        tab = self._tab_batch
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        card = _card(tab)
        card.grid(row=0, column=0, rowspan=2, padx=PAD, pady=PAD, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)

        ttk.Label(card, text="Batch Download (URLs.txt)",
                  style="Head.TLabel").grid(
                      row=0, column=0, columnspan=2,
                      padx=PAD, pady=(PAD, 4), sticky="w")
        ttk.Label(card,
                  text="Paste or drag any text with links: each gallery link goes in the list of its site "
                       "(saved automatically).\nThe three sites download at the same time; ▲ ▼ ✖ move or remove "
                       "the line with the cursor, if it has not started yet.",
                  justify="left",
                  style="Sub.TLabel").grid(
                      row=1, column=0, columnspan=2,
                      padx=PAD, pady=(0, 6), sticky="w")

        # One list per site, one under the other: each is the queue of that site's lane
        self._build_site_panes(card)
        self._load_urls_txt()
        self._batch_editor.tag_configure(
            "queued_batch_line",
            background=style.LINE_QUEUED_BG,
        )
        self._batch_editor.tag_configure(
            "active_batch_line",
            background=style.LINE_ACTIVE_BG,
            foreground=style.LINE_ACTIVE_FG,
        )
        self._batch_editor.tag_configure(
            "done_batch_line",
            background=style.LINE_DONE_BG,
            foreground=style.LINE_DONE_FG,
        )
        self._batch_editor.tag_configure(
            "fail_batch_line",
            background=style.LINE_FAIL_BG,
            foreground=style.LINE_FAIL_FG,
        )
        # Later states must win over "queued" when both are on a line
        for tag in ("active_batch_line", "done_batch_line", "fail_batch_line"):
            self._batch_editor.tag_raise(tag, "queued_batch_line")
        for tag in ("deco_ok", "deco_ko", "deco_badge"):  # they stand out on every line colour
            self._batch_editor.tag_raise(tag)

        # Estimate of the images still to download (exact once the links are verified)
        self._estimate_var = StringVar(value="")
        ttk.Label(card, textvariable=self._estimate_var,
                  style="Sub.TLabel").grid(
                      row=3, column=0, columnspan=2,
                      padx=PAD, pady=(2, 0), sticky="w")

        # Buttons row
        btn_row = tk.Frame(card, bg=style.PANEL)
        btn_row.grid(row=4, column=0, columnspan=2,
                     padx=PAD, pady=(6, PAD), sticky="ew")

        self._reload_btn = _btn(btn_row, "🔄  Reload", self._load_urls_txt,
                                style="Ghost.TButton")
        self._reload_btn.pack(side="left", padx=(0, 6))
        _btn(btn_row, "💾  Save", self._save_urls_txt,
             style="Ghost.TButton").pack(side="left", padx=(0, 6))
        self._clear_btn = _btn(btn_row, "🗑  Clear All", self._clear_urls_txt,
                               style="Ghost.TButton")
        self._clear_btn.pack(side="left", padx=(0, 6))
        self._dedupe_btn = _btn(btn_row, "🧹  Duplicates", self._remove_duplicates,
                                style="Ghost.TButton")
        self._dedupe_btn.pack(side="left", padx=(0, 6))
        self._verify_btn = _btn(btn_row, "🔍  Verify Links", self._start_verify,
                                style="Ghost.TButton")
        self._verify_btn.pack(side="left")

        self._batch_btn = _btn(btn_row, "▶  Start Batch", self._start_batch)
        self._batch_btn.pack(side="right", before=self._reload_btn)  # main actions keep their space
        # Six buttons on one row: size them on their text so all fit in the default window
        for child in btn_row.winfo_children():
            if isinstance(child, ttk.Button) and child is not self._batch_btn:
                child.configure(width=0)

    SITE_PANES = (
        (throttle.SITE_EH, "E-Hentai / ExHentai", "EHENTAI"),
        (throttle.SITE_NH, "nhentai", "NHENTAI"),
        (throttle.SITE_HI, "hitomi", "HITOMI"),
    )

    def _build_site_panes(self, card) -> None:
        """The batch list: one pane per site (header with logo, counts and ▲ ▼ ✖, then its lines).

        The panes are the queues of the three lanes, one under the other with the same height;
        together they are self._batch_editor (see src.gui.split_editor), saved as one URLs.txt.
        """
        from src.gui.split_editor import SplitEditor  # pylint: disable=import-outside-toplevel
        holder = tk.Frame(card, bg=style.PANEL)
        holder.grid(row=2, column=0, columnspan=2, padx=PAD, pady=4, sticky="nsew")
        holder.columnconfigure(0, weight=1)
        self._site_panes: dict[str, tk.Text] = {}
        self._pane_count_vars: dict[str, StringVar] = {}
        self._queue_buttons = []
        self._pane_logos = []
        self._pane_rows: dict[str, tuple] = {}
        for row, (lane, title, site) in enumerate(self.SITE_PANES):
            holder.rowconfigure(row, weight=1, uniform="site_panes")
            frame = tk.Frame(holder, bg=style.BORDER, bd=1)
            frame.grid(row=row, column=0, sticky="nsew", pady=(0 if row == 0 else 6, 0))
            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(1, weight=1)
            head = tk.Frame(frame, bg=style.BG)
            head.grid(row=0, column=0, columnspan=2, sticky="ew")
            logo = self._header_logo_image(site)
            self._pane_logos.append(logo)
            tk.Label(head, text=f"  {title}", image=logo, compound="left", bg=style.BG, fg=style.TEXT,
                     font=FONT_BTN).pack(side="left", padx=(6, 0), pady=1)
            count_var = StringVar(value="")
            tk.Label(head, textvariable=count_var, bg=style.BG, fg=style.TEXT_SEC,
                     font=FONT_SMALL).pack(side="left", padx=(10, 0))
            self._pane_count_vars[lane] = count_var
            editor = Text(
                frame,
                font=FONT_MONO, bg=style.PANEL, fg=style.TEXT,
                insertbackground=style.TEXT, selectbackground=style.SELECT_BG,
                relief="flat", bd=0, height=2,
                wrap="none", undo=True,
            )
            editor.grid(row=1, column=0, sticky="nsew")
            vsb = ttk.Scrollbar(frame, orient="vertical", command=editor.yview)
            vsb.grid(row=1, column=1, sticky="ns")
            editor.configure(yscrollcommand=vsb.set)
            self._site_panes[lane] = editor
            self._pane_rows[lane] = (holder, row)
            self._build_queue_buttons(head, lane)
        self._batch_editor = SplitEditor(self._site_panes)
        # Ctrl+V keeps only the gallery links of the copied text (a page, a message...)
        self._batch_editor.bind("<<Paste>>", self._on_batch_paste)
        self._batch_editor.bind("<FocusOut>", lambda _e: self.after_idle(self._route_misplaced_lines), add="+")
        self._batch_editor.bind("<Alt-Up>", lambda _e: self._move_batch_line(-1))
        self._batch_editor.bind("<Alt-Down>", lambda _e: self._move_batch_line(1))
        self._batch_editor.bind("<Control-Delete>", lambda _e: self._remove_batch_line())
        self._setup_line_tags(self._batch_editor)

    def _header_logo_image(self, site: str):
        """Site logo for a pane header (a bit larger than in the lines); None if missing."""
        from src.gui.queue_view import logo_path  # pylint: disable=import-outside-toplevel
        path = logo_path(site)
        if path is None:
            return None
        try:
            from PIL import Image, ImageTk  # pylint: disable=import-outside-toplevel
            with Image.open(path) as src:
                image = src.convert("RGBA").resize((64, 16), Image.LANCZOS)
            return ImageTk.PhotoImage(image, master=self)
        except Exception:  # pylint: disable=broad-except
            return None

    def _build_retry_tab(self) -> None:
        """Build the 'Retry Failed' tab: read-only list from failed_downloads.txt."""
        tab = self._tab_retry
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        card = _card(tab)
        card.grid(row=0, column=0, rowspan=2, padx=PAD, pady=PAD, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)

        ttk.Label(card, text="Retry Failed Downloads",
                  style="Head.TLabel").grid(
                      row=0, column=0, columnspan=2,
                      padx=PAD, pady=(PAD, 4), sticky="w")
        ttk.Label(card,
                  text="URLs loaded from failed_downloads.txt.",
                  style="Sub.TLabel").grid(
                      row=1, column=0, columnspan=2,
                      padx=PAD, pady=(0, 6), sticky="w")

        # Read-only list
        list_frame = tk.Frame(card, bg=style.BORDER, bd=1)
        list_frame.grid(row=2, column=0, columnspan=2,
                        padx=PAD, pady=4, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)

        self._retry_list = Text(
            list_frame,
            font=FONT_MONO, bg=style.RETRY_BG, fg=style.TEXT,
            relief="flat", bd=0, height=6,
            state="disabled", wrap="none",
        )
        self._retry_list.grid(row=0, column=0, sticky="nsew")
        vsb2 = ttk.Scrollbar(list_frame, orient="vertical",
                              command=self._retry_list.yview)
        vsb2.grid(row=0, column=1, sticky="ns")
        self._retry_list.configure(yscrollcommand=vsb2.set)
        self._setup_line_tags(self._retry_list)

        self._retry_list.tag_configure(
            "active_batch_line",
            background=style.LINE_ACTIVE_BG,
            foreground=style.LINE_ACTIVE_FG,
        )
        self._retry_list.tag_configure(
            "done_batch_line",
            background=style.LINE_DONE_BG,
            foreground=style.LINE_DONE_FG,
        )
        self._retry_list.tag_configure(
            "fail_batch_line",
            background=style.LINE_FAIL_BG,
            foreground=style.LINE_FAIL_FG,
        )
        for tag in ("deco_ok", "deco_ko", "deco_badge"):
            self._retry_list.tag_raise(tag)

        # Counter label
        self._retry_count_var = StringVar(value="")
        ttk.Label(card, textvariable=self._retry_count_var,
                  style="Sub.TLabel").grid(
                      row=3, column=0,
                      padx=PAD, pady=4, sticky="w")

        # Buttons row
        btn_row = tk.Frame(card, bg=style.PANEL)
        btn_row.grid(row=4, column=0, columnspan=2,
                     padx=PAD, pady=(6, PAD), sticky="ew")

        _btn(btn_row, "🔄  Refresh List", self._load_retry_list,
             style="Ghost.TButton").pack(side="left", padx=(0, 6))
        _btn(btn_row, "🗑  Clear Queue", self._clear_retry_queue,
             style="Ghost.TButton").pack(side="left")

        self._retry_btn = _btn(btn_row, "🔄  Retry Failed", self._start_retry)
        self._retry_btn.pack(side="right")

        self._load_retry_list()

    # Label of each site bar (the lanes of the parallel download) and its ttk style
    LANE_BARS = (
        (throttle.SITE_EH, "E-Hentai/ExHentai:", "Task.TProgressbar"),
        (throttle.SITE_NH, "nhentai:", "NH.TProgressbar"),
        (throttle.SITE_HI, "hitomi:", "HI.TProgressbar"),
    )
    LANE_IDLE = "Idle"

    def _build_progress_area(self) -> None:
        """Build the progress bars: the total, then one bar per site (E-Hentai / ExHentai, nhentai and hitomi).

        Single download: the site bar shows the page being downloaded.
        Batch / retry: each site bar shows the album of that site in progress, because the
        sites download at the same time.
        """
        prog_frame = tk.Frame(self, bg=style.BG)
        prog_frame.pack(side="bottom", fill="x", padx=PAD, pady=(4, 6))

        # Controls of the running download (single, batch or retry), at the right of the bars
        controls = tk.Frame(prog_frame, bg=style.BG)
        controls.pack(side="right", fill="y", padx=(10, 0))
        bars = tk.Frame(prog_frame, bg=style.BG)
        bars.pack(side="left", fill="x", expand=True)
        # Pause / Resume: freezes every request; the list and the partial album stay saved,
        # so the program can also be closed and the batch restarted later
        self._pause_btn = ttk.Button(controls, text="⏸  Pause", command=self._toggle_pause,
                                     style="Control.TButton", cursor="hand2")
        # Stop: the galleries in progress finish, then nothing new starts (the rest stays in
        # the list). Cancel: everything stops now, temp/ and both lists are emptied.
        self._stop_btn = ttk.Button(controls, text="⏹  Stop", command=self._request_stop,
                                    style="Control.TButton", cursor="hand2")
        self._cancel_btn = ttk.Button(controls, text="✖  Cancel", command=self._request_cancel,
                                      style="Control.TButton", cursor="hand2")
        for btn, tip in (
            (self._pause_btn, "Pause / resume every download (the list and the partial galleries stay saved)"),
            (self._stop_btn, "Finish the galleries already downloading, then stop (the rest stays in the list)"),
            (self._cancel_btn, "Stop everything now: deletes temp/ and empties the batch list and Retry Failed"),
        ):
            btn.pack(side="top", fill="x", pady=(0, 2))
            btn.configure(state="disabled")
            _Tooltip(btn, tip)

        def bar_row(label: str, bar_style: str, pady: tuple[int, int]) -> tuple:
            """One row: label, bar, value text."""
            row = tk.Frame(bars, bg=style.BG)
            row.pack(fill="x", pady=pady)
            row.columnconfigure(1, weight=1)
            lbl = tk.Label(
                row, text=label, bg=style.BG, fg=style.TEXT,
                font=FONT_SMALL, width=19, anchor="w",
            )
            lbl.grid(row=0, column=0, sticky="w", padx=(0, 6))
            progress = ttk.Progressbar(row, orient="horizontal", style=bar_style, length=100)
            progress.grid(row=0, column=1, sticky="ew", padx=(0, 10))
            pct = tk.Label(
                row, text="0%", bg=style.BG, fg=style.TEXT_SEC,
                font=FONT_SMALL, width=20, anchor="e",
            )
            pct.grid(row=0, column=2, sticky="e")
            return lbl, progress, pct

        # Total (Album Total / Batch Total / Retry Total / Verified)
        self._bar1_lbl, self._bar1, self._bar1_pct = bar_row("Album Total:", "Total.TProgressbar", (0, 3))

        # One bar per site
        self._lane_bars: dict[str, tuple] = {}
        for idx, (lane, label, bar_style) in enumerate(self.LANE_BARS):
            last = idx == len(self.LANE_BARS) - 1
            self._lane_bars[lane] = bar_row(label, bar_style, (0, 0 if last else 3))
        self._reset_lane_bars()

    def _set_lane_bar(self, lane: str, frac: float | None, text: str | None) -> None:
        """Update the bar of one site (None leaves that part as it is)."""
        widgets = self._lane_bars.get(lane)
        if widgets is None:
            return
        _lbl, progress, pct = widgets
        if frac is not None:
            progress["value"] = max(0.0, min(1.0, frac)) * 100
        if text is not None:
            pct.configure(text=text)

    def _reset_lane_bars(self) -> None:
        """Empty every site bar and mark it idle."""
        for lane in self._lane_bars:
            self._set_lane_bar(lane, 0.0, self.LANE_IDLE)

    def _build_log_area(self) -> None:
        """Build the coloured log box with 'Open Log File' and 'Clear' buttons."""
        log_container = tk.Frame(self, bg=style.BG)
        log_container.pack(side="bottom", fill="x", padx=PAD, pady=(0, 6))

        lbl_row = tk.Frame(log_container, bg=style.BG)
        lbl_row.pack(side="top", fill="x")
        tk.Label(lbl_row, text="Log", bg=style.BG, fg=style.TEXT_SEC,
                 font=FONT_SMALL).pack(side="left")
        tk.Button(lbl_row, text="Clear", bg=style.BG, fg=style.MUTED, font=FONT_SMALL,
                  relief="flat", cursor="hand2",
                  command=self._clear_log).pack(side="right")
        tk.Button(lbl_row, text="📄 Open Log File", bg=style.BG, fg=style.ACCENT, font=FONT_SMALL,
                  relief="flat", cursor="hand2",
                  command=self._open_session_log).pack(side="right", padx=(0, 8))

        log_frame = tk.Frame(log_container, bg=style.BORDER, bd=1, height=115)
        log_frame.pack(side="top", fill="x", pady=(2, 0))
        log_frame.pack_propagate(False)
        self._log_frame = log_frame

        self._log_box = Text(
            log_frame,
            font=FONT_MONO, bg=style.PANEL, fg=style.TEXT,
            relief="flat", bd=0,
            state="disabled", wrap="word",
        )
        self._log_box.pack(side="left", fill="both", expand=True)

        vsb = ttk.Scrollbar(log_frame, orient="vertical",
                             command=self._log_box.yview)
        vsb.pack(side="right", fill="y")
        self._log_box.configure(yscrollcommand=vsb.set)

        # Colour tags
        self._log_box.tag_configure("INFO",           foreground=style.TEXT_SEC)
        self._log_box.tag_configure("WARNING",        foreground=style.WARNING)
        self._log_box.tag_configure("ERROR",          foreground=style.ERROR)
        self._log_box.tag_configure("CRITICAL",       foreground=style.ERROR)
        self._log_box.tag_configure("DEBUG",          foreground=style.MUTED)
        self._log_box.tag_configure("ts",             foreground=style.MUTED)
        self._log_box.tag_configure("event",          foreground=style.ACCENT)
        self._log_box.tag_configure("ok",             foreground=style.SUCCESS)
        self._log_box.tag_configure("success_banner", foreground=style.OK_BANNER,  font=FONT_MONO_BOLD)
        self._log_box.tag_configure("warn_banner",    foreground=style.WARN_BANNER,  font=FONT_MONO_BOLD)
        self._log_box.tag_configure("warn_url",       foreground=style.WARN_BANNER,  font=FONT_MONO_BOLD)
        self._log_box.tag_configure("warn_item",      foreground=style.WARNING)
        # Clickable links (configured last, so their colour wins over the line colour)
        self._log_box.tag_configure("link", foreground=style.ACCENT, underline=True)
        self._log_box.tag_bind("link", "<Button-1>", self._on_log_link)
        self._log_box.tag_bind("link", "<Enter>", lambda _e: self._log_box.configure(cursor="hand2"))
        self._log_box.tag_bind("link", "<Leave>", lambda _e: self._log_box.configure(cursor=""))

    def _on_window_resize(self, event=None) -> None:
        """Dynamically scale log area between ~115px and 350px max when window is resized."""
        if event and event.widget == self:
            h = event.height
            new_log_h = min(350, max(115, 115 + int((h - self._initial_h) * 0.45)))
            if hasattr(self, "_log_frame"):
                self._log_frame.configure(height=new_log_h)
