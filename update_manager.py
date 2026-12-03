# update_manager.py
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import requests

logger = logging.getLogger("updater")
logger.setLevel(logging.DEBUG)

os.makedirs("logs", exist_ok=True)
if not logger.handlers:
    fh = logging.FileHandler("logs/update_logs.log", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(fh)

VERSION = "4.3"
DEFAULT_UPDATE_URL = "https://raw.githubusercontent.com/MRCHKK/SmartSocialMedia/refs/heads/main/version.json"


def _parse_version(version_str: str) -> tuple[int, ...]:
    """Parsuje numer wersji (np. '4.10.1' lub 'v4.2') na krotkę liczb całkowitych."""
    cleaned = str(version_str or "").strip().lstrip("vV")
    parts = [int(p) for p in re.findall(r"\d+", cleaned)]
    return tuple(parts) if parts else (0,)


def _is_newer_version(online_version: str, local_version: str) -> bool:
    return _parse_version(online_version) > _parse_version(local_version)


def download_and_install_update(download_url: str) -> bool:
    """
    Pobiera instalator (Setup_SmartSocialMedia.exe) z podanego URL do katalogu
    tymczasowego i uruchamia go w trybie cichej aktualizacji Inno Setup.
    """
    try:
        cache_buster = int(time.time())
        separator = "&" if "?" in download_url else "?"
        url = f"{download_url}{separator}t={cache_buster}"

        logger.info(f"[Self-Updater] Pobieranie instalatora z: {url}")
        response = requests.get(url, timeout=(10, 180), stream=True)
        if response.status_code != 200:
            logger.error(f"[Self-Updater] Błąd pobierania: HTTP {response.status_code}")
            return False

        expected_size = response.headers.get("Content-Length")
        temp_dir = tempfile.mkdtemp(prefix="ssm_update_")
        installer_path = os.path.join(temp_dir, "Setup_SmartSocialMedia.exe")

        downloaded_bytes = 0
        with open(installer_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
                    downloaded_bytes += len(chunk)

        if downloaded_bytes == 0:
            logger.error("[Self-Updater] Pobrany plik jest pusty.")
            return False

        if expected_size and expected_size.isdigit() and downloaded_bytes != int(expected_size):
            logger.error(f"[Self-Updater] Niekompletne pobieranie: {downloaded_bytes}/{expected_size} B")
            return False

        with open(installer_path, "rb") as f:
            if f.read(2) != b"MZ":
                logger.error("[Self-Updater] Pobrany plik nie jest poprawnym plikiem wykonywalnym (.exe).")
                return False

        cmd = [
            installer_path,
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            "/CLOSEAPPLICATIONS",
        ]

        if getattr(sys, "frozen", False):
            app_dir = os.path.dirname(os.path.abspath(sys.executable))
            cmd.append(f"/DIR={app_dir}")

        logger.info(f"[Self-Updater] Uruchamiam instalator: {cmd}")
        subprocess.Popen(cmd, close_fds=True)
        return True
    except Exception as e:
        logger.exception(f"[Self-Updater] Błąd krytyczny podczas auto-aktualizacji: {e}")
        return False


def check_for_updates(update_url: str = DEFAULT_UPDATE_URL) -> dict | None:
    """
    Sprawdza, czy dostępna jest nowsza wersja aplikacji.
    Zwraca słownik z informacjami o aktualizacji, jeśli jest dostępna, w przeciwnym razie None.
    """
    logger.info(f"[Update Checker] Sprawdzam aktualizacje: {update_url} (lokalna: {VERSION})")
    try:
        cache_buster = int(time.time())
        url = f"{update_url}?t={cache_buster}"
        response = requests.get(url, timeout=5)
        if response.status_code != 200:
            logger.warning(f"[Update Checker] HTTP {response.status_code}")
            return None

        data = response.json()
        online_version = str(data.get("version", "")).strip()
        download_url = str(data.get("download_url", "")).strip()
        changelog = data.get("changelog", "")

        if not online_version or not download_url:
            return None

        logger.info(f"[Update Checker] Wersja online: {online_version} vs lokalna: {VERSION}")
        if _is_newer_version(online_version, VERSION):
            logger.info("[Update Checker] Wykryto nowszą wersję!")
            return {
                "version": online_version,
                "download_url": download_url,
                "changelog": changelog,
            }
    except Exception as e:
        logger.debug(f"[Update Checker] Nie udało się sprawdzić aktualizacji: {e}")

    return None
