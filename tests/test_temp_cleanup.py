"""Empty album folders do not pile up in temp/."""

from src import config
from src.downloader.album_downloader import AlbumDownloader
from src.file_utils import prune_empty_folders, remove_empty_folder


def test_empty_album_folder_in_temp_is_removed(tmp_path):
    album = tmp_path / "temp" / "Some Album"
    album.mkdir(parents=True)
    assert remove_empty_folder(album, tmp_path / "temp")
    assert not album.exists() and (tmp_path / "temp").is_dir()


def test_folders_with_files_or_outside_temp_are_kept(tmp_path):
    temp = tmp_path / "temp"
    full = temp / "Half done"
    full.mkdir(parents=True)
    (full / "01.webp").write_bytes(b"x")
    finished = tmp_path / "hitomi" / "Album"
    finished.mkdir(parents=True)
    nested = temp / "a" / "b"
    nested.mkdir(parents=True)
    assert not remove_empty_folder(full, temp)
    assert not remove_empty_folder(finished, temp)   # not in temp/
    assert not remove_empty_folder(nested, temp)     # not directly in temp/
    assert not remove_empty_folder(temp / "missing", temp)
    assert full.exists() and finished.exists() and nested.exists()


def test_start_of_the_program_prunes_only_empty_folders(tmp_path):
    temp = tmp_path / "temp"
    for name in ("A", "B", "C"):
        (temp / name).mkdir(parents=True)
    (temp / "C" / "01.jpg").write_bytes(b"x")
    (temp / "file.txt").write_text("x")
    assert prune_empty_folders(temp) == 2
    assert sorted(p.name for p in temp.iterdir()) == ["C", "file.txt"]
    assert prune_empty_folders(tmp_path / "nothing") == 0


def test_album_close_drops_its_empty_temp_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("src.downloader.album_downloader.TEMP_FOLDER", config.TEMP_FOLDER)
    folder = tmp_path / config.TEMP_FOLDER / "Skipped album"
    folder.mkdir(parents=True)
    album = AlbumDownloader.__new__(AlbumDownloader)
    album.download_path = str(folder.relative_to(tmp_path))
    album.session = None
    album.close()  # e.g. album already packed as CBZ: nothing was downloaded
    assert not folder.exists()
