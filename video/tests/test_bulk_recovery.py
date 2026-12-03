"""LOCAL-11 — 1,001개 영상의 응답 유실·쿼터 중단 후 등록/CSV 정합성 검증."""

import codecs
import csv
import sys
import unittest
from collections import Counter
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch

# Windows에서도 video 폴더에서 독립적으로 테스트를 실행할 수 있다.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video import app
from video.core.checkpoint import Store
from video.core.playlist import PlaylistError, Playlists, QuotaExceeded
from video.core.register import publish


def report_bytes(store: Store, job: int) -> bytes:
    """화면의 CSV 다운로드 버튼이 실제로 전달받는 바이트를 수집한다."""
    csv_column, md_column = Mock(), Mock()
    with patch.object(app.st, "columns", return_value=(csv_column, md_column)):
        app.download_report(app.export_table(store.items(job)), "video-all", "전체 결과")
    csv_column.download_button.assert_called_once()
    return csv_column.download_button.call_args.args[1]


class BulkRecoveryTests(unittest.TestCase):
    def test_lost_ack_quota_resume_and_csv_for_1001_videos(self) -> None:
        ids = [f"v{i:010d}" for i in range(1, 1002)]
        playlist = "PL-local-11"
        preexisting, lost_ack, quota = ids[0], ids[500], ids[750]
        remote = [preexisting]  # 실제 등록을 리스트로 쌓아 잘못된 재전송이 가려지지 않게 한다.
        attempts: Counter[str] = Counter()
        api = Mock(spec_set=Playlists)

        def existing(target: str) -> set[str]:
            self.assertEqual(target, playlist)
            return set(remote)

        def add(target: str, video_id: str) -> None:
            self.assertEqual(target, playlist)
            attempts[video_id] += 1
            if video_id == quota and attempts[video_id] == 1:
                raise QuotaExceeded("모의 일일 할당량 소진")
            remote.append(video_id)
            if video_id == lost_ack and attempts[video_id] == 1:
                raise PlaylistError("모의 등록 후 응답 유실")

        api.existing.side_effect = existing
        api.add.side_effect = add
        progress = Mock()

        with TemporaryDirectory() as folder:
            path = Path(folder) / "상태.sqlite3"
            store = Store(path)
            items = [(f"https://www.youtube.com/watch?v={vid}", vid) for vid in ids]
            job = store.new_job("LOCAL-11", items, {})

            # 첫 실행만 대상 ID를 전달한다. 이후에는 디스크에 남은 작업을 열어 재개한다.
            with self.assertRaisesRegex(PlaylistError, "응답 유실"):
                publish(store, job, api, playlist, "", "", "private", progress)
            store = Store(path)
            self.assertEqual(store.job(job)["playlist"], playlist)
            rows = store.items(job)
            self.assertEqual(remote, ids[:501])
            self.assertEqual(rows[500]["registration"], "sending")
            self.assertEqual(Counter(r["registration"] for r in rows),
                             {"added": 499, "duplicate": 1, "sending": 1, "pending": 500})

            with self.assertRaises(QuotaExceeded):
                publish(store, job, api, None, "", "", "private", progress)
            store = Store(path)
            self.assertEqual(store.job(job)["playlist"], playlist)
            rows = store.items(job)
            self.assertEqual(remote, ids[:750])
            self.assertEqual(rows[500]["registration"], "added")
            self.assertEqual(rows[750]["registration"], "pending")
            self.assertEqual(Counter(r["registration"] for r in rows),
                             {"added": 749, "duplicate": 1, "pending": 251})

            self.assertEqual(publish(store, job, api, None, "", "", "private", progress), playlist)
            self.assertEqual(progress.call_args.args[:2], (1001, 1001))
            self.assertEqual(remote, ids)
            expected_attempts = Counter(ids[1:])
            expected_attempts[quota] += 1  # 할당량 거절 1회만 실제 추가 전에 재시도한다.
            self.assertEqual(attempts, expected_attempts)
            final = Store(path)
            rows = final.items(job)
            self.assertEqual([r["video"] for r in rows], ids)
            self.assertEqual([r["registration"] for r in rows], ["duplicate"] + ["added"] * 1000)
            payload = report_bytes(final, job)
            self.assertTrue(payload.startswith(codecs.BOM_UTF8))
            exported = list(csv.DictReader(StringIO(payload.decode("utf-8-sig"))))
            labels = {"added": "등록 성공", "duplicate": "중복"}
            self.assertEqual([(int(r["순번"]), r["영상 ID"], r["등록"]) for r in exported],
                             [(r["pos"], r["video"], labels[r["registration"]]) for r in rows])
            self.assertEqual([r["영상 ID"] for r in exported], remote)

            # 완료된 작업을 다시 열어도 등록 횟수와 결과 CSV가 그대로여야 한다.
            self.assertEqual(publish(final, job, api, None, "", "", "private", progress), playlist)
            self.assertEqual(remote, ids)
            self.assertEqual(attempts, expected_attempts)
            self.assertEqual(report_bytes(Store(path), job), payload)
            self.assertEqual(api.existing.call_args_list, [call(playlist)] * 4)
            api.create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
