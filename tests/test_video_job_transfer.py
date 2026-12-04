"""두 PC의 임시 작업 DB 사이에서 한 영상 작업의 이동과 이어서 등록을 검증한다."""

import hashlib
import json
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import Mock, call

from video.core.job_transfer import TransferError, export_job, import_job, read_transfer


A, B = "v0000000001", "v0000000002"
TARGET = "PL-transfer-fixture"
CLI = Path(__file__).resolve().parents[1] / "tools/video_job_transfer.py"


def comparable_job(store, number):
    header = dict(store.job(number))
    header.pop("id")
    header["filters"] = json.loads(header["filters"])
    items = store.items(number)
    for row in items:
        row.pop("job")
        row["candidates"] = json.loads(row["candidates"])
    return header, items


class VideoJobTransferTests(unittest.TestCase):
    def setUp(self):
        from video.core.checkpoint import Store

        root = Path(self.enterContext(TemporaryDirectory()))
        self.work = Store(root / "직장 PC" / "video/data/checkpoint.sqlite3")
        self.home = Store(root / "집 PC" / "video/data/checkpoint.sqlite3")
        self.file = root / "전달할 한 작업.json"

    def new_job(self, store, title):
        return store.new_job(title, [(f"https://youtu.be/{vid}", vid) for vid in (A, A, B)],
                             {"exclude_short": False, "priority": "조회수"})

    def test_cli_moves_only_chosen_completed_job_around_colliding_local_ids(self):
        for i in range(1, 7):
            self.work.new_job(f"work-only-{i}", [(f"pending-only-{i}", None)], {})
        source = self.new_job(self.work, "보낼 작업")
        self.assertEqual(source, 7)
        candidate = {"id": B, "title": "확정한 영상", "channel": "시험 채널", "score": 81.5,
                     "duration": 140, "webpage_url": f"https://www.youtube.com/watch?v={B}"}
        self.work.match(source, 3, "수정한 검색어", [candidate], candidate)
        self.work.set_target(source, TARGET)
        for pos, state in enumerate(["added", "duplicate", "added"], 1):
            self.work.mark(source, pos, state)
        for i in range(1, 8):
            self.home.new_job(f"home-only-{i}", [("이 PC의 입력", None)], {})
        self.work.charge("work-only-quota-day", 83)
        self.home.charge("home-only-quota-day", 17)
        private_files = ("video/token.json", "video/client_secrets.json", "music/browser.json", "local-reports/memo.txt")
        for relative in private_files:
            private = self.work.path.parents[2] / relative
            private.parent.mkdir(parents=True, exist_ok=True)
            private.write_bytes(b"private-fixture-only")
        local_jobs = {j["id"]: comparable_job(self.home, j["id"]) for j in self.home.jobs()}
        source_before = self.work.path.read_bytes()
        expected = comparable_job(self.work, source)

        def cli(*args, success=True):
            result = subprocess.run([sys.executable, "-X", "utf8", "-S", str(CLI), *map(str, args)],
                                    cwd=self.file.parent, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode == 0, success, result.stderr)
            return result.stdout.splitlines()

        self.assertEqual(cli("list", "--db", self.work.path),
                         ["#7 · 보낼 작업", *(f"#{i} · work-only-{i}" for i in range(6, 0, -1)), "로컬 영상 작업 총 7개"])
        empty_db = self.file.parent / "새로 열 PC" / "data.sqlite3"
        self.assertEqual(cli("list", "--db", empty_db), ["로컬 영상 작업 총 0개"])
        self.assertFalse(empty_db.exists())
        cli("export", "--db", self.work.path, "--job", source, "--output", self.file)
        exported = self.file.read_bytes()
        payload = read_transfer(exported)
        self.assertEqual(set(payload), {"label", "filters", "playlist", "creating", "items"})
        self.assertEqual((payload["label"], payload["playlist"]), ("보낼 작업", TARGET))
        self.assertEqual([(r["video"], r["registration"]) for r in payload["items"]],
                         [(A, "added"), (A, "duplicate"), (B, "added")])
        for private in (b"private-fixture-only", b"work-only-", b"pending-only-", b"home-only-"):
            self.assertNotIn(private, exported)
        cli("export", "--db", self.work.path, "--job", "6", "--output", self.file, success=False)
        self.assertEqual(self.file.read_bytes(), exported)
        self.assertNotIn("순번\t영상 ID\t등록 상태", cli("inspect", "--input", self.file))
        details = cli("inspect", "--input", self.file, "--rows")
        start = details.index("순번\t영상 ID\t등록 상태") + 1
        self.assertEqual(details[start:start + 3], [f"1\t{A}\tadded", f"2\t{A}\tduplicate", f"3\t{B}\tadded"])
        cli("import", "--db", self.home.path, "--input", self.file)
        cli("import", "--db", self.home.path, "--input", self.file)
        added = [j["id"] for j in self.home.jobs() if j["id"] not in local_jobs]
        self.assertEqual(len(added), 1)
        self.assertEqual(comparable_job(self.home, added[0]), expected)
        self.assertEqual({n: comparable_job(self.home, n) for n in local_jobs}, local_jobs)
        self.assertEqual(self.work.path.read_bytes(), source_before)
        for relative in private_files:
            self.assertEqual((self.work.path.parents[2] / relative).read_bytes(), b"private-fixture-only")
            self.assertFalse((self.home.path.parents[2] / relative).exists())
        self.assertEqual(self.home.usage("home-only-quota-day"), 17)
        self.assertEqual(self.home.usage("work-only-quota-day"), 0)

    @unittest.skipUnless(find_spec("googleapiclient") and find_spec("filelock"), "영상 등록 모듈 의존성 설치 필요")
    def test_imported_uncertain_registration_resumes_without_replaying_old_snapshot(self):
        from video.core.playlist import PlaylistError, Playlists
        from video.core.register import publish

        job = self.new_job(self.work, "등록 이어가기")
        self.work.set_target(job, TARGET)
        self.work.mark(job, 1, "sending")
        raw = export_job(self.work.path, job)
        imported, created = import_job(self.home.path, raw)
        self.assertTrue(created)
        api = Mock(spec_set=Playlists)
        api.existing.return_value = {A}
        self.assertEqual(publish(self.home, imported, api, None, "", "", "private", Mock()), TARGET)
        self.assertEqual(api.mock_calls, [call.existing(TARGET), call.add(TARGET, B)])
        self.assertEqual(import_job(self.home.path, raw), (imported, False))
        self.assertEqual([r["registration"] for r in self.home.items(imported)], ["added", "duplicate", "added"])
        self.assertEqual([r["registration"] for r in self.work.items(job)], ["sending", "pending", "pending"])
        self.work.mark(job, 1, "added")
        newer, created = import_job(self.home.path, export_job(self.work.path, job))
        self.assertTrue(created)
        self.assertNotEqual(newer, imported)
        self.assertEqual([r["registration"] for r in self.home.items(newer)], ["added", "pending", "pending"])
        self.assertEqual([r["registration"] for r in self.home.items(imported)], ["added", "duplicate", "added"])

        uncertain = self.new_job(self.work, "생성 확인 대기")
        self.work.set_target(uncertain, None, creating=True)
        imported, created = import_job(self.home.path, export_job(self.work.path, uncertain))
        self.assertTrue(created)
        api.reset_mock()
        with self.assertRaises(PlaylistError):
            publish(self.home, imported, api, None, "새 목록", "", "private", Mock())
        self.assertEqual(api.mock_calls, [])
        self.assertEqual(self.home.job(imported)["creating"], 1)

    def test_simultaneous_imports_of_one_snapshot_create_only_one_job(self):
        from video.core.checkpoint import Store

        job = self.new_job(self.work, "한 번만")
        raw = export_job(self.work.path, job)
        new_db = self.file.parent / "새 PC" / "video/data/checkpoint.sqlite3"
        barrier = Barrier(4, timeout=10)

        def import_after_barrier():
            barrier.wait()
            return import_job(new_db, raw)

        with ThreadPoolExecutor(max_workers=4) as pool:
            attempts = [pool.submit(import_after_barrier) for _ in range(4)]
            results = [attempt.result(timeout=30) for attempt in attempts]
        self.assertEqual(sum(created for _, created in results), 1)
        self.assertEqual(len({n for n, _ in results}), 1)
        reopened = Store(new_db)
        only, = reopened.jobs()
        self.assertEqual(comparable_job(reopened, only["id"]), comparable_job(self.work, job))

    def test_invalid_snapshot_is_refused_before_initializing_destination(self):
        raw = export_job(self.work.path, self.new_job(self.work, "검사"))
        unsigned = json.loads(raw)
        unsigned["job"]["label"] = "변조한 이름"
        bad_row = json.loads(raw)
        bad_row["job"]["items"][-1]["registration"] = "unknown-state"
        canonical = json.dumps(bad_row["job"], sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        bad_row["sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        new_db = self.file.parent / "아직 없는 폴더" / "checkpoint.sqlite3"
        for packet in (b"{", json.dumps(unsigned).encode(), json.dumps(bad_row).encode()):
            with self.subTest(packet=packet[:45]):
                with self.assertRaises(TransferError):
                    import_job(new_db, packet)
                self.assertFalse(new_db.exists())

    def test_mid_import_database_failure_rolls_back_all_rows_and_the_receipt(self):
        raw = export_job(self.work.path, self.new_job(self.work, "트랜잭션"))
        existing = self.new_job(self.home, "기존 작업")
        before = comparable_job(self.home, existing)
        with self.home.connect() as db:
            db.executescript("""
                CREATE TRIGGER fail_third BEFORE INSERT ON items WHEN NEW.pos=3
                BEGIN SELECT RAISE(ABORT, 'synthetic third-row error'); END;
            """)
        with self.assertRaises(TransferError):
            import_job(self.home.path, raw)
        self.assertEqual([j["id"] for j in self.home.jobs()], [existing])
        self.assertEqual(comparable_job(self.home, existing), before)
        with self.home.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM items").fetchone()[0], 3)
            db.execute("DROP TRIGGER fail_third")
        imported, created = import_job(self.home.path, raw)
        self.assertTrue(created)
        self.assertEqual(len(self.home.items(imported)), 3)
