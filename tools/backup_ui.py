"""통합 앱에서 로컬 작업 사본을 만들고 복원한다."""

from collections import Counter
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import streamlit as st

from tools.job_backup import BackupError, create_backup, restore_backup
from video.core.job_transfer import TransferError, export_job, import_job, list_jobs, read_transfer


def _output_path(parent: Path, prefix: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return parent / f"{prefix}-{stamp}-{uuid4().hex[:8]}"


def _database_backup(root: Path) -> None:
    backups = root / "local-reports" / "backups"
    st.write("이 PC의 음원·영상 작업 기록을 백업합니다. 복원본은 별도 폴더에 저장합니다.")
    try:
        if backups.resolve() != backups:
            raise BackupError("백업 폴더가 다른 위치에 연결되어 있습니다. 프로젝트 폴더를 확인하세요.")
        if st.button("현재 작업 백업", type="primary"):
            target = _output_path(backups, "backup")
            files = create_backup(root, target)
            st.success(f"작업 데이터베이스 {len(files)}개를 백업했습니다.")
            st.code(str(target), language=None, wrap_lines=True)

        choices = sorted(
            (path.name for path in backups.iterdir()
             if not path.name.startswith(".") and path.is_dir() and path.resolve() == path
             and (path / "manifest.json").is_file() and not (path / "manifest.json").is_symlink()),
            reverse=True,
        ) if backups.is_dir() else []
        if not choices:
            st.info("아직 복원할 백업이 없습니다.")
            return
        name = st.selectbox("복원할 백업", choices, index=None, placeholder="저장된 백업을 선택하세요.")
        if st.button("새 폴더에 복원", disabled=name is None) and name is not None:
            target = _output_path(root / "Temp", "restore")
            files = restore_backup(backups / name, target)
            st.success(f"선택한 백업에서 작업 데이터베이스 {len(files)}개를 복원했습니다.")
            st.code(str(target), language=None, wrap_lines=True)
            st.text("\n".join(files))
    except BackupError as exc:
        st.error(str(exc))
    except OSError:
        st.error("백업 폴더에 접근할 수 없습니다. 경로, 쓰기 권한, 남은 공간을 확인하세요.")


def _video_job_transfer(root: Path) -> None:
    db_path = root / "video" / "data" / "checkpoint.sqlite3"
    st.subheader("이 PC에서 내보내기")
    try:
        jobs = {job["id"]: job["label"] for job in list_jobs(db_path)}
        if jobs:
            selected = st.selectbox("내보낼 영상 작업", list(jobs), index=None,
                                    format_func=lambda key: f"#{key} · {jobs[key]}",
                                    placeholder="저장된 작업 하나를 선택하세요.")
            if selected is not None:
                st.download_button("영상 작업 파일 다운로드", export_job(db_path, selected),
                                   file_name=f"video-job-{selected}.playlist-job.json", mime="application/json")
        else:
            st.info("이 PC에 내보낼 영상 작업이 없습니다.")
    except TransferError as exc:
        st.error(str(exc))

    st.subheader("이 PC로 가져오기")
    upload = st.file_uploader("가져올 영상 작업 파일", type=["json"], key="transfer_video_upload",
                              help="다른 PC에서 내려받은 .playlist-job.json 파일을 선택하세요.")
    if upload is None:
        return
    try:
        raw = upload.getvalue()
        job = read_transfer(raw)
        rows = job["items"]
        counts = Counter(row["registration"] for row in rows)
        target = job["playlist"] or ("생성 결과 확인 필요" if job["creating"] else "미지정")
        st.text(f"작업명  {job['label']}\n대상 재생목록  {target}\n"
                f"입력 {len(rows):,}행 · 등록 대기 {counts['pending']:,} · 등록 성공 {counts['added']:,} · "
                f"중복 {counts['duplicate']:,} · 등록 실패 {counts['failed']:,} · 전송 확인 필요 {counts['sending']:,}")
        digest = sha256(raw).hexdigest()
        if st.button("이 PC로 가져오기", type="primary", key=f"import_video_job_{digest}"):
            local_id, created = import_job(db_path, raw)
            st.session_state["video_transfer_result"] = (digest, local_id, created)
            st.rerun()
        result = st.session_state.pop("video_transfer_result", None)
        if result and result[0] == digest:
            _, local_id, created = result
            if created:
                st.success(f"이 PC에 영상 작업 #{local_id}을 새로 만들었습니다.")
            else:
                st.info(f"이미 가져온 파일입니다. 이 PC의 기존 영상 작업 #{local_id}을 사용하세요.")
    except TransferError as exc:
        st.error(str(exc))


def backup_workspace(project: Path) -> None:
    st.subheader("작업 백업")
    mode = st.radio("작업 범위", ["전체 작업 DB 백업·복원", "영상 작업 하나 옮기기"],
                    horizontal=True, key="backup_mode")
    if mode == "영상 작업 하나 옮기기":
        _video_job_transfer(project.resolve())
    else:
        _database_backup(project.resolve())
