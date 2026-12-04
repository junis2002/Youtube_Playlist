"""등록 전후의 로컬 상태를 기록하고 원격 재생목록과 대조해 이어서 등록한다."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any

from filelock import Timeout

from .checkpoint import Store
from .playlist import PlaylistError, Playlists, Rejected, VideoUnavailable


def next_registration_item(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """입력 순서로 받은 행 중 한 건 실행 대상인 첫 행을 고른다."""
    return next((row for row in rows if row["status"] in {"High", "Manual"} and row["video"]
                 and row["registration"] in {"pending", "sending"}), None)


def publish(
    store: Store, job: int, api: Playlists, target: str | None, title: str,
    description: str, privacy: str, progress: Callable[[int, int, str], None], *, only_item: tuple[int, str] | None = None,
) -> str:
    try:
        with store.lock(job):
            return _publish_locked(store, job, api, target, title, description, privacy, progress, only_item=only_item)
    except Timeout:
        raise PlaylistError("다른 창에서 이 작업을 처리하고 있습니다. 그 창의 처리가 끝난 뒤 이어서 진행하세요.") from None


def _publish_locked(
    store: Store, job: int, api: Playlists, target: str | None, title: str,
    description: str, privacy: str, progress: Callable[[int, int, str], None], *, only_item: tuple[int, str] | None,
) -> str:
    task = store.job(job)
    saved = task["playlist"]
    if saved and saved != target:
        if only_item is not None:
            raise PlaylistError("대상 재생목록이 바뀌었습니다. 등록 미리보기에서 목록과 다음 항목을 확인한 뒤 다시 누르세요.")
        if target:
            raise PlaylistError("이 작업은 이미 다른 재생목록에 연결되어 있습니다. 새 대상으로 등록하려면 새 작업을 만드세요.")
    rows = store.items(job)
    completed_label = "등록 처리 완료"
    if only_item is not None:
        # 사용자가 본 행을 다른 창이 처리했으면 다음 행을 대신 등록할 수 없다.
        item = next_registration_item(rows)
        if item is None:
            raise PlaylistError("한 건씩 처리할 대기 항목이 없습니다. 이전 실패 항목은 ‘등록 이어서 진행’으로 재시도하세요.")
        if (item["pos"], item["video"]) != only_item:
            raise PlaylistError("다음 항목이 바뀌었습니다. 등록 미리보기에서 입력 번호와 영상 ID를 확인한 뒤 다시 누르세요.")
        approved = [item]
        completed_label = f"입력 {item['pos']}번 ({item['video']}) 1건 처리"
    else:
        approved = [r for r in rows if r["status"] in {"High", "Manual"} and r["video"]]
        if not approved:
            raise PlaylistError("먼저 영상을 검색하거나 검토 화면에서 후보를 확정하세요.")
    playlist_id = saved or target
    if not playlist_id:
        if task["creating"]:
            raise PlaylistError("마지막 생성 요청의 결과를 확인할 수 없습니다. YouTube에서 재생목록을 확인하고 기존 목록으로 연결하세요.")
        # 서버 반영 직후 앱이 종료되면 새 목록을 자동으로 또 만들지 않는다.
        store.set_target(job, None, creating=True)
        try:
            playlist_id = api.create(title, description, privacy)
        except Rejected:
            store.set_target(job, None)
            raise
        store.set_target(job, playlist_id)
    # 이미 등록된 항목과 응답 유실로 완료 여부가 불명확한 항목을 매 실행마다 확인한다.
    existing = api.existing(playlist_id)
    if target and not saved:
        store.set_target(job, playlist_id)
    counts = Counter(r["registration"] for r in approved if r["registration"] in {"added", "duplicate"})
    total = len(approved)

    def report(item: str) -> None:
        done = counts["added"] + counts["duplicate"] + counts["failed"]
        progress(done, total, f"{item} · 등록 {counts['added']} · 중복 {counts['duplicate']} · 실패 {counts['failed']}")

    for row in approved:
        state, vid, pos = row["registration"], row["video"], row["pos"]
        if state in {"added", "duplicate"}:
            continue
        report(row["query"])
        if vid in existing:
            status = "added" if state == "sending" else "duplicate"
        else:
            store.mark(job, pos, "sending")
            try:
                api.add(playlist_id, vid)
            except VideoUnavailable:
                status = "failed"
            except Rejected:
                # 명시적 거절(할당량 포함)은 재시도 가능하다. 통신 실패는 sending을 보존한다.
                store.mark(job, pos, "pending")
                raise
            else:
                existing.add(vid)
                status = "added"
        store.mark(job, pos, status)
        counts[status] += 1
    report(completed_label)
    return playlist_id
