"""
AuraPDF - macOS sürükle-bırak tekerleği girdi kaynakları
========================================================
Windows sürümü gibi sistem kancası kullanılmaz: tuş/fare durumu ve imlecin altındaki
pencere yoklanır. Kullanılan Quartz çağrıları Erişilebilirlik, Giriş İzleme veya Ekran
Kaydı izni gerektirmez (ad-hoc imzalı paketle doğrulandı).

Tetikleyiciler uygulamanın genel Ctrl -> Command eşlemesini izler:
  "ctrl_alt"   -> Command + Option
  "ctrl_shift" -> Command + Shift
  "middle"     -> orta fare düğmesi
Control tuşu kullanılmaz: macOS'ta Control + tıklama sağ tık (bağlam menüsü) demektir.
"""

import os
from typing import Iterable, Optional

# CGEventFlags maskeleri (Quartz sabitleriyle aynı değerler; testler Quartz olmadan çalışsın diye burada)
MASK_SHIFT = 1 << 17
MASK_CTRL = 1 << 18
MASK_ALT = 1 << 19
MASK_CMD = 1 << 20

FILE_MANAGER_OWNER = "Finder"


def trigger_from_state(trigger: str, flags: int, middle_down: bool) -> bool:
    """Yoklanan değiştirici bayrakları ve orta düğme durumundan tetikleyicinin basılı olup olmadığını döner."""
    if trigger == "middle":
        return bool(middle_down)
    if not flags & MASK_CMD:
        return False
    if trigger == "ctrl_shift":
        return bool(flags & MASK_SHIFT)
    return bool(flags & MASK_ALT)


def owner_at(windows: Iterable[dict], x: float, y: float, own_pid: int, desktop_layer: Optional[int]) -> str:
    """Noktanın altındaki en üstteki normal pencerenin (veya masaüstünün) sahibinin adı.

    Liste önden arkaya sıralıdır. Yalnızca normal pencereler (katman 0) ve masaüstü simgeleri
    katmanı dikkate alınır; Dock'un ekranı kaplayan görünmez penceresi, menü çubuğu ve sürükleme
    görüntüsü gibi üst katmanlar ile AuraPDF'in kendi pencereleri atlanır."""
    for win in windows:
        layer = win.get("kCGWindowLayer", 0)
        if layer != 0 and layer != desktop_layer:
            continue
        if win.get("kCGWindowOwnerPID") == own_pid:
            continue
        b = win.get("kCGWindowBounds") or {}
        bx, by = b.get("X", 0), b.get("Y", 0)
        if bx <= x < bx + b.get("Width", 0) and by <= y < by + b.get("Height", 0):
            return str(win.get("kCGWindowOwnerName") or "")
    return ""


def _source_state():
    import Quartz
    return Quartz, Quartz.kCGEventSourceStateCombinedSessionState


def left_button_down() -> bool:
    try:
        Quartz, state = _source_state()
        return bool(Quartz.CGEventSourceButtonState(state, Quartz.kCGMouseButtonLeft))
    except Exception:
        return False


def mac_trigger_active(trigger: str) -> bool:
    try:
        Quartz, state = _source_state()
        flags = int(Quartz.CGEventSourceFlagsState(state))
        middle = bool(Quartz.CGEventSourceButtonState(state, Quartz.kCGMouseButtonCenter)) if trigger == "middle" else False
        return trigger_from_state(trigger, flags, middle)
    except Exception:
        return False


def cursor_over_file_manager(x: float, y: float) -> bool:
    """İmleç Finder penceresinin veya masaüstünün üzerinde mi? (koordinatlar: genel nokta)"""
    try:
        import Quartz
        windows = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID) or []
        desktop = Quartz.CGWindowLevelForKey(Quartz.kCGDesktopIconWindowLevelKey)
        return owner_at(windows, x, y, os.getpid(), desktop) == FILE_MANAGER_OWNER
    except Exception:
        return False


def activate_self() -> None:
    """Uygulamayı öne getirir (başka bir süreçten tetiklenen eylemlerde pencere görünsün)."""
    try:
        from AppKit import NSApplication
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    except Exception:
        pass


def set_accessory_mode() -> None:
    """Yardımcı süreç Dock'ta ve uygulama değiştiricide görünmez; yalnızca menü çubuğunda durur."""
    try:
        from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
        NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    except Exception:
        pass


_K_CORE_EVENT_CLASS = int.from_bytes(b"aevt", "big")
_K_AE_REOPEN_APPLICATION = int.from_bytes(b"rapp", "big")


def install_reopen_handler(callback):
    """macOS'un "yeniden aç" Apple olayını (Dock / Applications / Spotlight ile açma) `callback`'e bağlar.

    AppKit bu olayı uygulama açılışında kendisi kaydeder; bu yüzden olay döngüsü başladıktan sonra
    çağrılmalıdır. Yalnızca pencere göstermeyen yardımcı süreçte kullanılır. Dönen nesne canlı tutulmalıdır."""
    try:
        import objc
        from Foundation import NSAppleEventManager, NSObject
    except Exception:
        return None

    class _AuraReopenHandler(NSObject):
        def initWithCallback_(self, cb):
            self = objc.super(_AuraReopenHandler, self).init()
            if self is not None:
                self._cb = cb
            return self

        @objc.signature(b"v@:@@")
        def handleReopen_withReplyEvent_(self, event, reply):
            try:
                self._cb()
            except Exception:
                pass

    handler = _AuraReopenHandler.alloc().initWithCallback_(callback)
    NSAppleEventManager.sharedAppleEventManager().setEventHandler_andSelector_forEventClass_andEventID_(
        handler, b"handleReopen:withReplyEvent:", _K_CORE_EVENT_CLASS, _K_AE_REOPEN_APPLICATION)
    return handler
