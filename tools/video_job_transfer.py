"""영상 작업 한 건을 오프라인 인계 파일로 내보내고 확인하거나 가져온다."""

from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    # 스크립트를 다른 작업 폴더에서 실행해도 이 설치본의 코어와 DB를 사용한다.
    sys.path.insert(0, str(PROJECT_ROOT))

from video.core.job_transfer import MAX_BYTES, TransferError, export_job, import_job, list_jobs, read_transfer

DEFAULT_DB = PROJECT_ROOT / "video" / "data" / "checkpoint.sqlite3"


def _read_file(path: Path) -> bytes:
    if not path.is_file():
        raise TransferError("인계 파일을 찾을 수 없습니다. --input에 실제 파일 경로를 지정하세요.")
    with path.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size > MAX_BYTES:
            raise TransferError(f"인계 파일은 {MAX_BYTES // (1024 * 1024)} MiB까지 읽을 수 있습니다.")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise TransferError("인계 파일의 크기가 허용 범위를 초과했습니다.")
    return raw


def _write_new(path: Path, raw: bytes) -> None:
    if os.path.lexists(path):
        raise TransferError("출력 경로가 이미 있습니다. 새 파일명을 지정하거나 inspect로 기존 파일을 확인하세요.")
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".video-job-", suffix=".tmp", delete=False) as stream:
            staged = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        # 다른 내보내기가 동시에 끝나더라도 완성된 새 파일만 게시한다.
        if os.name == "nt":
            staged.rename(path)  # Windows에서는 대상이 있으면 rename이 실패한다.
        else:
            os.link(staged, path)
    except FileExistsError:
        raise TransferError("출력 경로가 이미 있습니다. 다른 새 파일명을 지정하세요.") from None
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def _console_text(value: str) -> str:
    # 외부에서 전달받은 이름의 줄바꿈·터미널 제어문자는 한 줄의 이스케이프 표기로 출력한다.
    return "".join(ch if ch.isprintable() else ascii(ch)[1:-1] for ch in value)


def _summary(raw: bytes, *, show_identity: bool = False, show_rows: bool = False) -> str:
    payload = read_transfer(raw)
    counts = Counter(row["registration"] for row in payload["items"])
    target = "연결됨" if payload["playlist"] else ("생성 확인 필요" if payload["creating"] else "미연결")
    counts_line = (
        f"항목 {len(payload['items'])}건 · 등록 성공 {counts['added']}건 · 중복 {counts['duplicate']}건"
        f" · 실패 {counts['failed']}건 · 대기 {counts['pending']}건"
        f" · 전송 확인 필요 {counts['sending']}건 · 대상 목록 {target}"
    )
    lines = []
    if show_identity:
        label = _console_text(payload["label"])
        playlist = _console_text(payload["playlist"]) if payload["playlist"] else "없음"
        lines.extend((f"작업 이름 · {label}", f"저장된 대상 재생목록 ID · {playlist}"))
    lines.append(counts_line)
    if show_rows:
        lines.append("순번\t영상 ID\t등록 상태")
        lines.extend(f"{row['pos']}\t{row['video'] or '-'}\t{row['registration']}" for row in payload["items"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    listing = commands.add_parser("list", help="이 PC에 저장된 영상 작업 번호와 이름 확인")
    export = commands.add_parser("export", help="현재 PC의 영상 작업 한 건을 새 파일에 저장")
    export.add_argument("--job", type=int, required=True, metavar="번호", help="내보낼 로컬 영상 작업 번호")
    export.add_argument("--output", type=Path, required=True, metavar="파일", help="새 인계 파일 경로 (기존 파일 덮어쓰기 금지)")
    inspect = commands.add_parser("inspect", help="인계 파일의 무결성과 작업 상태를 확인")
    inspect.add_argument("--rows", action="store_true", help="각 행의 순번, 영상 ID와 등록 상태를 저장된 순서로 출력")
    restore = commands.add_parser("import", help="새 로컬 작업으로 가져오기 (동일 내용 재처리 시 기존 작업 재사용)")
    for command in (inspect, restore):
        command.add_argument("--input", type=Path, required=True, metavar="파일", help="전달받은 인계 파일")
    for command in (listing, export, restore):
        command.add_argument("--db", type=Path, default=DEFAULT_DB, metavar="DB", help="로컬 영상 작업 DB 경로")
    args = parser.parse_args(argv)
    try:
        if args.action == "list":
            jobs = list_jobs(args.db)
            for job in jobs:
                print(f"#{job['id']} · {_console_text(job['label'])}")
            print(f"로컬 영상 작업 총 {len(jobs)}개")
            return 0
        if args.action == "export":
            if not 1 <= args.job <= 2**63 - 1:
                raise TransferError("DB에 표시된 양의 정수 작업 번호를 입력하세요.")
            raw = export_job(args.db, args.job)
            summary = _summary(raw)
            _write_new(args.output, raw)
            message = f"내보내기 완료 · 로컬 영상 작업 #{args.job}"
        else:
            raw = _read_file(args.input)
            summary = _summary(raw, show_identity=args.action == "inspect", show_rows=getattr(args, "rows", False))
            if args.action == "import":
                job, created = import_job(args.db, raw)
                message = f"가져오기 완료 · 새 로컬 영상 작업 #{job}" if created else f"기존 로컬 영상 작업 #{job} 재사용"
            else:
                message = "인계 파일 검증 완료"
        print(message)
        print(summary)
        print(f"파일 SHA-256 · {hashlib.sha256(raw).hexdigest()}")
        return 0
    except TransferError as exc:
        print(f"작업 인계 오류 · {exc}", file=sys.stderr)
    except (OSError, sqlite3.Error):
        print("파일이나 DB에 접근할 수 없습니다. 경로, 권한, 남은 공간과 진행 중인 작업을 확인하세요.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    # Windows의 레거시 출력 인코딩에서도 이모지가 있는 작업을 검사할 수 있다.
    sys.stdout.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
