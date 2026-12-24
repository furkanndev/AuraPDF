"""Veri ve güvenlik: parola korunur, kurtarma anahtarı PDF'in yanına bırakılmaz, çökmede iş kaybolmaz,
belge metni onaysız dışarı gönderilmez."""

import os
import sys
import tempfile
import unittest
from unittest import mock

import pymupdf as fitz
from PyQt6.QtCore import QPointF, QSettings
from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.autosave import RecoveryStore
from src.ui.dialogs import toolbox_dialogs


def make_pdf(user="", owner="", pages=2):
    doc = fitz.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 100), f"Sayfa {i + 1}")
    if not owner:
        return doc.tobytes()
    return doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=user, owner_pw=owner,
                       permissions=fitz.PDF_PERM_PRINT)


def text_of(path, password=""):
    with fitz.open(path) as doc:
        if password:
            doc.authenticate(password)
        return " ".join(page.get_text() for page in doc)


class FakePasswordDialog:
    recovered_file = None
    password = "kullanici"

    def __init__(self, *_args):
        pass

    def exec(self):
        return QDialog.DialogCode.Accepted

    def get_password(self):
        return self.password


class ViewerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.app.setQuitOnLastWindowClosed(False)
        from src.viewer import AuraPDFViewer
        recent = mock.patch.object(AuraPDFViewer, "add_to_recent_files")
        recent.start()
        cls.addClassCleanup(recent.stop)
        cls.viewer = AuraPDFViewer()

    @classmethod
    def tearDownClass(cls):
        cls.viewer.deleteLater()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.path = os.path.join(self.folder, "belge.pdf")
        for name in ("information", "warning", "critical"):
            patcher = mock.patch.object(QMessageBox, name)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        self.addCleanup(self._close_tabs)

    def _close_tabs(self):
        while self.viewer.tab_widget.count():
            self.viewer.tab_widget.widget(0).is_modified = False
            self.viewer.close_tab(0)

    def open(self, data):
        with open(self.path, "wb") as f:
            f.write(data)
        with mock.patch.object(toolbox_dialogs, "PDFPasswordDialog", FakePasswordDialog):
            self.viewer.add_pdf_tab(self.path)
        return self.viewer.get_current_tab_doc()


class PasswordSurvivesSaveTests(ViewerCase):
    def assert_password(self, password, expected, path=None):
        with fitz.open(path or self.path) as doc:
            self.assertTrue(doc.needs_pass, "dosya parolasız kaydedildi")
            self.assertEqual(bool(doc.authenticate(password)), expected)

    def test_both_passwords_survive_an_edit_and_save(self):
        tab = self.open(make_pdf("kullanici", "sahip"))
        tab.doc[0].insert_text((72, 200), "eklenen")
        self.viewer.save_pdf()
        self.critical.assert_not_called()
        self.assert_password("kullanici", True)
        self.assert_password("sahip", True)
        self.assert_password("yanlis", False)
        self.assertIn("eklenen", text_of(self.path, "kullanici"))

    def test_save_as_keeps_the_password(self):
        self.open(make_pdf("kullanici", "sahip"))
        target = os.path.join(self.folder, "yeni.pdf")
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(target, "")):
            self.viewer.save_as_pdf()
        self.assert_password("kullanici", True, target)

    def test_document_rebuilt_by_a_tool_is_encrypted_again_and_user_is_told(self):
        """Filigran, numaralandırma ve geri alma belgeyi düz bayttan yeniden açar."""
        tab = self.open(make_pdf("kullanici", "sahip"))
        tab.doc = fitz.open("pdf", tab.doc.tobytes())
        self.viewer.save_pdf()
        self.assert_password("kullanici", True)
        self.warning.assert_called_once()
        self.viewer.save_pdf()
        self.warning.assert_called_once()

    def test_permission_only_protection_survives(self):
        self.open(make_pdf("", "sahip"))
        self.viewer.save_pdf()
        with fitz.open(self.path) as doc:
            self.assertFalse(doc.needs_pass)
            self.assertFalse(doc.permissions & fitz.PDF_PERM_COPY)
            self.assertTrue(doc.authenticate("sahip"))

    def test_password_hint_survives(self):
        self.open(make_pdf("kullanici", "sahip") + b"\n%AuraPDF_Hint:aXB1Y3U=\n")
        self.viewer.save_pdf()
        self.assertEqual(toolbox_dialogs.extract_pdf_hint(self.path), "ipucu")

    def test_plain_document_stays_plain(self):
        self.open(make_pdf())
        self.viewer.save_pdf()
        with fitz.open(self.path) as doc:
            self.assertFalse(doc.needs_pass)
        self.warning.assert_not_called()

    def test_reload_from_disk_works_for_protected_files(self):
        tab = self.open(make_pdf("kullanici", "sahip"))
        with open(self.path, "wb") as f:
            f.write(make_pdf("kullanici", "sahip", pages=3))
        tab.reload_from_disk()
        self.assertEqual(len(tab.doc), 3)
        self.assertIn("Sayfa 3", tab.doc[2].get_text())
        with open(self.path, "wb") as f:
            f.write(make_pdf("baska", "baska2", pages=4))
        tab.reload_from_disk()  # parola değişmiş: ekrandaki belge kullanılabilir kalır
        self.assertEqual(len(tab.doc), 3)


class RecoveryKeyTests(ViewerCase):
    def encrypt(self, picked):
        self.open(make_pdf())
        dlg = toolbox_dialogs.PDFEncryptDialog(self.viewer)
        self.addCleanup(dlg.deleteLater)
        self.key = dlg.txt_recovery_key.text()
        dlg.txt_protect_pw.setText("parola")
        dlg.txt_protect_confirm.setText("parola")
        dlg.chk_gen_recovery.setChecked(True)
        dlg.chk_open_tab.setChecked(False)
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(picked, "")) as pick:
            dlg.execute_encrypt()
        self.critical.assert_not_called()
        return pick

    def files_with_key(self):
        found = []
        for name in os.listdir(self.folder):
            with open(os.path.join(self.folder, name), "rb") as f:
                if self.key.encode() in f.read():
                    found.append(name)
        return found

    def test_key_is_not_written_unless_the_user_picks_a_place(self):
        pick = self.encrypt("")
        pick.assert_called_once()
        self.assertEqual(self.files_with_key(), [])
        suggested = os.path.dirname(os.path.abspath(pick.call_args.args[2]))
        self.assertNotEqual(os.path.normcase(suggested), os.path.normcase(os.path.abspath(self.folder)))
        self.assertIn(self.key, self.information.call_args.args[2])  # kaydedilmeyen anahtar son kez gösterilir

    def test_key_is_written_to_the_picked_file(self):
        self.encrypt(os.path.join(self.folder, "anahtar.txt"))
        self.assertEqual(self.files_with_key(), ["anahtar.txt"])
        self.warning.assert_called_once()  # PDF ile aynı klasör seçildi


class RecoveryStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name

    def test_only_sessions_that_died_are_offered(self):
        dead = RecoveryStore(self.root)
        dead.write("a", b"%PDF-1", {"title": "kira"})
        dead.wait()
        self.assertEqual(RecoveryStore(self.root).orphans(), [])  # sahibi hâlâ çalışıyor
        dead.release()  # çöken süreç: kilit düşer, dosyalar kalır
        found = RecoveryStore(self.root).orphans()
        self.assertEqual([item["title"] for item in found], ["kira"])
        RecoveryStore(self.root).remove(found[0])
        self.assertEqual(RecoveryStore(self.root).orphans(), [])

    def test_discard_wins_over_a_pending_write(self):
        store = RecoveryStore(self.root)
        store.write("a", b"%PDF" * 1000, {"title": "x"})
        store.discard("a")
        store.wait()
        store.release()
        self.assertEqual(RecoveryStore(self.root).orphans(), [])

    def test_clean_exit_leaves_nothing(self):
        store = RecoveryStore(self.root)
        store.write("a", b"%PDF", {"title": "x"})
        store.close()
        self.assertEqual(os.listdir(self.root), [])


class AutosaveTests(ViewerCase):
    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.folder, "kurtarma")
        self.viewer.start_autosave(self.root)
        self.addCleanup(self.viewer.stop_autosave)

    def crash(self):
        """Süreç ölmüş gibi: kilit düşer, dosyalar kalır, sekmeler kaydedilmeden gider."""
        self.viewer.recovery_store.wait()
        self.viewer.recovery_store.release()
        self.viewer.recovery_store = None  # ölen süreç sekme kapatmaz, kopya silmez
        self._close_tabs()
        self.viewer.start_autosave(self.root)

    def test_unsaved_work_returns_after_a_crash(self):
        tab = self.open(make_pdf())
        tab.doc[0].insert_text((72, 200), "kaybolmasin")
        tab.set_modified(True)
        self.viewer.autosave_now()
        self.crash()
        with mock.patch.object(self.viewer, "_ask_recovery", return_value="restore") as ask:
            self.viewer.offer_recovery()
        ask.assert_called_once()
        tab = self.viewer.get_current_tab_doc()
        self.assertIn("kaybolmasin", tab.doc[0].get_text())
        self.assertTrue(tab.is_modified)
        self.assertEqual(os.path.abspath(tab.file_path), os.path.abspath(self.path))
        self.assertNotIn("kaybolmasin", text_of(self.path))  # asıl dosyaya kullanıcı kaydedene dek dokunulmaz
        # İkinci çökmede de kurtarılabilmeli
        self.crash()
        self.assertEqual(len(self.viewer.recovery_store.orphans()), 1)

    def test_file_changed_since_is_restored_as_a_separate_document(self):
        tab = self.open(make_pdf())
        tab.set_modified(True)
        self.viewer.autosave_now()
        self.crash()
        with open(self.path, "wb") as f:
            f.write(make_pdf(pages=5))
        os.utime(self.path, (1, 1))
        with mock.patch.object(self.viewer, "_ask_recovery", return_value="restore"):
            self.viewer.offer_recovery()
        self.assertFalse(self.viewer.get_current_tab_doc().file_path)

    def test_later_keeps_and_discard_removes(self):
        self.open(make_pdf()).set_modified(True)
        self.viewer.autosave_now()
        self.crash()
        for answer, left in (("later", 1), ("discard", 0)):
            with mock.patch.object(self.viewer, "_ask_recovery", return_value=answer):
                self.viewer.offer_recovery()
            self.assertEqual(len(self.viewer.recovery_store.orphans()), left)

    def test_timer_writes_a_snapshot(self):
        self.open(make_pdf()).set_modified(True)
        self.viewer._autosave_tick()
        self.viewer.recovery_store.wait()
        self.assertTrue(self.viewer.recovery_store.has(self.viewer.get_current_tab_doc().recovery_key))
        self.assertGreaterEqual(self.viewer._autosave_timer.interval(), self.viewer.AUTOSAVE_INTERVAL_MS)

    def test_timer_waits_while_a_dialog_is_open(self):
        tab = self.open(make_pdf())
        tab.set_modified(True)
        dialog = QDialog()
        dialog.setModal(True)
        dialog.show()
        self.addCleanup(dialog.close)
        self.viewer._autosave_tick()
        self.assertFalse(self.viewer.recovery_store.has(tab.recovery_key))
        dialog.close()
        self.viewer._autosave_tick()
        self.viewer.recovery_store.wait()
        self.assertTrue(self.viewer.recovery_store.has(tab.recovery_key))

    def test_timer_does_not_interrupt_typing_in_a_text_box(self):
        tab = self.open(make_pdf())
        tab.set_modified(True)
        page = tab.page_positions[0]
        tab.create_inline_text(QPointF(page.get("left", 0) + 60, page["top"] + 60), 0)
        item = tab.active_text_item
        item.setPlainText("ornek.com yaz")
        drawings, undo = len(tab.drawings), len(tab.undo_stack)
        self.viewer._autosave_tick()
        self.assertEqual((len(tab.drawings), len(tab.undo_stack)), (drawings, undo))
        self.assertIs(tab.active_text_item, item)
        self.assertLess(self.viewer._autosave_timer.interval(), self.viewer.AUTOSAVE_INTERVAL_MS)

    def test_timer_does_not_close_a_table_cell_editor(self):
        from src.document.media_items import PDFTableItem
        tab = self.open(make_pdf())
        tab.set_modified(True)
        table = PDFTableItem(tab, {"rows": 2, "cols": 2, "w": 200, "h": 80, "page": 0})
        tab.scene.addItem(table)
        table.start_cell_editing(0, 0)
        editor = table._inline_editor
        self.viewer._autosave_tick()
        self.assertIs(table._inline_editor, editor)
        table.finish_cell_editing()

    def test_question_waits_for_an_open_password_dialog(self):
        self.open(make_pdf()).set_modified(True)
        self.viewer.autosave_now()
        self.crash()
        dialog = QDialog()
        dialog.setModal(True)
        dialog.show()
        self.addCleanup(dialog.close)
        with mock.patch.object(self.viewer, "_ask_recovery", return_value="later") as ask, \
                mock.patch("src.viewer.QTimer.singleShot") as again:
            self.viewer.offer_recovery()
            ask.assert_not_called()
            again.assert_called_once()
            dialog.close()
            self.viewer.offer_recovery()
            ask.assert_called_once()

    def test_password_prompt_names_the_original_document(self):
        self.open(make_pdf("kullanici", "sahip")).set_modified(True)
        self.viewer.autosave_now()
        self.crash()
        prompt = mock.Mock(side_effect=FakePasswordDialog)
        with mock.patch.object(self.viewer, "_ask_recovery", return_value="restore"), \
                mock.patch.object(toolbox_dialogs, "PDFPasswordDialog", prompt):
            self.viewer.offer_recovery()
        self.assertEqual(prompt.call_args.args[3], "belge.pdf")
        self.assertTrue(self.viewer.get_current_tab_doc().is_modified)

    def test_unchanged_document_is_not_written_again(self):
        tab = self.open(make_pdf())
        with mock.patch.object(self.viewer.recovery_store, "write", wraps=self.viewer.recovery_store.write) as write:
            self.viewer.autosave_now()
            write.assert_not_called()
            tab.set_modified(True)
            self.viewer.autosave_now()
            self.viewer.autosave_now()
            self.assertEqual(write.call_count, 1)
            tab.set_modified(True)
            self.viewer.autosave_now()
            self.assertEqual(write.call_count, 2)

    def test_saving_or_closing_removes_the_snapshot(self):
        for finish in (self.viewer.save_pdf, self._close_tabs):
            self.open(make_pdf()).set_modified(True)
            self.viewer.autosave_now()
            finish()
            self.viewer.recovery_store.wait()
            left = [n for _d, _s, names in os.walk(self.root) for n in names if n.endswith((".pdf", ".json"))]
            self.assertEqual(left, [])

    def test_protected_document_is_never_written_in_the_clear(self):
        for rebuilt in (False, True):
            tab = self.open(make_pdf("kullanici", "sahip"))
            if rebuilt:
                tab.doc = fitz.open("pdf", tab.doc.tobytes())
            tab.set_modified(True)
            self.viewer.autosave_now()
            self.viewer.recovery_store.wait()
            snaps = [os.path.join(d, n) for d, _s, names in os.walk(self.root) for n in names if n.endswith(".pdf")]
            self.assertEqual(len(snaps), 1)
            with fitz.open(snaps[0]) as doc:
                self.assertTrue(doc.needs_pass)
            self._close_tabs()


class CloudConsentTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication(sys.argv)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "belge.pdf")
        doc = fitz.open()
        doc.new_page().insert_textbox((50, 50, 500, 700), "Bu bir deneme sözleşmesidir. " * 40)
        doc.save(self.path)
        from src.core import ai_assistant
        from src.ui.dialogs import ai_assistant_dialog
        self.ai, self.dialog_module = ai_assistant, ai_assistant_dialog
        ini = os.path.join(folder.name, "ai.ini")
        settings = mock.patch.object(ai_assistant, "QSettings", lambda *_a: QSettings(ini, QSettings.Format.IniFormat))
        key = mock.patch.object(ai_assistant.GeminiApiClient, "get_api_key", return_value="anahtar")
        call = mock.patch.object(ai_assistant.GeminiApiClient, "call_gemini", return_value="yanit")
        for patcher in (settings, key):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.call = call.start()
        self.addCleanup(call.stop)

    def _dialog(self, answer):
        with mock.patch.object(self.dialog_module.QTimer, "singleShot"):
            dlg = self.dialog_module.AuraAiAssistantDialog(self.path)
        self.addCleanup(dlg.deleteLater)
        ask = mock.patch.object(dlg, "_ask_cloud_consent", return_value=answer)
        self.addCleanup(ask.stop)
        return dlg, ask.start()

    def test_worker_never_sends_text_without_permission(self):
        for task in ("analyze", "chat"):
            info = self.ai.LocalDocumentIntelligence.extract_document_text(self.path)
            self.ai.AuraAiWorker(task, self.path, query="konu nedir", doc_info=info).run()
        self.call.assert_not_called()
        self.ai.AuraAiWorker("chat", self.path, query="konu nedir", doc_info=info, allow_cloud=True).run()
        self.call.assert_called_once()

    def test_answer_applies_to_this_document_only(self):
        dlg, ask = self._dialog((False, False))
        self.assertFalse(dlg._cloud_allowed())
        self.assertFalse(dlg._cloud_allowed())
        ask.assert_called_once()
        dlg, ask = self._dialog((True, False))
        self.assertTrue(dlg._cloud_allowed())
        ask.assert_called_once()

    def test_remembered_permission_can_be_withdrawn(self):
        dlg, _ask = self._dialog((True, True))
        self.assertTrue(dlg._cloud_allowed())
        dlg, ask = self._dialog((False, False))
        self.assertTrue(dlg._cloud_allowed())
        ask.assert_not_called()
        self.ai.GeminiApiClient.set_always_allowed(False)
        dlg, ask = self._dialog((False, False))
        self.assertFalse(dlg._cloud_allowed())
        ask.assert_called_once()

    def test_no_key_means_no_question(self):
        dlg, ask = self._dialog((True, True))
        with mock.patch.object(self.ai.GeminiApiClient, "get_api_key", return_value=""):
            self.assertFalse(dlg._cloud_allowed())
        ask.assert_not_called()


if __name__ == "__main__":
    unittest.main()
