"""LOCAL-12 — HTTP 429 중단과 같은 영상 작업의 두 번째 등록 요청을 검증한다."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import Mock, call

import httplib2
from googleapiclient.errors import HttpError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video.core.checkpoint import Store
from video.core.playlist import PlaylistError, Playlists, Rejected
from video.core.register import publish


class RegistrationInterruptionTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "작업.sqlite3"
        self.store = Store(self.path)
        self.target = "PL-local-12"
        self.ids = ["v0000000001", "v0000000002", "v0000000003"]
        self.job = self.store.new_job("LOCAL-12", [(vid, vid) for vid in self.ids], {})

    def test_http_429_stops_then_resumes_on_saved_target(self) -> None:
        remote: list[str] = []
        attempts: list[tuple[str, str, int]] = []
        service = Mock(spec_set=["playlists", "playlistItems"])
        items = service.playlistItems.return_value
        items.list.return_value.execute.side_effect = lambda **_: {
            "items": [{"contentDetails": {"videoId": vid}} for vid in remote]
        }

        def insert(*, body: dict[str, Any], **_: Any) -> Mock:
            snippet = body["snippet"]
            vid = snippet["resourceId"]["videoId"]

            def execute(*, num_retries: int) -> dict[str, str]:
                attempts.append((snippet["playlistId"], vid, num_retries))
                if vid == self.ids[1] and len(attempts) == 2:
                    # 두 번째 등록을 서버가 거절한다. 첫 번째 등록만 원격 목록에 있다.
                    raise HttpError(httplib2.Response({"status": "429"}),
                                    b'{"error":{"code":429,"message":"Too Many Requests"}}')
                remote.append(vid)
                return {"id": f"item-{vid}"}

            return Mock(execute=execute)

        items.insert.side_effect = insert
        estimates: list[int] = []
        api = Playlists(service, estimates.append)
        with self.assertRaisesRegex(Rejected, "요청이 많습니다"):
            publish(self.store, self.job, api, self.target, "", "", "private", Mock())

        reopened = Store(self.path)
        self.assertEqual(reopened.job(self.job)["playlist"], self.target)
        self.assertEqual([r["registration"] for r in reopened.items(self.job)], ["added", "pending", "pending"])
        self.assertEqual(remote, self.ids[:1])
        self.assertEqual(attempts, [(self.target, vid, 0) for vid in self.ids[:2]])
        self.assertEqual(estimates, [1, 50, 50])

        self.assertEqual(publish(reopened, self.job, api, None, "", "", "private", Mock()), self.target)
        self.assertEqual(remote, self.ids)
        self.assertEqual([r["registration"] for r in reopened.items(self.job)], ["added"] * 3)
        self.assertEqual(attempts, [(self.target, vid, 0) for vid in self.ids[:2] + self.ids[1:]])
        self.assertEqual(estimates, [1, 50, 50, 1, 50, 50])
        self.assertEqual([c.kwargs["playlistId"] for c in items.list.call_args_list], [self.target] * 2)
        service.playlists.assert_not_called()

    def test_overlapping_publish_excludes_second_session_and_completed_rerun_is_idempotent(self) -> None:
        self.store.set_target(self.job, self.target)
        second_store = Store(self.path)
        second_api = Mock(spec_set=Playlists)
        first_api = Mock(spec_set=Playlists)
        remote: list[str] = []
        first_api.existing.side_effect = lambda target: set(remote)

        def add(target: str, vid: str) -> None:
            if vid == self.ids[0]:
                # 첫 창이 sending을 커밋한 뒤 응답을 기다리는 동안 별도 Store로 정확히 한 번 겹친다.
                before = second_store.items(self.job)
                self.assertEqual([r["registration"] for r in before], ["sending", "pending", "pending"])
                with second_store.connect() as observer:
                    version = observer.execute("PRAGMA data_version").fetchone()[0]
                    with self.assertRaisesRegex(PlaylistError, "다른 창"):
                        publish(second_store, self.job, second_api, None, "", "", "private", Mock())
                    self.assertEqual(observer.execute("PRAGMA data_version").fetchone()[0], version)
                self.assertEqual(second_store.items(self.job), before)
                self.assertEqual(second_api.mock_calls, [])
            self.assertEqual(target, self.target)
            remote.append(vid)

        first_api.add.side_effect = add
        self.assertEqual(publish(self.store, self.job, first_api, None, "", "", "private", Mock()), self.target)
        final_rows = second_store.items(self.job)
        self.assertEqual([r["registration"] for r in final_rows], ["added"] * 3)
        self.assertEqual(remote, self.ids)

        # 잠금 해제 뒤 두 번째 창에서 같은 완료 작업을 열면 기존 목록만 조회한다.
        second_api.existing.return_value = set(remote)
        self.assertEqual(publish(second_store, self.job, second_api, None, "", "", "private", Mock()), self.target)
        self.assertEqual(second_api.mock_calls, [call.existing(self.target)])
        self.assertEqual(first_api.add.call_args_list, [call(self.target, vid) for vid in self.ids])
        first_api.create.assert_not_called()
        self.assertEqual(second_store.items(self.job), final_rows)
        self.assertEqual(remote, self.ids)
