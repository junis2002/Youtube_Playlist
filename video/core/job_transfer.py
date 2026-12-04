"""선택한 영상 작업 하나를 JSON으로 옮긴다. Google 인증과 원격 API는 사용하지 않는다."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from .checkpoint import Store

MAX_BYTES = 64 * 1024 * 1024
VERSION = 1
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
ITEM_FIELDS = ("pos", "original", "query", "status", "video", "score", "candidates", "registration")
FILTER_FIELDS = {"exclude_short", "min_minutes", "max_minutes", "priority", "channel", "exclude"}
CANDIDATE_FIELDS = {"id", "title", "channel", "duration", "view_count", "score", "thumbnail", "webpage_url"}


class TransferError(ValueError):
    """화면이나 CLI에 표시할 수 있는 작업 파일 오류."""


def _require(condition: bool, field: str) -> None:
    if not condition:
        raise TransferError(f"영상 작업의 {field} 값이 올바르지 않습니다.")


def _unique_dict(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    _require(len(result) == len(pairs), "중복 JSON 필드")
    return result


def _json(data: str) -> Any:
    try:
        return json.loads(data, object_pairs_hook=_unique_dict)
    except (ValueError, TypeError, RecursionError):
        raise TransferError("올바른 UTF-8 JSON 영상 작업 파일인지 확인하세요.") from None


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError, TypeError):
        raise TransferError("영상 작업에 JSON으로 표현할 수 없는 값이 있습니다.") from None


def _digest(job: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(job)).hexdigest()


def _number(value: Any, upper: int | float = math.inf) -> bool:
    return type(value) in (int, float) and 0 <= value < math.inf and value <= upper


def _video(value: Any) -> bool:
    return isinstance(value, str) and VIDEO_ID.fullmatch(value) is not None


def _validate_filters(filters: Any) -> None:
    _require(isinstance(filters, dict) and filters.keys() <= FILTER_FIELDS, "검색 필터")
    _require(type(filters.get("exclude_short", False)) is bool, "짧은 영상 제외")
    for key in ("min_minutes", "max_minutes"):
        _require(_number(filters.get(key, 0)), "길이 필터")
    _require(all(isinstance(filters.get(key, ""), str) for key in ("channel", "exclude")), "검색 필터 문자열")
    _require(filters.get("priority", "유사도") in ("유사도", "조회수", "채널명 포함"), "후보 정렬 기준")


def _validate_candidate(candidate: Any) -> None:
    _require(isinstance(candidate, dict) and candidate.keys() <= CANDIDATE_FIELDS, "검색 후보")
    vid = candidate.get("id")
    _require(_video(vid), "후보 영상 ID")
    _require(all(isinstance(candidate.get(key), str) for key in ("title", "channel")), "후보 제목·채널")
    for key in ("duration", "view_count", "score"):
        value = candidate.get(key)
        _require(value is None or _number(value, 100 if key == "score" else math.inf), "후보 수치")
    # 링크·썸네일은 선택 후보의 공개 YouTube 주소만 허용한다. 로컬 파일은 해석하지 않는다.
    _require(candidate.get("webpage_url") in (f"https://www.youtube.com/watch?v={vid}",
                                              f"https://youtube.com/watch?v={vid}", f"https://youtu.be/{vid}"),
             "후보 영상 링크")
    thumbnail = candidate.get("thumbnail")
    if thumbnail:
        _require(isinstance(thumbnail, str) and re.fullmatch(
            rf"https://(?:i\.ytimg\.com|img\.youtube\.com)/(?:vi|vi_webp)/{vid}/[A-Za-z0-9_-]+\.(?:jpg|webp|png)",
            thumbnail) is not None, "후보 썸네일 주소")
    else:
        _require(thumbnail in (None, ""), "후보 썸네일")


def _validate_job(job: Any) -> None:
    _require(isinstance(job, dict) and job.keys() == {"label", "filters", "playlist", "creating", "items"}, "작업 필드")
    _require(isinstance(job["label"], str) and bool(job["label"].strip()), "작업 이름")
    _validate_filters(job["filters"])
    target = job["playlist"]
    _require(target is None or (isinstance(target, str) and re.fullmatch(r"[A-Za-z0-9_-]+", target) is not None), "목록 ID")
    _require(type(job["creating"]) is bool and not (job["creating"] and target), "목록 생성 상태")
    _require(isinstance(job["items"], list) and bool(job["items"]), "입력 행 목록")
    last_pos = 0
    for row in job["items"]:
        _require(isinstance(row, dict) and row.keys() == set(ITEM_FIELDS), "입력 행 필드")
        pos = row["pos"]
        _require(type(pos) is int and last_pos < pos <= 2**63 - 1, "입력 행 순서")
        last_pos = pos
        _require(isinstance(row["original"], str) and isinstance(row["query"], str), "원문·검색어")
        status, registration, vid = row["status"], row["registration"], row["video"]
        _require(status in ("pending", "High", "Low", "Not Found", "Manual"), "검색 상태")
        _require(registration in ("pending", "sending", "added", "duplicate", "failed"), "등록 상태")
        _require(registration == "pending" or (target is not None and status in ("High", "Manual")), "등록 대상·상태")
        score = row["score"]
        _require(score is None or _number(score, 100), "선택 점수")
        choices = row["candidates"]
        _require(isinstance(choices, list) and len(choices) <= 5, "검색 후보 목록")
        for candidate in choices:
            _validate_candidate(candidate)
        if status in ("pending", "Not Found"):
            _require(vid is None and score is None and not choices, "미선택 행")
        else:
            _require(_video(vid) and (not choices or any(c["id"] == vid for c in choices)), "선택 영상")
            _require(bool(choices) or status == "High", "검토 후보")


def read_transfer(raw: bytes) -> dict[str, Any]:
    """외부 파일의 버전·체크섬·내용을 검증한 뒤 미리보기에 쓸 작업 데이터를 반환한다."""
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise TransferError("64 MiB 이하의 영상 작업 JSON 파일을 선택하세요.")
    try:
        envelope = _json(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise TransferError("UTF-8 영상 작업 JSON 파일을 선택하세요.") from None
    _require(isinstance(envelope, dict) and envelope.keys() == {"version", "sha256", "job"}, "파일 구조")
    if type(envelope["version"]) is not int or envelope["version"] != VERSION:
        raise TransferError("지원하지 않는 영상 작업 파일 버전입니다.")
    job = envelope["job"]
    if envelope["sha256"] != _digest(job):
        raise TransferError("영상 작업의 SHA-256이 일치하지 않습니다. 원본 파일을 확인하세요.")
    _validate_job(job)
    return job


def _read_connection(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)
    db.row_factory = sqlite3.Row
    return db


def list_jobs(db_path: Path) -> list[dict[str, Any]]:
    """아직 영상 앱을 실행하지 않은 PC에는 새 DB를 만들지 않는다."""
    try:
        if not db_path.exists():
            return []
        with closing(_read_connection(db_path)) as db:
            return [dict(row) for row in db.execute("SELECT id,label,playlist,creating FROM jobs ORDER BY id DESC")]
    except (OSError, sqlite3.Error):
        raise TransferError("영상 작업 목록을 읽지 못했습니다. DB와 폴더 권한을 확인하세요.") from None


def export_job(db_path: Path, job: int) -> bytes:
    """읽기 트랜잭션 하나에서 선택한 작업과 해당 행만 조회한다."""
    try:
        with closing(_read_connection(db_path)) as db:
            db.execute("BEGIN")
            record = db.execute("SELECT label,filters,playlist,creating FROM jobs WHERE id=?", (job,)).fetchone()
            if record is None:
                raise TransferError("선택한 영상 작업이 없습니다.")
            filters = _json(record["filters"])
            _require(isinstance(filters, dict), "검색 필터")
            _require(record["creating"] in (0, 1), "목록 생성 상태")
            items = []
            for row in db.execute("SELECT pos,original,query,status,video,score,candidates,registration "
                                  "FROM items WHERE job=? ORDER BY pos", (job,)):
                item = dict(row)
                choices = _json(item["candidates"])
                _require(isinstance(choices, list), "검색 후보 목록")
                item["candidates"] = []
                for candidate in choices:
                    _require(isinstance(candidate, dict), "검색 후보")
                    clean = {k: v for k, v in candidate.items() if k in CANDIDATE_FIELDS}
                    # 예전 작업에 없는 화면용 기본값은 영상 ID로 복구한다.
                    clean.setdefault("channel", "")
                    clean.setdefault("webpage_url", f"https://www.youtube.com/watch?v={clean.get('id', '')}")
                    item["candidates"].append(clean)
                items.append(item)
            payload = {"label": record["label"], "playlist": record["playlist"], "creating": bool(record["creating"]),
                       "filters": {k: v for k, v in filters.items() if k in FILTER_FIELDS}, "items": items}
    except (OSError, sqlite3.Error, OverflowError):
        raise TransferError("영상 작업을 읽지 못했습니다. 작업 DB와 번호를 확인하세요.") from None
    _validate_job(payload)
    raw = _canonical({"version": VERSION, "sha256": _digest(payload), "job": payload})
    if len(raw) > MAX_BYTES:
        raise TransferError("영상 작업이 64 MiB를 초과하여 내보낼 수 없습니다.")
    return raw


def import_job(db_path: Path, raw: bytes) -> tuple[int, bool]:
    """같은 스냅샷이면 기존 작업을 열고, 새 스냅샷만 독립적인 로컬 작업으로 추가한다."""
    job = read_transfer(raw)
    digest = _digest(job)
    try:
        with Store(db_path).connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS video_job_imports (
                sha256 TEXT PRIMARY KEY, job INTEGER NOT NULL REFERENCES jobs(id)
            )""")
            existing = db.execute("SELECT j.id FROM video_job_imports i JOIN jobs j ON j.id=i.job WHERE i.sha256=?",
                                  (digest,)).fetchone()
            if existing:
                return existing["id"], False
            local_id = db.execute("INSERT INTO jobs(label,filters,playlist,creating) VALUES (?,?,?,?)",
                                  (job["label"], _canonical(job["filters"]).decode(), job["playlist"], job["creating"])).lastrowid
            assert local_id is not None
            db.executemany("""INSERT INTO items(job,pos,original,query,status,video,score,candidates,registration)
                              VALUES(:job,:pos,:original,:query,:status,:video,:score,:candidates,:registration)""",
                           ({**row, "job": local_id, "candidates": _canonical(row["candidates"]).decode()}
                            for row in job["items"]))
            db.execute("INSERT OR REPLACE INTO video_job_imports(sha256,job) VALUES(?,?)", (digest, local_id))
            return local_id, True
    except (OSError, sqlite3.Error, OverflowError):
        raise TransferError("영상 작업을 가져오지 못했습니다. 대상 DB와 폴더 쓰기 권한을 확인하세요.") from None
