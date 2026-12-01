<p align="center"><img src="assets/logo.png" alt="EHentai Downloader logo" width="220"></p>

# E-Hentai Downloader

> A Python tool to download E-Hentai, ExHentai, nhentai and hitomi galleries, with a simple desktop GUI, a command-line interface and a [Docker version with a web interface](docker/README.md).

<p align="center">
  <img src="assets/screenshots/batch.png" alt="Batch Download tab: the queue in columns, with site logo, favorite tag, pages and title" width="49%">
  <img src="assets/screenshots/statistics.png" alt="Statistics tab: totals and session per site, speeds and most downloaded tags" width="49%">
</p>
<p align="center">
  <img src="assets/screenshots/single.png" alt="Single Download tab" width="49%">
  <img src="assets/screenshots/favorite_tags.png" alt="Settings → Favorite tags window" width="49%">
</p>

> This project is a fork of [Lysagxra/EHentaiDownloader](https://github.com/Lysagxra/EHentaiDownloader), extended with a GUI, image format conversion, sequential renaming, smarter retries and more. It is distributed under the same license (GPL-3.0).

---

## What's new in 2.2.3

- 🗂️ **Batch Download split by site**: three lists one under the other — *E-Hentai / ExHentai*, *nhentai* and *hitomi* — each with its logo and counters (downloading, waiting, done, failed), so you can follow the three sites downloading at the same time. Pasted or dropped links go in the list of their site by themselves; ▲ ▼ ✖ work inside each list.
- 🏳️ **Language flag** next to the site logo in every list (England for English, Japan, China, Korea…), read from the gallery tags.
- 📶 **Steadier downloads**: a short network hiccup no longer fails a hitomi gallery at once (the program waits and asks again), systems without IPv6 connect over IPv4 only, clearer network errors in the log, and no more empty folders left in `temp/`.

Desktop and Docker / web alike.

## What's new in 2.2.2

- 🐳 **Docker / web: steady memory**: the image sets `MALLOC_ARENA_MAX=2`, so the container no longer grows until its memory limit during long batches (it was killed and restarted, and the batch looked stopped).
- ↻ **Docker / web: interrupted batch resumed by itself**: if the container restarts while a batch is downloading (crash, host reboot, image update), the batch starts again by itself after 15 s, skipping the pages already on disk. A paused, stopped or cancelled batch is left as it is.
- 🔌 Each gallery closes its connections as soon as it is over (desktop and Docker / web).

All changes, also of earlier versions: [CHANGELOG.md](CHANGELOG.md).

---

## Features

- 🌐 **Four sites**: E-Hentai, ExHentai, **nhentai.net** (`https://nhentai.net/g/<number>/`) and **hitomi.la** (`https://hitomi.la/galleries/<number>.html`, or the `/doujinshi/…-<number>.html`, `/manga/…`, `/reader/…` links of the same gallery). Paste the link as usual: the site is recognised automatically and the album is saved the same way (same formats, renaming, CBZ).
- 🎨 **Light, dark or automatic theme** (follows the Windows / macOS / Linux setting), from **Settings → Theme**.
- 🧭 **Menu bar**: *File* (folders, log, account cookies), *Settings* (Auto Rename, CBZ, download folder, favorite tags, Speed, When done, Theme), *Help* (GitHub, report a problem, disclaimer, license, about).
- 🐳 **Docker version** with a web interface for a home server ([docker/README.md](docker/README.md)).
- 🖥️ **Desktop GUI** (Tkinter): single, batch and retry modes, live progress bars and a coloured log. Start it by double-clicking `EHentaiDownloader.pyw`.
- 🔽 **Background downloads in the system tray** (Windows, Linux): minimize the window and it goes to the tray icon (next to the clock), with *Show*, *Pause / Resume*, *Stop*, *Cancel*, *Open Downloads* and *Quit*; the tooltip shows what is downloading and a notification says when the downloads are finished (**Settings → Minimize to system tray**, ON by default). On macOS the window is minimized to the Dock as usual (downloads go on there too).
- 📥 **Quick link input**: paste text with links (Ctrl+V in the batch list), drag links or text files anywhere onto the window (also during a download), or let the clipboard watcher collect every gallery link you copy.
- 🗂️ **One folder per site**: `Downloads/E-Hentai/<title>`, `Downloads/nhentai/<title>` and `Downloads/hitomi/<title>` (or `.cbz`). Albums and archives made by older versions directly in `Downloads/` are still recognised. The `Downloads` folder itself can be anywhere (**Settings → Download folder…**).
- 🏷️ **Favorite tags**: the tags of each gallery are read from the site and collected in a list where you tick your favorites (**Settings → Favorite tags…**); they stand out in the lists and, if you want, decide the sub-folder: `Downloads/E-Hentai/Netorare/<title>`. Similar tags can be **merged** into one favorite (*gender bender + gender morph + gender change*), the favorite with the lowest number wins, and folders can be **nested by priority** (`E-Hentai/Gender Bender/Netorare/<title>`).
- 📊 **Statistics**: galleries, images, size, time and speed (average, peak, now) since the first start and for this session, per site, and the most downloaded tags.
- 🖼️ **Image format conversion**
  - **Native (Original)**: each image is saved exactly as the server sends it, without any change.
  - **WEBP** (default), **JPEG**, **JPEG XL**, **PNG**, **AVIF**: every image is converted to that format. WEBP and AVIF keep animations; with the others animated images keep only their first frame (you are warned when you choose them).
  - All the formats offered are **open standards and royalty-free**.
  - Uses **Pillow** (with `pillow-jxl-plugin` for JPEG XL), or **ImageMagick** when installed. Details: [Image formats](#image-formats).
- 🔢 **Sequential renaming**: when an album is fully downloaded, images are renamed `01…N`. The number of digits depends on the image count: up to 99 → 2 digits (`01`), up to 999 → 3 (`001`), up to 9999 → 4 (`0001`)… Toggle it in **Settings → Auto Rename**.
- 📚 **CBZ archives** (optional): each completed album is saved as a single `Downloads/<site>/<gallery title>.cbz` (no album folder), pages named `01…N` (zero-padded so every reader shows them in order) plus, if you want, a `ComicInfo.xml` (**Settings → ComicInfo.xml in CBZ**, OFF by default); the images and their temp folder are deleted only after the archive is verified (if it cannot be made, the album is saved as a normal folder). Toggle it in **Settings → CBZ archive**. Albums already archived are skipped on later runs.
- ✅ **Completeness check**: an album counts as complete only if every page is really on disk; otherwise it goes to the retry queue.
- 🛟 **Resilient downloads**
  - Network errors, timeouts and HTTP 429/5xx are retried with increasing waits.
  - If an image server is broken, another one is requested through the gallery's "reload" link.
  - The 509 "image quota exceeded" placeholder is detected: it is never saved as a page, and the album is queued for retry.
- ⚡ **Parallel downloads** with an adjustable **speed** (**Settings → Speed**, 1x Very slow … 5x Very fast): it sets the pause between page requests, shared by all threads of the same site, and how many images download at once. One page request per image (the "reload" link is used only when an image server fails).
- ⏸ **IP-ban pause**: when E-Hentai answers *"This IP address has been temporarily banned … The ban expires in X minutes and Y seconds"*, the ban time is read from the page and every download pauses for that long plus 30–45 s, then resumes the same album (it never skips to the next one). When nhentai or hitomi answers *Too Many Requests* (HTTP 429) the same pause is used, only for that site, for the time asked by the site plus a random 10–15 s. The status bar shows a warning with a countdown; after switching IP (e.g. with a VPN) press **Resume now**.
- 📡 **Internet connection lost**: when a request fails and no site at all can be reached, every download waits (checked every 10 s) instead of failing, and goes on by itself when the connection is back. The gallery that was downloading is then gone through once more (pages already on disk are skipped) so no image is lost; a gallery whose page could not be read during the outage is tried again.
- ♻️ **Resume**: images already on disk (also from earlier runs or renamed files) are skipped. Every image is first written to a `.part` temp file and renamed only when complete, so an interrupted run can never leave a truncated image that looks finished (leftover `.part` files are deleted on the next run).
- 📋 **Batch mode** from `URLs.txt` and 🔄 **retry queue** in `failed_downloads.txt`.
- 🔍 **Link check before downloading**: malformed links (e.g. a token missing a character) are reported before starting; *Verify Links* also checks every gallery online and shows its title, size and the site it will be downloaded from (e-hentai.org, exhentai.org, nhentai.net or hitomi.la).
- 🧹 **Duplicate cleanup**: links pointing to the same gallery are detected (by gallery id, even with a different domain or a broken token) and removed after confirmation, keeping the valid link.
- 🏷️ **Clear lists**: after verification each line shows `✅/❌ [site logo][language flag] | FAVORITE TAG | title` (the link stays hidden), and every error and failure summary names the gallery, not just its link. Lines not started yet can be moved or removed while the batch runs.
- 🗂️ **One list per site**: the Batch Download tab shows the *E-Hentai / ExHentai*, *nhentai* and *hitomi* queues one under the other, each with its own counters, so you can follow the three sites downloading at the same time. Links go in the list of their site by themselves.
- 🗂️ **Log rotation**: `session.log` rotates automatically (`session.log.1` … `session.log.3`).

---

## Download (no Python needed)

Ready-to-use versions are attached to every [release](https://github.com/LainX84/EHentaiDownloader/releases/latest):

| System | File | How to start |
| :--- | :--- | :--- |
| **Windows** 10/11 (64-bit) | `EHentaiDownloader-<version>-windows-x64.zip` | Unzip anywhere and double-click `EHentaiDownloader.exe`. Windows SmartScreen may warn about an unknown publisher (the app is not signed): *More info → Run anyway*. |
| **macOS** Apple Silicon (M1…) | `EHentaiDownloader-<version>-macos-arm64.zip` | Unzip and move `EHentaiDownloader.app` to *Applications*. The app is not signed by Apple: the first time, right-click it → *Open* → *Open* (or *System Settings → Privacy & Security → Open Anyway*). |
| **macOS** Intel | `EHentaiDownloader-<version>-macos-x64.zip` | As above. |
| **Linux** x64 | `EHentaiDownloader-<version>-linux-x64.tar.gz` | `tar xzf EHentaiDownloader-*-linux-x64.tar.gz`, then run `EHentaiDownloader/EHentaiDownloader`. |

Where the app keeps its files (`Downloads/`, `temp/`, `URLs.txt`, `cookies.json`, `settings.json`, `stats.json`, `session.log`):

- **Windows / Linux**: in the folder of the executable ("portable": move the folder and everything moves with it). If that folder can't be written (e.g. *Program Files*), `EHentaiDownloader` in your home folder is used.
- **macOS**: `~/EHentaiDownloader` (in your home folder).

*Help → About* shows the folder in use. ImageMagick is optional for the packaged app too (Pillow is included).

---

## Requirements (to run from the source code)

- **Python 3.10+** (with Tkinter, included in the official Windows/macOS installers; on Linux install it with the system package, e.g. `sudo apt install python3-tk` on Debian/Ubuntu, `sudo dnf install python3-tkinter` on Fedora)
- Python packages: `beautifulsoup4`, `requests`, `rich`, `Pillow` (11.3 or later, for AVIF), `pillow-jxl-plugin` (JPEG XL), `tkinterdnd2` for drag and drop and `pystray` for the system tray icon (both optional: without them everything else works; on Linux the tray needs a desktop with a system tray / AppIndicator area, e.g. GNOME with the *AppIndicator* extension, KDE, Xfce, Cinnamon)
- *(Optional)* [ImageMagick](https://imagemagick.org/script/download.php) in the system `PATH` for faster conversions

---

## Installation (from the source code)

```bash
git clone https://github.com/LainX84/EHentaiDownloader.git
cd EHentaiDownloader
pip install -r requirements.txt
```

---

## ExHentai cookies (optional)

E-Hentai galleries work without logging in. ExHentai galleries and some restricted galleries need your account cookies.

**Easiest way, from the GUI: File → Account & cookies…**

1. Press the button of the site: the login page opens in your usual browser (any browser: Chrome, Chromium, Edge, Firefox, also Flatpak / Snap installs). Log in.
2. Open the developer tools (F12, or Cmd+Option+I on macOS) → *Application* / *Storage* → *Cookies* → the site, select the cookie rows and copy them (or export a `cookies.txt` with a browser extension).
3. Press **Paste** (or **Import cookies.txt…**): the program reads only `ipb_member_id`, `ipb_pass_hash` and `igneous`, ignores everything else, and **Save** writes `cookies.json` for you.

The same window has an optional field for an **nhentai API key** (not needed; with it the API limit goes from 20 to 45 requests per minute).

By hand: copy `cookies.example.json` to `cookies.json` and fill in your values:

```json
{
  "ipb_member_id": "your_member_id",
  "ipb_pass_hash": "your_pass_hash",
  "igneous": "your_igneous_value"
}
```

A Netscape-format `cookies.txt` (exported by browser extensions) also works.

## nhentai (nothing to set up)

nhentai galleries work without an account and without cookies. The program reads the whole gallery with **one request** to the site's public API v2 (`/api/v2/galleries/<id>`; the gallery page is used if the API does not answer), gets the list of image servers from `/api/v2/cdn` once per run, and then downloads the images, switching to another server if one does not answer.

The API allows **20 requests per minute per IP** without an account: API requests are spaced by at least 3.2 s (`NHENTAI_API_INTERVAL`), they follow the **Speed** and the **Pause** button, and HTTP 429 (*Too Many Requests*) pauses every nhentai download for the time asked plus 10–15 s (E-Hentai downloads go on), with a warning and a countdown. Downloading a gallery takes 1–2 API requests, so even *Verify Links* on long lists stays within the limit.

Only if nhentai ever showed the program a Cloudflare check (*"Just a moment…"*) the log would say so: in that case you can add your browser's `cf_clearance` cookie and User-Agent to an optional `"nhentai"` section of `cookies.json` (see `cookies.example.json`). The User-Agent must be the one of the browser the cookie comes from. nhentai cookies are only sent to nhentai.net, and E-Hentai cookies are never sent to nhentai.

## hitomi (nothing to set up)

hitomi.la galleries work without an account and without cookies. Any link of a gallery is accepted (`/galleries/<number>.html`, `/reader/<number>.html`, `/doujinshi/<title>-<number>.html`, `/manga/…`, `/cg/…`, `/gamecg/…`, `/imageset/…`); search, tag and artist pages are not galleries. Video galleries (*anime*) are reported as such, since they have no images.

The program reads the whole gallery with **one request** (the site's data file `galleries/<number>.js`: title, tags and the list of images), then reads the site's small `gg.js` script, which says on which image server each image is. `gg.js` changes now and then: it is read again every 30 minutes, and at once if an image server refuses an image. If hitomi moves its data servers to another domain, the program finds the new one from a hitomi page by itself (the domain is `HITOMI_CDN_DOMAIN` in `src/config.py`).

**Titles.** hitomi keeps the authors apart from the title, so the program puts them in front of it, as in the E-Hentai and nhentai titles: `[Artist] Title`, or `[Group (Artist)] Title` (more than 3 names become `Various`; names are written with capitals, as the site shows them). For example the folder / CBZ of a gallery by Hiiragi Popura is `[Hiiragi Popura] 彼女と入れ替わった僕は寝取られる.cbz`.

**Formats.** hitomi no longer gives the original files: every image is offered as **WebP**, and usually also as **AVIF** (sometimes **JPEG XL**). The program asks the site for the format chosen in *Image Format* when it has it, so nothing is converted; otherwise it downloads the WebP and converts it. *Native (Original)* saves the WebP as it is. Animated images are WebP only.

hitomi has its own pace and its own pause, like the other sites: its downloads go side by side with E-Hentai and nhentai ones.

**Cautious by default.** hitomi publishes no limits, but it answers *503 Service Unavailable* (or *429 Too Many Requests*) to clients that download too fast. So the program:

- downloads fewer hitomi images at a time than the other sites, with a pause of 1.1–2.5 s after each image:

  | Speed | 1 Very slow | 2 Slow | 3 Normal | 4 Fast | 5 Very fast |
  | :--- | :---: | :---: | :---: | :---: | :---: |
  | hitomi images in parallel | 1 | 2 | 2 | 3 | 4 |

- on a 503 / 429 (**soft ban**) **pauses every hitomi download** for the time asked by the site (or 30–60 s for a 503, 60 s for a 429) **plus a random 45–60 s**, to be safe. The log says so (*⚠ hitomi soft ban…*, with the seconds), the status bar shows *Soft ban by hitomi* with a countdown, and with the window in the tray a notification appears. Then the program **asks for the same image again**: it is not counted as failed, and no other format is tried meanwhile. E-Hentai and nhentai downloads go on;
- after **2 soft bans in the same gallery**, downloads the rest of it **one image at a time**;
- if the site keeps answering 503 for the same image (5 soft bans), leaves that page to *Retry Failed* and goes on.

> ⚠️ **Never share or commit `cookies.json` / `cookies.txt`**: they give full access to your account. Both are already listed in `.gitignore`.

---

## Usage

The program is meant to be used through the **GUI**: every feature is there (menus, account cookies, themes, pause, speed, progress). The command line is kept only as an optional, legacy mode for whoever prefers it.

### 1. GUI (recommended)

Double-click **`EHentaiDownloader.pyw`** (Windows opens it without a console window), or run:

```bash
python EHentaiDownloader.pyw
```

| Area | What it does |
| :--- | :--- |
| **Image Format** | Output format for all downloads (see the table below). |
| **File** menu | *Open Downloads folder*, *Open log file*, *Account & cookies…* (fills `cookies.json`, see above), *Exit*. |
| **Settings → Auto Rename** | ON/OFF: rename images `01…N` when an album is complete. |
| **Settings → CBZ archive** | ON/OFF: save each completed album as `Downloads/<site>/<gallery title>.cbz` instead of a folder of images. |
| **Settings → ComicInfo.xml in CBZ** | ON/OFF (default OFF): also put a `ComicInfo.xml` (title, page count, source link) inside each new CBZ, for readers that use it. |
| **Settings → Download folder…** | Where the finished albums go (default: `Downloads` next to `URLs.txt`); `E-Hentai/`, `nhentai/` and `hitomi/` are made inside it. *Use the default download folder* goes back to `Downloads`. Albums still downloading stay in `temp/`. |
| **Settings → Favorite tags…** | List of the tags met in your galleries, with a selector (☐ / ★) next to each one: tick the ones to highlight. The list **fills up as you verify or download galleries** (their tags are saved in `tags.json`, with how many galleries had them); before the first downloads it offers only a few common tags ("suggested"), and you can add any tag by hand (also `artist:name`). Each favorite has a label (shown in capitals, at most 20 characters, also the folder name), **its own colour** (*Colour…*) and a priority (▲ ▼): when a gallery has more than one favorite, the **lowest number** wins (★ 1 beats ★ 2) for the label and the folder. **Merge**: select a tag, choose a favorite in *Merge into* and press *Merge* — the tags then count as that favorite (one label, colour and folder; e.g. *gender bender + gender morph + gender change*, *netorare + netorase + netori*); *Split* separates them. In *Add a tag* you can also type `netorare, netorase, netori = NTR`. The tags of every gallery are remembered, so the lists follow a new priority also after a restart. A favorite matches the tag on every site; `female:big breasts` matches that namespace only. |
| **Settings → Sort downloads into folders by favorite tag** | ON/OFF (default OFF): a gallery with a favorite tag goes into `Downloads/<site>/<label>/<title>`, the others stay in `Downloads/<site>/`. With **Nest the folders by priority** (in the *Favorite tags* window, default OFF) every favorite of the gallery is a folder level in priority order, ★ 1 outermost: a gallery with *netorare* and *gender morph* goes into `Downloads/E-Hentai/Gender Bender/Netorare/<title>` (at most 5 levels). |
| **Settings → Watch clipboard for links** | ON/OFF (default OFF): every gallery link you copy (also several at once, inside any text) is added to the batch list, skipping galleries already listed. Links copied before you turn it on are ignored. |
| **Settings → Minimize to system tray** | ON/OFF (default ON; Windows and Linux): minimizing the window hides it in the system tray (next to the clock) and the downloads go on in the background. Click the tray icon (or *Show EHentai Downloader* in its menu) to bring the window back; the menu also has *Pause / Resume downloads*, *Stop after the current galleries*, *Cancel all downloads…*, *Open Downloads* and *Quit*. The tooltip shows what is downloading, and a notification says when the downloads are finished. Closing the window while a download runs asks: *Yes* keeps downloading in the tray, *No* stops and closes (see *Closing the program* below). Greyed out on macOS (the window goes to the Dock as usual) or when `pystray` / a system tray is missing. |
| **Settings → Speed** | 1x Very slow … 5x Very fast (default 3x Normal), also shown bottom right (click it to change). Lower it if you get temporary IP bans. The request pace changes at once, the number of parallel downloads from the next album. |
| **Settings → Theme** | *Automatic (system)*, *Light* or *Dark*; the window changes at once. *Automatic* follows the system setting (checked every minute). |
| **Help** menu | GitHub page, *Report a problem* (GitHub issues), *Check for updates now*, *Check for updates at start-up* (ON by default, at most once a day: one request to the GitHub API, nothing is downloaded or installed), *Disclaimer*, *License* (GPL-3.0 and third-party software), *About*. |
| *One window only* | The program runs **once per data folder**: starting it again (double-click, Start menu, shortcut) does not open a second copy, it brings the open window to the front, also when it is hidden in the system tray. The lock (`.instance.lock`) is released by the system when the program ends, even after a crash. |
| *Closing the program* | Window ✕, *File → Exit* and the tray's *Quit* ask for a confirmation when something is left to do: downloads in progress (also paused), links waiting in the batch list or failed downloads to retry; the dialog lists them. The lists are always saved and come back at the next start. With nothing pending the program closes at once; *When done → Close program* never asks. |
| *Start-up notice* | At start the program shows the disclaimer (no warranty, use at your own risk, may stop working, developed with the help of Claude AI). *Decline and exit* closes the program; *Don't show this again for 30 days* hides it for a month (`DISCLAIMER_SNOOZE_DAYS`). |
| **Pause / Resume** | At the right of the progress bars, active while a download runs: no new request starts (images already being received finish), freeing the bandwidth. On pause `URLs.txt` is saved and the album in progress stays in `temp/`, so you can also close the program (after the usual confirmation) or shut down the PC: the next *Start Batch* resumes from that album, skipping the pages already on disk. |
| **Stop** | Under *Pause*: the galleries already downloading finish, then the download ends. The links not started yet stay in the batch list (in the retry queue for *Retry Failed*) for the next start. During *Verify Links* it stops after the current link. |
| **Cancel** | Under *Stop*, after a confirmation: every download stops at once (even while paused or waiting for a ban), the galleries in progress are interrupted, the `temp/` folder is emptied (partial galleries of earlier sessions too) and both the batch list (`URLs.txt`) and *Retry Failed* (`failed_downloads.txt`) are emptied. Completed galleries stay in the download folder; the *When done* action is skipped. |
| **When done** | Bottom right, and in **Settings → When done**: *Do nothing*, *Close program* or *Shut down PC* when all downloads are finished (handy for a list left running overnight). A 60 s countdown lets you cancel; the list and settings are saved first. You can change it while a download runs. It always starts as *Do nothing* (never remembered, so the PC is not switched off by surprise next time). |
| **Resume now** | Appears in the status bar during a temporary IP ban: stop waiting after you changed IP (VPN). If the ban is still active the pause simply starts again. |
| *Remembered settings* | Image Format, Auto Rename, CBZ archive, ComicInfo.xml, download folder, favorite tags, folders by tag, clipboard watcher, system tray, update check, Speed, Theme and the start-up notice choice are saved in `settings.json` as soon as you change them and restored at the next start (delete the file to go back to the `src/config.py` defaults). |
| **Open Downloads** | Button on the right of the tab bar (always visible, also in *File*): opens the `Downloads` folder (with the `E-Hentai`, `nhentai` and `hitomi` sub-folders). |
| **Single Download** tab | Paste one gallery URL and press *Start Download*. If *Paste* finds several links in the clipboard, it offers to add all of them to the batch list. |
| **Batch Download** tab | Editor for `URLs.txt`: one URL per line, lines starting with `#` are skipped. **Ctrl+V** keeps only the gallery links of the copied text (a whole web page or message is fine) and adds those not already listed; you can also **drag** links, text or `.txt` files onto the window. *Start Batch* first checks for duplicates and malformed links. The list is saved automatically every few seconds; while the batch runs you can keep adding links at the bottom and they are queued too. Links never verified are checked online in parallel with the download (unreadable ones are skipped and go to *Retry Failed*). **E-Hentai / ExHentai, nhentai and hitomi links download side by side**: they are different servers with their own limits, so the batch keeps one gallery of each site going at the same time (galleries of the same site still go one after another). *Retry Failed* works the same way. Downloaded lines turn green and disappear after ~45 s; *Clear All* asks for confirmation. |
| **▲ ▼ ✖** (right of the list) | Move up / down or remove the line with the cursor (also **Alt+Up**, **Alt+Down**, **Ctrl+Delete**). Lines not started yet can be moved and removed also while the batch runs: each site downloads its galleries in the order of the list, removed lines are skipped. A gallery already downloading can't be moved or removed. |
| **Duplicates** button | Finds links to the same gallery and, after confirmation, keeps one link per gallery. |
| **Verify Links** button | Checks every link online without downloading: title, number of images, tags and source site (e-hentai.org / exhentai.org / nhentai.net / hitomi.la). Rewrites each line (see [Link lists format](#link-lists-format)), then **sorts the list**: E-Hentai / ExHentai galleries first, then nhentai, then hitomi, and in each group the galleries with fewer images first (links with problems at the bottom of their group). The list is sorted the same way when *Start Batch* is pressed: each site then goes down the list line by line, so the list does not jump up and down while it downloads. Lines moved by hand while the batch runs keep their place. |
| **Retry Failed** tab | Albums from `failed_downloads.txt`, in the same column format; press *Retry Failed* to try them again. |
| **Statistics** tab | Since the first start (`stats.json`) and this session: galleries · images, size and time downloading, average and peak speed, the same per site (E-Hentai, ExHentai, nhentai, hitomi), and the most downloaded tags. *Reset* starts again from zero. The speed right now is also in the status bar. |
| **Log** | Live events; *Open Log File* opens `session.log`. |

### 2. Command line (optional, legacy)

A minimal mode without a window, kept for whoever wants it (scripts, servers without a desktop). It downloads from **E-Hentai, ExHentai, nhentai and hitomi** exactly like the GUI, with the same files and settings, but it has none of the GUI tools (menus, Account & cookies window, pause, live speed change): settings come from `src/config.py` and `cookies.json`, and the speed is `DEFAULT_SPEED`. New features are developed for the GUI first.

Run these from the project folder (the one with `EHentaiDownloader.pyw`):

```bash
# Single gallery
python -m src.cli.downloader https://e-hentai.org/g/3392858/1a77348e16/

# Every URL in URLs.txt (one per line), plus albums waiting in the retry queue
python -m src.cli.main

# Retry only the albums in failed_downloads.txt
python -m src.cli.retry
```

The GUI and the command line share the same `URLs.txt` and `failed_downloads.txt`.

The CLI uses `DEFAULT_IMAGE_FORMAT`, `RENAME_SEQUENTIAL`, `CREATE_CBZ`, `CBZ_COMIC_INFO` and `DEFAULT_SPEED` from `src/config.py` (not the GUI choices saved in `settings.json`).

### 3. Docker (web interface)

There is also a **Docker version with a web interface**, for a home server: the same downloads
from any browser of the house. How to install and use it:
[docker/README.md](docker/README.md), or the image pages on
[Docker Hub](https://hub.docker.com/r/lainx84/ehentaidownloader) and
[GitHub Packages](https://github.com/LainX84/EHentaiDownloader/pkgs/container/ehentaidownloader).

### Link lists format

In the batch editor (and `URLs.txt`) just paste **one link per line**. After **Verify Links**, or once a gallery has been downloaded, each line is rewritten as columns:

```text
✅ EHENTAI  EN |               |  35 | [MeowWithMe] To Love Ru: Double Trouble | https://e-hentai.org/g/1908257/7261eadc3e/
✅ NHENTAI  JA |   NETORARE    | 123 | [Spiral] Musume no Tomodachi… | https://nhentai.net/g/694850/
✅ HITOMI   KO |               |  28 | Another title | https://hitomi.la/galleries/3105447.html
❌ EXHENTAI    |               |   - | https://exhentai.org/g/4077626/00cb5bea6/ — invalid link | https://exhentai.org/g/4077626/00cb5bea6/
```

In the window the same lines read `✅ [logo][flag] | [ NETORARE ] | 123 | [Spiral] Musume no Tomodachi…`, aligned in columns: the site name becomes its logo, the language code its flag, the favorite tag is a label in its own colour (blank when the gallery has none) and the link is hidden (it is still in the line).

The batch editor is split by site: *E-Hentai / ExHentai* (`EHENTAI` and `EXHENTAI` lines), *nhentai* and *hitomi*, one under the other. `URLs.txt` holds the three lists one after the other; when it is loaded every line goes in the list of its site.

| Column | Meaning |
| :--- | :--- |
| `✅` / `❌` | Whether the gallery page could be read with this link |
| Site | `EHENTAI`, `EXHENTAI`, `NHENTAI` or `HITOMI` (shown as a logo) |
| Language | Two-letter code of the gallery language (`JA`, `EN`, `ZH`, `KO`…; blank when unknown), shown as a flag: England for English, Brazil for Portuguese. It comes from the gallery tags; an E-Hentai / ExHentai gallery without a language tag is Japanese |
| Tag | The [favorite tag](#1-gui-recommended) of the gallery with the highest priority (blank if none); the column is as wide as the longest favorite label |
| `123` | Number of images (pages) of the gallery (`-` when unknown) |
| Title | Gallery title; for `❌` lines the link followed by a short reason |
| Link | The gallery URL (always the last column) |

The same format is used in the *Retry Failed* list and in `failed_downloads.txt`. Lines starting with `#` are ignored; bare links and the older `GOOD | 35 | title | link` and `URL  # title` forms are still accepted (table lines are rewritten in the current form).

The site logos are original badges in `assets/sites/`. To use other images, put `ehentai.png`, `exhentai.png`, `nhentai.png` and `hitomi.png` (4:1, e.g. 160×40) in a `logos/` folder next to `URLs.txt` (Docker: `/config/logos/`).

The language flags in `assets/flags/` (`<code>.png`, 4:3, e.g. `en.png`) are made by `tools/make_flags.py` from [flag-icons](https://github.com/lipis/flag-icons) by Panayiotis Lipiridis (MIT License). To use another flag for a language, put your own `<code>.png` in a `flags/` folder next to `URLs.txt` (Docker: `/config/flags/`).

A gallery link always ends with a **10-character token** (`/g/<number>/<token>/`). If a character is lost while copying, the site answers *"Key missing, or incorrect key provided"*: the program now detects this before downloading.

---

## Image formats

| Mode | Result | Animations |
| :--- | :--- | :---: |
| **Native (Original)** | Each image saved exactly as the server sends it (`.webp`, `.jpg`, `.png`, `.gif`…), without any change. hitomi only sends WebP (see [hitomi](#hitomi-nothing-to-set-up)). | ✅ kept as they are |
| **WEBP** (default) | Everything converted to WebP: small files, read everywhere. | ✅ animated WebP, same timing |
| **JPEG** | Everything converted to JPEG (`.jpg`). | ❌ first frame only |
| **JPEG XL** | Everything converted to JPEG XL (`.jxl`). | ❌ first frame only ¹ |
| **PNG** | Everything converted to PNG (lossless, big files). | ❌ first frame only |
| **AVIF** | Everything converted to AVIF: very small files. | ✅ animated AVIF, same timing |

WEBP is the format chosen at the first start; the choice is then remembered. Choosing a format that drops animations, or one that needs extra codecs to be viewed, shows a notice; tick *Don't show this again for 30 days* to skip it (for that format). A short reminder is always written in the log, with the install link when Windows needs an extension.

¹ JPEG XL can hold animations, but the library used to write it (`pillow-jxl-plugin`) saves still images only.

**Open formats.** All the formats offered — WebP, JPEG, JPEG XL, PNG and AVIF — are open standards and royalty-free: no license or fee is needed to create or open the files.

**AVIF and JPEG XL need codecs to be viewed.** The program converts the images by itself (the support is included in the app and in `requirements.txt`), but many systems cannot open these files out of the box:

| System | AVIF | JPEG XL |
| :--- | :--- | :--- |
| **Windows** | Install the free [*AV1 Video Extension*](https://apps.microsoft.com/detail/9mvzqvxjbq9v) from the Microsoft Store | Install the free [*JPEG XL Image Extension*](https://apps.microsoft.com/detail/9mzprth5c0tb) from the Microsoft Store (Windows 11 24H2 or later) |
| **Linux** | `libavif` and the AVIF plug-in of your image viewer, if missing | `libjxl` and the JPEG XL plug-in of your image viewer, if missing |
| **macOS** | Built in from macOS 13 Ventura | Built in from macOS 14 Sonoma |

On Windows the install link in the notice and in the log opens just the small install window of the Microsoft Store (not the whole Store app); press *Get* there. Without the Store app the product page opens in the browser. From a terminal you can also run `winget install 9MVZQVXJBQ9V` (AVIF) or `winget install 9MZPRTH5C0TB` (JPEG XL).

Comic readers and CBZ apps may not show AVIF / JPEG XL images either: check yours before choosing them.

### Building the app yourself

```bash
pip install -r requirements.txt pyinstaller
python tools/build.py
```

The archive for your system is written to `release/` (PyInstaller can only build for the system it runs on).

**Publishing a release** (maintainers): set `APP_VERSION` in `src/config.py`, add a section to `CHANGELOG.md`, commit, then push a tag with the same version:

```bash
git tag v2.2.3
git push origin v2.2.3
```

The GitHub workflow `.github/workflows/release.yml` builds Windows, macOS (Apple Silicon and Intel) and Linux on GitHub's servers and attaches the four archives to a new release with generated notes. *Actions → Build release → Run workflow* makes a test build without publishing (the archives can be downloaded from the run page).

---

## Configuration

All settings are in [`src/config.py`](src/config.py):

| Setting | Default | Meaning |
| :--- | :--- | :--- |
| `DOWNLOAD_FOLDER` | `Downloads` | Where albums are saved (one sub-folder per album). The GUI can change it from **Settings → Download folder…** (saved in `settings.json`). |
| `STATS_FILE` | `stats.json` | Statistics since the first start (Statistics tab). |
| `TAGS_FILE` | `tags.json` | Tags met in the verified / downloaded galleries (list of **Settings → Favorite tags…**). |
| `TEMP_FOLDER` | `temp` | Albums are downloaded here and moved to `DOWNLOAD_FOLDER` only when complete (incomplete ones stay here and are resumed by *Retry Failed*). |
| `AUTOSAVE_INTERVAL` | `10` | Seconds between automatic saves of the batch list to `URLs.txt`. |
| `DONE_LINE_REMOVE_DELAY` | `45` | Seconds a downloaded (green) line stays in the batch list before being removed. |
| `MAX_WORKERS` | `5` | Upper limit of images downloaded in parallel (the speed level picks 1…5). |
| `DEFAULT_SPEED` | `3` | Speed level on first start and for the CLI: 1 Very slow (4 s between page requests, 1 download), 2 Slow (2.5 s, 2), 3 Normal (1.5 s, 3), 4 Fast (0.8 s, 4), 5 Very fast (0.3 s, 5). |
| `DEFAULT_IMAGE_FORMAT` | `webp` | Format at the first start of the window / web page and for the command-line scripts: `original`, `webp`, `jpg`, `jxl`, `png` or `avif`. |
| `RENAME_SEQUENTIAL` | `True` | Rename images `01…N` when an album is complete (initial state of the GUI button on first start). |
| `CREATE_CBZ` | `False` | Save each completed album as `Downloads/<site>/<gallery title>.cbz` instead of a folder (initial state of the GUI button on first start; also used by the CLI). |
| `CBZ_COMIC_INFO` | `False` | Put a `ComicInfo.xml` inside each CBZ (initial state of the GUI option on first start; also used by the CLI). |
| `IMAGE_SERVER_RETRIES` | `3` | Different image servers tried per page. |
| `IMAGE_FETCH_RETRIES` | `3` | Attempts on the same image server before switching. |
| `PAGE_FETCH_RETRIES` | `3` | Attempts for HTML pages on temporary errors. |
| `ALBUM_PAGE_DELAY` | `(0.5, 1.5)` | Random pause (seconds) between gallery pages. |
| `NHENTAI_IMAGE_MIRRORS` | `i1`…`i4.nhentai.net`, `i.nhentai.net` | nhentai image servers used when the site's list (`/api/v2/cdn`) can't be read (a server that fails is moved to the end). |
| `NHENTAI_API_INTERVAL` / `NHENTAI_API_INTERVAL_KEY` | `3.2` / `1.4` | Minimum seconds between nhentai API requests without / with an API key (site limit: 20 / 45 per minute per IP). |
| `NHENTAI_BLOCK_EXTRA_WAIT` | `(10, 15)` | Random extra seconds waited after the time asked by nhentai on HTTP 429. |
| `DISCLAIMER_SNOOZE_DAYS` | `30` | Days the start-up notice stays hidden after *Don't show this again*. |
| `NHENTAI_MAX_MIRRORS` | `4` | nhentai mirrors tried per image before it is marked as failed. |
| `NHENTAI_IMAGE_DELAY` | `(0.4, 1.2)` | Random pause (seconds) after each nhentai image, per download thread. |
| `HITOMI_CDN_DOMAIN` | `gold-usergeneratedcontent.net` | Domain of hitomi's data and image servers (found again by itself from a hitomi page if the site moves). |
| `HITOMI_GG_MAX_AGE` | `1800` | Seconds hitomi's `gg.js` (where each image is) is kept before reading it again. |
| `HITOMI_DATA_INTERVAL` | `1.0` | Minimum seconds between hitomi data requests (gallery data, `gg.js`). |
| `HITOMI_IMAGE_DELAY` | `(1.1, 2.5)` | Random pause (seconds) after each hitomi image, per download thread. |
| `HITOMI_WORKERS` | `{1: 1, 2: 2, 3: 2, 4: 3, 5: 4}` | hitomi images downloaded at the same time for each Speed level. |
| `HITOMI_SLOWDOWN_WAIT` | `(30, 60)` | Wait (random seconds) when hitomi answers 503 without saying how long. |
| `HITOMI_BLOCK_DEFAULT_WAIT` | `60` | Wait when hitomi answers 429 without saying how long. |
| `HITOMI_SOFTBAN_EXTRA_WAIT` | `(45, 60)` | Random extra seconds added to every hitomi soft ban (503 / 429). |
| `HITOMI_SLOWDOWN_LIMIT` | `2` | Soft bans in one gallery after which the rest of it goes one image at a time. |
| `HITOMI_SLOWDOWN_TRIES` | `5` | Soft bans waited for the same image before it goes to *Retry Failed*. |
| `CONNECTION_TIMEOUT` | `30` | Network timeout in seconds. |
| `RATE_LIMIT_SLEEPING_TIME` | `60` | Wait in seconds after a rate-limit response. |
| `BAN_EXTRA_WAIT` | `(30, 45)` | Extra random seconds waited after a temporary IP ban expires. |
| `BAN_DEFAULT_WAIT` | `300` | Wait used when the ban page does not say how long the ban lasts. |
| `MAX_BAN_WAITS` | `10` | Bans in a row on the same page before giving up on it. |
| `SESSION_LOG_MAX_BYTES` / `SESSION_LOG_BACKUPS` | `5 MB` / `3` | Log rotation size and number of old logs kept. |
| `USER_AGENT` | Firefox | Browser identity sent with every request. |

---

## How downloading works

1. The link is checked (format), then the gallery page is read to get the title, the number of images and the list of gallery pages. If the requested site does not answer correctly, the other one (e-hentai.org ↔ exhentai.org) is tried; the log line `Source` says which one is used.
2. For every image page, the direct image link is taken from the image viewer page.
3. Images are downloaded in parallel into `temp/<album>/`, converted if needed, and saved as `NN_originalname.ext` while the album is in progress (each one through a `.part` temp file).
4. When nothing failed and every page is on disk, the images are renamed `01…N` (if enabled) and the album is moved to `Downloads/E-Hentai/<clean gallery title>` (`Downloads/nhentai/…` for nhentai, `Downloads/hitomi/…` for hitomi). With **CBZ archive** ON, the images are instead packed straight from `temp/` into `Downloads/<site>/<clean gallery title>.cbz` and the temp folder is removed. Names follow the same rules on every system (characters not allowed on Windows become `_`, at most 255 bytes), so the `Downloads` folder can be copied anywhere.

nhentai galleries work the same way, except steps 1–2: title, tags and the image path of every page come from a single request (API v2, or the gallery page as a fallback), so no per-image page is loaded; each image is taken directly from an image server (another mirror, or another file type if the site's one is wrong, is tried on failure). hitomi galleries are read the same way (one request for the gallery data, plus `gg.js` for the image addresses).

5. Albums with missing images stay in `temp/` and are written to `failed_downloads.txt` for a later retry; images already downloaded are not downloaded again.

---

## Troubleshooting

| Message in the log | Meaning / fix |
| :--- | :--- |
| `Image limit … 509` | Your E-Hentai image quota is exhausted. Wait (or reset it from your account), then use *Retry Failed*. |
| `cookies rejected … igneous=mystery` / `Sad Panda` | ExHentai cookies missing, expired or wrong: update `cookies.json`. |
| `IP temporarily banned by E-Hentai … Downloads paused` | Too many requests. Nothing to do: E-Hentai downloads resume by themselves when the ban ends (+30–45 s); nhentai and hitomi downloads in the same batch go on. Lower the **Speed** to avoid it, or switch IP with a VPN and press **Resume now**. |
| `CBZ failed` / `CBZ skipped` | The archive could not be written or verified (or pages were duplicated): the album is saved as a normal folder instead, nothing is lost. |
| `Rename skipped` | Some pages were missing or duplicated on disk, so images were left with their download names. |
| `Invalid gallery URL … token` / `Key missing, or incorrect key provided` | The link is incomplete or mistyped: copy it again from the browser. |
| `Too many requests: blocked for a while by nhentai` | nhentai asked to slow down (HTTP 429): nhentai downloads pause for the time asked plus 10–15 s (E-Hentai ones go on), with a countdown in the status bar, then continues by itself. Lower the **Speed**, or switch IP with a VPN and press **Resume now**. |
| `Cloudflare browser check` (nhentai) | nhentai asked for a browser check: add `cf_clearance` and `user_agent` to the `"nhentai"` section of `cookies.json` (see *nhentai* above). |
| `gallery … does not exist or was removed from nhentai` | Wrong gallery number, or the gallery was deleted. |
| `⚠ hitomi soft ban (HTTP 503 …)` / `Soft ban by hitomi` | hitomi answered 503 or 429: only hitomi downloads pause (the time asked, or 30–60 s, plus 45–60 s extra), then the same images are asked again. After two soft bans the gallery goes on one image at a time. Nothing to do; if it happens often, lower the **Speed**. |
| `gallery … does not exist or was removed from hitomi` | Wrong gallery number, or the gallery was deleted. |
| `this hitomi gallery is an anime (video)` | Video galleries have no images: they can't be downloaded. |
| `Invalid hitomi URL` | The link is a search, tag or artist page: open the gallery and copy its link. |
| `the image server refused it, reading gg.js again` (hitomi) | The site changed its image addresses: the program reads them again and goes on by itself. If a page still fails, *Retry Failed* later. |
| `exhentai.org did not answer correctly, using e-hentai.org` | ExHentai is down or your cookies are not valid: the gallery is downloaded from e-hentai.org instead (only works for galleries that exist there). |

---

## Project structure

```
EHentaiDownloader/
├── EHentaiDownloader.pyw    # Starts the GUI (double-click on Windows)
├── docker/                  # Web version: Dockerfile, compose.yml, requirements-web.txt, README.md
├── cookies.example.json     # Template for your ExHentai (and optional nhentai) cookies
├── .pylintrc                # Pylint settings used by the GitHub Actions check
├── .github/workflows/       # pylint.yml (Pylint + tests), release.yml (builds the apps), docker.yml (Docker image)
├── .github/dependabot.yml   # Weekly pull requests for dependency / security updates
├── tests/                   # pytest tests (run: python -m pytest)
├── tools/build.py           # Builds the ready-to-use app with PyInstaller
├── tools/make_icons.py      # Makes logo / icons (assets/) from assets/logo_source.jpg
├── tools/make_flags.py      # Makes the language flags (assets/flags/) from the flag-icons set
├── requirements.txt
├── CHANGELOG.md             # What changed in every version
├── assets/                  # Logo and app icons ("EHD" letters at 16–32 px), sites/ (site logos), flags/ (language flags), screenshots/ (README)
└── src/
    ├── cli/
    │   ├── downloader.py    # CLI: single gallery + download logic shared with the GUI
    │   ├── main.py          # CLI: batch download from URLs.txt
    │   └── retry.py         # CLI: retry failed_downloads.txt
    ├── config.py            # All settings
    ├── file_utils.py        # Files, folder names, session log + rotation
    ├── general_utils.py     # HTTP session, cookies, page fetching with retries & diagnostics
    ├── image_formats.py     # Image Format choices, default (WebP) and their notices
    ├── nhentai.py           # nhentai: link check, gallery data (API v2 / page), image servers
    ├── hitomi.py            # hitomi: link check, gallery data, gg.js, image addresses
    ├── throttle.py          # Speed levels (request pacing) and temporary IP-ban / rate-limit pause
    ├── tags.py              # Gallery tags (E-Hentai page / nhentai / hitomi data), favorite tags, tag folders
    ├── languages.py         # Gallery language from the tags, language codes and their flags
    ├── stats.py             # Download statistics (stats.json), speeds
    ├── paths.py             # Data folder and bundled files (source code or packaged app)
    ├── ui_theme.py          # Light / dark / automatic theme, platform fonts
    ├── gui_dialogs.py       # Start-up notice, Account & cookies, License, About windows
    ├── texts.py             # Disclaimer and credits shared by the window and the web page
    ├── update_check.py      # Asks GitHub for the latest release
    ├── gui/
    │   ├── app.py           # Main window (EHentaiGUI), assembled from the modules below
    │   ├── layout.py        # Styles, menu bar, theme, tabs, progress bars, log
    │   ├── url_list.py      # Batch list editor, retry list, duplicates, estimates
    │   ├── split_editor.py  # Batch list split by site (three panes used as one list)
    │   ├── queue_view.py    # Look of the list lines (logos, flags, tag labels), ▲ ▼ ✖ queue order
    │   ├── stats_tab.py     # Statistics tab and speed in the status bar
    │   ├── link_intake.py   # Paste many links, drag and drop, clipboard watcher
    │   ├── workers.py       # Background download / link-check threads
    │   ├── when_done.py     # End-of-download summary, close / shut down, exit
    │   ├── tray.py          # System tray icon: minimize to tray, background downloads
    │   ├── single_instance.py # Only one copy at a time; a second start shows the open window
    │   ├── updates.py       # Update check (Help menu)
    │   ├── live_manager.py  # Progress / log messages from the threads to the window
    │   └── style.py         # Colours, fonts, small widget helpers
    ├── cookie_import.py     # Reads pasted cookies / cookies.txt, writes cookies.json
    ├── crawler/
    │   ├── crawler.py       # Gallery parsing: title, image count, page list
    │   └── crawler_utils.py # Link helpers ("reload" token, picture pages)
    ├── downloader/
    │   ├── album_downloader.py  # Download, conversion, completeness check, renaming
    │   ├── nhentai_downloader.py # Same, for nhentai galleries
    │   ├── hitomi_downloader.py  # Same, for hitomi galleries
    │   └── download_utils.py    # Image requests with retries and backoff
    ├── web/                 # Web interface (Docker): engine.py (lists, threads), server.py (API), static/ (page)
    └── managers/            # Rich terminal display used by the CLI
```

Files created at runtime (and ignored by git): `Downloads/`, `temp/`, `URLs.txt`, `failed_downloads.txt`, `session.log*`, `cookies.json`, `settings.json`, `stats.json`, `tags.json`, `logos/`, `flags/`.

---

## Contributors

- [LainX84](https://github.com/LainX84)
- [Claude](https://github.com/claude)

## Disclaimer

This tool is for personal use. Respect the website's terms of service and do not overload its servers.

- The developer takes no responsibility for bans, blocks, account restrictions, copyright issues or any other problem coming from the use of this program.
- The program is free and provided **as is**, without any warranty: you use it at your own risk.
- The websites can change at any time, so the program may stop working, completely or in part. Bugs can be reported in the [issues](https://github.com/LainX84/EHentaiDownloader/issues), but a quick answer is not guaranteed; you are free to fork it and fix problems yourself, keeping the credits to the [original project](https://github.com/Lysagxra/EHentaiDownloader) and to this version.
- This version has been developed and modified with the help of **Claude AI** (Anthropic).

The same notice is shown when the program starts (*Help → Disclaimer* shows it again).

## License

Released under the [GNU General Public License v3.0](LICENSE), like the original project by [Lysagxra](https://github.com/Lysagxra/EHentaiDownloader).
