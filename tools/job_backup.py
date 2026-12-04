"""두 앱의 SQLite 작업 기록을 새 폴더에 백업하고 별도 폴더로 복원한다."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

DATABASES = ("video/data/checkpoint.sqlite3", "music/.data/music.sqlite3")
MANIFEST = "manifest.json"
VERSION = 1


class BackupError(RuntimeError):
    """화면과 CLI에 표시할 수 있는 백업·복원 오류."""


def _path(value: Path) -> Path:
    return Path(os.path.abspath(value.expanduser()))


def _exists(path: Path) -> bool:
    """링크와 Windows 재분석 지점이 가리키는 다른 위치를 사용하지 않는다."""
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            return False
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise BackupError("심볼릭 링크 또는 연결 폴더가 포함되어 있습니다. 실제 폴더와 파일을 선택하세요.")
    return True


def _source_file(path: Path) -> bool:
    if not _exists(path):
        return False
    if not path.is_file():
        raise BackupError(f"일반 파일이 필요합니다({path.name}).")
    return True


@contextmanager
def _staged_output(output: Path) -> Iterator[Path]:
    if _exists(output):
        raise BackupError("출력 경로가 이미 있습니다. 아직 없는 새 폴더를 지정하세요.")
    output.parent.mkdir(parents=True, exist_ok=True)
    # 같은 파일시스템에서 검증을 끝낸 결과 폴더 전체를 한 번에 공개한다.
    with tempfile.TemporaryDirectory(prefix=".job-backup-", dir=output.parent) as temporary:
        staged = Path(temporary) / "result"
        staged.mkdir()
        yield staged
        if _exists(output):
            raise BackupError("처리 중 출력 경로가 생겼습니다. 다른 새 폴더를 지정하세요.")
        staged.rename(output)


def _database_uri(path: Path, *, immutable: bool = False) -> str:
    return path.as_uri() + ("?mode=ro&immutable=1" if immutable else "?mode=ro")


def _check_database(path: Path) -> None:
    # 검증 대상은 프로그램이 만든 단독 사본이다. 옆에 놓인 WAL 등의 영향을 받지 않는다.
    with path.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\0":
            raise BackupError(f"SQLite 작업 DB 형식이 아닙니다({path.name}).")
    with closing(sqlite3.connect(_database_uri(path, immutable=True), uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise BackupError(f"SQLite 작업 DB 무결성 검사에 실패했습니다({path.name}).")


def _snapshot(source: Path, dest: Path) -> None:
    with source.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\0":
            raise BackupError(f"SQLite 작업 DB 형식이 아닙니다({source.name}).")
    # 읽기 전용 원본 연결로 커밋된 WAL을 포함한 일관된 SQLite 사본을 얻는다.
    last_progress = time.monotonic()

    def check_lock(status: int, remaining: int, total: int) -> None:
        nonlocal last_progress
        if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            if time.monotonic() - last_progress > 15:
                raise BackupError("작업 DB가 사용 중입니다. 진행 중인 등록이 끝난 뒤 다시 시도하세요.")
        else:
            last_progress = time.monotonic()

    with closing(sqlite3.connect(_database_uri(source), uri=True)) as original:
        with closing(sqlite3.connect(dest)) as copy:
            original.backup(copy, pages=256, progress=check_lock, sleep=0.1)
    _check_database(dest)


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def create_backup(project: Path, output: Path) -> list[str]:
    """존재하는 작업 DB만 백업하고 매니페스트에 기록한 상대 경로 목록을 반환한다."""
    try:
        root, out = _path(project), _path(output)
        if any(out.is_relative_to(root / rel) or (root / rel).is_relative_to(out) for rel in DATABASES):
            raise BackupError("백업 출력 경로와 원본 작업 DB 경로가 겹칩니다. 별도 폴더를 지정하세요.")
        available = [rel for rel in DATABASES if _source_file(root / rel)]
        if not available:
            raise BackupError("백업할 작업 DB가 없습니다. 영상 또는 음원 앱에 저장한 작업이 있는지 확인하세요.")
        with _staged_output(out) as staged:
            files = []
            for rel in available:
                dest = staged / rel
                dest.parent.mkdir(parents=True)
                _snapshot(root / rel, dest)
                files.append({"path": rel, "sha256": _digest(dest)})
            manifest = {"version": VERSION, "files": files}
            (staged / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return available
    except (OSError, sqlite3.Error):
        raise BackupError("작업 DB를 백업하지 못했습니다. DB 상태와 폴더 권한, 여유 공간을 확인하세요.") from None


def _manifest_files(backup: Path) -> dict[str, str]:
    path = backup / MANIFEST
    if not _source_file(path):
        raise BackupError("선택한 폴더에 manifest.json이 없습니다.")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, RecursionError):
        raise BackupError("manifest.json을 읽지 못했습니다. 원본 백업을 확인하세요.") from None
    if not isinstance(manifest, dict) or type(manifest.get("version")) is not int or manifest["version"] != VERSION:
        raise BackupError("지원하지 않는 작업 백업 버전입니다.")
    files = manifest.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= len(DATABASES):
        raise BackupError("백업의 작업 DB 목록이 올바르지 않습니다.")
    hashes = {}
    for entry in files:
        if not isinstance(entry, dict):
            raise BackupError("백업의 작업 DB 항목이 올바르지 않습니다.")
        rel, digest = entry.get("path"), entry.get("sha256")
        if rel not in DATABASES or rel in hashes:
            raise BackupError("백업에 허용되지 않거나 중복된 작업 DB 경로가 있습니다.")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise BackupError("백업의 SHA-256 형식이 올바르지 않습니다.")
        hashes[rel] = digest
    return hashes


def restore_backup(backup: Path, output: Path) -> list[str]:
    """사본의 체크섬과 DB 무결성을 검증한 뒤 새 프로젝트 구조로 복원한다."""
    try:
        root, out = _path(backup), _path(output)
        if out.is_relative_to(root):
            raise BackupError("백업 폴더 바깥의 새 복원 경로를 지정하세요.")
        hashes = _manifest_files(root)
        restored = [rel for rel in DATABASES if rel in hashes]
        with _staged_output(out) as staged:
            for rel in restored:
                if not _source_file(root / rel):
                    raise BackupError(f"백업에 작업 DB가 누락되었습니다({rel}).")
                dest = staged / rel
                dest.parent.mkdir(parents=True)
                shutil.copyfile(root / rel, dest)
                if _digest(dest) != hashes[rel]:
                    raise BackupError(f"작업 DB의 SHA-256이 일치하지 않습니다({rel}).")
                _check_database(dest)
        return restored
    except (OSError, sqlite3.Error):
        raise BackupError("작업 DB를 복원하지 못했습니다. 백업 상태와 폴더 권한, 여유 공간을 확인하세요.") from None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    create = actions.add_parser("create", help="현재 프로젝트의 작업 백업 생성")
    create.add_argument("--output", type=Path, required=True, help="새 백업 폴더")
    restore = actions.add_parser("restore", help="별도 폴더에 작업 DB 복원")
    restore.add_argument("--backup", type=Path, required=True, help="manifest.json이 있는 백업 폴더")
    restore.add_argument("--output", type=Path, required=True, help="새 복원 폴더")
    args = parser.parse_args()
    try:
        if args.action == "create":
            files = create_backup(Path(__file__).resolve().parents[1], args.output)
            action = "백업"
        else:
            files = restore_backup(args.backup, args.output)
            action = "복원"
    except BackupError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"{action} 완료 · {len(files)}개 DB · {_path(args.output)}")
    for rel in files:
        print(rel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
