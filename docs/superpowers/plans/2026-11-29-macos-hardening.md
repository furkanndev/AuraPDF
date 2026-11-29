# AuraPDF macOS Sağlamlaştırma Planı

Kaynak: macOS desteği sonrası yapılan çökme ve eksik denetimi (Opus ile bağımsız denetim + kendi
kök neden araştırmam). Her madde önce başarısız olan bir testle doğrulanır, sonra düzeltilir.
Windows davranışı değişmez (AGENTS.md).

## Kök neden araştırmasının sonucu (çökme)

Test setindeki "bellek temizliği sırasında segfault", yalnızca testlere özgü değil:
- Ana pencere (`viewer.py:324`), animasyon sistemi, çark ve bazı açılır pencereler kendilerini
  **uygulama genelinde** Python olay filtresi olarak kurar. PyQt her olayda `obj`'yi Python'a çevirir.
- Python'un döngüsel bellek temizliği sahipsiz bir pencere ağacını yok ederken Qt, alt pencereler için
  `Destroy` olayı gönderir. Python sarmalayıcısı zaten silinmiş bir alt pencere çevrilirken
  `sipQWidget::metaObject()` boş işaretçiye erişir ve süreç çöker.
- macOS çökme raporundaki yığın: `gc_collect_main → sipWrapper_dealloc → ~QWidget → deleteChildren →
  ~QWidget → sendEvent → sendThroughApplicationEventFilters → sipQMainWindow::eventFilter →
  sip_api_convert_from_type → SIGSEGV`.
- Doğrulama: çökmeyi her seferinde üreten eski kodda, bellek temizliği süresince uygulama filtreleri
  çıkarılıp sonra geri takılınca çökme 3/3 kayboldu.

## Görevler (öncelik sırasıyla)

1. **Çökme: bellek temizliği sırasında uygulama filtreleri.** `src/core/app_filter_guard.py`:
   uygulama genelindeki olay filtrelerini kaydeder; `gc.callbacks` ile temizlik başlarken (yalnızca
   ana iş parçacığında) filtreleri çıkarır, bitince aynı sırayla geri takar. `main()` ve `--tray`
   açılışında kurulur. `tests/conftest.py`'deki "her testten sonra gc.collect()" geçici çözümü
   kaldırılır, yerine aynı koruma kullanılır.
2. **Veri kaybı + Türkçe karakter bozulması: PDF'e yazılan metinler.** Platformdan bağımsız font
   çözücü (`src/core/platform/font_files.py`): macOS'ta `/System/Library/Fonts/Supplemental`,
   `/Library/Fonts`, `~/Library/Fonts`; Windows yolu aynen. Calibri/Segoe/Consolas gibi macOS'ta
   olmayanlar için Unicode yedeği (Arial Unicode). Kullanan yerler: doğrudan metin düzenleme, metin
   kutuları, tablolar, sayfa numarası, filigran, içerik düzenleyici. Doğrudan düzenlemede eski metin
   yalnızca yeni metin başarıyla eklenebilecekse silinir.
3. **Çökme: mikrofon.** `Info.plist`'e `NSMicrophoneUsageDescription`; kayıttan önce Qt mikrofon
   izni istenir; reddedilirse TR/EN mesaj.
4. **Çökme: çıkışta çalışan iş parçacıkları.** Ana pencere kapanırken sekmelerin sayfa çizim
   işçileri ve AI işçileri durdurulup beklenir.
5. **Bozuk özellik: dosya açma / klasörde gösterme.** `open_path()` ve `reveal_in_file_manager()`
   yardımcıları; kalan 5 `os.startfile` ve `explorer` çağrısı bunlara taşınır; macOS'ta
   "Finder'da Göster" metni; tüm `src/` için koruma testi.
6. **macOS girdi davranışı.** Trackpad ile ⌘+kaydırma yakınlaştırmasının birikimli çalışması ve
   iki parmakla yakınlaştırma; tam ekran için ⌃⌘F; Finder'dan dosya gelince pencerenin zorla
   büyütülmemesi; Mac "delete" (Backspace) tuşunun silme kısayollarında çalışması.
7. **Eksik entegrasyonlar.** macOS'ta Calibre (`ebook-convert`) yolları; güncelleyici DMG'yi açmadan
   önce çark yardımcısını kapatır; tek örnek kilidi sabit kullanıcı klasöründe.
8. **Görünüm.** `redo@mac` (⇧⌘Z), Consolas/Cascadia yerine Menlo, Windows'a özgü User-Agent,
   eklerde Windows ters bölü yollarının dosya adına indirgenmesi.

## Kapsam dışı (ayrı iş)

- Fiziksel yazdırma düzeni (çoklu sayfa / kitapçık / poster) tüm platformlarda eksik; büyük bir
  yeniden yazım gerektirir.
- Dönüştürme sürerken diyaloğun Esc ile gizlenmesi (çökme değil).
- macOS menüsünde "Hakkında" (uygulamada Hakkında penceresi yok).

## Durum (2026-11-29)

Tamamlandı: 1–8 (her biri önce başarısız olan bir testle). Ek olarak yapılanlar:
- Tek örnek kilidi ve yerel soket TMPDIR yerine `~/Library/Application Support/AuraPDF` içinde.
- Güncelleme DMG'si açılmadan önce eski çark yardımcısı kapatılır.
- Arayüz stili ve sabit genişlikli metin fontları macOS'ta Gill Sans / Avenir Next / Menlo.

Bilerek değiştirilmeyen: Windows tarayıcı kimliği taşıyan User-Agent (bazı servisler tarayıcı
benzeri kimlik bekleyebilir; macOS'ta işlevsel sorun yaratmıyor).

Açık kalan: kapsam dışı maddeler (yazdırma düzeni, dönüştürme sırasında Esc, "Hakkında" menüsü)
ve testlerin gerçek günlük klasörüne yazması.
