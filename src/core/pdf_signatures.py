"""
AuraPDF - Dijital imza tespiti
==============================
AuraPDF kaydederken dosyayı baştan yazar. Sertifikalı dijital imza dosyanın baytlarını kapsadığı
için (/ByteRange) bu işlem imzayı geçersiz kılar; kaydetmeden önce kullanıcıyı uyarmak gerekir.
"""


def has_digital_signature(doc) -> bool:
    """Belgede atılmış (yalnızca alanı değil, değeri de olan) bir dijital imza varsa True."""
    if doc is None or not doc.is_pdf or doc.get_sigflags() <= 0:
        return False
    for xref in range(1, doc.xref_length()):
        try:
            if "/ByteRange" in doc.xref_object(xref, compressed=True):
                return True
        except Exception:
            continue
    return False
