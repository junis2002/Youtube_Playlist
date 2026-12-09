"""완료 작업의 대상 대조를 명시적으로 누를 때만 조회하고 결과를 올바른 작업에 표시한다."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video import app


AUDIT = "완료된 영상과 실제 목록 대조"
A, B = "v0000000001", "v0000000002"
TARGET = "PL-home-audit"


class CompletedTargetScreen(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(app, "ROOT", root))
        self.db = app.Store(root / "data" / "checkpoint.sqlite3")
        for name in ("이전 작업", "인계받은 작업"):
            self.job = self.db.new_job(name, [(vid, vid) for vid in (A, A, B)], {})
            self.db.set_target(self.job, TARGET)
            for pos, state in enumerate(("added", "duplicate", "added"), 1):
                self.db.mark(self.job, pos, state)
        self.enterContext(patch.object(app, "get_service", return_value=Mock(spec_set=[])))
        self.enterContext(patch.object(app.Playlists, "channel_title", return_value="현재 채널"))
        self.enterContext(patch.object(app.Playlists, "playlist_info",
                                      side_effect=lambda target: app.PlaylistInfo(target, "저장된 제목", "private")))
        self.audit = self.enterContext(patch.object(app.Playlists, "audit_saved_target"))
        self.membership = self.enterContext(patch.object(app.Playlists, "existing"))
        self.publish = self.enterContext(patch.object(app, "publish"))
        self.addCleanup(self.membership.assert_not_called)
        self.addCleanup(self.publish.assert_not_called)
        self.page = AppTest.from_string("from video.app import workspace\nworkspace()", default_timeout=30).run()
        self.assertNotIn(AUDIT, [b.label for b in self.page.button])
        self.page.radio(key="video_mode").set_value("내 계정에 등록 (공식 API)").run()
        self.audit.assert_not_called()

    def click(self, label=AUDIT):
        next(b for b in self.page.button if b.label == label).click().run()
        self.assertFalse(self.page.exception)

    def results(self):
        return [frame.value.to_dict("records") for frame in self.page.dataframe if "실제 목록 내 횟수" in frame.value.columns]

    def test_completed_work_can_be_checked_without_enabling_registration(self):
        self.assertEqual(self.page.selectbox(key="video_job_id").value, 2)
        initial = self.db.job(self.job), self.db.items(self.job)
        buttons = {b.label: b for b in self.page.button}
        for label in ("기존 목록과 중복 대조", "다음 1건만 처리", "등록 이어서 진행"):
            self.assertTrue(buttons[label].disabled)
        self.assertFalse(buttons[AUDIT].disabled)
        self.audit.return_value = app.SavedTargetAudit(True, "지금 읽은 제목", "private", 3, {A: 2, B: 0})
        self.click()
        self.page.run()
        self.audit.assert_called_once_with(TARGET, [A, B])
        self.assertTrue(any("목록 소유 채널  로그인 채널과 일치" in t.value and "지금 읽은 제목" in t.value
                            and "공개 범위  private" in t.value for t in self.page.text))
        self.assertIn("실제 목록 전체 3개", [w.value for w in self.page.caption])
        self.assertEqual(self.results(), [[{"영상 ID": A, "실제 목록 내 횟수": 2}, {"영상 ID": B, "실제 목록 내 횟수": 0}]])
        self.assertEqual((self.db.job(self.job), self.db.items(self.job)), initial)

    def test_unknown_or_foreign_owner_and_failed_retry_never_show_false_counts(self):
        self.audit.side_effect = [
            app.SavedTargetAudit(True, "이전 조회", "private", 2, {A: 1, B: 1}),
            app.SavedTargetAudit(False, "다른 채널의 목록", "public", None, {}),
            app.SavedTargetAudit(None, "", "", None, {}),
            app.PlaylistError("조회 중 연결이 끊겼습니다."),
        ]
        self.click()
        self.assertTrue(self.results())
        for owner in ("로그인 채널과 다름", "확인 불가"):
            self.click()
            self.assertTrue(any(f"목록 소유 채널  {owner}" in w.value for w in self.page.text))
            self.assertFalse(self.results())
            self.assertFalse(any("실제 목록 전체" in w.value for w in self.page.caption))
        self.click()
        self.assertIn("조회 중 연결이 끊겼습니다.", [w.value for w in self.page.error])
        self.assertFalse(any("목록 소유 채널" in w.value for w in self.page.text))
        self.assertFalse(self.results())

    def test_job_target_account_completed_rows_and_refresh_invalidate_the_snapshot(self):
        self.audit.return_value = app.SavedTargetAudit(True, "조회 결과", "private", 2, {A: 1, B: 1})
        self.click()
        self.page.selectbox(key="video_job_id").set_value(1).run()
        self.assertFalse(self.results())
        self.click()
        self.db.set_target(1, "PL-next")
        self.page.run()
        self.assertFalse(self.results())
        self.click()
        (app.ROOT / "token.json").write_text("changed-synthetic-token", encoding="utf-8")
        self.page.run()
        self.assertFalse(self.results())
        self.click()
        self.db.mark(1, 3, "pending")
        self.page.run()
        self.assertFalse(self.results())
        self.click()
        self.audit.assert_called_with("PL-next", [A])
        self.click("등록 정보 새로고침")
        self.assertFalse(self.results())
        self.assertEqual(self.audit.call_count, 5)
        self.db.set_target(1, None)
        self.page.run()
        self.assertNotIn(AUDIT, [b.label for b in self.page.button])
