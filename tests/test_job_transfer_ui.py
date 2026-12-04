"""선택한 영상 작업만 내보내고, 확인한 파일만 대상 PC에 가져오는 화면 검증."""

from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


@unittest.skipUnless(find_spec("streamlit") and find_spec("filelock"), "작업 전송 화면 테스트 의존성 미설치")
class JobTransferScreenTests(unittest.TestCase):
    def test_export_selected_job_preview_before_import_and_reuse_local_id(self):
        from streamlit.testing.v1 import AppTest
        from tools import backup_ui
        from video.core.checkpoint import Store
        from video.core.job_transfer import read_transfer

        folder = Path(self.enterContext(TemporaryDirectory()))
        source, target = folder / "직장", folder / "집"
        db = Path("video/data/checkpoint.sqlite3")
        original = Store(source / db)
        original.new_job("다른 작업", [("이전 영상", "v0000000003")], {})
        job = original.new_job("옮길 작업", [("첫 영상", "v0000000001"), ("둘째 영상", "v0000000002")], {})
        original.set_target(job, "PLfixture123")
        original.mark(job, 1, "added")

        def open_transfer(project):
            page = AppTest.from_string(
                "from pathlib import Path\nfrom tools.backup_ui import backup_workspace\n"
                f"backup_workspace(Path({str(project)!r}))"
            ).run()
            page.radio(key="backup_mode").set_value("영상 작업 하나 옮기기").run()
            self.assertFalse(page.exception)
            self.assertFalse(page.error)
            return page

        outgoing = open_transfer(source)
        self.assertIsNone(outgoing.selectbox[0].value)
        self.assertFalse(outgoing.get("download_button"))
        with patch.object(backup_ui.st, "download_button", wraps=backup_ui.st.download_button) as download:
            outgoing.selectbox[0].set_value(job).run()
            self.assertFalse(outgoing.error)
            download.assert_called_once()
            label, payload = download.call_args.args
            filename = download.call_args.kwargs["file_name"]
            self.assertEqual(label, "영상 작업 파일 다운로드")
            self.assertEqual(filename, f"video-job-{job}.playlist-job.json")
            self.assertEqual(read_transfer(payload)["label"], "옮길 작업")

        incoming = open_transfer(target)
        self.assertFalse((target / db).exists())
        uploader = incoming.get("file_uploader")[0]
        if hasattr(uploader, "set_value"):
            uploader.set_value((filename, payload, "application/json"))
        else:
            # Earlier supported Streamlit releases do not expose file inputs through AppTest.
            self.enterContext(patch.object(backup_ui.st, "file_uploader", return_value=BytesIO(payload)))
        incoming.run()
        self.assertFalse(incoming.error)
        preview = incoming.text[0].value
        for value in ("옮길 작업", "PLfixture123", "입력 2행", "등록 대기 1", "등록 성공 1"):
            self.assertIn(value, preview)
        self.assertFalse((target / db).exists())
        next(b for b in incoming.button if b.label == "이 PC로 가져오기").click().run()
        self.assertFalse(incoming.exception)
        self.assertFalse(incoming.error)
        imported = Store(target / db)
        saved, = imported.jobs()
        self.assertIn(f"#{saved['id']}", incoming.success[0].value)
        self.assertEqual((saved["label"], saved["playlist"]), ("옮길 작업", "PLfixture123"))
        self.assertEqual([row["registration"] for row in imported.items(saved["id"])], ["added", "pending"])
        next(b for b in incoming.button if b.label == "이 PC로 가져오기").click().run()
        self.assertTrue(any("이미 가져온" in msg.value and f"#{saved['id']}" in msg.value for msg in incoming.info))
        self.assertEqual(imported.jobs(), [saved])
