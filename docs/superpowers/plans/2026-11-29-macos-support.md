# AuraPDF Pro macOS Desteği Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** AuraPDF Pro'nun aynı kod tabanından Windows'u bozmadan Apple Silicon macOS'ta tam çalışması ve `.dmg` olarak dağıtılması.

**Architecture:** Windows'a özel her davranış `src/core/platform/` altındaki küçük modüllere veya mevcut modüllerde `sys.platform` dallarına ayrılır; Windows kod yolu değiştirilmeden kalır, macOS yolu yanına eklenir. Sürükle-bırak çarkı mevcut `DragTracker` durum makinesini korur, yalnızca girdi kaynakları macOS'ta Quartz'dan okunur. Paketleme `build_setup.py` içinde platforma göre ayrılır.

**Tech Stack:** Python 3.13 (arm64), PyQt6, PyInstaller, pyobjc (Quartz, AppKit), keyring, plistlib, hdiutil, codesign, pytest.

**Spec:** `docs/superpowers/specs/2026-11-29-macos-support-design.md`

## Global Constraints

- Windows davranışı birebir korunur: her değişiklik `sys.platform == "darwin"` dalı olarak eklenir, Windows yolu taşınabilir ama değiştirilmez.
- Yalnızca Apple Silicon (arm64). Intel / universal binary yok.
- İmza varsayılanı ad-hoc (`codesign -s -`); `AURAPDF_MAC_SIGN_IDENTITY` ortam değişkeni verilirse o kimlik kullanılır.
- Kullanıcıya görünen her metin `LanguageManager.tr()` ile; her yeni anahtar TR ve EN'e aynı anda eklenir, anahtar farkı 0 (AGENTS.md §3).
- Emoji yok; ikonlar `AuraIconFactory` (AGENTS.md §2). Tüm 8 tema ile uyum (AGENTS.md §1).
- CPU/G-Ç yoğun iş UI iş parçacığında yapılmaz (AGENTS.md §4).
- Paket kimliği: `com.aurapdf.pro`. Uygulama adı: `AuraPDF`. Çıktı: `Kurulum/Pro/AuraPDF_Pro v<sürüm>.dmg`.
- macOS ve Windows aynı sürüm numarasını ve aynı GitHub sürümünü (`Pro-v<sürüm>`) paylaşır; güncelleyici platformuna uygun dosyayı seçer.
- Commit mesajları Conventional Commits, emojisiz, `Co-Authored-By` satırıyla biter.
- Her görevden önce `aurapdf-safe-change`, arayüze dokunan görevden sonra `aurapdf-ui-verify` becerisi uygulanır.

## Review Focus

1. **Kurulu Windows sürümünde gerileme:** platform dalı eklenen her fonksiyon `sys.platform="win32"` ile çağrıldığında eski çıktıyı vermeli. Testler `mock.patch.object(sys, "platform", "win32")` ile Windows yolunu da sabitler (Task 2, 3, 4, 6).
2. **Türkçe "Alt" kelimesi:** kısayol dönüştürücü "Alt Bilgi", "Alt Sayfa" gibi metinleri ⌥'ye çevirmemeli (Task 3 testi).
3. **Uygulama kapalıyken Finder'dan PDF çift tıklama:** `QFileOpenEvent`, pencere oluşmadan gelir; kaybolmamalı (Task 5 testi).
4. **Keychain kilitli veya erişim reddedildi:** `read_secret` istisna fırlatmamalı, boş dönmeli; uygulama açılmaya devam etmeli (Task 4 testi).
5. **İmlecin altında AuraPDF'in kendi çark penceresi varken:** pencere sahibi tespiti kendi sürecini atlamalı, yoksa çark kendini tetikler/kapatır (Task 8 testi).

---

### Task 0: Geliştirme ortamı ve temel test çalıştırması

**Files:**
- Modify: `.gitignore` (`.venv/` ekle)
- Modify: `requirements.txt`
- Modify: Windows'a özel olduğu çıkan test dosyaları (yalnızca `skipif` işareti)

**Interfaces:**
- Produces: Python 3.13 arm64 `.venv`; `pytest` ile çalışan test seti.

- [ ] **Step 1: Kullanıcıdan Python 3.13 kurulumu iste.** Bu Mac'te yalnızca Python 3.11 var; kod 3.12+ sözdizimi kullanıyor (`src/viewer.py:5291`). Kullanıcı python.org'dan macOS 3.13 yükleyicisini kurar (parola gerektirir, ajan yapamaz). Doğrulama: `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13 -c "import platform;print(platform.machine())"` → `arm64`.
- [ ] **Step 2: Eski `.venv`'i kaldırıp yenisini kur.** `python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest pyinstaller`.
- [ ] **Step 3: `requirements.txt`'ye macOS bağımlılıklarını ekle:**

```
pyobjc-framework-Quartz>=10.3; sys_platform == "darwin"
pyobjc-framework-Cocoa>=10.3; sys_platform == "darwin"
keyring>=25.0; sys_platform == "darwin"
```

ve kur. `.gitignore`'a `.venv/` ekle.
- [ ] **Step 4: Uygulamanın açıldığını doğrula.** `QT_QPA_PLATFORM=offscreen .venv/bin/python main.py` 10 sn içinde traceback vermemeli.
- [ ] **Step 5: Tüm testleri çalıştır.** `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests -q -p no:cacheprovider`. Her başarısız testi sınıflandır: yalnızca Windows API'sine dayanıyorsa `@pytest.mark.skipif(sys.platform != "win32", reason="Windows API")` ekle; macOS'ta gerçek bir hata gösteriyorsa ilgili Task'a not düş, şimdi düzeltme. Sınıflandırma listesini commit mesajına yaz.
- [ ] **Step 6: Commit** — `chore(macos): set up python 3.13 environment and mark windows-only tests`

### Task 1: Platform temeli (bayraklar, günlük klasörü, açılış korumaları, dosya açma)

**Files:**
- Create: `src/core/platform/__init__.py`
- Modify: `src/core/logger.py:20-27`, `main.py` (≈280-300 arası `ctypes.windll` bloğu), `src/document/media_items.py:2331,2698`
- Test: `tests/test_platform_basics.py`

**Interfaces:**
- Produces: `IS_MAC: bool`, `IS_WINDOWS: bool` (`sys.platform`'a göre, modül yüklenirken hesaplanır). Testlerde platformu değiştirmek için modül sabitleri değil `sys.platform` yamalanır; bu yüzden fonksiyonlar `sys.platform`'u çağrı anında okur.

- [ ] **Step 1: Testleri yaz**

```python
def test_log_dir_on_mac_is_library_logs(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert logger.get_log_dir() == str(tmp_path / "Library" / "Logs" / "AuraPDF")

def test_log_dir_on_windows_unchanged(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert logger.get_log_dir() == os.path.join(str(tmp_path), "AuraPDF", "logs")

def test_no_os_startfile_outside_windows_branches():
    # media_items artık QDesktopServices kullanıyor
    assert "os.startfile" not in Path("src/document/media_items.py").read_text(encoding="utf-8")
```

- [ ] **Step 2: Çalıştır, başarısız olduğunu gör.** `pytest tests/test_platform_basics.py -v`
- [ ] **Step 3: Uygula.** `get_log_dir()` darwin dalı `~/Library/Logs/AuraPDF`. `main.py`'deki AppUserModelID ve DPI `windll` çağrıları `if sys.platform == "win32":` altına alınır. `media_items.py`'deki iki `os.startfile(x)` → `QDesktopServices.openUrl(QUrl.fromUserInput(x))` (yerel yolsa `QUrl.fromLocalFile`).
- [ ] **Step 4: Testler geçer.** Ardından tüm test seti yeşil.
- [ ] **Step 5: Commit** — `feat(macos): add platform flags, mac log dir and portable file opening`

### Task 2: Platform fontları

**Files:**
- Create: `src/core/platform/fonts.py`
- Modify: "Segoe" geçen 18 dosya (`grep -rn Segoe --include='*.py' src main.py`)
- Test: `tests/test_platform_fonts.py`, `tests/test_static_guards.py`

**Interfaces:**
- Produces: `ui_font_family() -> str`, `script_font_family() -> str`, `emoji_font_family() -> str`.
  - win32: `"Segoe UI"`, `"Segoe Script"`, `"Segoe UI Emoji"` (aynen).
  - darwin: `QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()`, `"Snell Roundhand"`, `"Apple Color Emoji"`.

- [ ] **Step 1: Testleri yaz**

```python
def test_windows_families_unchanged(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert (fonts.ui_font_family(), fonts.script_font_family(), fonts.emoji_font_family()) == \
           ("Segoe UI", "Segoe Script", "Segoe UI Emoji")

def test_mac_ui_family_is_installed(qapp, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    fam = fonts.ui_font_family()
    assert fam and "Segoe" not in fam

# test_static_guards.py
def test_segoe_only_in_fonts_module():
    hits = [p for p in Path("src").rglob("*.py") if "Segoe" in p.read_text(encoding="utf-8")
            and p.as_posix() != "src/core/platform/fonts.py"]
    assert hits == [] and "Segoe" not in Path("main.py").read_text(encoding="utf-8")
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula.** `fonts.py`'yi yaz; her `QFont("Segoe UI", ...)` → `QFont(ui_font_family(), ...)`, QSS içindeki `font-family: 'Segoe UI'` → f-string ile `ui_font_family()`. "Segoe Script" ve "Segoe UI Emoji" karşılıklarına bağlanır. Görsel çıktıda değişiklik olmayan Windows yolu korunur.
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Commit** — `feat(macos): route hardcoded segoe fonts through platform font helper`

### Task 3: Kısayol gösterimi ve macOS metin varyantları

**Files:**
- Create: `src/core/platform/keys.py`
- Modify: `src/core/i18n.py` (`LanguageManager.tr`), `src/core/shortcut_helper.py` (`format_shortcut_display`, `get_mouse_preset_options`)
- Test: `tests/test_platform_keys.py`

**Interfaces:**
- Produces:
  - `mac_shortcut_text(text: str) -> str` — metindeki kısayol zincirlerini macOS simgelerine çevirir.
  - `LanguageManager.tr(key, **kw)`: `sys.platform == "darwin"` iken önce `f"{key}@mac"` anahtarını arar; yoksa normal metni `mac_shortcut_text`'ten geçirir. Windows'ta davranış değişmez.
  - `@mac` sonekli anahtarlar normal anahtarlarla aynı sözlüklerde (TR ve EN) durur.

Dönüşüm kuralları: `Ctrl`→`⌘` her zaman (kelime sınırıyla); `Shift`→`⇧` ve `Alt`→`⌥` yalnızca bir `+` ile başka bir tuş/değiştiriciye bağlıysa; değiştiriciden sonraki `\s*\+\s*` ayırıcısı kaldırılır (macOS biçimi `⌘⇧S`). Ayırıcıdan sonra tuş yoksa (`Ctrl +` yakınlaştır) `+` tuşun kendisidir ve korunur.

- [ ] **Step 1: Testleri yaz**

```python
@pytest.mark.parametrize("src,expected", [
    ("Geri Al (Ctrl+Z)", "Geri Al (⌘Z)"),
    ("Yakınlaştır (Ctrl +)", "Yakınlaştır (⌘+)"),
    ("Uzaklaştır (Ctrl -)", "Uzaklaştır (⌘-)"),
    ("Farklı Kaydet (Ctrl+Shift+S)", "Farklı Kaydet (⌘⇧S)"),
    ("Ctrl + Alt (önerilen)", "⌘⌥ (önerilen)"),
    ("Alt Bilgi", "Alt Bilgi"),
    ("Shift tuşuyla seçin", "Shift tuşuyla seçin"),
    ("Alt Sayfa Ekle", "Alt Sayfa Ekle"),
])
def test_mac_shortcut_text(src, expected):
    assert keys.mac_shortcut_text(src) == expected

def test_tr_prefers_mac_variant(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_demo", "Ctrl+Alt")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_demo@mac", "Control + Option")
    LanguageManager.set_language("tr")
    assert LanguageManager.tr("x_demo") == "Control + Option"

def test_tr_unchanged_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    LanguageManager.set_language("tr")
    assert LanguageManager.tr("undo") == "Geri Al (Ctrl+Z)"

def test_tr_en_key_parity_including_mac_variants():
    tr, en = LanguageManager.TRANSLATIONS["tr"], LanguageManager.TRANSLATIONS["en"]
    assert set(tr) == set(en)

def test_mouse_shortcut_display_on_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert "⌘" in format_shortcut_display("Ctrl+Mouse:Middle")
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula.** `mac_shortcut_text` regex ile; `tr()` içinde biçimlendirme (`format(**kwargs)`) dönüşümden sonra yapılır. `format_shortcut_display` klavye kısayolları için macOS'ta `QKeySequence(s).toString(QKeySequence.SequenceFormat.NativeText)` döner; fare kısayollarında değiştiriciler `mac_shortcut_text`'ten geçer.
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Commit** — `feat(macos): show shortcuts with mac modifier symbols and support mac text variants`

### Task 4: Anahtar Zinciri ile şifreli kayıt

**Files:**
- Modify: `src/core/secure_store.py`
- Test: `tests/test_secure_store_mac.py`

**Interfaces:**
- Consumes: `keyring` (Task 0).
- Produces: `read_secret(settings, key) -> str` ve `write_secret(settings, key, value) -> None` imzaları aynı. macOS'ta QSettings'e yalnızca `"keychain:"` işareti yazılır; değer Keychain'de servis `"AuraPDF"`, hesap `key` altında tutulur. Boş değer yazmak Keychain kaydını siler ve ayarı `""` yapar.

- [ ] **Step 1: Testleri yaz** (gerçek Keychain yerine bellek içi `keyring` arka ucu: `keyring.set_keyring(MemoryKeyring())`, `MemoryKeyring` test dosyasında `keyring.backend.KeyringBackend` alt sınıfı)

```python
def test_write_then_read_roundtrip_on_mac(mac, settings):
    write_secret(settings, "ai_api_key", "sk-123")
    assert settings.value("ai_api_key") == "keychain:"
    assert read_secret(settings, "ai_api_key") == "sk-123"

def test_plaintext_legacy_value_migrates_to_keychain(mac, settings):
    settings.setValue("ai_api_key", "sk-old")
    assert read_secret(settings, "ai_api_key") == "sk-old"
    assert settings.value("ai_api_key") == "keychain:"

def test_keychain_failure_returns_empty(mac, settings, failing_keyring):
    settings.setValue("ai_api_key", "keychain:")
    assert read_secret(settings, "ai_api_key") == ""

def test_empty_value_deletes(mac, settings):
    write_secret(settings, "k", "v"); write_secret(settings, "k", "")
    assert settings.value("k") == "" and read_secret(settings, "k") == ""

def test_windows_path_untouched(monkeypatch, settings):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(secure_store, "_dpapi", lambda data, encrypt: data[::-1])
    write_secret(settings, "k", "abc")
    assert settings.value("k").startswith("dpapi:")
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula.** darwin dalı `keyring.get_password/set_password/delete_password` kullanır; tüm keyring istisnaları yakalanıp loglanır. Windows dalı ve `dpapi:` biçimi aynen kalır.
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Commit** — `feat(macos): store secrets in the macos keychain`

### Task 5: Finder'dan dosya açma ve macOS uygulama menüsü

**Files:**
- Create: `src/core/platform/file_open.py`, `src/ui/mac_menu.py`
- Modify: `main.py` (QApplication oluşturulduktan hemen sonra toplayıcıyı kur; viewer oluşunca bağla), `src/core/i18n.py` (gerekirse menü metinleri)
- Test: `tests/test_file_open_events.py`

**Interfaces:**
- Produces:
  - `class FileOpenCollector(QObject)`: `file_requested = pyqtSignal(str)`; `eventFilter` yalnızca `QEvent.Type.FileOpen` ve `.pdf` uzantılı yerel dosyalar için çalışır; `attach(handler: Callable[[str], None])` bağlanmadan önce gelen yolları sırayla `handler`'a boşaltır, sonra sinyali `handler`'a bağlar.
  - `install_mac_app_menu(viewer) -> QMenuBar | None`: darwin dışında `None`. Ebeveynsiz `QMenuBar`; "Ayarlar…" eylemi `PreferencesRole`, `QKeySequence.StandardKey.Preferences`, `viewer.open_settings_dialog()`'ı çağırır; "Çık" eylemi `QuitRole`.
- `main.py`'de handler, `viewer.add_pdf_tab(path)` + `activate_window(viewer)`; tekerlek başsız kipindeyse mevcut "normal açma isteği" yolu (başsız kipten çıkış) aynen uygulanır.

- [ ] **Step 1: Testleri yaz**

```python
def test_events_before_attach_are_queued(qapp, tmp_path):
    pdf = tmp_path / "a.pdf"; pdf.write_bytes(b"%PDF-1.4")
    c = FileOpenCollector()
    c.eventFilter(qapp, QFileOpenEvent(str(pdf)))
    opened = []; c.attach(opened.append)
    assert opened == [str(pdf)]

def test_events_after_attach_are_delivered(qapp, tmp_path): ...  # aynı, attach önce
def test_non_pdf_is_ignored(qapp, tmp_path):                      # .txt → opened == []
def test_mac_menu_none_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32"); assert install_mac_app_menu(object()) is None
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula** ve `main.py`'de `app.installEventFilter(collector)` (yalnızca darwin).
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Commit** — `feat(macos): open pdfs from finder and add native app menu`

### Task 6: Güncelleyici `.dmg` desteği

**Files:**
- Modify: `src/core/updater.py:324-340` (varlık seçimi), `src/core/updater.py:392-396,464-480`, `src/ui/dialogs/update_dialog.py:186`
- Test: `tests/test_updater_platform.py`

**Interfaces:**
- Produces: `select_release_asset(assets: list[dict], platform: str) -> dict | None` — `win32` için ilk `.exe`, `darwin` için ilk `.dmg`, diğerleri `None`. `default_installer_name(version: str, platform: str) -> str` — `AuraPDF_<v>_Setup.exe` / `AuraPDF_<v>.dmg`.
- `launch_installer(path)`: darwin'de `subprocess.Popen(["open", path])` ve uygulamadan çıkış; win32 aynen.

- [ ] **Step 1: Testleri yaz**

```python
ASSETS = [{"name": "AuraPDF_Pro v2.4.dmg"}, {"name": "AuraPDF_Pro v2.4.exe"}]
def test_select_exe_on_windows(): assert select_release_asset(ASSETS, "win32")["name"].endswith(".exe")
def test_select_dmg_on_mac():     assert select_release_asset(ASSETS, "darwin")["name"].endswith(".dmg")
def test_no_matching_asset():     assert select_release_asset([{"name": "x.exe"}], "darwin") is None
def test_default_names():
    assert default_installer_name("2.4", "darwin") == "AuraPDF_2.4.dmg"
    assert default_installer_name("2.4", "win32") == "AuraPDF_2.4_Setup.exe"
def test_launch_dmg_uses_open(monkeypatch, tmp_path): # Popen yakalanır, ["open", path] beklenir
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula.** `UpdateChecker.run` döngüsü `select_release_asset(assets, sys.platform)` kullanır; SHA-256 ve güvenilir URL kontrolleri aynen kalır.
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Commit** — `feat(macos): download and open dmg updates on macos`

### Task 7: Çark izin denemesi (geçit — kod yazılmaz)

**Files:**
- Create (geçici, commit edilmez): scratchpad'de `wheel_probe.py`

Amaç: Quartz okumalarının ad-hoc imzalı paketlenmiş uygulamada izin istemeden çalıştığını göstermek. Terminalden çalıştırma yetmez (Terminal'in izinlerini devralır).

- [ ] **Step 1: Deneme betiği.** 100 ms'de bir şunları bir log dosyasına yazan küçük bir PyQt6 uygulaması: `CGEventSourceButtonState(kCGEventSourceStateCombinedSessionState, kCGMouseButtonLeft)`, `CGEventSourceFlagsState(...)` içindeki Control/Option bitleri, imleç konumundaki en üst pencerenin `kCGWindowOwnerName` değeri (`CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly, kCGNullWindowID)`), ve imleç altında açılan küçük bir pencereye Finder'dan bırakılan dosyanın yolu.
- [ ] **Step 2: PyInstaller ile `--windowed` `.app` yap, `codesign --force --deep -s -` ile imzala, Finder'dan aç.**
- [ ] **Step 3: Kullanıcıyla birlikte doğrula:** Control+Option basılıyken Finder'dan ve masaüstünden bir PDF sürükle. Beklenen: hiçbir izin penceresi çıkmaz; log'da sol düğme `True`, Control/Option bitleri açık, sahip `Finder`, bırakılan yol doğru.
- [ ] **Step 4: Karar.** Hepsi geçerse Task 8'e geç. Herhangi biri izin isterse veya boş dönerse dur ve kullanıcıya sonucu ve seçenekleri sun (spec §7.2).

### Task 8: macOS sürükle-bırak çarkı

**Files:**
- Create: `src/core/platform/wheel_input_mac.py`, `src/core/platform/launch_agent.py`
- Modify: `src/core/drag_wheel_service.py` (`trigger_active`, `_key_down` kullanımı, `_cursor_root_window_class` kullanımı, `allow_foreground`, `set_autostart`/`is_autostart_enabled`, `helper_running`, `_acquire_single_instance_mutex`, `run_tray_app`), `src/ui/drag_wheel.py:99` (`force_foreground`), `src/core/i18n.py` (`@mac` varyantları)
- Test: `tests/test_drag_wheel_mac.py`

**Interfaces:**
- Consumes: `DragTracker` (değişmez), Task 3'ün `@mac` mekanizması.
- Produces (`wheel_input_mac.py`):
  - `left_button_down() -> bool`
  - `mac_trigger_active(trigger: str) -> bool` — `"ctrl_alt"` = fiziksel Control+Option, `"ctrl_shift"` = Control+Shift, `"middle"` = orta düğme.
  - `owner_at(windows: list[dict], x: float, y: float, own_pid: int) -> str` — saf fonksiyon: listeyi önden arkaya tarar, `kCGWindowBounds` noktayı içeren ve `kCGWindowOwnerPID != own_pid` olan ilk pencerenin `kCGWindowOwnerName` değerini döner.
  - `cursor_over_file_manager() -> bool` — `owner_at(...) == "Finder"`.
  - `activate_self() -> None` — `NSApplication.sharedApplication().activateIgnoringOtherApps_(True)`.
  - `set_accessory_mode() -> None` — `setActivationPolicy_(NSApplicationActivationPolicyAccessory)` (yardımcı Dock'ta görünmez).
- Produces (`launch_agent.py`): `LABEL = "com.aurapdf.pro.dragwheel"`; `agent_path() -> Path` (`~/Library/LaunchAgents/<LABEL>.plist`); `agent_plist(cmd: list[str]) -> dict` (`Label`, `ProgramArguments=cmd`, `RunAtLoad=True`, `ProcessType="Interactive"`); `is_enabled() -> bool`; `set_enabled(enabled: bool, cmd: list[str]) -> bool` (plistlib ile yazar/siler).
- `drag_wheel_service.py` macOS'ta: tek örnek kilidi `QLockFile` (`QStandardPaths` `CacheLocation`/`aurapdf_tray.lock`); `helper_running` aynı kilidi `tryLock(0)` ile yoklar; `spawn`'da `creationflags` yalnızca Windows'ta.
- `@mac` metinleri (TR ve EN, ikisine birden): `settings_drag_wheel_desc`, `tray_tooltip`, `wheel_cfg_trigger_ctrl_alt`, `wheel_cfg_trigger_ctrl_shift` ve i18n'de Windows / Gezgin / Explorer / kayıt defteri / "Windows ile başlat" geçen tüm çark ve tepsi anahtarları (`grep -nE "Gezgin|Explorer|Windows" src/core/i18n.py`). macOS metinleri "Control + Option", "Finder" ve "oturum açılışında başlat" der.

- [ ] **Step 1: Testleri yaz**

```python
WINS = [
    {"kCGWindowOwnerPID": 999, "kCGWindowOwnerName": "AuraPDF",
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 200, "Height": 200}},
    {"kCGWindowOwnerPID": 50, "kCGWindowOwnerName": "Finder",
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 800, "Height": 600}},
]
def test_owner_skips_own_overlay(): assert owner_at(WINS, 10, 10, own_pid=999) == "Finder"
def test_owner_outside_all(): assert owner_at(WINS, 5000, 5000, own_pid=999) == ""
def test_agent_plist_contents():
    p = agent_plist(["/Applications/AuraPDF.app/Contents/MacOS/AuraPDF", "--tray"])
    assert p["Label"] == "com.aurapdf.pro.dragwheel" and p["RunAtLoad"] is True
    assert p["ProgramArguments"][-1] == "--tray"
def test_set_enabled_writes_and_removes(tmp_path, monkeypatch): ...  # agent_path tmp'ye yönlendirilir
def test_mac_trigger_mapping(monkeypatch):  # CGEventSourceFlagsState sahte bayraklarla yamalanır
    # Control+Option → ctrl_alt True; yalnız Command → False (Cmd, Control sayılmaz)
def test_wheel_strings_have_mac_variants_in_both_languages():
    for k in ("settings_drag_wheel_desc", "tray_tooltip", "wheel_cfg_trigger_ctrl_alt"):
        for lang in ("tr", "en"):
            assert f"{k}@mac" in LanguageManager.TRANSLATIONS[lang]
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula.** `drag_wheel_service.py`'de Windows fonksiyonları yerinde kalır; darwin dalları `wheel_input_mac`/`launch_agent`'a yönlendirir. `_poll` mantığı değişmez, yalnızca `left`, `allowed` ve tetikleyici değerleri platforma göre alınır. `run_tray_app` darwin'de önce `set_accessory_mode()`.
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Paketlenmiş uygulamada elle doğrula** (Task 9 sonrası tekrarlanır): Ayarlardan çark açılır, menü çubuğunda simge görünür, Finder'dan Control+Option ile PDF sürüklenince çark açılır, Birleştir/Böl/Word/PowerPoint/Excel dilimleri çalışır, AuraPDF kapalıyken de çalışır, oturum açılışında başlat seçeneği LaunchAgent'ı yazar/siler. `aurapdf-ui-verify` (8 tema, TR/EN).
- [ ] **Step 6: Commit** — `feat(macos): port drag-and-drop action wheel and tray helper to macos`

### Task 9: `.app` ve `.dmg` paketleme

**Files:**
- Modify: `build_setup.py`
- Create: `assets/app_icon.icns` (derleme sırasında `assets/app_icon_*.png` dosyalarından `sips` + `iconutil` ile üretilir ve commit edilir), `assets/mac/first_launch_tr_en.txt` (DMG'ye konan ilk açılış talimatı; uygulama içi metin olmadığı için i18n dışında, iki dil aynı dosyada)
- Test: `tests/test_build_macos.py`

**Interfaces:**
- Produces:
  - `mac_info_plist_overrides(version: str) -> dict` — `CFBundleIdentifier="com.aurapdf.pro"`, `CFBundleShortVersionString=version`, `CFBundleVersion=version`, `NSHighResolutionCapable=True`, `LSMinimumSystemVersion=<QtCore ikilisinin minos değeri>`, `CFBundleDocumentTypes=[{"CFBundleTypeName": "PDF Document", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Alternate", "LSItemContentTypes": ["com.adobe.pdf"]}]`.
  - `pyinstaller_data_arg(src: str, dest: str) -> str` — `f"{src}{os.pathsep}{dest}"` (Windows'taki `;` ayracı bu fonksiyona taşınır).
  - `build()` platformu algılar: win32 mevcut akış; darwin `build_macos()`.
  - `build_macos()`: PyInstaller (`--windowed --onedir --target-arch arm64 --osx-bundle-identifier com.aurapdf.pro --icon assets/app_icon.icns`, Windows'taki aynı `--collect-all`/`--hidden-import` listesi + `Quartz`, `AppKit`, `keyring.backends.macOS`) → `Info.plist`'e `mac_info_plist_overrides` birleştir → `codesign --force --deep --sign <AURAPDF_MAC_SIGN_IDENTITY veya ->` → `codesign --verify --deep --strict` → staging klasörü (`AuraPDF.app`, `Applications` sembolik bağı, ilk açılış dosyası) → `hdiutil create -volname AuraPDF -srcfolder <staging> -format UDZO -ov <çıktı>`.
  - Çıktı yolu `get_setup_target_info()`'dan gelir, uzantı `.dmg`.

- [ ] **Step 1: Testleri yaz**

```python
def test_plist_overrides():
    p = mac_info_plist_overrides("2.3.2")
    assert p["CFBundleIdentifier"] == "com.aurapdf.pro"
    assert p["CFBundleShortVersionString"] == "2.3.2"
    assert p["CFBundleDocumentTypes"][0]["LSItemContentTypes"] == ["com.adobe.pdf"]
def test_data_arg_uses_pathsep(): assert pyinstaller_data_arg("a", "b") == f"a{os.pathsep}b"
def test_windows_build_path_still_selected(monkeypatch): # sys.platform=win32 → build_windows çağrılır (yamalı)
```

- [ ] **Step 2: Başarısız olduğunu gör.**
- [ ] **Step 3: Uygula.** Mevcut Windows gövdesi `build_windows()` adıyla aynen taşınır.
- [ ] **Step 4: Testler + tüm set yeşil.**
- [ ] **Step 5: Gerçek derleme.** `.venv/bin/python build_setup.py` → `Kurulum/Pro/AuraPDF_Pro v2.3.2.dmg` oluşur; `codesign --verify --deep --strict dist/AuraPDF.app` sıfır döner; `lipo -archs dist/AuraPDF.app/Contents/MacOS/AuraPDF` → `arm64`.
- [ ] **Step 6: DMG'den kurulum denemesi.** DMG'yi aç, Applications'a sürükle, ilk açılışta Gatekeeper engeli → Sistem Ayarları → "Yine de Aç" ile açılır (talimat dosyasıyla aynı adımlar). Finder'da bir PDF → Bilgi Al → Birlikte Aç listesinde AuraPDF görünür, çift tıklamayla açılır (uygulama kapalıyken ve açıkken). Task 8 Step 5 burada tekrarlanır.
- [ ] **Step 7: Commit** — `feat(macos): build signed app bundle and dmg installer on macos`

### Task 10: Belgeler ve son doğrulama

**Files:**
- Modify: `AGENTS.md` (§7: macOS yürütücüsü `.venv/bin/python`, derleme çıktısı `.dmg`; §5: `aurapdf_pro_macos` dalı ve Windows'a birleştirme koşulu), `README.md` (macOS indirme, ilk açılış adımları, kaynaktan çalıştırma)

- [ ] **Step 1: Belgeleri güncelle.**
- [ ] **Step 2: Tüm testler.** `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests -q -p no:cacheprovider` → başarısız yok.
- [ ] **Step 3: Paketlenmiş uygulamada son tur** (`aurapdf-ui-verify`): 8 tema, TR/EN, Retina, kısayolların ⌘ ile çalışıp gösterilmesi, Cmd+, ayarları açar, Cmd+Q çıkar, AI anahtarı kaydedilip yeniden açılışta okunur (Keychain), güncelleme denetimi hata vermez.
- [ ] **Step 4: Windows doğrulama notu.** Kullanıcıya: dal `aurapdf_pro_windows`'a birleştirilmeden önce bir Windows makinede testler ve `build_setup.py` çalıştırılmalı.
- [ ] **Step 5: Commit** — `docs(macos): document macos build and first launch steps`
