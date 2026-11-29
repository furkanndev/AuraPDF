# AuraPDF Pro: macOS Desteği Tasarımı

Tarih: 2026-11-29
Dal: `aurapdf_pro_macos` (`aurapdf_pro_windows` @ `73e4361`, Pro v2.3.2 üzerinden açılır)

## 1. Amaç ve neden

AuraPDF Pro'nun aynı kod tabanından hem Windows'ta hem macOS'ta çalışması. macOS sürümü herkese
dağıtılacak: kullanıcı GitHub'dan bir `.dmg` indirip uygulamayı Applications klasörüne sürükleyerek
kurar. Windows'a gelen her yenilik macOS'a da kendiliğinden gelmeli; bu yüzden ayrı bir "macOS
çatalı" değil, ortak koda eklenen bir platform katmanı yapılır.

## 2. Hedefler

- Uygulama Apple Silicon Mac'te (arm64) açılır ve Windows'taki tüm özellikler çalışır.
- Sürükle-bırak çarkı ve arka plan yardımcısı ilk macOS sürümünde vardır.
- Mac kullanıcısına yabancı gelmez: kısayollar Cmd ile çalışır ve ⌘ ⌥ ⇧ ⌃ simgeleriyle gösterilir,
  macOS sistem fontu kullanılır, uygulama menüsünde Ayarlar (Cmd+,) ve Çık (Cmd+Q) bulunur,
  Finder'dan "Birlikte Aç" / çift tıklama ile PDF açılır.
- Şifreli ayarlar (API anahtarları vb.) macOS Anahtar Zinciri'nde (Keychain) saklanır.
- Güncelleyici macOS'ta `.dmg` indirir.
- Tek komutla `Kurulum/Pro/AuraPDF_Pro v<sürüm>.dmg` üretilir.
- Windows davranışı birebir korunur; dal ileride `aurapdf_pro_windows`'a birleştirilebilir durumda olur.

## 3. Hedef dışı (bu iş kapsamında yok)

- Intel Mac desteği / universal binary.
- Apple imzası ve notarization (Developer hesabı yok). Ad-hoc imza kullanılır; imzalama adımı
  ileride gerçek kimlikle değiştirilebilecek şekilde ayrı tutulur.
- Finder küçük resim / Quick Look eklentisi: macOS PDF küçük resimlerini zaten kendisi gösterir.
  Windows'taki küçük resim sağlayıcısının (`shell_integration.py`) macOS karşılığı yapılmaz.
- Mac App Store, iPadOS projesi, Basic sürüm (platform katmanı Basic'e sonradan aynı şekilde taşınabilir).

## 4. Anti-hedefler (çalışsa bile başarısızlık sayılır)

- Windows sürümünde herhangi bir davranış değişikliği veya gerileme.
- "Windows'tan taşınmış" hissi veren macOS sürümü: ekranda "Ctrl" yazması, Segoe yedeğine düşen
  fontlar, Cmd yerine Control isteyen kısayollar.
- Çarkın her güncellemede yeniden sistem izni istemesi.
- Kullanıcı görünür metinlerin sabit yazılması veya TR/EN anahtar farkı (AGENTS.md §3).

## 5. Kısıtlar

- Developer hesabı yok: uygulama ad-hoc imzalı olur, ilk açılışta Gatekeeper engeller. Kullanıcı
  Sistem Ayarları → Gizlilik ve Güvenlik → "Yine de Aç" yapmalıdır. Bu adım DMG içinde, README'de
  ve GitHub sürüm notunda kısa ve görselli anlatılır.
- Ad-hoc imzalı uygulamada macOS izinleri (Erişilebilirlik, Giriş İzleme) her güncellemede sıfırlanır.
  Bu yüzden çark, izin gerektirmeyen yöntemlerle yapılmalıdır (bkz. §7.2).
- Kod Python 3.12+ sözdizimi kullanıyor (iç içe aynı tırnaklı f-string'ler, örn. `src/viewer.py:5291`).
  Mevcut `.venv` Python 3.11 olduğu için uygulama bu Mac'te şu an açılmıyor. Python 3.13 (arm64)
  ile yeni bir sanal ortam kurulur. `.venv/` `.gitignore`'a eklenir.
- Windows burada test edilemez. Windows'a dokunan her değişiklik platform kontrolüyle ayrılır ve
  mevcut Windows kod yolu aynen korunur; dal `aurapdf_pro_windows`'a birleştirilmeden önce Windows'ta
  testler ve `build_setup.py` çalıştırılmalıdır.
- AGENTS.md kuralları geçerlidir: tema uyumu, `AuraIconFactory` ikonları, i18n, QThread, güvenli kayıt,
  emojisiz Conventional Commits.

## 6. Yaklaşımlar

| Yaklaşım | Artı | Eksi |
|---|---|---|
| **A. Ortak kod + platform katmanı (seçilen)** | Tek kod iki platformu üretir; Windows yenilikleri macOS'a kendiliğinden gelir. | İlk iş daha uzun; Windows'u bozmadığı ayrıca doğrulanmalı. |
| B. Ayrı macOS dalı, Windows kodunu doğrudan değiştirmek | İlk sürüm daha çabuk. | Kod ayrışır; her güncellemede çakışma çıkar. |
| C. Doğrudan `aurapdf_pro_windows`'a eklemek | Ek dal yok. | Yarım macOS işi Windows dalını riske atar. |

Kullanıcı A'yı seçti: amaç uygulamanın hem Windows'ta hem macOS'ta çalışması.

## 7. Tasarım

### 7.1 Platform katmanı

Windows'a özel kod, platforma göre seçilen küçük modüllere ayrılır. Mevcut Windows kodu taşınır,
yeniden yazılmaz. Ortak arayüz `src/core/platform/` altında toplanır (yer ve adlandırma uygulayıcının
kararı). Platforma özel her parça için:

| Alan | Windows (mevcut) | macOS (yeni) |
|---|---|---|
| Şifreli kayıt (`secure_store.py`) | DPAPI | Anahtar Zinciri. Var olan `read_secret`/`write_secret` arayüzü değişmez; mevcut düz metin değerler ilk okumada Keychain'e taşınır. |
| Günlük klasörü (`logger.py`) | `%LOCALAPPDATA%` | `~/Library/Logs/AuraPDF` |
| Dosya/URL açma (`media_items.py` `os.startfile`) | `os.startfile` | `QDesktopServices.openUrl` (her iki platformda da çalışır, tercihen ikisinde de bu kullanılır). |
| Dosya ilişkilendirme (`shell_integration.py`) | Registry | `Info.plist` `CFBundleDocumentTypes` ile PDF açabilen uygulama olarak kayıt. Ayarlardaki "varsayılan PDF uygulaması yap" seçeneği macOS'ta Launch Services ile çalışır; Windows'a özel kabuk temizliği seçenekleri macOS'ta gizlenir. |
| Güncelleyici (`updater.py`, `update_dialog.py`) | `.exe` indirir, çalıştırır | GitHub sürümünden `.dmg` varlığını seçer, indirir ve `open` ile açar; kullanıcı yeni sürümü Applications'a sürükler. Varlık seçimi platforma göre uzantıyla yapılır. |
| Tek örnek / dosya iletme (`main.py`) | `QLocalServer` | Aynı mekanizma. Ek olarak macOS, Finder'dan açılan dosyaları komut satırı yerine `QFileOpenEvent` ile gönderir; uygulama bu olayı yakalayıp dosyayı yeni sekmede açar (uygulama kapalıyken açılışta da). |

### 7.2 Sürükle-bırak çarkı (macOS)

Windows sürümü sistem kancası kullanmaz; tuş/fare durumunu zamanlayıcıyla yoklar. macOS sürümü
aynı tasarımı ve aynı `DragTracker` durum makinesini kullanır, yalnızca girdi kaynakları değişir:

- **Tuş ve fare durumu:** Quartz `CGEventSourceFlagsState` / `CGEventSourceButtonState`.
- **İmlecin altındaki pencere:** `CGWindowListCopyWindowInfo` ile pencere sahibi (Finder ve masaüstü).
- **Sürüklenen dosya:** sürükleme panosu (`NSPasteboard` drag panosu).
- **Yardımcı süreç:** aynı uygulama `--tray` ile başlar; menü çubuğunda simge olarak durur, Dock'ta
  görünmez. Tek örnek kilidi Windows mutex'i yerine yerel kilit/`QLocalServer` ile sağlanır.
- **Oturum açılışında başlatma:** Windows `Run` kaydı yerine `~/Library/LaunchAgents` altında bir
  LaunchAgent plist'i.
- **Tetikleyici:** varsayılan Control+Option (Windows'taki Ctrl+Alt'ın fiziksel karşılığı); orta
  düğme seçeneği aynen kalır. Ayarlar diyaloğu tuşları macOS simgeleriyle gösterir.
- Bu API'ler için `pyobjc` (yalnızca macOS'ta kurulan bağımlılık) kullanılır.

**Önce doğrulama denemesi:** Yukarıdaki üç okuma yolunun ad-hoc imzalı paketlenmiş uygulamada
Erişilebilirlik / Giriş İzleme / Ekran Kaydı izni istemeden çalıştığı, asıl kod yazılmadan önce
küçük bir denemeyle doğrulanır. Herhangi biri izin gerektirirse iş durur ve kullanıcıya seçenekler
sunulur (izin gerektirmeyen başka yol, izinle yaşamak, ya da tetikleyiciyi değiştirmek).

### 7.3 Kısayollar ve tuş adları

- Qt, macOS'ta `Ctrl` kısayollarını otomatik olarak Cmd'ye eşler (`ControlModifier` = ⌘). Kayıtlı
  kısayol metinleri ve kullanıcı ayarları değişmeden kalır; iki platform aynı ayar biçimini paylaşır.
- Ekranda gösterilen her kısayol (kısayollar diyaloğu, ipuçları, menüler, i18n metinlerindeki
  "Ctrl+..." ifadeleri) macOS'ta ⌘ ⌥ ⇧ ⌃ simgeleriyle gösterilir. Bunun için tek bir biçimlendirme
  yardımcısı kullanılır (`shortcut_helper.py`); i18n metinlerine gömülü kısayol adları bu yardımcıdan
  geçecek şekilde parametreleştirilir.
- Gerçek Control tuşunu kullanan özel durumlar (fare kısayolları, çark) ayrıca kontrol edilir.

### 7.4 Fontlar

45 yerde sabit "Segoe UI" (ve Segoe Script / Segoe UI Emoji) geçiyor. Bunlar tek bir font
yardımcısından gelen platform fontuna bağlanır: Windows'ta Segoe UI (değişmez), macOS'ta sistem
fontu (SF Pro). Stil sayfalarındaki (QSS) font adları da aynı kaynaktan üretilir.

### 7.5 macOS uygulama davranışı

- Uygulama menüsü: Hakkında, Ayarlar (Cmd+,), Gizle, Çık (Cmd+Q) — Qt menü rolleriyle.
- Son pencere kapandığında macOS alışkanlığına uyulup uyulmayacağı (uygulamanın Dock'ta açık kalması)
  uygulayıcının kararı; varsayılan öneri: pencere kapanınca uygulama kapanır (mevcut davranış).
- Tüm temalar, yüksek DPI (Retina) ve koyu/açık sistem görünümüyle uyum korunur.

### 7.6 Paketleme

- `build_setup.py` platformu algılar: Windows'ta mevcut akış (PyInstaller + Inno Setup) aynen kalır;
  macOS'ta:
  1. PyInstaller ile `AuraPDF.app` (arm64, `windowed`).
  2. `Info.plist`: paket kimliği, sürüm (`CURRENT_VERSION`), PDF belge türleri, Retina desteği,
     asgari macOS sürümü (kullanılan Qt sürümünün desteklediği en düşük sürüm), menü çubuğu
     yardımcısı için gerekli ayarlar.
  3. Uygulama ikonu `.icns` olarak mevcut ikondan üretilir.
  4. İmzalama: varsayılan ad-hoc (`codesign -s -`). Ortam değişkeni ile gerçek Developer ID kimliği
     ve notarization adımı ileride eklenebilir.
  5. `hdiutil` ile DMG: `AuraPDF.app`, Applications kısayolu ve "İlk açılış" talimatı.
  6. Çıktı: `Kurulum/Pro/AuraPDF_Pro v<sürüm>.dmg`.
- `AuraPDF.spec` platformdan bağımsız hale getirilir ya da her derlemede yeniden üretilir (şu an
  makineye özel mutlak yollar içeriyor ve `.gitignore`'da).

### 7.7 Geliştirme ortamı

- Python 3.13 arm64 ile `.venv` yeniden kurulur; `requirements.txt`'ye `pyobjc` bağımlılıkları
  `sys_platform == "darwin"` işaretiyle eklenir.
- AGENTS.md §7 ve README'ye macOS çalıştırma ve derleme adımları eklenir.

## 8. Test ve doğrulama

- Mevcut 30 test dosyası macOS'ta (`QT_QPA_PLATFORM=offscreen`) çalıştırılır; yalnızca Windows'ta
  anlamlı olan testler `sys.platform` ile atlanır, silinmez.
- Platform katmanının her macOS parçası için yeni testler (Keychain okuma/yazma, kısayol gösterimi,
  font seçimi, güncelleyici varlık seçimi, `QFileOpenEvent`, çark durum makinesi).
- Paketlenmiş `.app` gerçekten açılır; Finder'dan PDF çift tıklama, çark, tüm temalar ve
  TR/EN dil geçişi elle kontrol edilir (`aurapdf-ui-verify` adımları).
- Windows doğrulaması bu Mac'te yapılamaz; birleştirmeden önce Windows'ta yapılmalıdır.

## 9. Uygulayıcıya bırakılanlar

- Platform katmanının dosya yerleşimi ve adları.
- Keychain erişiminin kütüphanesi (`keyring` veya doğrudan `pyobjc` Security).
- Çarkın sürüklenen PDF'i tespit etmesinin ayrıntıları (Windows sürümüyle aynı davranışı vermesi şartıyla).
- Asgari macOS sürümünün kesin değeri.
- İşlerin sıralaması; ancak çark denemesi (§7.2) çark kodundan önce yapılır.

## 10. Benim kararlarım (kullanıcının onayına sunulur)

- Yalnızca Apple Silicon.
- Ad-hoc imza + DMG içinde ilk açılış talimatı.
- Finder küçük resim eklentisi yapılmaz.
- Çarkın macOS'taki varsayılan tetikleyicisi Control+Option.
- Kısayol ayarları iki platformda aynı biçimde saklanır, yalnızca gösterim değişir.
- Packaging için mevcut PyInstaller kullanılır.
- Paketleme `build_setup.py` içinde platforma göre ayrılır (ayrı bir betik değil).
- macOS ve Windows aynı sürüm numarasını kullanır ve aynı GitHub sürümünde (`Pro-v<sürüm>` etiketi)
  yan yana `.exe` ve `.dmg` olarak yayımlanır; güncelleyici kendi platformunun dosyasını seçer.
