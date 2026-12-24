"""
AuraPDF - Kaydederken parola korumasını sürdürme
================================================
PyMuPDF bir belgeyi varsayılan olarak şifresiz yazar. Parolalı açılan belge, kullanıcı ayrıca
istemedikçe parolasız kaydedilmemelidir. Belge bellekte hâlâ özgün şifrelemesini taşıyorsa bu aynen
korunur (açma parolası, sahip parolası ve izinler). Filigran veya geri alma gibi belgeyi düz bayttan
yeniden açan işlemlerden sonra özgün şifreleme yoktur; belge, açarken girilen parolayla yeniden şifrelenir.
"""

from typing import Any, Dict, Tuple

import pymupdf as fitz

KEPT = ""
PASSWORD_ONLY = "protection_password_only"        # diğer parola (sahip / kurtarma anahtarı) artık geçerli değil
RESTRICTIONS_LOST = "protection_restrictions_lost"  # parolasız açılan belgenin izin kısıtları kalktı


def is_protected(doc) -> bool:
    return bool((doc.metadata or {}).get("encryption"))


def open_copy(doc, password: str = ""):
    """Belgenin bellekteki bağımsız kopyası; varsa özgün şifrelemesini taşır."""
    mode = fitz.PDF_ENCRYPT_KEEP if is_protected(doc) else fitz.PDF_ENCRYPT_NONE
    copy = fitz.open(stream=doc.tobytes(encryption=mode), filetype="pdf")
    if copy.needs_pass and not copy.authenticate(password):
        copy.close()
        raise ValueError("password")
    return copy


def save_options(copy, was_protected: bool, password: str) -> Tuple[Dict[str, Any], str]:
    """save()/tobytes() için şifreleme seçenekleri ve kullanıcıya gösterilecek notun çeviri anahtarı."""
    if is_protected(copy):
        return {"encryption": fitz.PDF_ENCRYPT_KEEP}, KEPT
    if not was_protected:
        return {}, KEPT
    if password:
        return {"encryption": fitz.PDF_ENCRYPT_AES_256, "user_pw": password, "owner_pw": password}, PASSWORD_ONLY
    return {}, RESTRICTIONS_LOST
