"""검색 서비스 중단 뒤 실제 화면과 저장 행이 함께 복원되는지 확인한다."""

import csv
import sys
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video import app


def candidate(vid: str, title: str, score: int) -> dict:
    return {"id": vid, "title": title, "score": score, "channel": "채널",
            "webpage_url": f"https://www.youtube.com/watch?v={vid}"}


class SearchResumeScreen(unittest.TestCase):
    def test_partial_search_refreshes_counts_and_reopens_at_the_failed_row(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(app, "ROOT", root))
        db = app.Store(root / "data" / "checkpoint.sqlite3")
        manual = candidate("manual00001", "직접 고른 영상", 60)
        reviewed = candidate("review00001", "검토할 영상", 70)
        retry = candidate("resume00001", "재개한 영상", 90)
        job = db.new_job("저장 작업", [("기존 링크", "known000001"), ("수동 입력", None), ("새 검색", None),
                                      ("중단될 검색", None), ("마지막 검색", None)], {})
        db.match(job, 2, "수동 입력", [manual], manual)
        before = db.items(job)
        search = self.enterContext(patch.object(app, "search", side_effect=[[reviewed], OSError(), [retry], []]))
        downloads = self.enterContext(patch.object(DeltaGenerator, "download_button", autospec=True,
                                                   side_effect=DeltaGenerator.download_button))

        def latest_csv():
            call = next(c for c in reversed(downloads.call_args_list) if c.args[1] == "전체 결과 CSV")
            return list(csv.DictReader(StringIO(call.args[2].decode("utf-8-sig"))))

        def resume(page):
            return next(b for b in page.button if b.label == "이어서 검색")

        def assert_partial(page):
            self.assertFalse(page.exception)
            self.assertIn("총 5개 · 검색 대기 2 · 자동 확정 1 · 수동 확정 1 · 검토 필요 1 · 검색 실패 0",
                          [c.value for c in page.caption])
            self.assertFalse(resume(page).disabled)
            self.assertIn("검토할 영상", page.radio(key=f"choice-{job}-3-새 검색").options[0])
            report = latest_csv()
            self.assertEqual([r["판정"] for r in report], ["자동 확정", "수동 확정", "검토 필요", "대기", "대기"])
            self.assertEqual([r["영상 ID"] for r in report], ["known000001", manual["id"], reviewed["id"], "", ""])

        page = AppTest.from_string("from video.app import main\nmain()", default_timeout=30).run()
        search.assert_not_called()
        resume(page).click().run()
        assert_partial(page)
        self.assertEqual(len(page.warning), 1)
        self.assertIn("검색 서비스가 응답하지 않았습니다", page.warning[0].value)
        checkpoint = app.Store(db.path).items(job)
        self.assertEqual(checkpoint[:2], before[:2])
        self.assertEqual(checkpoint[3:], before[3:])
        self.assertEqual(checkpoint[2]["status"], "Low")

        page.run()
        assert_partial(page)
        self.assertFalse(page.warning)
        # 새 Streamlit 세션은 통합 앱의 영상 작업 화면과 같은 진입점을 사용한다.
        reopened = AppTest.from_string("from video.app import workspace\nworkspace()", default_timeout=30).run()
        assert_partial(reopened)
        self.assertEqual(reopened.selectbox(key="video_job_id").value, job)
        self.assertFalse(reopened.warning)
        self.assertEqual(app.Store(db.path).items(job), checkpoint)
        self.assertEqual([c.args[0] for c in search.call_args_list], ["새 검색", "중단될 검색"])

        resume(reopened).click().run()
        reopened.run()
        self.assertFalse(reopened.exception)
        self.assertFalse(reopened.warning)
        self.assertTrue(resume(reopened).disabled)
        self.assertIn("총 5개 · 검색 대기 0 · 자동 확정 2 · 수동 확정 1 · 검토 필요 1 · 검색 실패 1",
                      [c.value for c in reopened.caption])
        final = app.Store(db.path).items(job)
        self.assertEqual(final[:3], checkpoint[:3])
        self.assertEqual([(r["status"], r["video"]) for r in final[3:]], [("High", retry["id"]), ("Not Found", None)])
        self.assertEqual([r["판정"] for r in latest_csv()], ["자동 확정", "수동 확정", "검토 필요", "자동 확정", "검색 실패"])
        self.assertEqual([c.args[0] for c in search.call_args_list], ["새 검색", "중단될 검색", "중단될 검색", "마지막 검색"])
