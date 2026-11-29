"""
AuraPDF - Kaydırma ve sıkıştırma ile yakınlaştırma
==================================================
Fare tekerleği her çentikte 120 birim gönderir; trackpad ve Magic Mouse ise çok sayıda küçük olay
ve parmak kalktıktan sonra "momentum" olayları gönderir. Her olayda bir adım yakınlaştırmak trackpad'de
yakınlaştırmayı sınıra fırlatır. Bu sınıf küçük değerleri biriktirip 120 birimde bir adım üretir
(fare tekerleğinde eski davranış aynen korunur) ve momentum olaylarını yok sayar.

İki parmakla sıkıştırma (macOS ZoomNativeGesture) için de ölçek değişimi biriktirilir.
"""

WHEEL_STEP = 120
PINCH_STEP = 0.08


class WheelZoomAccumulator:
    def __init__(self):
        self._wheel = 0
        self._pinch = 0.0

    def feed(self, delta: int, momentum: bool = False) -> int:
        """Kaydırma değeri ekler; yakınlaştırılacak adım sayısını döner (+ yakın, - uzak, 0 bekle)."""
        if momentum or not delta:
            return 0
        if (self._wheel > 0 > delta) or (self._wheel < 0 < delta):
            self._wheel = 0  # yön değişti
        self._wheel += delta
        steps = int(self._wheel / WHEEL_STEP)
        self._wheel -= steps * WHEEL_STEP
        return steps

    def feed_pinch(self, scale_delta: float) -> int:
        """Sıkıştırma ölçek değişimini ekler; adım sayısını döner."""
        if (self._pinch > 0 > scale_delta) or (self._pinch < 0 < scale_delta):
            self._pinch = 0.0
        self._pinch += scale_delta
        steps = int(self._pinch / PINCH_STEP)
        self._pinch -= steps * PINCH_STEP
        return steps
