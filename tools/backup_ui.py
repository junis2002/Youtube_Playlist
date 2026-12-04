"""통합 앱에서 로컬 작업 사본을 만들고 복원한다."""

from datetime import datetime
from pathlib import Path
from uuid import uuid4

import streamlit as st

from tools.job_backup import BackupError, create_backup, restore_backup


def _output_path(parent: Path, prefix: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return parent / f"{prefix}-{stamp}-{uuid4().hex[:8]}"


def backup_workspace(project: Path) -> None:
    root = project.resolve()
    backups = root / "local-reports" / "backups"
    st.subheader("작업 백업")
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
