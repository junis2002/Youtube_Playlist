"""저장된 대상의 소유권과 영상별 실제 수록 횟수를 조회 전용 API로 검증한다."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, call

import httplib2
from googleapiclient.errors import HttpError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video.core.playlist import PlaylistError, Playlists, QuotaExceeded, SavedTargetAudit


CHANNEL = "UC-owner"
TARGET = "PL-saved"
PRESENT, MISSING, OTHER = "v0000000001", "v0000000002", "v0000000003"


def target_row(owner=CHANNEL, size=0):
    return {"id": TARGET, "snippet": {"channelId": owner, "title": "저장된 목록"},
            "status": {"privacyStatus": "private"}, "contentDetails": {"itemCount": size}}


def item(item_id, video_id):
    return {"id": item_id, "contentDetails": {"videoId": video_id}}


class SavedTargetAuditTests(unittest.TestCase):
    def setUp(self):
        # 쓰기 메서드는 모의 서비스에서 제공하지 않는다.
        service = Mock(spec_set=["channels", "playlists", "playlistItems"])
        self.channels = service.channels.return_value = Mock(spec_set=["list"])
        self.playlists = service.playlists.return_value = Mock(spec_set=["list"])
        self.items = service.playlistItems.return_value = Mock(spec_set=["list"])
        self.channel_request = self.channels.list.return_value
        self.target_request = self.playlists.list.return_value
        self.item_request = self.items.list.return_value
        self.channel_request.execute.return_value = {"items": [{"id": CHANNEL}]}
        self.target_request.execute.return_value = {"items": [target_row()]}
        self.units = []
        self.api = Playlists(service, self.units.append)

    def test_paginates_and_counts_target_videos_by_distinct_playlist_item(self):
        self.target_request.execute.return_value = {"items": [target_row(size=3)]}
        self.item_request.execute.side_effect = [
            {"items": [item("a", PRESENT), item("b", OTHER)], "nextPageToken": "more"},
            {"items": [item("c", PRESENT)]},
        ]
        audit = self.api.audit_saved_target(TARGET, [PRESENT, MISSING, PRESENT])
        self.assertEqual(audit, SavedTargetAudit(True, "저장된 목록", "private", 3, {PRESENT: 2, MISSING: 0}))
        channel_params = self.channels.list.call_args.kwargs
        self.assertIs(channel_params["mine"], True)
        self.assertEqual(channel_params["part"], "id")
        target_params = self.playlists.list.call_args.kwargs
        self.assertEqual(target_params["id"], TARGET)
        self.assertEqual(set(target_params["part"].split(",")), {"snippet", "status", "contentDetails"})
        self.assertEqual([(c.kwargs["playlistId"], c.kwargs.get("pageToken")) for c in self.items.list.call_args_list],
                         [(TARGET, None), (TARGET, "more")])
        self.assertEqual(self.units, [1, 1, 1, 1])
        self.assertEqual(self.item_request.execute.call_args_list, [call(num_retries=0)] * 2)

    def test_empty_playlist_requires_an_empty_membership_page(self):
        self.item_request.execute.return_value = {"items": []}
        audit = self.api.audit_saved_target(TARGET, [MISSING])
        self.assertEqual((audit.total, audit.counts), (0, {MISSING: 0}))
        self.assertEqual(self.units, [1, 1, 1])

    def test_missing_or_ambiguous_channel_stops_before_target_lookup(self):
        for page in [{"items": []}, {"items": [{}]}, {"items": [{"id": ""}]},
                     {"items": [{"id": CHANNEL}, {"id": "UC-other"}]},
                     {"items": [{"id": CHANNEL}], "nextPageToken": "more"}]:
            with self.subTest(page=page):
                self.units.clear()
                self.channel_request.execute.return_value = page
                audit = self.api.audit_saved_target(TARGET, [PRESENT])
                self.assertIsNone(audit.owned)
                self.assertIsNone(audit.total)
                self.assertEqual(audit.counts, {})
                self.assertEqual(self.units, [1])
        self.playlists.list.assert_not_called()
        self.items.list.assert_not_called()

    def test_target_identity_or_owner_unconfirmed_stops_before_membership(self):
        for page in [{"items": []}, {"items": [dict(target_row(), id="PL-other")]},
                     {"items": [target_row(), target_row()]}, {"items": [target_row()], "nextPageToken": "more"},
                     {"items": [{"id": TARGET, "snippet": {"title": "저장된 목록"}}]},
                     {"items": [target_row(owner=" ")]}]:
            with self.subTest(page=page):
                self.units.clear()
                self.target_request.execute.return_value = page
                audit = self.api.audit_saved_target(TARGET, [PRESENT])
                self.assertIsNone(audit.owned)
                self.assertIsNone(audit.total)
                self.assertEqual(audit.counts, {})
                self.assertEqual(self.units, [1, 1])
        self.items.list.assert_not_called()

    def test_foreign_target_is_reported_without_membership(self):
        self.target_request.execute.return_value = {"items": [target_row(owner="UC-other", size=5)]}
        audit = self.api.audit_saved_target(TARGET, [MISSING])
        self.assertIs(audit.owned, False)
        self.assertIsNone(audit.total)
        self.assertEqual(audit.counts, {})
        self.items.list.assert_not_called()
        self.assertEqual(self.units, [1, 1])

    def test_unusable_metadata_count_stops_before_membership(self):
        for details in [{}, {"itemCount": True}, {"itemCount": -1}, {"itemCount": "1"}]:
            with self.subTest(details=details):
                self.units.clear()
                self.target_request.execute.return_value = {"items": [dict(target_row(), contentDetails=details)]}
                with self.assertRaises(PlaylistError):
                    self.api.audit_saved_target(TARGET, [PRESENT])
                self.assertEqual(self.units, [1, 1])
        self.items.list.assert_not_called()

    def test_malformed_incomplete_or_repeated_pages_do_not_return_partial_counts(self):
        first = {"items": [item("a", PRESENT)], "nextPageToken": "more"}
        for size, pages in [
            (0, [{}]), (0, [{"items": None}]),
            (1, [{"items": [{"contentDetails": {"videoId": PRESENT}}]}]),
            (1, [{"items": [item("a", "bad-id")]}]),
            (2, [first, {"items": [{"id": "b", "contentDetails": {}}]}]),
            (2, [first, {"items": [item("a", PRESENT)]}]),
            (2, [first, {"items": [item("b", OTHER)], "nextPageToken": "more"}]),
            (2, [{"items": [item("a", PRESENT)]}]),
            (0, [{"items": [item("a", PRESENT)]}]),
        ]:
            with self.subTest(size=size, pages=pages):
                self.units.clear()
                self.target_request.execute.return_value = {"items": [target_row(size=size)]}
                self.item_request.execute.side_effect = pages
                with self.assertRaises(PlaylistError):
                    self.api.audit_saved_target(TARGET, [PRESENT])
                self.assertEqual(self.units, [1] * (2 + len(pages)))

    def test_quota_and_transport_failures_are_charged_and_leave_no_partial_result(self):
        error_body = {"error": {"errors": [{"reason": "quotaExceeded"}], "message": "secret-server-detail"}}
        quota = HttpError(httplib2.Response({"status": "403"}), json.dumps(error_body).encode())
        self.target_request.execute.return_value = {"items": [target_row(size=2)]}
        for error, expected in [(quota, QuotaExceeded), (OSError("secret-server-detail"), PlaylistError)]:
            with self.subTest(error=type(error)):
                self.units.clear()
                self.item_request.execute.side_effect = [{"items": [item("a", PRESENT)], "nextPageToken": "more"}, error]
                with self.assertRaises(expected) as caught:
                    self.api.audit_saved_target(TARGET, [PRESENT])
                self.assertNotIn("secret-server-detail", str(caught.exception))
                self.assertEqual(self.units, [1, 1, 1, 1])
