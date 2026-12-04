"""표준 Python만 사용해 등록 순서 보존, WAL 스냅샷과 복원 거부 조건을 확인한다."""

import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.job_backup import BackupError, create_backup, restore_backup


VIDEO = "video/data/checkpoint.sqlite3"
MUSIC = "music/.data/music.sqlite3"
SCRIPT = Path(__file__).resolve().parents[1] / "tools/job_backup.py"


def files(root):
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def query(path, sql):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(sql).fetchall()


class JobBackupTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())) / "한글 작업 폴더"
        self.project = self.base / "작업실"
        self.backup = self.base / "백업"
        self.restored = self.base / "복원 사본"
        self.video = self.project / VIDEO
        self.video.parent.mkdir(parents=True)
        self.rows = [(1, "v0000000001", "added"), (2, "v0000000001", "duplicate"), (3, "v0000000002", "added")]
        with closing(sqlite3.connect(self.video)) as db:
            db.executescript("""
                CREATE TABLE jobs(id INTEGER PRIMARY KEY, label TEXT, playlist TEXT);
                CREATE TABLE items(job INTEGER, pos INTEGER, video TEXT, registration TEXT, PRIMARY KEY(job,pos));
                INSERT INTO jobs VALUES(7, '재개한 작업', 'PL-fixture-target');
            """)
            db.executemany("INSERT INTO items VALUES(7, ?, ?, ?)", self.rows)
            db.commit()

    def test_cli_round_trip_copies_only_checkpoints_and_preserves_source(self):
        music = self.project / MUSIC
        music.parent.mkdir(parents=True)
        with closing(sqlite3.connect(music)) as db:
            db.executescript("""
                CREATE TABLE tracks(job TEXT, seq INTEGER, title TEXT, delivery TEXT);
                INSERT INTO tracks VALUES('music-test', 1, '음원 후보', 'skipped');
            """)
        for name in ("video/token.json", "video/client_secrets.json", "music/browser.json", ".env",
                     "local-reports/개인 메모.txt", "video/data/another.sqlite3"):
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"excluded-fixture")
        script = self.project / "tools" / SCRIPT.name
        script.parent.mkdir()
        shutil.copyfile(SCRIPT, script)
        before = {name: (self.project / name).read_bytes() for name in files(self.project)}

        # -S로 실행하여 앱의 가상 환경이나 서드 파티 모듈 없이 쓸 수 있는지 확인한다.
        subprocess.run([sys.executable, "-S", str(script), "create", "--output", str(self.backup)],
                       check=True, capture_output=True, cwd=self.base)
        self.assertEqual(files(self.backup), {VIDEO, MUSIC, "manifest.json"})
        expected = [{"path": name, "sha256": hashlib.sha256((self.backup / name).read_bytes()).hexdigest()}
                    for name in (VIDEO, MUSIC)]
        self.assertEqual(json.loads((self.backup / "manifest.json").read_text(encoding="utf-8")),
                         {"version": 1, "files": expected})
        (self.backup / "추가 파일.txt").write_text("복원 제외", encoding="utf-8")
        subprocess.run([sys.executable, "-S", str(script), "restore", "--backup", str(self.backup),
                        "--output", str(self.restored)], check=True, capture_output=True, cwd=self.base)
        self.assertEqual(files(self.restored), {VIDEO, MUSIC})
        self.assertEqual(query(self.restored / VIDEO, "SELECT id,label,playlist FROM jobs"),
                         [(7, "재개한 작업", "PL-fixture-target")])
        self.assertEqual(query(self.restored / VIDEO, "SELECT pos,video,registration FROM items WHERE job=7 ORDER BY pos"),
                         self.rows)
        self.assertEqual(query(self.restored / MUSIC, "SELECT job,seq,title,delivery FROM tracks"),
                         [("music-test", 1, "음원 후보", "skipped")])
        self.assertEqual({name: (self.project / name).read_bytes() for name in files(self.project)}, before)

    def test_committed_wal_row_is_captured_without_copying_sidecars(self):
        with closing(sqlite3.connect(self.video)) as writer:
            self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
            writer.execute("PRAGMA wal_autocheckpoint=0")
            writer.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            main_before = self.video.read_bytes()
            writer.execute("UPDATE jobs SET label='WAL에만 기록' WHERE id=7")
            writer.commit()
            self.assertEqual(self.video.read_bytes(), main_before)
            self.assertGreater(Path(str(self.video) + "-wal").stat().st_size, 0)
            self.assertEqual(create_backup(self.project, self.backup), [VIDEO])
            self.assertEqual(files(self.backup), {VIDEO, "manifest.json"})
        self.assertEqual(restore_backup(self.backup, self.restored), [VIDEO])
        self.assertEqual(query(self.restored / VIDEO, "SELECT label FROM jobs"), [("WAL에만 기록",)])
        self.assertEqual(query(self.video, "SELECT label FROM jobs"), [("WAL에만 기록",)])

    def test_damaged_partial_or_unrecognized_manifest_cannot_publish_an_output(self):
        create_backup(self.project, self.backup)
        for case in ("missing-manifest", "missing-db", "wrong-hash", "damaged-db", "unknown-path", "traversal"):
            with self.subTest(case=case):
                bad = self.base / case
                shutil.copytree(self.backup, bad)
                manifest = bad / "manifest.json"
                if case == "missing-manifest":
                    manifest.unlink()
                elif case == "missing-db":
                    (bad / VIDEO).unlink()
                elif case == "wrong-hash":
                    with (bad / VIDEO).open("ab") as db:
                        db.write(b"unexpected change")
                elif case == "damaged-db":
                    damaged = b"invalid SQLite despite matching manifest hash"
                    (bad / VIDEO).write_bytes(damaged)
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    data["files"][0]["sha256"] = hashlib.sha256(damaged).hexdigest()
                    manifest.write_text(json.dumps(data), encoding="utf-8")
                else:
                    extra = "video/token.json" if case == "unknown-path" else "../unlisted.sqlite3"
                    shutil.copyfile(bad / VIDEO, bad / extra)
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    data["files"].append({**data["files"][0], "path": extra})
                    manifest.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(BackupError):
                    restore_backup(bad, self.restored)
                self.assertFalse(self.restored.exists())

    def test_existing_destinations_and_missing_or_damaged_sources_are_preserved(self):
        create_backup(self.project, self.backup)
        before = {name: (self.backup / name).read_bytes() for name in files(self.backup)}
        with self.assertRaises(BackupError):
            create_backup(self.project, self.backup)
        self.assertEqual({name: (self.backup / name).read_bytes() for name in files(self.backup)}, before)
        self.restored.mkdir()
        with self.assertRaises(BackupError):
            restore_backup(self.backup, self.restored)
        marker = self.restored / "기존 작업.txt"
        marker.write_bytes(b"original")
        with self.assertRaises(BackupError):
            restore_backup(self.backup, self.restored)
        self.assertEqual(files(self.restored), {marker.name})
        self.assertEqual(marker.read_bytes(), b"original")

        new_output = self.base / "미완료 백업"
        music = self.project / MUSIC
        music.parent.mkdir(parents=True)
        music.write_bytes(b"invalid SQLite file")
        with self.assertRaises(BackupError):
            create_backup(self.project, new_output)
        self.assertFalse(new_output.exists())
        self.assertEqual(music.read_bytes(), b"invalid SQLite file")
        empty = self.base / "빈 프로젝트"
        empty.mkdir()
        with self.assertRaises(BackupError):
            create_backup(empty, new_output)
        self.assertFalse(new_output.exists())
