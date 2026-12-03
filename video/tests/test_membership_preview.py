"""기존 재생목록 대조의 조회 시점과 실제 등록의 재조회 동작을 화면에서 검증한다."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video import app
from video.core.playlist import PlaylistInfo


def page_of(*ids, next_token=None):
    page = {"items": [{"contentDetails": {"videoId": vid}} for vid in ids]}
    if next_token:
        page["nextPageToken"] = next_token
    return page


class MembershipPreviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(app, "ROOT", root))
        self.enterContext(patch.object(app, "quota_day", return_value="2026-01-05"))
        self.db = app.Store(root / "data" / "checkpoint.sqlite3")
        self.a = PlaylistInfo("PL-preview-A", "첫 목록", "private")
        self.b = PlaylistInfo("PL-preview-B", "둘째 목록", "private")
        playlists = {p.id: p for p in (self.a, self.b)}
        self.service = Mock(spec_set=["playlists", "playlistItems"])
        self.items = self.service.playlistItems.return_value = Mock(spec_set=["list", "insert"])
        self.service.playlists.return_value = Mock(spec_set=["insert"])
        self.enterContext(patch.object(app, "get_service", return_value=self.service))
        self.enterContext(patch.object(app.Playlists, "channel_title", return_value="시험 채널"))
        self.enterContext(patch.object(app.Playlists, "mine_info", return_value=playlists))
        self.enterContext(patch.object(app.Playlists, "playlist_info", side_effect=playlists.get))

    def open_job(self):
        page = AppTest.from_string("from video.app import workspace\nworkspace()", default_timeout=30).run()
        page.radio(key="video_mode").set_value("내 계정에 등록 (공식 API)").run()
        self.assertFalse(page.exception)
        return page

    def click(self, page, label):
        next(button for button in page.button if button.label == label).click().run()
        self.assertFalse(page.exception)

    def preview_rows(self, page):
        return [frame.value.to_dict("records") for frame in page.dataframe if "대조 결과" in frame.value.columns]

    def test_selected_target_previews_only_distinct_unfinished_confirmed_ids(self):
        present, manual, sending, added, duplicated, low = [f"v{i:010d}" for i in range(1, 7)]
        job = self.db.new_job("선택할 대상", [(vid, vid) for vid in (present, present, manual, sending, added, duplicated)]
                              + [("검색 대기", None), ("검토 중", None)], {})
        for pos, vid, score in [(3, manual, 85), (8, low, 60)]:
            candidate = {"id": vid, "title": vid, "channel": "채널", "score": score,
                         "webpage_url": f"https://www.youtube.com/watch?v={vid}"}
            self.db.match(job, pos, vid, [candidate], candidate if pos == 3 else None)
        for pos, status in [(3, "failed"), (4, "sending"), (5, "added"), (6, "duplicate")]:
            self.db.mark(job, pos, status)
        initial_job, initial_rows = self.db.job(job), self.db.items(job)
        self.items.list.return_value.execute.side_effect = [
            page_of(next_token="next"), page_of(present, added, low), page_of(manual, sending), OSError("offline"),
        ]
        page = self.open_job()
        self.assertFalse(self.preview_rows(page))
        page.radio(key=f"dest-{job}-False").set_value("기존 목록에 이어붙이기").run()
        self.click(page, "내 재생목록 불러오기")
        self.items.list.assert_not_called()
        self.click(page, "기존 목록과 중복 대조")
        self.assertIn("조회 시점의 고유 영상 3개 · 목록에 있음 1개 · 목록에 없음 2개", [w.value for w in page.caption])
        self.assertEqual(self.preview_rows(page), [[
            {"영상 ID": present, "대조 결과": "목록에 있음"}, {"영상 ID": manual, "대조 결과": "목록에 없음"},
            {"영상 ID": sending, "대조 결과": "목록에 없음"},
        ]])
        page.run()
        self.assertEqual(self.items.list.call_count, 2)  # 첫 목록은 두 페이지

        next(w for w in page.selectbox if w.label == "내 재생목록").set_value(self.b.id).run()
        self.assertFalse(self.preview_rows(page))
        self.assertEqual(self.items.list.call_count, 2)
        self.click(page, "기존 목록과 중복 대조")
        self.assertIn("조회 시점의 고유 영상 3개 · 목록에 있음 2개 · 목록에 없음 1개", [w.value for w in page.caption])
        self.click(page, "기존 목록과 중복 대조")
        self.assertTrue(page.warning or page.error)
        self.assertFalse(self.preview_rows(page))
        self.assertFalse(any("조회 시점의 고유 영상" in w.value for w in page.caption))
        page.run()
        self.assertEqual([(c.kwargs["playlistId"], c.kwargs.get("pageToken")) for c in self.items.list.call_args_list],
                         [(self.a.id, None), (self.a.id, "next"), (self.b.id, None), (self.b.id, None)])
        self.assertEqual(self.db.usage(app.quota_day()), 4)
        self.assertEqual(self.db.job(job), initial_job)
        self.assertEqual(self.db.items(job), initial_rows)
        self.items.insert.assert_not_called()
        self.service.playlists.return_value.insert.assert_not_called()

    def test_changed_local_selection_or_account_requires_an_explicit_new_preview(self):
        first, second = "v0000000001", "v0000000002"
        job = self.db.new_job("다른 창에서 등록", [(first, first), (second, second)], {})
        self.db.set_target(job, self.a.id)
        self.items.list.return_value.execute.return_value = page_of(second)
        page = self.open_job()
        self.click(page, "기존 목록과 중복 대조")
        self.db.mark(job, 1, "added")
        page.run()
        self.assertFalse(self.preview_rows(page))
        self.items.list.assert_called_once()
        self.click(page, "기존 목록과 중복 대조")
        self.assertEqual(self.preview_rows(page), [[{"영상 ID": second, "대조 결과": "목록에 있음"}]])

        (app.ROOT / "token.json").write_text("changed-test-token", encoding="utf-8")
        page.run()
        self.assertFalse(self.preview_rows(page))
        self.assertEqual(self.items.list.call_count, 2)
        self.items.insert.assert_not_called()

    def test_saved_target_is_read_again_at_publish_after_remote_membership_changes(self):
        first, second = "v0000000001", "v0000000002"
        job = self.db.new_job("연결된 대상", [(vid, vid) for vid in (first, first, second)], {})
        self.db.set_target(job, self.b.id)
        initial_job, initial_rows = self.db.job(job), self.db.items(job)
        self.items.list.return_value.execute.side_effect = [page_of(first), page_of(second)]
        page = self.open_job()
        self.items.list.assert_not_called()
        self.click(page, "기존 목록과 중복 대조")
        self.assertEqual(self.preview_rows(page), [[
            {"영상 ID": first, "대조 결과": "목록에 있음"}, {"영상 ID": second, "대조 결과": "목록에 없음"},
        ]])
        self.assertEqual(self.db.job(job), initial_job)
        self.assertEqual(self.db.items(job), initial_rows)
        self.items.insert.assert_not_called()

        self.click(page, "등록 이어서 진행")
        self.items.insert.assert_called_once()
        insert = self.items.insert.call_args.kwargs["body"]["snippet"]
        self.assertEqual((insert["playlistId"], insert["resourceId"]["videoId"]), (self.b.id, first))
        self.assertEqual([r["registration"] for r in self.db.items(job)], ["added", "duplicate", "duplicate"])
        self.assertEqual([c.kwargs["playlistId"] for c in self.items.list.call_args_list], [self.b.id, self.b.id])
        self.assertFalse(self.preview_rows(page))
        self.service.playlists.return_value.insert.assert_not_called()
