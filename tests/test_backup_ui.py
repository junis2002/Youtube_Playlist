"""통합 화면에서 선택한 백업을 별도 위치에 복원하는 왕복 검증."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch


APP_MODULES = ("streamlit", "ytmusicapi", "yt_dlp", "googleapiclient", "google_auth_oauthlib",
               "filelock", "rapidfuzz", "pandas", "openpyxl")
MISSING = [name for name in APP_MODULES if find_spec(name) is None]


@unittest.skipIf(MISSING, "통합 앱 의존성 미설치: " + ", ".join(MISSING))
class BackupScreenTests(unittest.TestCase):
    def test_restore_selected_earlier_backup_and_preserve_live_jobs(self):
        import app
        from streamlit.testing.v1 import AppTest
        from video.core.checkpoint import Store

        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "로컬 작업실"
        self.enterContext(patch.object(app, "PROJECT_ROOT", root))
        self.enterContext(patch.object(app.video, "ROOT", root / "video"))
        self.enterContext(patch.object(app.music, "ROOT", root / "music"))
        video_db = Path("video/data/checkpoint.sqlite3")
        store = Store(root / video_db)
        store.new_job("백업 시점의 작업", [("영상", "v0000000001")], {})
        credential = root / "video/token.json"
        credential.write_text("local-only-test-value", encoding="utf-8")
        backup_dir = root / "local-reports/backups"
        (backup_dir / "작성 중").mkdir(parents=True)

        page = AppTest.from_string("from app import main\nmain()").run()
        page.radio(key="workspace_view").set_value("작업 백업").run()
        self.assertFalse(page.exception)
        self.assertFalse(page.selectbox)
        self.assertFalse(page.text_input)
        next(b for b in page.button if b.label == "현재 작업 백업").click().run()
        self.assertFalse(page.error)
        first = Path(page.code[0].value)
        self.assertEqual(first.parent, backup_dir)
        self.assertTrue((first / "manifest.json").is_file())
        self.assertFalse(any(first.rglob("token.json")))

        store.new_job("백업 이후 작업", [("다른 영상", "v0000000002")], {})
        next(b for b in page.button if b.label == "현재 작업 백업").click().run()
        self.assertFalse(page.error)
        second = Path(page.code[0].value)
        self.assertNotEqual(first, second)
        picker = next(w for w in page.selectbox if w.label == "복원할 백업")
        self.assertEqual(set(picker.options), {first.name, second.name})
        self.assertTrue(next(b for b in page.button if b.label == "새 폴더에 복원").disabled)
        picker.set_value(first.name).run()
        next(b for b in page.button if b.label == "새 폴더에 복원").click().run()
        self.assertFalse(page.exception)
        self.assertFalse(page.error)
        restored, = (root / "Temp").glob("restore-*")
        self.assertEqual(page.code[0].value, str(restored))
        self.assertIn(video_db.as_posix(), page.text[0].value.splitlines())
        with closing(sqlite3.connect(f"{(restored / video_db).as_uri()}?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("SELECT label FROM jobs ORDER BY id").fetchall(), [("백업 시점의 작업",)])
        self.assertEqual([j["label"] for j in store.jobs()], ["백업 이후 작업", "백업 시점의 작업"])
        self.assertEqual(credential.read_text(encoding="utf-8"), "local-only-test-value")
        self.assertFalse(any(restored.rglob("token.json")))
        page.run()
        self.assertEqual(list((root / "Temp").glob("restore-*")), [restored])
