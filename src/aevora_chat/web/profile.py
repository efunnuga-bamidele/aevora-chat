"""One isolated browser profile per account: cookies, storage and cache on disk."""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import (
    QWebEngineDownloadRequest,
    QWebEngineNotification,
    QWebEngineProfile,
    QWebEngineScript,
    qWebEngineChromiumVersion,
)

from aevora_chat.config import Account, AppConfig, data_dir
from aevora_chat.web_rules import chrome_user_agent, is_video

log = logging.getLogger(__name__)

BLUR_CSS = """
html.aevora-blur #pane-side span[title],
html.aevora-blur #pane-side img,
html.aevora-blur #main .copyable-text,
html.aevora-blur #main img,
html.aevora-blur #main video {
  filter: blur(7px) !important;
  transition: filter .15s ease;
}
html.aevora-blur #pane-side:hover span[title],
html.aevora-blur #pane-side:hover img,
html.aevora-blur #main:hover .copyable-text,
html.aevora-blur #main:hover img,
html.aevora-blur #main:hover video {
  filter: none !important;
}
"""


def profile_dir(account_id: str) -> Path:
    return data_dir() / "profiles" / account_id


def dictionaries_dir() -> Path | None:
    """Spellcheck .bdic files bundled with the AppImage (or set by the environment)."""
    env = os.environ.get("QTWEBENGINE_DICTIONARIES_PATH")
    if env:
        return Path(env)
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen:
        return Path(frozen) / "qtwebengine_dictionaries"
    return None


def available_languages(wanted: list[str]) -> list[str]:
    folder = dictionaries_dir()
    if folder is None:
        return []
    return [lang for lang in wanted if (folder / f"{lang}.bdic").exists()]


def _blur_script() -> QWebEngineScript:
    css = BLUR_CSS.replace("\\", "\\\\").replace("`", "\\`")
    script = QWebEngineScript()
    script.setName("aevora-blur-css")
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
    script.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld)
    script.setRunsOnSubFrames(False)
    script.setSourceCode(
        "(()=>{const s=document.createElement('style');s.id='aevora-blur';"
        f"s.textContent=`{css}`;document.head.appendChild(s);}})();"
    )
    return script


class AccountProfile(QObject):
    """Owns the QWebEngineProfile for one account and handles its downloads."""

    download_finished = Signal(str, str, bool)  # account id, file path, is video
    download_failed = Signal(str, str)  # account id, file name

    def __init__(
        self,
        account: Account,
        get_config: Callable[[], AppConfig],
        notification_presenter: Callable[[str, QWebEngineNotification], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.account = account
        self._get_config = get_config
        self._downloads: list[QWebEngineDownloadRequest] = []
        root = profile_dir(account.id)
        root.mkdir(parents=True, exist_ok=True)
        os.chmod(root, 0o700)

        profile = QWebEngineProfile(f"aevora-chat-{account.id}", self)
        profile.setPersistentStoragePath(str(root / "storage"))
        profile.setCachePath(str(root / "cache"))
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
        profile.setHttpUserAgent(chrome_user_agent(str(qWebEngineChromiumVersion())))
        profile.setNotificationPresenter(lambda n, aid=account.id: notification_presenter(aid, n))
        profile.downloadRequested.connect(self._on_download)
        profile.scripts().insert(_blur_script())
        self.profile = profile
        self.apply_settings()

    def apply_settings(self) -> None:
        cfg = self._get_config()
        langs = available_languages(cfg.spellcheck_langs)
        self.profile.setSpellCheckEnabled(bool(langs))
        self.profile.setSpellCheckLanguages(langs)

    # ---- downloads --------------------------------------------------------------
    def _on_download(self, download: QWebEngineDownloadRequest) -> None:
        cfg = self._get_config()
        folder = Path(cfg.download_dir).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        download.setDownloadDirectory(str(folder))
        download.stateChanged.connect(lambda _s, d=download: self._on_state(d))
        self._downloads.append(download)
        download.accept()

    def _on_state(self, download: QWebEngineDownloadRequest) -> None:
        state = download.state()
        done = QWebEngineDownloadRequest.DownloadState
        if state not in (done.DownloadCompleted, done.DownloadCancelled, done.DownloadInterrupted):
            return
        if download in self._downloads:
            self._downloads.remove(download)
        name = download.downloadFileName()
        if state == done.DownloadCompleted:
            path = str(Path(download.downloadDirectory()) / name)
            video = is_video(name, download.mimeType())
            self.download_finished.emit(self.account.id, path, video)
            if video and self._get_config().open_videos_in_player:
                # Qt's web engine ships without licensed video codecs, so play videos
                # in the system player instead.
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        elif state == done.DownloadInterrupted:
            self.download_failed.emit(self.account.id, name)
