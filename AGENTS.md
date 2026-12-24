# AuraPDF Proje İlkeleri, Kuralları ve Geliştirme Rehberi

Bu belge, AuraPDF projesinde kod yazan, hata gideren veya yeni özellik geliştiren tüm geliştiriciler ve AI agent'lar için bağlayıcı temel kuralları tanımlar.

---

## 1. Tema ve Görsel Bütünlük Kuralları
* **Tüm Temalarla Kusursuz Uyum:**
  * AuraPDF bünyesinde 8 tema yer alır (`dark`, `gray`, `emerald`, `purple`, `crimson`, `nord`, `vice_city`, `apple`).
  * Geliştirilen her yeni diyalog, pencere, açılır menü (popup) ve araç kutusu mutlaka tüm bu temalarla uyumlu olmalıdır.
  * Diyalog pencerelerinde `apply_dialog_theme(self, parent)` fonksiyonu kullanılmalıdır.
  * Sabit (hardcoded) ve temayı bozan arka plan/yazı renkleri yerine tema paletine duyarlı veya nötr/şeffaf stiller tercih edilmelidir.
* **Görsel Kalite ve Tipografi:**
  * Kenarlıklar, arka plan geçişleri ve yarı-saydam katmanlar modern işletim sistemi estetiğine (Windows 11 / macOS) uygun olmalıdır.
  * Odaklanma (focus), üzerine gelme (hover) ve devre dışı (disabled) durumları için görsel geri bildirim tanımlanmalıdır.

---

## 2. İkon ve Simge Kullanımı
* **Gereksiz Emoji Yasağı:**
  * Buton etiketlerinde, sekmelerde, araç çubuğunda, durum çubuklarında, hata veya bilgilendirme diyaloglarında gereksiz ve tutarsız emoji kullanımından kesinlikle kaçınılmalıdır.
* **Vektörel Çizim İkonları:**
  * Tüm simgeler `AuraIconFactory` (`src/ui/icons.py`) üzerinden `QPainterPath` / vektörel çizimle üretilmelidir.
  * Çizimler özgün olmalıdır. İstisna: kullanıcının onayladığı, MIT / ISC gibi izin veren lisanslı hazır setler; çizimleri ayrı dosyada tutulur (`src/ui/icon_pack_<ad>.py`) ve lisans bildirimi `THIRD_PARTY_NOTICES.txt` içine eklenir.
  * İkonlar açık ve koyu tema renklerine duyarlı olmalı, yüksek DPI (retina/ölçekli ekranlar) ekranlarda pikselleşmemelidir.

---

## 3. Çoklu Dil ve Yerelleştirme (i18n)
* **Sabit Metin (Hardcoded String) Yasağı:**
  * Kullanıcıya görünen hiçbir metin (pencere başlıkları, butonlar, ipuçları, hata mesajları vb.) doğrudan kod içerisine yazılmamalıdır.
  * Tüm metinler `LanguageManager.tr("anahtar")` çağrısı ile yerelleştirilmelidir.
* **TR - EN Tam Eşitlik:**
  * Yeni bir anahtar eklendiğinde hem Türkçe (`tr`) hem İngilizce (`en`) sözlüklerine aynı anda eklenmelidir.
  * İki sözlük arasındaki anahtar farkı (diff) daima `0` olmalıdır.

---

## 4. Mimari, Kaynak ve Bellek Güvenliği
* **Qt C++ Nesne Yaşam Döngüsü:**
  * `QTimer`, `QThread`, `QGraphicsItem` ve `QGraphicsProxyWidget` nesneleri silinirken veya sekme kapatılırken (`close_document`) silinmiş C++ nesnelerinden kaynaklanan `RuntimeError` riskine karşı korunmalıdır.
  * Zamanlayıcılar (`QTimer`) durdurulurken `try/except Exception` blokları kullanılmalıdır.
* **Asenkron İşlemler (Non-blocking UI):**
  * PDF sıkıştırma, OCR, sayfa dönüştürme ve parola kurtarma gibi CPU/G-Ç yoğun işlemler kesinlikle ana iş parçacığında (UI thread) çalıştırılmamalıdır; `QThread` ile arka planda yürütülmeli ve durum sinyallerle arayüze iletilmelidir.
* **Güvenli Dosya Kaydı:**
  * Dosyalar doğrudan üzerine yazılmak yerine geçici dosya (`.tmp_save`) oluşturulup başarı teyidinden sonra atomik olarak asıl dosyayla değiştirilmelidir.

---

## 5. Sürüm ve Branch Ayrımı
* **`aurapdf-basic-windows`:**
  * Standart, hızlı, bağımsız ve temel araçları eksiksiz barındıran tüketici/ofis sürümü.
  * Temel PDF okuma, not alma, çizim, AcroForms doldurma, PDF birleştirme/bölme/sıkıştırma, OCR ve sayfa yönetimi bu sürümün omurgasıdır.
* **`aurapdf_pro`** (GitHub'daki varsayılan dal):
  * Gelişmiş profesyonel ve kurumsal yetenekler (yapay zeka destekli belge analizi, e-imza / zaman damgası, ileri düzey toplu işleme vb.) bu dalda geliştirilir.
  * Windows ve macOS (Apple Silicon) aynı koddan çıkar; dallar işletim sistemine göre ayrılmaz. Platforma özel davranış `sys.platform` kontrolleri ve `src/core/platform/` modülleriyle ayrılır.
  * Bir platform için yapılan değişiklik diğer platformun davranışını bozmamalıdır; testler her iki platformda da geçmelidir.
  * Basic sürümdeki geliştirmeler Pro dalına aktarılabilir olmalı, kod tabanları uyumlu tutulmalıdır.

---

## 6. Commit Mesaj Standartları
Commit mesajları açık, anlaşılır ve Conventional Commits standardına uygun olmalıdır. Asla emoji içermemelidir. Yapay zeka araçları için `Co-Authored-By` satırı veya "Generated with" imzası eklenmemelidir; bu satırlar GitHub'da aracı katkıda bulunan olarak gösterir.

* **Format:** `<tip>(<kapsam>): <kısa açıklama>`
* **Kullanılacak Tipler:**
  * `feat`: Yeni bir kullanıcı özelliği eklendiğinde.
    * *Örnek:* `feat(compress): add background pdf compression with presets`
  * `fix`: Bir hata veya çökme giderildiğinde.
    * *Örnek:* `fix(timer): prevent runtimeerror on document close`
  * `refactor`: İşlevselliği değiştirmeden kod kalitesini artıran düzenlemeler.
    * *Örnek:* `refactor(forms): improve widget synchronization on save`
  * `style`: Mantıksal değişiklik içermeyen stil, tema ve UI düzenlemeleri.
    * *Örnek:* `style(ribbon): unify toolbar spacing and dark mode borders`
  * `i18n`: Çeviri anahtarları ve yerelleştirme düzeltmeleri.
    * *Örnek:* `i18n: add english translations for shortcuts guide`
  * `docs`: Dokümantasyon, kılavuz veya kural güncellemeleri.
    * *Örnek:* `docs: update AGENTS.md with architecture principles`
  * `chore`: Paketleme, derleme betikleri veya bağımlılık güncellemeleri.
    * *Örnek:* `chore(build): update inno setup script dependencies`

---

## 7. Çalışma Ortamı ve Dağıtım
* **Python Yürütücüsü (Windows):** `C:\Users\MRF4 ROG\AppData\Local\Microsoft\WindowsApps\python3.13.exe` (`python3.13`)
* **Python Yürütücüsü (macOS):** proje klasöründeki `.venv/bin/python` (Python 3.13, arm64). Testler: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests`
* **Sürüm Numarası:** Her sürüm güncellemesinde sürüm tam olarak `v0.0.1` artırılır (örn. `v2.2.5` → `v2.2.6`). Kullanıcı açıkça istemedikçe sürüm atlanmaz, orta veya büyük numara artırılmaz. Sürüm `src/core/updater.py`, `installer.iss` ve `README.md` içinde birlikte güncellenir.
* **Paketleme / Dağıtım:** `build_setup.py` çalıştırılarak aktif branch'e göre (`aurapdf-basic-windows` dalında `Kurulum\Basic\AuraPDF_Basic v<sürüm>.exe`, `aurapdf_pro` dalında Windows'ta `Kurulum\Pro\AuraPDF_Pro v<sürüm>.exe`) kurulum paketi oluşturulur.
* **macOS Paketleme:** aynı betik macOS'ta `dist/AuraPDF.app` (arm64, ad-hoc imzalı) ve `Kurulum/Pro/AuraPDF_Pro v<sürüm>.dmg` üretir. Developer ID ile imzalamak için `AURAPDF_MAC_SIGN_IDENTITY` ortam değişkeni kullanılır.
* **macOS Kuralları:** Sabit "Segoe" fontu yazılmaz (`src/core/platform/fonts.py`); kodda yazılı kısayol etiketleri `shortcut_label()` ile, çeviri metinlerindeki kısayollar `LanguageManager.tr()` ile otomatik olarak ⌘ ⌥ ⇧ simgelerine çevrilir; Windows'a özgü ifade içeren metinler için `<anahtar>@mac` varyantı TR ve EN sözlüklerine birlikte eklenir.

---

## 8. Kalite, Detay ve Telif Hakkı Standartları (Altın Kural)
* **En Güncel, Sorunsuz ve Detaylı Çözümler:**
  * Kullanıcının verdiği her talimatta geçici veya yüzeysel yamalar yerine; mimariyi, kullanıcı deneyimini (UX), kenar durumlarını (edge cases) ve işletim sistemi standartlarını bütünüyle kapsayan en detaylı ve en kusursuz çözüm üretilmelidir.
* **Telif Hakkı Güvencesi ve Özgünlük:**
  * İhtiyaç duyulduğunda en güncel teknik dokümantasyon, Qt standartları ve açık kaynak desenleri incelenebilir; ancak projeye eklenen tüm kod, algoritma ve tasarımlar kesinlikle telif hakkı ihlali içermeyen, bağımsız ve AuraPDF mimarisine özgü temiz çözümler olmalıdır.
* **Bütüncül Deneyim ve Eksiksiz Tamamlama:**
  * Fare etkileşimleri (boş alana tıklama ile seçimi temizleme, kutu ile çoklu seçim, sürükle-bırak yerleşim göstergeleri, interaktif tutamaçlar ve imleç değişimleri), klavye kısayolları, asenkron iş parçacıkları ve tema uyumu tam bir bütünlük içinde eksiksiz çalışmalıdır.

---

## 9. Korunan Çözümler ve Değişiklik Disiplini
Bu bölüm, bu projede çalışan tüm yapay zeka araçları (Claude, Codex, Gemini / Antigravity, Cursor, Copilot vb.) için geçerlidir. Amaç, bir aracın yaptığı düzeltmenin başka bir araç tarafından sessizce geri alınmasını önlemektir.

* **Değiştirmeden Önce Oku:**
  * Bir dosyayı değiştirmeden önce ilgili kod için `git log` geçmişine bakılmalı ve kodun neden öyle yazıldığı anlaşılmalıdır.
  * Hata düzeltme veya özellik işine başlarken `aurapdf-safe-change` skill'i (`.claude/skills/aurapdf-safe-change/SKILL.md`) izlenmelidir.
* **Kapsamı Dar Tut:**
  * Yalnızca istenen iş için gereken satırlar değiştirilmelidir. İstenmeden toplu biçimlendirme, yeniden adlandırma, taşıma veya yeniden yazma yapılmamalıdır.
  * Çalışan bir çözüm, daha "temiz" görünüyor diye değiştirilmemelidir.
* **Koruma Testlerine Dokunma:**
  * Kırılan bir koruma testi, kodda sorun olduğunu gösterir. Test gevşetilmemeli, silinmemeli veya atlanmamalıdır.
  * Bir testin gerçekten değişmesi gerekiyorsa önce gerekçesi kullanıcıya açıklanıp onay alınmalıdır.
* **Korunan Davranışı Değiştirme:**
  * Aşağıdaki tablodaki bir davranış, kullanıcı açıkça istemedikçe değiştirilmemelidir. Geri alma veya değiştirme gerekiyorsa önce kullanıcıya sorulmalıdır.
  * Her yeni kritik düzeltmede bu hatayı yakalayan test yazılmalı ve tabloya bir satır eklenmelidir.
* **Çalışma Ağaçlarına Saygı:**
  * Commit edilmemiş iş `git checkout`, `git restore`, `git reset --hard` veya `git clean` ile silinmemelidir.
  * Başka bir worktree'nin dosyaları düzenlenmemelidir. Aranan özellik bu dalda yoksa önce `git worktree list` ile diğer çalışma ağaçlarına bakılmalıdır.
* **Dürüst Raporlama:**
  * Test edilmeyen bir değişiklik "çalışıyor" diye raporlanmamalıdır. Çalıştırılamayan kontroller kullanıcıya açıkça bildirilmelidir.

### Korunan Çözümler Tablosu
| Davranış | Konum | Koruma |
| --- | --- | --- |
| İkon seti kartında ad üst satırda, ikonlar alt satırdadır; her genişlikte çakışmazlar. | `AuraIconSetGallery` (`src/ui/dialogs/settings_dialog.py`) | `tests/test_icon_sets.py` |
| Her ikon seti ayrı siluet üretir; galeri örnekleri birbirine benzemez ve kendi rengini korur. | `_ICON_SET_SHAPES`, `SAMPLES` | `tests/test_icon_sets.py` |
| İkon seti kodları (`modern`, `duotone`, `solid`, `badge`, `bold`, `sharp`, `classic`) saklı ayardır; görünen adlar yalnızca `i18n.py` içinden değişir. | `src/ui/icon_glyphs.py`, `src/core/i18n.py` | `tests/test_icon_sets.py` |
| Yeni sekmenin başlığı ilk açılıştan itibaren aktif temanın rengiyle çizilir. | `AuraTabItem` (`src/ui/aura_views.py`) | Görsel kontrol (offscreen test bu hatayı yakalamaz) |
| Sayfa stili penceresinde radyo düğmesi seçilince metni kırpılmaz; seçili ve seçili olmayan gösterge aynı boyuttadır. | `src/ui/dialogs/new_page_dialog.py` | `tests/test_ui_regressions.py` |
| PDF simgesi, Gezgin'in gerçekte kullandığı ProgID'ye (`AssocQueryString`, Windows 11'de `UserChoiceLatest`) göre belirlenir; AuraPDF varsayılan değilken ve kurulum kaydı yokken HKCU'ya ProgID yazılmaz; kaldırmada AuraPDF'i gösteren varsayılan uygulama seçimi silinir ve simge önbelleği yenilenir. | `src/core/shell_integration.py`, `installer.iss` | `tests/test_shell_integration.py` |
| Testler kullanıcının gerçek ayarlarını (kayıt defteri) okumaz veya değiştirmez; pytest, `QSettings`'i geçici INI'ye yönlendirir. | `tests/conftest.py` | `python -m pytest tests` sonrası ayarların aynı kalması |
| TR ve EN sözlükleri eştir; koddaki anahtarlar sözlükte vardır; arayüzde gömülü Türkçe metin yoktur. | `src/core/i18n.py` | `tests/test_static_guards.py` |
| Silinmiş modüllere import ve sınıf içinde tekrar eden metot bulunmaz. | `src/`, `main.py` | `tests/test_static_guards.py` |
| Yer imi ekleme, yeniden adlandırma ve düzenleme akışları temalı `AuraAddBookmarkDialog` kullanır; `QInputDialog.getText` kullanılmaz. | `src/document/tab_document.py`, `src/ui/widgets.py`, `src/ui/dialogs/media_dialogs.py` | `tests/test_static_guards.py` (`BookmarkThemeGuardTests`) |
| Tablo ekle penceresindeki renk ve şablon düğmeleri sabit renk yerine `_make_item_btn_style()` ile tema paletini kullanır. | `TableInsertDialog` (`src/ui/dialogs/media_dialogs.py`) | Görsel kontrol (offscreen test bu hatayı yakalamaz) |
| Metin kutusu köprü penceresi (hyperlink) sabit renkler yerine apply_dialog_theme ile 8 temanın paletini, vektörel ikonunu ve temalı butonlarını (PrimaryBtn, CancelBtn, DangerBtn) kullanır. | `AuraLinkInputDialog` (`src/ui/widgets.py`) | `tests/test_ui_regressions.py`, `tests/test_all_dialogs.py` |
| Metin kutuları, GIF/resimler, tablolar, ses ve video kartları; Ctrl+C / Ctrl+V ve sağ tık bağlam menüsüyle diğer sayfalara birebir koordinat ve özellikleri korunarak kopyalanıp yapıştırılabilir; aynı sayfada +15pt öteleme ile çoğaltılır. | `src/document/tab_document.py`, `src/document/media_items.py`, `src/ui/widgets.py`, `src/viewer.py` | `tests/test_copy_paste_items.py` |
| PDF sürüklenirken açılan eylem tekerleği (birleştir, böl, Word, PowerPoint, Excel, aç): uygulama içinde Ctrl, uygulama kapalıyken sistem tepsisi yardımcısı (`--tray`) ile varsayılan Ctrl+Alt; yardımcı kanca kullanmaz, yalnızca tuş durumunu yoklar ve yalnızca Gezgin/masaüstü üzerinde tetiklenir. Eylemler (3-8), sıra, tetikleyici (Ctrl+Alt, Ctrl+Shift, orta düğme) ve boyut Ayarlar > Genel > Özelleştir'den değişir; Alt+Shift dil değiştirme kısayolu olduğu için sunulmaz. AuraPDF her açılışta yardımcıyı geri getirir (`ensure_helper_running`). | `src/ui/drag_wheel.py`, `src/core/drag_wheel_service.py`, `src/core/drag_wheel_config.py`, `src/ui/dialogs/drag_wheel_settings_dialog.py`, `main.py`, `installer.iss` | `tests/test_drag_wheel_and_printer.py` |
| Yazdır penceresinde varsayılan sistem yazıcısı ilk sırada ve seçili gelir; "PDF Olarak Kaydet" listenin sonundadır. | `AuraPrintDialog._populate_printers` (`src/ui/dialogs/print_dialog.py`) | `tests/test_drag_wheel_and_printer.py` |
| `src/__init__.py`, PyMuPDF'in isteğe bağlı `pymupdf.layout` ve `pymupdf4llm` paketlerini yüklemesini engeller (onnxruntime/numpy nedeniyle açılışı saniyelerce uzatır); kaldırılmamalıdır. | `src/__init__.py` | `tests/test_startup_speed.py`, açılış süresi (`python -X importtime -c "import main"`) |
| Açılışta tema renkleri bileşenler kurulmadan önce belirlenir (`prime_startup_colors`) ve pencere kurulurken aynı stil ikinci kez uygulanmaz (`startup_styling`). | `src/ui/ui_style.py`, `src/viewer.py` | `tests/test_startup_speed.py` |
| Ctrl+C, PDF üzerinde fareyle seçilen metni kopyalar; seçili metin, son kullanılan metin kutusundan önceliklidir. Pencere kısayolu tuşu olay filtresinden önce yakaladığı için `copy_current_selection` çağrılır. | `src/viewer.py`, `src/document/tab_document.py` | `tests/test_text_selection_copy.py` |
| Hareketli araç çubuğunun (üst/sol/sağ/serbest) konumu arayüz stili başına saklanır (`capsule_dock_style_<stil>`); stil varsayılanı yalnızca kayıt yoksa uygulanır. | `_remember_capsule_dock`, `_saved_style_dock`, `_apply_interface_layout` (`src/viewer.py`) | `tests/test_static_guards.py` (`ReportedIssueGuardTests`) |
| Bağımsız tekerlek, imleç pencere dışına çıkınca (`dragLeaveEvent`) kapanmaz; yalnızca fare düğmesi bırakılınca yardımcı kapatır. | `AuraDragWheelOverlay.dragLeaveEvent` (`src/ui/drag_wheel.py`) | `tests/test_drag_wheel_and_printer.py` |
| "Rozet" ve "Dolu Form" ikon setleri kaldırılmıştır; TTS başlığında "EMA AI" etiketi yoktur; gezinme ikonları (küçük resim, yer imi, ek, erişilebilirlik) renkli sette renklidir. | `src/ui/icon_glyphs.py`, `src/ui/aura_views.py` | `tests/test_static_guards.py` (`ReportedIssueGuardTests`) |
| Hazır "Phosphor İki Ton" seti (`phosphor`) `GLYPHS` içindeki her ikonu kapsar; `GLYPHS`'e eklenen her yeni ikonun karşılığı bu sete de eklenir. Çizimler açılışı yavaşlatmamak için yalnızca set kullanılınca yüklenir. | `pack_form` (`src/ui/icon_glyphs.py`), `src/ui/icon_pack_phosphor.py` | `tests/test_icon_sets.py` (`PhosphorPackTests`) |
| OCR'un okuduğu her satır, aranabilir PDF'e görünmez metin olarak ve kendi yerine yazılır (döndürülmüş sayfalar dahil); `insert_textbox` kullanılmaz, çünkü sığmayan satırı sessizce atlar. Zaten dijital metin olan yere ikinci kez yazılmaz; okunamayan sayfalar kullanıcıya bildirilir. | `add_invisible_text` (`src/core/ocr_layer.py`), `OCRWorker` (`src/ui/dialogs/pdf_ocr_dialog.py`) | `tests/test_ocr_text_layer.py` |
| OCR yalnızca `create_ocr_engine()` ile kurulur: pakete giren Latin modeli (`assets/ocr/`) ve ölçülerek seçilen "ı" / "İ" ağırlıkları Türkçe harfleri sağlar. RapidOCR'ın varsayılan modeli Türkçe harfleri tanımaz. | `src/core/ocr_engine.py`, `RUNTIME_ASSETS` (`build_setup.py`) | `tests/test_ocr_engine.py` |
| Kalıcı karartma görüntünün yalnızca kutunun altındaki piksellerini siler (`PDF_REDACT_IMAGE_PIXELS`); elle çizilen kutular her sayfa için ayrı saklanır ve döndürülmüş sayfada veya ortalanmış önizlemede de çizildiği yere uygulanır; üstveri temizliği XMP'yi ve özel alanları da siler; karartılmış kopya diskteki dosyadan değil ekrandaki belgeden üretilir. | `src/ui/dialogs/pdf_redaction_dialog.py` | `tests/test_redaction_dialog.py` |
| Dijital imzalı dosyanın üzerine sormadan kaydedilmez (kaydetme dosyayı baştan yazar ve imzayı bozar); kopya, üzerine yazma ve iptal seçenekleri sunulur. | `_perform_save` (`src/viewer.py`), `src/core/pdf_signatures.py` | `tests/test_signed_pdf_save.py` |
| Parolalı PDF, kaydedilince ve karartılmış kopyası alınınca parolalı kalır: belge özgün şifrelemesini taşıyorsa aynen korunur (iki parola ve izinler), taşımıyorsa açarken girilen parolayla yeniden şifrelenir ve kullanıcıya bir kez bildirilir. PyMuPDF `save()` / `tobytes()` varsayılanı şifrelemeyi sildiği için kaydetme `open_copy` + `save_options` ile yapılır. | `src/core/pdf_protection.py`, `_perform_save` (`src/viewer.py`) | `tests/test_data_safety.py` (`PasswordSurvivesSaveTests`) |
| Kurtarma anahtarı PDF'in yanına kendiliğinden yazılmaz; yerini kullanıcı seçer, vazgeçerse anahtar bir kez ekranda gösterilir. | `_pick_recovery_key_path` (`src/ui/dialogs/toolbox_dialogs.py`) | `tests/test_data_safety.py` (`RecoveryKeyTests`) |
| Kaydedilmemiş belgelerin kopyası dakikada bir kullanıcının uygulama verisi klasörüne yazılır (parolalı belge parolalı) ve çökmeden sonraki açılışta geri getirme önerilir; asıl dosyaya dokunulmaz. Otomatik kaydı yalnızca `main.py` başlatır; testler gerçek klasöre yazmaz. | `src/core/autosave.py`, `offer_recovery` (`src/viewer.py`), `main.py` | `tests/test_data_safety.py` (`RecoveryStoreTests`, `AutosaveTests`) |
| Belge metni, kullanıcı o belge için izin vermeden veya "her zaman izin ver" demeden Gemini'ye gönderilmez; `AuraAiWorker` varsayılanı `allow_cloud=False` değeridir. | `src/core/ai_assistant.py`, `_cloud_allowed` (`src/ui/dialogs/ai_assistant_dialog.py`) | `tests/test_data_safety.py` (`CloudConsentTests`) |
| Üst çubuktaki öğeler hiçbir pencere genişliğinde (en az 800) çakışmaz: çubuk daraldıkça kademe kademe sıkışır (arama, menü, aralıklar, modların tek düğmede toplanması); hiçbir işlev kaybolmaz. | `_apply_level`, `_fit_to_width` (`AuraHeaderBar`, `src/ui/aura_views.py`) | `tests/test_ui_layout.py` (`HeaderBarTests`) |
| Temalı pencereler, içindekiler ezilmeyecek kadar büyür ve ekranı aşmaz. Elle verilen `setMinimumSize`, Qt'nin içerik alt sınırını devre dışı bıraktığı için bu gereklidir. | `fit_dialog_to_content` (`src/ui/dialog_theme.py`) | `tests/test_ui_layout.py` (`DialogFitTests`) |

### Proje Skill'leri
| Skill | Ne zaman |
| --- | --- |
| `aurapdf-safe-change` | Kod değiştiren her görevden önce |
| `aurapdf-icons` | İkon, ikon seti veya galeri çalışmalarında |
| `aurapdf-ui-verify` | Arayüz değişikliğini bitirmeden önce |

Skill dosyaları `.claude/skills/<ad>/SKILL.md` altındadır. Skill mekanizması olmayan araçlar bu dosyaları doğrudan okuyup adımlarını izlemelidir.
| Fiziksel yazdırma, PDF olarak kaydet ile aynı yerleşimi (`compute_sheets` + `build_imposed_pdf`) kullanır: N-up, kitapçık ve poster sayfa düşürmez, özel ölçek uygulanır; yazdırma `PrintJobWorker` (QThread) içinde çalışır; "Özellikler..." panelinde seçilen ayarlar yazdırmada korunur. "Sığdır" tek sayfa yolu önceki çıktıyla birebir aynıdır. | `src/core/print_layout.py`, `src/ui/dialogs/print_dialog.py` | `tests/test_print_layout.py` |
