import os
import sys
import subprocess
import shutil
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.core.updater import CURRENT_VERSION

DIST_DIR = os.path.join(BASE_DIR, "dist")
BUILD_DIR = os.path.join(BASE_DIR, "build")
ICON_PATH = os.path.join(BASE_DIR, "app_icon.ico")
MAIN_SCRIPT = os.path.join(BASE_DIR, "main.py")
ISS_SCRIPT = os.path.join(BASE_DIR, "installer.iss")
KURULUM_DIR = os.path.join(BASE_DIR, "Kurulum")

# Uygulamanın çalışma anında gerçekten okuduğu varlık dosyaları.
# Thumbnail sağlayıcı DLL/EXE ve .pdb dosyaları pakete GİRMEZ: kurulum programı
# bunları ayrıca {app} klasörüne kopyalar (çift kopya ve ~20 MB şişme önlenir).
RUNTIME_ASSETS = [
    "app_icon.ico",
    "app_icon.png",
    "pdf_file.ico",
    "spin_up.png",
    "spin_down.png",
    "ocr/latin_PP-OCRv5_rec_mobile.onnx",  # Türkçe OCR modeli (src/core/ocr_engine.py)
]


def stage_runtime_assets() -> str:
    """Yalnızca çalışma anında gereken varlıkları geçici bir klasöre kopyalar."""
    stage_dir = os.path.join(BUILD_DIR, "_assets_stage")
    if os.path.isdir(stage_dir):
        shutil.rmtree(stage_dir, ignore_errors=True)
    os.makedirs(stage_dir, exist_ok=True)
    for name in RUNTIME_ASSETS:
        src = os.path.join(BASE_DIR, "assets", name)
        if os.path.isfile(src):
            dst = os.path.join(stage_dir, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        else:
            print(f"[UYARI] Varlik bulunamadi: {src}")
    return stage_dir


def sign_file(path: str) -> None:
    """İsteğe bağlı Authenticode imzalama.

    AURAPDF_SIGN_CERT (.pfx yolu) ve AURAPDF_SIGN_PASSWORD ortam değişkenleri
    tanımlıysa signtool ile imzalar. İmzasız dağıtım Windows SmartScreen
    uyarısına ve antivirüs yanlış pozitiflerine yol açar.
    """
    cert = os.environ.get("AURAPDF_SIGN_CERT", "").strip()
    if not cert or not os.path.isfile(cert):
        print(f"[BILGI] Kod imzalama atlandi (AURAPDF_SIGN_CERT tanimli degil): {os.path.basename(path)}")
        return
    signtool = os.environ.get("AURAPDF_SIGNTOOL", "").strip() or shutil.which("signtool.exe") or shutil.which("signtool")
    if not signtool:
        print("[UYARI] signtool bulunamadi; imzalama atlandi.")
        return
    cmd = [signtool, "sign", "/fd", "SHA256", "/f", cert,
           "/tr", os.environ.get("AURAPDF_TIMESTAMP_URL", "http://timestamp.digicert.com"), "/td", "SHA256"]
    pwd = os.environ.get("AURAPDF_SIGN_PASSWORD", "")
    if pwd:
        cmd += ["/p", pwd]
    cmd.append(path)
    res = subprocess.run(cmd)
    if res.returncode != 0:
        print(f"[HATA] Imzalama basarisiz: {path}")
        sys.exit(res.returncode)

# Masaüstü dizinini dinamik ve güvenli belirle
_desktop_candidates = [
    os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"),
    os.path.expanduser("~/Desktop"),
]
DESKTOP_DIR = next((d for d in _desktop_candidates if os.path.isdir(d)), _desktop_candidates[0])

ISCC_CANDIDATES = [
    os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Inno Setup 6\ISCC.exe"),
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
    shutil.which("ISCC.exe") or ""
]

def find_iscc():
    for c in ISCC_CANDIDATES:
        if c and os.path.isfile(c):
            return c
    return None

def get_current_git_branch() -> str:
    try:
        res = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                             cwd=BASE_DIR, capture_output=True, text=True)
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""

def get_setup_target_info() -> tuple[str, str, str]:
    """
    Aktif git branch'e ve CURRENT_VERSION'a göre hedef alt klasor (Basic / Pro),
    Inno Setup cikti dosya adi (OutputFileName) ve surumunu belirler.
    - Pro branch'inda ise: Kurulum/Pro/AuraPDF_Pro v<surum>.exe
    - Basic branch'inda ise: Kurulum/Basic/AuraPDF_Basic v<surum>.exe
    """
    branch = get_current_git_branch().lower()
    raw_ver = str(CURRENT_VERSION).strip()

    # Surum numarasini yakala (orn: '2.2.3', '1.1')
    digits = re.findall(r'\d+(?:\.\d+)*', raw_ver)
    ver_num = digits[0] if digits else "2.2.3"
    formatted_ver = f"v{ver_num}" if not ver_num.startswith("v") else ver_num

    if "basic" in branch or "basic" in raw_ver.lower():
        sub_folder = "Basic"
        output_filename = f"AuraPDF_Basic {formatted_ver}"
        version_str = f"Basic {formatted_ver}"
    else:
        # Varsayilan veya Pro
        sub_folder = "Pro"
        output_filename = f"AuraPDF_Pro {formatted_ver}"
        version_str = f"Pro {formatted_ver}"

    return sub_folder, output_filename, version_str

def pyinstaller_data_arg(src: str, dest: str) -> str:
    """PyInstaller --add-data değeri; ayırıcı platforma göre (Windows ';', macOS ':')."""
    return f"{src}{os.pathsep}{dest}"


# İki platformda da aynı olan PyInstaller bağımlılık argümanları
COMMON_PYINSTALLER_ARGS = [
    "--collect-submodules", "src",
    "--collect-all", "pdf2docx",
    "--collect-all", "docx",
    "--collect-all", "pymupdf",
    "--collect-all", "pptx",
    "--collect-all", "openpyxl",
    "--collect-all", "rapidocr_onnxruntime",
    "--collect-all", "onnxruntime",
    "--hidden-import", "PyQt6",
    "--hidden-import", "PyQt6.QtCore",
    "--hidden-import", "PyQt6.QtGui",
    "--hidden-import", "PyQt6.QtWidgets",
    "--hidden-import", "PyQt6.QtNetwork",
    "--hidden-import", "PyQt6.QtPrintSupport",
    "--hidden-import", "PyQt6.QtMultimedia",
    "--hidden-import", "PyQt6.QtMultimediaWidgets",
    "--hidden-import", "PyQt6.QtTextToSpeech",
    "--hidden-import", "pdf2docx",
    "--hidden-import", "docx",
    "--hidden-import", "pptx",
    "--hidden-import", "openpyxl",
    "--hidden-import", "fitz",
    "--hidden-import", "rapidocr_onnxruntime",
    "--hidden-import", "onnxruntime",
]


def build(skip_pyinstaller: bool = False):
    """Platforma göre kurulum paketi üretir: Windows'ta Setup.exe, macOS'ta .dmg."""
    if sys.platform == "darwin":
        build_macos(skip_pyinstaller=skip_pyinstaller)
    else:
        build_windows(skip_pyinstaller=skip_pyinstaller)


def build_windows(skip_pyinstaller: bool = False):
    branch_name = get_current_git_branch()
    sub_folder, output_filename, version_str = get_setup_target_info()
    target_kurulum_dir = os.path.join(KURULUM_DIR, sub_folder)

    print(f"Aktif Git Dali: {branch_name or 'Bilinmiyor'}")
    print(f"Hedef Kurulum Klasoru: {target_kurulum_dir}")
    print(f"Hedef Kurulum Paketi: {output_filename}.exe")

    exe_path = os.path.join(DIST_DIR, "AuraPDF", "AuraPDF.exe")
    if not skip_pyinstaller or not os.path.isfile(exe_path):
        print("=" * 60)
        print("1. PyInstaller ile AuraPDF.exe derleniyor...")
        print("=" * 60)

        pyinstaller_cmd = [
            sys.executable, "-m", "PyInstaller",
            "--name", "AuraPDF",
            "--onedir",
            "--windowed",
            "--noconfirm",
            "--clean",
            f"--icon={ICON_PATH}",
            f"--distpath={DIST_DIR}",
            f"--workpath={BUILD_DIR}",
            # Kaynak kod (.py ve __pycache__) veri olarak kopyalanmaz; modüller PyInstaller
            # tarafından derlenir. Yalnızca çalışma anında okunan dosyalar eklenir.
            f"--add-data={pyinstaller_data_arg(os.path.join(BASE_DIR, 'src', 'assets'), 'src/assets')}",
            f"--add-data={pyinstaller_data_arg(stage_runtime_assets(), 'assets')}",
            f"--add-data={pyinstaller_data_arg(ICON_PATH, '.')}",
            *COMMON_PYINSTALLER_ARGS,
            MAIN_SCRIPT
        ]

        print("Komut:", " ".join(pyinstaller_cmd))
        res = subprocess.run(pyinstaller_cmd, cwd=BASE_DIR)
        if res.returncode != 0:
            print("[HATA] PyInstaller derlemesi basarisiz oldu!")
            sys.exit(res.returncode)
    else:
        print("=" * 60)
        print("1. Mevcut AuraPDF.exe kullaniliyor (PyInstaller derlemesi atlandi)...")
        print("=" * 60)

    exe_path = os.path.join(DIST_DIR, "AuraPDF", "AuraPDF.exe")
    if not os.path.isfile(exe_path):
        print(f"[HATA] Beklenen exe bulunamadi: {exe_path}")
        sys.exit(1)
    sign_file(exe_path)

    print("\n" + "=" * 60)
    print("2. Inno Setup ile Setup.exe olusturuluyor...")
    print("=" * 60)

    iscc_path = find_iscc()
    if not iscc_path:
        print("[HATA] Inno Setup derleyicisi (ISCC.exe) bulunamadi!")
        sys.exit(1)

    print(f"ISCC Yolu: {iscc_path}")
    os.makedirs(target_kurulum_dir, exist_ok=True)

    iscc_cmd = [
        iscc_path,
        f"/DMyAppVersion={version_str}",
        f"/DOutputFileName={output_filename}",
        f"/DOutputDir={target_kurulum_dir}",
        f"/DMyAppIcon={ICON_PATH}",
        ISS_SCRIPT
    ]
    print("Komut:", " ".join(iscc_cmd))
    success = False
    import time
    for attempt in range(1, 4):
        res = subprocess.run(iscc_cmd, cwd=BASE_DIR)
        if res.returncode == 0:
            success = True
            break
        print(f"[UYARI] Inno Setup derlemesi basarisiz oldu (Deneme {attempt}/3), 2 saniye sonra tekrar deneniyor...")
        time.sleep(2)
    if not success:
        print("[HATA] Inno Setup derlemesi tum denemelere ragmen basarisiz oldu!")
        sys.exit(1)

    setup_filename = f"{output_filename}.exe"
    setup_src = os.path.join(target_kurulum_dir, setup_filename)
    if not os.path.isfile(setup_src):
        alt_root_setup = os.path.join(KURULUM_DIR, setup_filename)
        if os.path.isfile(alt_root_setup):
            shutil.move(alt_root_setup, setup_src)
        else:
            print(f"[HATA] Beklenen setup bulunamadi: {setup_src}")
            sys.exit(1)

    sign_file(setup_src)

    target_desktop = os.path.join(DESKTOP_DIR, os.path.basename(setup_src))
    try:
        if os.path.isdir(DESKTOP_DIR):
            shutil.copyfile(setup_src, target_desktop)
            print(f"Masaustune de kopyalandi: {target_desktop}")
            try:
                import ctypes
                ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
            except Exception:
                pass
    except Exception as e:
        print("Desktop kopyalama uyarisi:", e)

    size_mb = os.path.getsize(setup_src) / (1024 * 1024)
    print("\n" + "=" * 60)
    print(f"[BASARILI] {os.path.basename(setup_src)} basariyla olusturuldu! ({size_mb:.2f} MB)")
    print(f"Hedef Kurulum Dosyasi: {setup_src}")
    print("=" * 60)

# =============================================================================== macOS
MAC_BUNDLE_ID = "com.aurapdf.pro"
MAC_ICON_PATH = os.path.join(BASE_DIR, "assets", "app_icon.icns")
MAC_ICON_SOURCE = os.path.join(BASE_DIR, "assets", "app_icon_1024.png")
MAC_FIRST_LAUNCH = os.path.join(BASE_DIR, "assets", "mac", "first_launch_tr_en.txt")
MAC_MIN_FALLBACK = "14.0"


def parse_minos(otool_text: str):
    """`otool -l` çıktısındaki LC_BUILD_VERSION komutunun asgari macOS sürümünü döner."""
    m = re.search(r"cmd LC_BUILD_VERSION.*?minos\s+([\d.]+)", otool_text, re.S)
    return m.group(1) if m else None


def qt_min_macos() -> str:
    """Paketlenen Qt'nin desteklediği en düşük macOS sürümü (uygulamanın asgari sürümü de budur)."""
    try:
        import PyQt6
        root = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6", "lib", "QtCore.framework")
        for dp, _dns, fs in os.walk(root):
            if "QtCore" in fs and not os.path.islink(os.path.join(dp, "QtCore")):
                out = subprocess.run(["otool", "-l", os.path.join(dp, "QtCore")],
                                     capture_output=True, text=True).stdout
                return parse_minos(out) or MAC_MIN_FALLBACK
    except Exception:
        pass
    return MAC_MIN_FALLBACK


def numeric_version() -> str:
    digits = re.findall(r"\d+(?:\.\d+)*", str(CURRENT_VERSION))
    return digits[0] if digits else "0"


def mac_info_plist_overrides(version: str, min_macos: str) -> dict:
    return {
        "CFBundleIdentifier": MAC_BUNDLE_ID,
        "CFBundleName": "AuraPDF",
        "CFBundleDisplayName": "AuraPDF",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": min_macos,
        "LSApplicationCategoryType": "public.app-category.productivity",
        # Sesli not kaydı: açıklama olmadan mikrofona erişen uygulamayı macOS sonlandırır
        "NSMicrophoneUsageDescription": "AuraPDF, belgelere sesli not kaydetmek için mikrofonu kullanır. "
                                        "AuraPDF uses the microphone to record voice notes in documents.",
        "CFBundleDocumentTypes": [{
            "CFBundleTypeName": "PDF Document",
            "CFBundleTypeRole": "Editor",
            "LSHandlerRank": "Alternate",
            "LSItemContentTypes": ["com.adobe.pdf"],
        }],
    }


def dmg_output_path() -> str:
    sub_folder, output_filename, _version_str = get_setup_target_info()
    return os.path.join(KURULUM_DIR, sub_folder, f"{output_filename}.dmg")


def ensure_mac_icon() -> str:
    """assets/app_icon.icns yoksa 1024 px PNG'den sips + iconutil ile üretir."""
    if os.path.isfile(MAC_ICON_PATH):
        return MAC_ICON_PATH
    iconset = os.path.join(BUILD_DIR, "app_icon.iconset")
    shutil.rmtree(iconset, ignore_errors=True)
    os.makedirs(iconset)
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            px = size * scale
            name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
            subprocess.run(["sips", "-z", str(px), str(px), MAC_ICON_SOURCE, "--out",
                            os.path.join(iconset, name)], check=True, capture_output=True)
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", MAC_ICON_PATH], check=True)
    return MAC_ICON_PATH


def mac_sign(app_path: str) -> None:
    """Uygulamayı imzalar. Varsayılan ad-hoc imza ("-"): Apple Silicon'da çalışmak için zorunludur
    ama Apple onayı (notarization) yerine geçmez. AURAPDF_MAC_SIGN_IDENTITY ile Developer ID verilebilir."""
    identity = os.environ.get("AURAPDF_MAC_SIGN_IDENTITY", "").strip() or "-"
    cmd = ["codesign", "--force", "--deep", "--sign", identity]
    if identity != "-":
        cmd += ["--options", "runtime", "--timestamp"]
    subprocess.run(cmd + [app_path], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app_path], check=True)
    print(f"[BILGI] Imza: {'ad-hoc' if identity == '-' else identity}")


def build_macos(skip_pyinstaller: bool = False):
    import plistlib

    version = numeric_version()
    out_dmg = dmg_output_path()
    app_path = os.path.join(DIST_DIR, "AuraPDF.app")
    print(f"Aktif Git Dali: {get_current_git_branch() or 'Bilinmiyor'}")
    print(f"Hedef Kurulum Paketi: {out_dmg}")

    if not skip_pyinstaller or not os.path.isdir(app_path):
        print("=" * 60)
        print("1. PyInstaller ile AuraPDF.app derleniyor...")
        print("=" * 60)
        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--name", "AuraPDF",
            "--onedir",
            "--windowed",
            "--noconfirm",
            "--clean",
            "--target-arch", "arm64",
            "--osx-bundle-identifier", MAC_BUNDLE_ID,
            f"--icon={ensure_mac_icon()}",
            f"--distpath={DIST_DIR}",
            f"--workpath={BUILD_DIR}",
            f"--specpath={BUILD_DIR}",
            f"--add-data={pyinstaller_data_arg(os.path.join(BASE_DIR, 'src', 'assets'), 'src/assets')}",
            f"--add-data={pyinstaller_data_arg(stage_runtime_assets(), 'assets')}",
            *COMMON_PYINSTALLER_ARGS,
            "--hidden-import", "Quartz",
            "--hidden-import", "AppKit",
            "--hidden-import", "Foundation",
            "--collect-submodules", "keyring",
            "--copy-metadata", "keyring",
            MAIN_SCRIPT,
        ]
        res = subprocess.run(cmd, cwd=BASE_DIR)
        if res.returncode != 0:
            print("[HATA] PyInstaller derlemesi basarisiz oldu!")
            sys.exit(res.returncode)

    if not os.path.isdir(app_path):
        print(f"[HATA] Beklenen uygulama bulunamadi: {app_path}")
        sys.exit(1)

    print("2. Info.plist guncelleniyor ve imzalaniyor...")
    plist_path = os.path.join(app_path, "Contents", "Info.plist")
    with open(plist_path, "rb") as f:
        info = plistlib.load(f)
    info.update(mac_info_plist_overrides(version, qt_min_macos()))
    with open(plist_path, "wb") as f:
        plistlib.dump(info, f)
    mac_sign(app_path)

    print("3. DMG olusturuluyor...")
    stage = os.path.join(BUILD_DIR, "_dmg_stage")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    shutil.copytree(app_path, os.path.join(stage, "AuraPDF.app"), symlinks=True)
    os.symlink("/Applications", os.path.join(stage, "Applications"))
    if os.path.isfile(MAC_FIRST_LAUNCH):
        shutil.copy2(MAC_FIRST_LAUNCH, os.path.join(stage, "İlk Açılış - First Launch.txt"))
    os.makedirs(os.path.dirname(out_dmg), exist_ok=True)
    tmp_dmg = out_dmg + ".tmp_save.dmg"
    subprocess.run(["hdiutil", "create", "-volname", "AuraPDF", "-srcfolder", stage,
                    "-format", "UDZO", "-ov", tmp_dmg], check=True)
    os.replace(tmp_dmg, out_dmg)

    size_mb = os.path.getsize(out_dmg) / (1024 * 1024)
    print("\n" + "=" * 60)
    print(f"[BASARILI] {os.path.basename(out_dmg)} olusturuldu ({size_mb:.2f} MB)")
    print(f"Hedef: {out_dmg}")
    print("=" * 60)


if __name__ == "__main__":
    skip_py = "--iss-only" in sys.argv or "--no-pyinstaller" in sys.argv
    build(skip_pyinstaller=skip_py)
