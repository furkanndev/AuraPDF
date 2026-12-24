"""
AuraPDF - OCR motoru
====================
RapidOCR'ın varsayılan modeli Çince ve İngilizce içindir; ş, ğ, ı ve İ harflerini tanımaz.
Bunun yerine pakete dahil edilen Latin alfabesi modeli (PP-OCRv5, Apache-2.0) kullanılır.
"""

import os

import numpy as np

from src.core.shell_integration import get_bundled_file_path

MODEL_FILE = os.path.join("ocr", "latin_PP-OCRv5_rec_mobile.onnx")

# Model bu iki harfi görüyor ama olasılığını çok düşük veriyor ve ağırlıksız hâlde hep "i" / "I" seçiyor.
# Gerçek "i" ve "I" harflerinde ise bu olasılık çok daha küçüktür. Ağırlıklar Türkçe ve İngilizce
# ağırlıklı yapay örneklerde ölçülerek seçildi: "ı"nın yaklaşık %90'ı, "İ"nin yaklaşık yarısı bulundu
# ve diğer dillerdeki örnekler değişmedi. Daha büyük ağırlıklar "i" ve "I" harflerini bozmaya başlar.
_LETTER_WEIGHTS = {"ı": 5000.0, "İ": 300.0}


class _TurkishLetterWeights:
    """Tanıma sonucunu metne çeviren adımdan önce Türkçe harflerin olasılığını ağırlıklandırır."""

    def __init__(self, decode):
        self._decode = decode
        self._columns = [(decode.character.index(c), w) for c, w in _LETTER_WEIGHTS.items() if c in decode.character]

    def __call__(self, preds, *args, **kwargs):
        preds = np.array(preds)
        for column, weight in self._columns:
            preds[..., column] = np.minimum(preds[..., column] * weight, 1.0)
        return self._decode(preds, *args, **kwargs)


def create_ocr_engine():
    """Türkçe destekli OCR motorunu kurar; model dosyası yoksa RapidOCR'ın varsayılanına döner."""
    from rapidocr_onnxruntime import RapidOCR

    model_path = get_bundled_file_path(MODEL_FILE)
    if not model_path:
        return RapidOCR()
    engine = RapidOCR(rec_model_path=model_path)
    try:
        try:
            recognizer = engine.text_recognizer
        except AttributeError:
            recognizer = engine.text_rec  # RapidOCR 1.4 sürümündeki adı
        recognizer.postprocess_op = _TurkishLetterWeights(recognizer.postprocess_op)
    except AttributeError as e:
        print("OCR harf ağırlıkları uygulanamadı:", e)  # iç yapı değişmişse OCR ağırlıksız çalışır
    return engine
