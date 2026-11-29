"""
AuraPDF - macOS Anahtar Zinciri ile gizli değer saklama
=======================================================
Gerçek Anahtar Zinciri yerine bellek içi bir keyring arka ucu kullanılır.
"""

import sys
from pathlib import Path

import pytest

keyring = pytest.importorskip("keyring")
from keyring.backend import KeyringBackend  # noqa: E402
from keyring.errors import KeyringError, PasswordDeleteError  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QSettings  # noqa: E402

from src.core import secure_store  # noqa: E402
from src.core.secure_store import read_secret, write_secret  # noqa: E402


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.store = {}

    def get_password(self, service, username):
        return self.store.get((service, username))

    def set_password(self, service, username, password):
        self.store[(service, username)] = password

    def delete_password(self, service, username):
        if (service, username) not in self.store:
            raise PasswordDeleteError("yok")
        del self.store[(service, username)]


class FailingKeyring(KeyringBackend):
    priority = 1

    def get_password(self, service, username):
        raise KeyringError("Anahtar Zinciri kilitli")

    def set_password(self, service, username, password):
        raise KeyringError("Anahtar Zinciri kilitli")

    def delete_password(self, service, username):
        raise KeyringError("Anahtar Zinciri kilitli")


@pytest.fixture
def settings(tmp_path):
    return QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    previous = keyring.get_keyring()
    backend = MemoryKeyring()
    keyring.set_keyring(backend)
    yield backend
    keyring.set_keyring(previous)


@pytest.fixture
def failing_keyring():
    previous = keyring.get_keyring()
    keyring.set_keyring(FailingKeyring())
    yield
    keyring.set_keyring(previous)


def test_write_then_read_roundtrip_on_mac(mac, settings):
    write_secret(settings, "ai_api_key", "sk-123")
    assert settings.value("ai_api_key") == "keychain:"
    assert mac.store[("AuraPDF", "ai_api_key")] == "sk-123"
    assert read_secret(settings, "ai_api_key") == "sk-123"


def test_plaintext_legacy_value_migrates_to_keychain(mac, settings):
    settings.setValue("ai_api_key", "sk-old")
    assert read_secret(settings, "ai_api_key") == "sk-old"
    assert settings.value("ai_api_key") == "keychain:"
    assert read_secret(settings, "ai_api_key") == "sk-old"


def test_keychain_failure_returns_empty(mac, settings, failing_keyring):
    settings.setValue("ai_api_key", "keychain:")
    assert read_secret(settings, "ai_api_key") == ""


def test_write_failure_does_not_raise_or_store_plaintext(mac, settings, failing_keyring):
    write_secret(settings, "ai_api_key", "sk-123")
    assert settings.value("ai_api_key", "") != "sk-123"


def test_legacy_plaintext_kept_when_keychain_unavailable(mac, settings, failing_keyring):
    settings.setValue("ai_api_key", "sk-old")
    assert read_secret(settings, "ai_api_key") == "sk-old"
    assert settings.value("ai_api_key") == "sk-old"  # taşınamadıysa kaybolmamalı


def test_empty_value_deletes(mac, settings):
    write_secret(settings, "k", "v")
    write_secret(settings, "k", "")
    assert settings.value("k") == ""
    assert read_secret(settings, "k") == ""
    assert ("AuraPDF", "k") not in mac.store


def test_windows_path_untouched(monkeypatch, settings):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(secure_store, "_dpapi", lambda data, encrypt: data[::-1])
    write_secret(settings, "k", "abc")
    assert settings.value("k").startswith("dpapi:")
    assert read_secret(settings, "k") == "abc"


def test_keychain_errors_are_logged(mac, settings, failing_keyring, caplog):
    import logging
    settings.setValue("ai_api_key", "keychain:")
    with caplog.at_level(logging.WARNING, logger="AuraPDF"):
        read_secret(settings, "ai_api_key")
    assert any("Keychain" in r.getMessage() for r in caplog.records)


def test_settings_save_keeps_token_when_keychain_read_failed(monkeypatch):
    # Anahtar Zinciri okunamazsa (kilitli / erişim reddedildi) alan boş görünür; kullanıcı yalnızca
    # tema değiştirip kaydettiğinde saklı token silinmemeli.
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841 (canlı tutulmalı)
    from src.core import secure_store as ss
    from src.ui.dialogs.settings_dialog import AuraSettingsDialog
    writes = []
    monkeypatch.setattr(ss, "read_secret", lambda settings, key: "")
    monkeypatch.setattr(ss, "write_secret", lambda settings, key, value: writes.append((key, value)))
    dlg = AuraSettingsDialog()
    dlg._commit_settings()
    assert ("github_token", "") not in writes
    dlg.txt_github_token.setText("new-token")
    dlg._commit_settings()
    assert ("github_token", "new-token") in writes
    dlg.close()
