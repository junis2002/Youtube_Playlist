"""한 행만 처리한 영상 작업을 다시 열고 나머지 행을 같은 목록에 등록한다."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video import app


class SingleRegistrationTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(app, "ROOT", root))
        self.db = app.Store(root / "data" / "checkpoint.sqlite3")
        self.target = "PL-single-test"

    def test_one_new_private_playlist_then_reopen_preview_and_finish(self):
        first, second = "v0000000001", "v0000000002"
        urls = [f"https://youtu.be/{vid}" for vid in (first, first, second)]
        remote = []
        service = Mock(spec_set=["playlists", "playlistItems"])
        create = service.playlists.return_value.insert
        create.return_value.execute.return_value = {"id": self.target}
        items = service.playlistItems.return_value
        items.list.return_value.execute.side_effect = lambda **_: {
            "items": [{"contentDetails": {"videoId": vid}} for vid in remote],
        }

        def insert(*, body, **_):
            snippet = body["snippet"]
            self.assertEqual(snippet["playlistId"], self.target)
            def execute(*, num_retries):
                self.assertEqual(num_retries, 0)
                remote.append(snippet["resourceId"]["videoId"])
                return {"id": f"item-{len(remote)}"}
            return Mock(execute=execute)

        items.insert.side_effect = insert
        self.enterContext(patch.object(app, "get_service", return_value=service))
        self.enterContext(patch.object(app.Playlists, "channel_title", return_value="시험 채널"))
        title = "한 건 등록 검증"
        self.enterContext(patch.object(app.Playlists, "playlist_info", return_value=app.PlaylistInfo(self.target, title, "private")))

        def open_page():
            return AppTest.from_string("from video.app import workspace\nworkspace()", default_timeout=30).run()

        def button(page, label):
            return next(b for b in page.button if b.label == label)

        page = open_page()
        upload = next(w for w in page.get("file_uploader") if w.label == "입력 파일")
        if hasattr(upload, "set_value"):
            upload.set_value(("검증.txt", "\n".join(urls).encode("utf-8"), "text/plain")).run()
            next(w for w in page.checkbox if w.label == "선택 구간에서 중복 제거").set_value(False).run()
            button(page, "새 작업 저장").click().run()
        else:
            # 구버전 AppTest에는 업로드 제어가 없어 동일한 중복 포함 행을 SQLite에 준비한다.
            self.db.new_job("검증.txt", [(url, app.video_id(url)) for url in urls], {})
            page.run()
        job = page.selectbox(key="video_job_id").value
        self.assertEqual([(r["video"], r["status"]) for r in self.db.items(job)],
                         [(first, "High"), (first, "High"), (second, "High")])
        page.radio(key="video_mode").set_value("내 계정에 등록 (공식 API)").run()
        page.text_input(key=f"title-{job}").set_value(title).run()
        self.assertEqual(page.selectbox(key=f"privacy-{job}").value, "private")
        create.assert_not_called()
        button(page, "다음 1건만 처리").click().run()
        self.assertFalse(page.exception)
        self.assertTrue(any(f"입력 1번 ({first}) 1건 처리" in message.value for message in page.info))
        create.assert_called_once()
        self.assertEqual(create.call_args.kwargs["body"], {
            "snippet": {"title": title, "description": ""}, "status": {"privacyStatus": "private"},
        })
        saved = app.Store(self.db.path)
        self.assertEqual(saved.job(job)["playlist"], self.target)
        self.assertEqual([r["registration"] for r in saved.items(job)], ["added", "pending", "pending"])
        self.assertEqual(remote, [first])
        self.assertEqual(items.list.call_count, 1)

        reopened = open_page()
        self.assertEqual(reopened.selectbox(key="video_job_id").value, job)
        reopened.radio(key="video_mode").set_value("내 계정에 등록 (공식 API)").run()
        self.assertIn(self.target, reopened.text[0].value)
        self.assertEqual(items.list.call_count, 1)
        button(reopened, "기존 목록과 중복 대조").click().run()
        preview = next(w.value for w in reopened.dataframe if "대조 결과" in w.value.columns)
        self.assertEqual(preview.to_dict("records"), [
            {"영상 ID": first, "대조 결과": "목록에 있음"}, {"영상 ID": second, "대조 결과": "목록에 없음"},
        ])
        self.assertEqual([r["registration"] for r in saved.items(job)], ["added", "pending", "pending"])
        self.assertEqual(remote, [first])
        self.assertEqual(items.list.call_count, 2)
        button(reopened, "등록 이어서 진행").click().run()
        reopened.run()
        self.assertFalse(reopened.exception)
        self.assertTrue(button(reopened, "다음 1건만 처리").disabled)
        self.assertTrue(button(reopened, "등록 이어서 진행").disabled)
        self.assertEqual([r["registration"] for r in saved.items(job)], ["added", "duplicate", "added"])
        self.assertEqual([c.kwargs["playlistId"] for c in items.list.call_args_list], [self.target] * 3)
        self.assertEqual(remote, [first, second])
        create.assert_called_once()
        self.assertEqual(saved.job(job)["playlist"], self.target)

    def test_single_duplicate_and_uncertain_rows_are_resolved_separately_without_retrying_failed(self):
        failed, pending, sending = [f"v{i:010d}" for i in range(1, 4)]
        job = self.db.new_job("이어서 처리", [(vid, vid) for vid in (failed, pending, sending)], {})
        self.db.set_target(job, self.target)
        self.db.mark(job, 1, "failed")
        self.db.mark(job, 3, "sending")
        api = Mock(spec_set=app.Playlists)
        api.existing.return_value = {pending, sending}
        for item, expected in [((2, pending), ["failed", "duplicate", "sending"]),
                               ((3, sending), ["failed", "duplicate", "added"])]:
            app.publish(self.db, job, api, self.target, "", "", "private", Mock(), only_item=item)
            self.assertEqual([r["registration"] for r in self.db.items(job)], expected)
        with self.assertRaises(app.PlaylistError):
            app.publish(self.db, job, api, self.target, "", "", "private", Mock(), only_item=(3, sending))
        self.assertEqual(api.mock_calls, [call.existing(self.target), call.existing(self.target)])

    def test_stale_single_command_never_substitutes_another_row_video_or_target(self):
        first, second, replacement = [f"v{i:010d}" for i in range(1, 4)]
        job = self.db.new_job("두 창", [(first, first), (second, second)], {})
        other = app.Store(self.db.path)
        api = Mock(spec_set=app.Playlists)

        def assert_rejected(target):
            rows, state = other.items(job), other.job(job)
            with self.assertRaises(app.PlaylistError):
                app.publish(self.db, job, api, target, "새 목록", "", "private", Mock(), only_item=(1, first))
            self.assertEqual(api.mock_calls, [])
            self.assertEqual(other.items(job), rows)
            self.assertEqual(other.job(job), state)

        other.set_target(job, self.target)
        assert_rejected(None)  # 새 목록을 보고 있었지만 다른 창에서 대상을 먼저 연결했다.
        assert_rejected("PL-old-selection")
        new_choice = {"id": replacement, "title": "다시 선택한 영상", "score": 90}
        other.match(job, 1, "수정한 검색어", [new_choice], new_choice)
        assert_rejected(self.target)
        other.mark(job, 1, "added")
        assert_rejected(self.target)

    def test_click_from_a_superseded_screen_does_not_start_the_new_next_row(self):
        first, second = "v0000000001", "v0000000002"
        job = self.db.new_job("열린 두 창", [(first, first), (second, second)], {})
        self.db.set_target(job, self.target)
        service = Mock(spec_set=["playlists", "playlistItems"])
        service.playlistItems.return_value.list.return_value.execute.return_value = {"items": []}
        self.enterContext(patch.object(app, "get_service", return_value=service))
        self.enterContext(patch.object(app.Playlists, "channel_title", return_value="시험 채널"))
        self.enterContext(patch.object(app.Playlists, "playlist_info",
                                      side_effect=lambda target: app.PlaylistInfo(target, "목록", "private")))
        page = AppTest.from_string("from video.app import workspace\nworkspace()", default_timeout=30).run()
        page.radio(key="video_mode").set_value("내 계정에 등록 (공식 API)").run()
        old_button = next(b for b in page.button if b.label == "다음 1건만 처리")
        self.assertFalse(old_button.disabled)
        other = app.Store(self.db.path)
        other.mark(job, 1, "added")
        old_button.click().run()
        self.assertFalse(page.exception)
        self.assertEqual([r["registration"] for r in other.items(job)], ["added", "pending"])
        self.assertTrue(any("입력 2번" in w.value and second in w.value for w in page.caption))

        old_button = next(b for b in page.button if b.label == "다음 1건만 처리")
        other.set_target(job, "PL-other-selection")
        old_button.click().run()
        self.assertFalse(page.exception)
        self.assertEqual([r["registration"] for r in other.items(job)], ["added", "pending"])
        self.assertEqual(other.job(job)["playlist"], "PL-other-selection")
        service.playlistItems.assert_not_called()
        service.playlists.assert_not_called()
