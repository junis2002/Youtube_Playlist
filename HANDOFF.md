# 직장·집 PC 작업표

코드와 재사용할 예시는 GitHub의 `main`에서 관리합니다. 기기별 Git 동기화 현황과 앱 검증 결과는 서로 다른 기록입니다. Git 현황에는 단말이 마지막으로 보고한 커밋을, 아래 표에는 로컬 실행 결과를 기록합니다.

| 작업 | 담당 | 결과 |
|---|---|---|
| LOCAL-01 | 직장 | 두 앱 실행, URL 중복 제거, 작업 재시작 복원 확인 |
| LOCAL-02 | 집 | 독립 설치, 이메일 입력 없는 시작, 중복 제거와 재시작 복원 확인 |
| LOCAL-03 | 집 | 실제 음원 1곡을 비공개 목록에 등록하고 API로 확인. 1곡은 사용자 선택으로 건너뜀 |
| LOCAL-04 | 직장 | 같은 목록을 소유 채널 브라우저에서 확인 |
| LOCAL-05 | 직장 | 일반 영상 실제 검색, Google 로그인, 비공개 등록과 브라우저 확인 |
| LOCAL-06 | 직장 | 공개 검색 후보 0건. 동봉 TXT로 비공개 등록 1건, Music에서 20초 재생 확인. 두 번째 곡 보류 |
| LOCAL-06-R1 | 직장 | `ed549c1`에서 세 검색 경로를 확인. 통합 검색 17행, 음원 후보 0건. TXT 미생성 |
| LOCAL-06-R2 | 직장 | `b6a4d8b` 통합 검색 17행·음원 후보 0건. 정확한 앨범을 선택했으나 내보낼 트랙 0건 |
| LOCAL-06-R3 | 직장 | `9557a4c` 공개 응답 14곡 모두 재생 불가. 공식 API 14곡 중 11번 윤하 원곡의 URL TXT 확인 |
| LOCAL-06-R4 | 직장 | `80e9db7` 아이유 《Palette》의 8번 원곡을 공식 응답에서 골라 한 줄 TXT와 ID 대조 완료 |
| LOCAL-07 | 직장 | `e3cc8d3` 단일 실행기·작업 #3 복원·#4 중복 제거·#5 원곡 전달·비공개 1건 미리보기 통과 |
| LOCAL-08 | 직장 | `3fabd74`에서 공식 수록곡 10개로 AI 추천과 오류 응답 거부 3종 확인. 수록곡 미선택 유지, 독립 평가 생략 |
| LOCAL-09 | 직장 | `9c08296` · 독립 판정 3건, 기준선 보류 3건. Codex 응답 검증 3건, 모델명 미확인으로 모델별 비교 0건 |
| LOCAL-10 | 직장 | `a247645` · 원본 대조 3건, 일치 2건. 〈팔레트〉 요청에서 사람은 〈Jam Jam〉, Codex는 〈Palette〉 선택. 차이 원인 미확인 |
| LOCAL-11 | 직장 | `404f1df` · Windows에서 영상 1,001개의 모의 등록 중단·재개와 CSV 대조 통과 |
| LOCAL-12 | 직장 | `014f2db` · 검색 중단 후 재개, HTTP 429 후 등록 재개, 동시 등록 방지·완료 작업 재실행 통과 |
| LOCAL-13 | 직장 | `8bb81ac` · 재인증 후 앱·Chrome에서 비공개 목록 대조 통과. 있음 1건·없음 1건, #6 등록 대기 2건 유지 |
| LOCAL-14 | 직장 | `548da5a` · #7 재개 통과. 성공 2·중복 1·실패 0·대기 0, Chrome에서 비공개·두 영상 각 1회·순서 확인 |
| LOCAL-15 | 직장 | `443dd80` 최초 통과, `a89bf31` 재검증 통과. #7·#6, 음원 3작업·5트랙 및 기존 백업·복원본 보존 확인 |
| LOCAL-16 | 직장 → 집 | 직장 `b6684a4`의 #7을 집 `ab12736`에서 #2로 가져옴. 작업 수 1 → 2 → 2, 수신·재내보내기 해시 일치. 통과 |
| LOCAL-17 | 직장·집 | 직장 `a0c2a88`의 #7에서 소유 채널 일치, 비공개 목록에 두 영상 각 1회 확인. 집 #2의 실제 목록 조회 보류 |
| [LOCAL-18](#local-18--직장-windows-영상-입력-형식-검증) | 직장 | 영상 입력 5종 직접 업로드 통과 |
| [LOCAL-19](#local-19--직장-windows-전체-결과-csv-다운로드) | 직장 | 기존 #11의 전체 결과 CSV 다운로드·화면 대조 통과 |
| [LOCAL-20](#local-20--직장-windows-전체-결과-md와-csv-대조) | 직장 | 기존 #11에서 내려받은 MD와 LOCAL-19 CSV의 전체 표 대조 통과 |
| [LOCAL-21](#local-21--직장-windows-결과-md-다시-올리기) | 직장 | LOCAL-20의 MD를 다시 올려 두 영상 링크의 순서·횟수와 미리보기 건수 확인. 통과 |

## 버전 확인

```powershell
py -3 tools/pc_sync.py status
```

`work`는 직장, `home`은 집입니다. 아직 Git 설치 전환·보고를 하지 않은 PC는 미보고입니다. ZIP 설치 기록은 Git 동기화 시점을 알려주지 않습니다. 로컬 브라우저 인증·계정 토큰·작업 데이터는 각 PC가 관리합니다. [Git 시작 및 동기화 방법](SYNC.md)

## LOCAL-06 실기 결과

직장 PC에 ZIP의 추가 파일 4개를 배치했습니다. 윤하 〈사건의 지평선〉의 공개 검색은 후보 0건으로 끝났습니다. 검색 화면에서 원곡을 골라 TXT를 만드는 경로는 실기 검증이 남아 있습니다.

등록 시험에는 [동봉된 표본 TXT](examples/LOCAL-06.txt)를 사용했습니다. 기존 OAuth 연결로 새 비공개 재생목록을 만들었고, 처음 목록 조회가 실패한 뒤 같은 등록 대상을 다시 조회해 복구했습니다. 영상 ID `j1uXcHwLhHM`이 목록에 정확히 한 번 들어갔고 YouTube Music에서 재생 시간이 0:00에서 0:20까지 진행됐습니다. 다른 가수의 두 번째 곡은 보류했으며 두 앱 서버는 종료했습니다.

## LOCAL-06-R1 실기 결과

직장 PC에서 `ed549c1`로 윤하 〈사건의 지평선〉을 검색했습니다.

| 검색 경로 | 응답 행 | 음원 후보 |
| --- | ---: | ---: |
| 한국어 곡 검색 | 0 | 0 |
| 영어 곡 검색 | 0 | 0 |
| 영어 통합 검색 | 17 | 0 |

음원 후보에 기준 ID `j1uXcHwLhHM`이 없어 TXT를 생성하지 않았습니다. 통합 검색의 17행에 어떤 유형과 ID가 있었는지는 이번 회신으로 확인할 수 없습니다. 종료 후 포트 8501이 닫혔습니다.

## LOCAL-06-R2 실기 결과

직장 PC의 `b6a4d8b`에서 한국어 곡 검색은 응답 0행·음원 후보 0건, 영어 곡 검색도 0행·0건이었습니다. 영어 통합 검색의 17행은 에피소드 6개, 아티스트 4개, 앨범 3개, 재생목록 4개였습니다. 영상 유형은 팟캐스트 6개, 값 없음 11개였고, 17행에 기준 ID `j1uXcHwLhHM`은 없었습니다. 음원 후보는 0건이었습니다.

앨범 검색 결과 3개 중 두 번째인 YOUNHA의 **END THEORY : Final Edition**을 선택했습니다. TXT로 내보낼 수 있는 트랙은 0개였습니다. 이 버전에서는 앨범 응답의 원본 트랙 수와 제외 이유를 확인할 수 없었습니다. TXT 생성과 재생목록 쓰기는 수행하지 않았고, 종료 후 포트 8501이 닫혔습니다.

## LOCAL-06-R3 실기 결과

직장 PC의 `9557a4c`에서 앨범 후보 3개 중 **YOUNHA 6th Album Repackage 'END THEORY : Final Edition'**을 선택했습니다. 공개 앨범 응답에는 수록곡이 14개 있었고, 14개 모두 ‘재생 불가’로 표시돼 공개 경로의 TXT 후보는 0개였습니다. 이 결과로 R2에서 내보낼 곡이 없었던 현상을 같은 발매본에서 설명할 수 있습니다.

앱이 제공한 앨범 링크를 열고 기존 Google 연결로 공식 API를 조회했습니다. 응답 14개 모두 내보낼 수 있었고, 11번 **Event Horizon (사건의 지평선) / Younha - Topic**의 ID는 `j1uXcHwLhHM`이었습니다. Chrome 다운로드 감지 도구가 실패한 뒤 내장 브라우저에서 다시 조회해 파일을 받았습니다. UTF-8 TXT는 44바이트, 정확히 한 줄이었고 선택한 곡의 URL과 일치했습니다.

```text
https://www.youtube.com/watch?v=j1uXcHwLhHM
```

새 로그인과 재생목록 등록은 실행하지 않았습니다. 두 서버를 종료하고 포트 8501·8502가 닫힌 것을 확인했습니다. 재생은 앞선 LOCAL-06에서 별도로 검증했습니다.

## LOCAL-06-R4 실기 결과

직장 PC의 `80e9db7`에서 검색 결과 10개 중 1번인 **IU / Palette**를 선택했습니다. 공개 수록곡 10개는 모두 이용 불가로 표시됐고, 기존 Google OAuth로 읽은 공식 API 수록곡 10개는 모두 내보낼 수 있었습니다. 제목과 채널을 보고 선택한 8번 **Through the Night (밤편지) / IU - Topic**의 영상 ID는 응답에서 얻은 `6744glqD6lk`이었습니다.

내장 브라우저에서 받은 UTF-8 TXT는 44바이트, URL 한 줄이었고 영상 ID가 선택한 행과 일치했습니다. 새 로그인과 재생목록 쓰기 없이 종료했고 8501·8502 포트가 닫혔습니다. R3의 윤하와 R4의 아이유 두 앨범에서 **공개 앨범 선택 → 기존 Google 연결로 수록곡 읽기 → 선택한 원곡의 URL 확보**를 확인했습니다.

## LOCAL-07 실기 결과

직장 PC의 `e3cc8d3`에서 프로젝트 루트의 실행기로 8503 통합 화면을 열었습니다. 저장된 영상 작업 #3의 원본 기록과 빠른 링크를 확인했습니다. 복원할 기존 음원 작업은 없었습니다. 같은 영상을 가리키는 URL 두 줄로 영상 작업 #4를 만들었고, 원본 2개에서 중복 1개를 제거한 뒤 저장한 1개와 빠른 링크가 다시 열렸습니다.

아이유 / 밤편지 / Palette 입력 행에서 공식 앨범 수록곡을 선택해 TXT 전달 없이 작업 #5에 영상 ID `6744glqD6lk`를 확인했습니다. 비공개 목록의 등록 미리보기에서 예정 수는 1건이었습니다. 새 로그인과 원격 재생목록 쓰기 없이 종료했고 8503 포트가 닫혔습니다. 이 결과로 2단계 통합 화면의 Windows 인수 시험을 통과했습니다.

## LOCAL-08 실기 결과

직장 PC에서 기존 시험 작업을 다시 열고 기존 Google 연결로 IU의 《Palette》 수록곡 10개를 조회했습니다. Codex는 제목·가수·앨범이 일치하고 다른 버전 표기가 없다는 이유로 **Through the Night (밤편지) · IU - Topic**을 추천했습니다. 추천 ID `6744glqD6lk`는 앞선 실기에서 확인한 원곡과 일치했습니다. 기존 유사도 방식은 보류했습니다.

추천을 검증한 직후에도 수록곡 선택란은 비어 있었습니다. 잘못된 JSON, 다른 사례 ID, 후보 밖 영상 ID를 각각 거부했고, 원래 응답을 다시 넣으면 검증을 통과했습니다. 첫 실행에서는 새 시험 행의 건너뛰기·다시 열기로 미검색·미등록 상태를 복원했습니다. 최종 트랙은 미선택, 기존 LOCAL-07 작업은 보존, 새 로그인 및 재생목록 쓰기 없이 8503 서버를 종료했습니다.

이 사례는 독립 판정을 생략했고 사용한 Codex의 정확한 모델 이름은 미확인입니다. 평가 JSONL을 만들지 않았고 50건 평가에 추가된 사례는 0건입니다.

## LOCAL-09 실기 결과

직장 PC에서 IU의 《Palette》 수록곡 10개를 각 요청에 대해 조회했습니다. 사용자는 모델 요청을 보내기 전에 세 사례를 판정했고, 후보 선택 2건과 보류 1건을 JSONL 세 파일에 보관했습니다. 유사도 기준선은 오선택 0건, 수동 검토 3건이었습니다.

| 요청한 곡 | 원래 Codex 응답에서 관찰한 값 |
| --- | --- |
| 팔레트 | `2C1Jg04INb4` 추천 |
| 이름에게 | `JSOBF_WhqEM` 추천 |
| 이 지금 (Instrumental) | 보류. 후보에서 해당 버전을 확인할 수 없었음 |

사람 판정은 모델에 제공하지 않았고 세 응답 모두 앱의 검증을 통과했습니다. 사람 판정과 다른 추천이 1건 보고됐고, LOCAL-10에서 해당 곡을 확인했습니다. 모델 이름이 확인되지 않아 모델별 짝지은 사례는 0건입니다. 실제 트랙 확정·새 로그인·목록 쓰기 없이 서버 종료와 8503 포트 닫힘을 확인했습니다.

## LOCAL-10 원본 대조 결과

직장 PC에서 커밋 `a247645`로 기존 사람 판정 파일 3개와 당시 세 대화의 원래 응답을 대조했습니다. 세 건 모두 전체 사례 ID와 후보 ID 순서가 일치했습니다.

| 요청한 곡 | 사람 판정 | 원래 Codex 응답 | 대조 |
| --- | --- | --- | --- |
| 팔레트 | Jam Jam (잼잼) · `KWjDSRdIFgc` | Palette · `2C1Jg04INb4` | 다름 |
| 이름에게 | `JSOBF_WhqEM` | `JSOBF_WhqEM` | 일치 |
| 이 지금 (Instrumental) | 보류 | 보류 | 일치 |

원본 대조 3건 중 일치 2건, 다름 1건입니다. 보고값만 대조한 사례와 확인 불가 사례는 각각 0건입니다. 〈팔레트〉 선택이 달랐던 이유는 미확인입니다. 기존 사람 판정 파일은 보존했고, 확인된 모델명이 없어 모델별 비교는 0건입니다. 파일 대조로 종료했으며 앱 실행·새 로그인·트랙 확정·재생목록 쓰기는 없었습니다.

원본을 다시 대조할 때는 사람 JSONL과 원래 응답 JSON을 사용합니다. 여러 원본을 처리하려면 파일마다 `--audit-reply`를 지정합니다.

```powershell
py -3 tools/evaluate_ai_reviews.py 사람판정.jsonl --audit-reply 원래응답.json
```

## LOCAL-11 · 영상 등록 중단 후 이어하기

이번 오프라인 시험은 기존 영상 등록 코드와 CSV 다운로드 코드를 사용합니다. 임시 SQLite 작업에 서로 다른 가상 영상 ID 1,001개를 넣고 모의 재생목록에는 그중 1개를 미리 둡니다.

1. 501번째 영상은 모의 목록에 추가한 직후 응답이 유실됩니다. 저장된 작업을 다시 열면 해당 영상을 목록과 대조해 처리합니다.
2. 751번째 영상은 모의 할당량 초과로 한 번 거절됩니다. 같은 대상으로 다시 열어 남은 251개를 마칩니다.
3. 완료 후 목록에 기존 1개와 신규 1,000개가 각각 한 번씩 있는지 확인합니다. 결과 CSV 1,001행의 순번·영상 ID·등록 상태를 DB와 대조하고, 영상 순서도 목록과 대조합니다. 완료 작업을 다시 실행한 뒤 추가 등록이 0건이고 CSV 바이트가 동일한지 확인합니다.

직장 PC는 `404f1df`를 받아 기존 루트 `.venv`에서 `test_lost_ack_quota_resume_and_csv_for_1001_videos`를 실행했습니다. 결과는 `Ran 1 test in 17.299s`, `OK`입니다. 앱 서버 실행과 계정 로그인 없이 Windows 검증을 마쳤습니다.

## LOCAL-12 · 검색과 등록 중단 시험

다음 세 상황을 임시 SQLite DB와 모의 서비스로 검증합니다.

1. **검색 중단 후 재개** — 검색 도중 서비스 오류가 나면 처리된 행과 남은 행이 화면 요약과 DB에 반영되는지 확인합니다. 새 화면 세션에서 같은 작업을 열고 검색을 이어서 완료한 행은 다시 검색하지 않는지 확인합니다.
2. **등록 중 HTTP 429** — 이미 등록한 항목을 보존하고, 요청을 거절당한 항목은 대기 상태로 남기는지 확인합니다. 같은 대상에 다시 등록할 때 각 영상이 최종 목록에 한 번만 있어야 합니다.
3. **같은 작업의 동시 등록** — 한 세션이 등록 중일 때 두 번째 세션이 같은 작업의 모의 API를 호출하거나 상태를 수정하는지 확인합니다. 첫 등록이 끝나고 다시 실행해도 추가 등록은 0건이어야 합니다.

직장 PC에서 `014f2db`를 받아 기존 루트 `.venv`로 실행했습니다. 결과는 `Ran 3 tests in 1.946s`, `OK`였으며 앱 서버 실행과 계정 로그인 없이 마쳤습니다. 같은 오프라인 시험을 다시 실행하려면 프로젝트 루트 PowerShell에서 아래 명령을 사용하세요.

```powershell
py -3 tools/pc_sync.py pull
if ($LASTEXITCODE -ne 0) { throw "PC 동기화 실패" }
py -3 tools/pc_sync.py status
if ($LASTEXITCODE -ne 0) { throw "동기화 상태 확인 실패" }

$testPython = '.\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $testPython)) { $testPython = '.\video\.venv\Scripts\python.exe' }
& $testPython -m unittest -v video.tests.test_search_resume video.tests.test_registration_interruptions
if ($LASTEXITCODE -ne 0) { throw "LOCAL-12 실패" }
```

기존 통합 앱 또는 영상 앱의 가상환경을 사용하세요. 두 환경이 모두 없는 새 설치에서는 `py -3 -m venv video\.venv`와 `.\video\.venv\Scripts\python.exe -m pip install -r video\requirements.txt`로 준비할 수 있습니다.

## LOCAL-13 · 기존 재생목록에 들어 있는 영상 확인

직장 PC에서 `0b376d1`로 저장한 **#6 · LOCAL-13.txt**를 `8bb81ac`에서 복원했습니다. 처음에는 Google이 인증 갱신을 거절했고(`invalid_grant`), 사용자가 재인증한 뒤 앱과 Chrome에서 같은 소유 채널의 **LOCAL-05 일반 영상 등록 테스트**를 열었습니다. 앱은 공개 범위를 `private`, Chrome은 비공개로 표시했습니다.

| 영상 | 앱 중복 대조 | Chrome에서 확인한 전체 목록 |
| --- | --- | --- |
| Me at the zoo · `jNQXAC9IVRw` | 목록에 있음 | jawed 영상 1개 |
| 사건의 지평선 · `j1uXcHwLhHM` | 목록에 없음 | 0개 |

파일 재업로드와 원격 쓰기 없이 작업 #6은 자동 확정 2개, 등록 대기 2개, 등록 성공 0개를 유지했습니다. 이번 서버를 종료한 뒤 8503 포트에 수신 대기 프로세스가 없었습니다.

## LOCAL-14 · 한 건 등록 후 같은 작업 이어가기

직장 PC는 `548da5a`에서 **#7 · LOCAL-14.txt**로 전용 비공개 목록을 검증했습니다. 최초 요청에서는 목록만 생성됐습니다. 중단 원인은 미확정이며 같은 작업과 목록에서 재시도해 첫 영상 등록을 마쳤습니다.

| 확인 시점 | 등록 성공 | 중복 | 실패 | 대기 |
| --- | ---: | ---: | ---: | ---: |
| 서버 재시작 직전 | 1 | 0 | 0 | 2 |
| 재시작 후 같은 작업·대상 ID 복원 | 1 | 0 | 0 | 2 |
| 남은 두 행 처리 후 | 2 | 1 | 0 | 0 |

재개 전 대조에서 `jNQXAC9IVRw`는 목록에 있었고 `j1uXcHwLhHM`은 없었습니다. Chrome에서 **LOCAL-14 등록 재개 테스트**의 비공개 표시와 전체 영상 2개를 확인했습니다. 〈Me at the zoo〉와 〈Event Horizon (사건의 지평선)〉이 입력 순서대로 정확히 한 번씩 표시됐습니다. 기존 LOCAL-05 목록과 작업 #6(대기 2·성공 0)은 보존됐으며 이번 서버 종료 후 8503 포트가 닫혔습니다. 종료 시 GitHub main은 기록 변경 `353921b`였고 PC의 검증 커밋은 `548da5a`였습니다.

## LOCAL-15 · 작업 DB 백업과 별도 폴더 복원

직장 Windows PC에서 `443dd80`의 PowerShell CLI로 백업을 만들고 별도 폴더에 복원했습니다. 같은 PC에서 `a89bf31`로 업데이트한 뒤 새 경로를 사용해 재검증했고, 이전 백업과 복원본도 보존했습니다. 두 실행 모두 백업에는 `manifest.json`, `video/data/checkpoint.sqlite3`, `music/.data/music.sqlite3` 세 파일만 있었습니다. 두 DB 모두 SHA-256과 SQLite 무결성 검사를 통과했고, 백업 전후 원본 DB의 SHA-256도 일치했습니다.

| 확인 항목 | 원본·복원본 대조 결과 |
| --- | --- |
| #7 · LOCAL-14.txt | 같은 대상 목록 ID, 입력 순서대로 `jNQXAC9IVRw / added`, `jNQXAC9IVRw / duplicate`, `j1uXcHwLhHM / added` |
| #6 · LOCAL-13.txt | 두 행 모두 `pending` |
| 음원 DB | 양쪽 모두 작업 3개·트랙 5개 |

앱 서버를 실행하지 않았고 8503 포트에 수신 대기 프로세스가 없었습니다. 전체 DB 백업을 반복하는 명령은 다음과 같습니다.

```powershell
$runId = [guid]::NewGuid().ToString('N')
$backupPath = ".\local-reports\backups\LOCAL-15-$runId"
$restorePath = ".\Temp\LOCAL-15-$runId"
py -3 tools/job_backup.py create --output "$backupPath"
if ($LASTEXITCODE -ne 0) { throw "백업 실패" }
py -3 tools/job_backup.py restore --backup "$backupPath" --output "$restorePath"
if ($LASTEXITCODE -ne 0) { throw "복원 실패" }
```

## LOCAL-16 · 영상 작업 하나를 직장에서 집 PC로 옮기기

직장 PC의 `b6684a4`에서 **#7 · LOCAL-14.txt** 한 건을 새 파일로 내보냈습니다. `inspect --rows`로 작업명, 대상 목록 ID, 세 행의 영상 ID와 상태(등록 성공·중복·등록 성공)를 입력 순서대로 대조하고 파일의 SHA-256을 기록했습니다. 원본 DB는 보존됐으며 앱 서버 실행이나 YouTube 로그인 없이 완료했습니다.

집 PC는 기존 ZIP 설치를 Git 설치본으로 전환하고 `home` 역할로 `ab12736`을 받은 뒤 검증했습니다. 기존 소스는 별도 백업에 보관했습니다.

| 집 PC에서 확인한 항목 | 결과 |
| --- | --- |
| 수신 파일 | SHA-256이 직장 원본과 일치. 작업명·대상 목록 ID·세 행의 영상 ID와 상태가 입력 순서대로 일치 |
| 첫 가져오기와 재가져오기 | 첫 가져오기에서 #2 생성, 두 번째에는 #2 재사용. 전체 작업 수 1 → 2 → 2 |
| 기존 기록 | #1 · LOCAL-02.txt의 번호·이름·1행 유지. 영상 DB 외 보존 대상 파일 7개의 해시 일치 |
| 집 #2 재내보내기 | 집 DB에서 다시 내보낸 파일의 전체 SHA-256이 직장 원본과 일치 |

보조 임시기록이 소실되어 기존 집 DB의 모든 열에 대한 전후 해시는 대조하지 못했습니다. 앱 서버 실행, YouTube 로그인, 실제 등록 없이 LOCAL-16을 마쳤습니다.

### 직장 PC에서 내보내기

1. 프로젝트 루트에서 `py -3 tools/pc_sync.py pull`과 `py -3 tools/pc_sync.py status`를 실행하고 커밋을 기록합니다. `py -3 tools/video_job_transfer.py list`로 **#7 · LOCAL-14.txt**를 확인합니다.
2. 아래 명령으로 #7 한 건을 내보냅니다. 재개 시 이미 파일이 있으면 `inspect`로 작업명·대상·행 수를 먼저 확인해 재사용합니다.

```powershell
$transferDir = '.\local-reports\LOCAL-16'
New-Item -ItemType Directory -Force -Path $transferDir | Out-Null
$file = Join-Path $transferDir 'LOCAL-16.playlist-job.json'
if (-not (Test-Path -LiteralPath $file)) {
    py -3 tools/video_job_transfer.py export --job 7 --output "$file"
    if ($LASTEXITCODE -ne 0) { throw "내보내기 실패" }
}
py -3 tools/video_job_transfer.py inspect --input "$file" --rows
if ($LASTEXITCODE -ne 0) { throw "인계 파일 확인 실패" }
Get-FileHash -LiteralPath "$file" -Algorithm SHA256
```

3. 출력된 작업명·대상 목록 ID와 세 행을 LOCAL-14 원본과 대조합니다. 행은 순서대로 `jNQXAC9IVRw / added`, `jNQXAC9IVRw / duplicate`, `j1uXcHwLhHM / added`이고 대기는 0건입니다. 사용자 본인이 선택한 비공개 전달 수단으로 이 파일 하나를 집 PC에 옮기고, 전체 파일 SHA-256을 별도로 기록합니다. 이 파일에는 해당 작업의 입력과 대상 목록 ID가 포함됩니다.

### 집 PC에서 가져오기

1. 처음 GitHub를 연결한다면 `SYNC.md`의 기존 설치 전환 및 `init home` 절차를 사용합니다. 이미 연결했다면 `py -3 tools/pc_sync.py pull`, `py -3 tools/pc_sync.py status`로 소스 버전을 확인합니다. `py -3 tools/video_job_transfer.py list`로 기존 영상 작업의 번호와 개수를 기록합니다. 영상 DB가 없으면 기존 개수는 0입니다. [두 PC 동기화 안내](SYNC.md)
2. 전달받은 파일을 `local-reports\LOCAL-16\LOCAL-16.playlist-job.json`에 두고 `Get-FileHash`의 결과를 직장 PC에서 기록한 SHA-256과 대조합니다. 일치하면 아래 명령으로 미리 본 뒤 가져옵니다.

```powershell
$file = '.\local-reports\LOCAL-16\LOCAL-16.playlist-job.json'
$expected = (Read-Host '직장에서 기록한 파일 SHA-256').Trim()
if ($expected -notmatch '^[0-9a-fA-F]{64}$') { throw "직장 파일의 SHA-256 64자리를 확인하세요" }
$received = (Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction Stop).Hash
if ($received -ne $expected) { throw "직장 파일과 SHA-256이 다릅니다" }
py -3 tools/video_job_transfer.py inspect --input "$file" --rows
if ($LASTEXITCODE -ne 0) { throw "인계 파일 확인 실패" }
py -3 tools/video_job_transfer.py import --input "$file"
if ($LASTEXITCODE -ne 0) { throw "가져오기 실패" }
py -3 tools/video_job_transfer.py import --input "$file"
if ($LASTEXITCODE -ne 0) { throw "재가져오기 실패" }
py -3 tools/video_job_transfer.py list
```

3. 처음에는 집 PC에서 새 작업 번호가 배정되고, 같은 파일의 두 번째 가져오기에서는 같은 로컬 번호를 재사용해야 합니다. 기존 작업이 유지되고 전체 작업 수가 처음보다 1개만 늘었는지 확인합니다. 이미 완료한 시험을 다시 실행했다면 기존 가져오기 번호와 개수가 유지되는지 확인합니다.
4. 집 DB에 실제로 저장된 작업까지 확인하려면 아래 명령의 `$localJob`에 가져오기 결과의 번호를 사용합니다. 집 PC에서 다시 내보낸 파일과 직장 원본의 전체 SHA-256이 일치하면 작업명, 저장된 대상, 행 순서와 등록 상태까지 보존된 것입니다.

```powershell
$localJob = [int](Read-Host '가져오기 결과의 집 PC 작업 번호')
$copy = Join-Path '.\Temp' ("LOCAL-16-" + [guid]::NewGuid().ToString('N') + '.playlist-job.json')
py -3 tools/video_job_transfer.py export --job $localJob --output "$copy"
if ($LASTEXITCODE -ne 0) { throw "집 PC 검증용 내보내기 실패" }
if ((Get-FileHash -LiteralPath $file).Hash -ne (Get-FileHash -LiteralPath $copy).Hash) {
    throw "집 PC에 저장된 작업과 원본의 내용이 다릅니다"
}
```

양쪽 커밋, 파일 해시 일치 여부, 집 PC의 작업 수 변화와 재가져오기 결과를 회신합니다. 두 PC를 모두 쓸 수 없는 날에는 직장 내보내기와 집 가져오기를 나누어 기록합니다.

## LOCAL-17 · 집 PC에서 완료된 영상과 실제 목록 대조

### 직장 PC 검증 결과

직장 PC의 `a0c2a88`에서 **#7 · LOCAL-14.txt**를 열고 기존 Google 연결로 **완료된 영상과 실제 목록 대조**를 실행했습니다. 로그인 채널과 **LOCAL-14 등록 재개 테스트** 목록의 소유 채널이 일치했습니다. 공개 범위는 `private`, 전체 영상은 2개였으며 `jNQXAC9IVRw`와 `j1uXcHwLhHM`이 각각 1회 포함됐습니다.

#7의 로컬 기록은 등록 성공 2·중복 1·실패 0·대기 0이었습니다. 재생목록 변경 없이 서버를 종료했고 8503 포트에 수신 대기 프로세스가 없었습니다.

### 집 PC에서 이어서 확인

LOCAL-16에서 이미 가져온 **#2 · LOCAL-14.txt**를 엽니다. 집 PC의 Google 연결에서도 같은 저장 대상을 소유하고, 두 영상의 실제 수록 횟수가 같은지 확인합니다.

1. 프로젝트 루트에서 `py -3 tools/pc_sync.py pull`과 `py -3 tools/pc_sync.py status`를 실행해 받은 커밋을 기록합니다. 루트 `run.bat`으로 작업실을 열고 **영상 목록 → 작업 선택 → #2 · LOCAL-14.txt**를 고릅니다.
2. **내 계정에 등록 (공식 API) → 재생목록**을 엽니다. 집 PC에 저장된 영상 앱의 Google 연결을 사용합니다. 연결이 없거나 갱신이 거부되면 화면 문구와 도달 단계만 기록하고, 사용자가 집 브라우저에서 계정을 연결하면 같은 #2에서 재개합니다.
3. 등록 미리보기의 제목이 **LOCAL-14 등록 재개 테스트**, 대상 목록 ID가 LOCAL-16 원본과 같은지 확인합니다. **완료된 영상과 실제 목록 대조**를 누르면 앱이 로그인 채널 ID와 저장된 목록의 소유 채널 ID를 비교합니다. 조회 결과에서 소유 일치, 공개 범위 `private`, 전체 영상 2개, `jNQXAC9IVRw`와 `j1uXcHwLhHM` 각각 1회를 확인합니다. 소유 불일치, 조회 불가 또는 예상과 다른 횟수가 나오면 표시된 결과를 그대로 기록합니다.
4. #2의 로컬 기록이 등록 성공 2·중복 1·실패 0·대기 0인지 확인합니다. 조회에는 공식 API 읽기 할당량이 사용됩니다. 이번에 시작한 서버를 종료하고 받은 커밋, 소유 일치 여부, 공개 범위, 실제 수록 횟수, 로컬 처리 건수와 서버 종료 결과를 회신합니다. 재생목록 생성과 영상 추가는 시험 범위에서 제외합니다.

## LOCAL-18 · 직장 Windows 영상 입력 형식 검증

직장 Windows PC(`work`, 검증 커밋 `b22a17bd9d154f798dddb3c234f9bb40d916b936`)의 작업실에서 **영상 목록 → 빠른 링크 (무인증)**로 아래 파일을 각각 직접 업로드했습니다. 표본 폴더는 프로젝트의 `Temp/LOCAL-18/한글 입력 표본`이었고, 입력은 모두 [LOCAL-14.txt](examples/LOCAL-14.txt)의 URL 세 줄을 원래 순서대로 사용했습니다.

| 파일 | Windows에서 확인한 내용 | 저장 작업 |
| --- | --- | --- |
| LOCAL-18-목록.txt | 기본 ‘검색어’ 열로 세 줄 인식 | #8 |
| LOCAL-18-표.md | 한글 표 인식. 머리글 바로 아래에 구분선 배치 | #9 |
| LOCAL-18-UTF8.csv | UTF-8 한글 및 열 선택 정상 | #10 |
| LOCAL-18-CP949.csv | 엄격한 CP949 디코딩 성공·UTF-8 디코딩 실패 표본에서 한글 및 열 선택 정상 | #11 |
| LOCAL-18-목록.xlsx | 첫 시트 ‘입력’의 A1:B4에서 머리글과 세 행 인식 | #12 |

Markdown 구분선은 `| --- | --- |`였습니다. 표 형식 네 파일에서 ‘메모’ 열의 ‘첫째’, ‘둘째’, ‘셋째’만 선택하면 중복이 0개였습니다. ‘영상 주소’ 열로 바꾼 네 파일과 TXT의 기본 열에서 다음 건수가 같았습니다.

| 입력 구간 | 전체 | 선택 | 구간 내 중복 |
| --- | ---: | ---: | ---: |
| 1~3 | 3 | 3 | 1 |
| 2~3 | 3 | 2 | 0 |

구간을 1~3으로 복원하고 중복 제거를 켜서 저장한 다섯 작업 모두 자동 확정 2개였습니다. 빠른 링크에는 두 ID가 입력 순서대로 각각 한 번씩 들어 있었습니다.

```text
https://www.youtube.com/watch_videos?video_ids=jNQXAC9IVRw,j1uXcHwLhHM
```

다섯 표본 모두 통과했습니다. 링크 열기·Google 로그인·원격 재생목록 변경은 미실행입니다. 기존 작업 #6·#7은 실기 전후 읽기 전용으로 대조해 보존을 확인했고, 이번 서버 종료 후 8503 포트에 수신 대기 프로세스가 없었습니다.

### 클라우드 자동 검증

같은 커밋에서 메모리에 만든 다섯 표본을 영상 파서로 읽어 열 선택, 두 구간의 ID·중복 수, 생성된 빠른 링크를 대조했습니다. 저장소 테스트 128건(루트 38·영상 43·음원 47)도 통과했습니다.

## LOCAL-19 · 직장 Windows 전체 결과 CSV 다운로드

직장 PC(`work`)에서 검증한 커밋은 `16f176b3ffdf6f9e1bd2f0c71b700c79952ca17c`이며, 동기화 당시 GitHub `main`과 직장 PC의 보고가 일치했습니다. 루트 `run.bat`으로 작업실을 실행하고 **영상 목록 → 빠른 링크 (무인증)**에서 기존 **#11 · LOCAL-18-CP949.csv**를 열었습니다. 파일 재업로드 없이 **결과 다운로드 → 전체 결과 CSV**를 정확히 한 번 눌렀습니다.

Windows 다운로드 폴더에 저장된 `video-11-all.csv`를 읽기 전용으로 검사했습니다. 파일은 **453바이트**였고, 첫 3바이트는 UTF-8 BOM(`EF BB BF`)이었습니다. `utf-8-sig`로 디코딩한 뒤 CSV로 읽은 결과, 헤더를 제외한 데이터는 정확히 2행이었고 화면과 일치했습니다.

| 순번 | 영상 ID | 판정 | 등록 |
| ---: | --- | --- | --- |
| 1 | `jNQXAC9IVRw` | 자동 확정 | 대기 |
| 2 | `j1uXcHwLhHM` | 자동 확정 | 대기 |

직장에서 측정한 다운로드 파일 SHA-256은 `9e9f4249a7f7c0288a745d76b70ee1234dfc4e069a547bd1da9337967fcd83f1`입니다. 원본 작업 DB의 SHA-256은 실행 전후 동일했습니다. Google 로그인이나 원격 등록 없이 마쳤고 관찰된 오류는 없었습니다. 이번 서버 종료 후 8503 포트에 수신 대기 프로세스가 없었습니다.

### 클라우드 자동 검증

같은 커밋의 저장소 테스트 128건(루트 38·영상 43·음원 47)이 통과했습니다. 이 중 영상 CSV 회귀 테스트는 임시 DB와 모의 API로 처리한 1,001개 영상의 결과 바이트에서 BOM과 행 내용을 검사합니다. 위 453바이트 파일의 크기·해시·화면 대조 결과는 직장 PC에서 받은 파일의 실측값입니다.

## LOCAL-20 · 직장 Windows 전체 결과 MD와 CSV 대조

직장 PC(`work`)의 검증 커밋은 `bffcc3f8f17ae91297c1fd0590cd0d93a07ebe6a`였고 동기화 당시 GitHub `main`과 직장 PC 보고가 일치했습니다. 루트 `run.bat`으로 작업실을 열고 **영상 목록 → 빠른 링크 (무인증)**에서 기존 **#11 · LOCAL-18-CP949.csv**를 선택했습니다. 재업로드 없이 **결과 다운로드 → 전체 결과 MD**를 한 번 눌렀습니다.

Windows 다운로드 폴더의 `video-11-all.md`와 LOCAL-19에서 내려받아 보관한 `video-11-all.csv`를 읽기 전용으로 대조했습니다. CSV의 SHA-256은 [LOCAL-19 기록](#local-19--직장-windows-전체-결과-csv-다운로드)과 일치했습니다.

| 실제 파일에서 검사한 항목 | 직장 PC 결과 |
| --- | --- |
| MD 크기·인코딩 | 574바이트, 엄격한 UTF-8 디코딩 통과 |
| MD 표 구조 | 머리글 10열, 바로 아래 구분선에 `---` 셀 10개, 데이터 2행 |
| 1행 | `jNQXAC9IVRw` · 자동 확정 · 대기 |
| 2행 | `j1uXcHwLhHM` · 자동 확정 · 대기 |
| CSV와 대조 | 두 행 모두 10개 열 전체의 값과 행 순서 일치 |

직장에서 측정한 MD 파일의 SHA-256은 `4f30fb805f7d292997e1584b1a04cd56ed013b9284afe7bc8257ce4b719e4851`입니다. 원본 작업 DB의 SHA-256은 실행 전후 동일했습니다. Google 로그인·원격 등록 없이 마쳤고 관찰된 실패나 오류는 없었습니다. 이번 서버 종료 후 8503 포트에 수신 대기 프로세스가 없었습니다.

### 클라우드 자동 검증

같은 커밋에서 저장소 테스트 128건(루트 38·영상 43·음원 47)이 통과했습니다. 영상 파서 테스트는 메모리의 Markdown 표에서 한글 셀과 URL을 읽는 동작을 확인합니다. 위 파일 크기·SHA-256·10열 대조 결과는 직장 브라우저에서 실제 내려받은 두 파일의 실기 기록입니다.

## LOCAL-21 · 직장 Windows 결과 MD 다시 올리기

**Windows 실기 통과.** 직장 PC(`DESKTOP-1U8OH88` / `work`)의 `C:\My Projects\Youtube_Playlist`에서 pull·status를 마쳤고, 검증 커밋 `00faba73a4b9eb46fc9602bbeced173b7235cfce`는 당시 GitHub `main`과 일치했습니다.

**영상 목록 → 빠른 링크 (무인증)**에서 LOCAL-20 때 실제로 내려받은 `%USERPROFILE%\Downloads\video-11-all.md`를 업로드했습니다. 파일 SHA-256은 `4f30fb805f7d292997e1584b1a04cd56ed013b9284afe7bc8257ce4b719e4851`로 LOCAL-20 기록과 일치했고, 업로드 후에도 같았습니다.

‘검색 열’에서 **영상 링크**만 선택하고 구간을 **1~2**로 두자 화면에 **전체 2개 · 선택 2개 · 구간 내 중복 0개**가 표시됐습니다.

| 미리보기 순서 | 영상 링크 | 표시 횟수 |
| ---: | --- | ---: |
| 1 | `https://www.youtube.com/watch?v=jNQXAC9IVRw` | 1회 |
| 2 | `https://www.youtube.com/watch?v=j1uXcHwLhHM` | 1회 |

새 작업 저장·Google 로그인·원격 등록은 미실행이며 기존 작업 DB에 변경이 없었습니다. 이번 서버를 종료한 뒤 8503 포트의 LISTEN 프로세스는 0개였습니다. LOCAL-17 집 PC 검증은 계속 보류합니다.

### 다음 직장 검증 · LOCAL-22 음원 CP949 CSV 미리보기

[LOCAL-09.csv](examples/LOCAL-09.csv)의 내용은 그대로 두고 인코딩만 CP949로 바꾼 사본을 사용합니다. 직장 Windows의 음원 업로드 화면에서 한글 열과 세 곡을 읽는지 확인할 예정입니다.

```text
LOCAL-22를 직장 PC DESKTOP-1U8OH88(work)의 C:\My Projects\Youtube_Playlist에서 진행해줘.
LOCAL-17 집 검증은 계속 보류해.

1. 프로젝트 루트에서 py -3 tools/pc_sync.py pull과 py -3 tools/pc_sync.py status를 차례로 실행하고 받은 커밋을 기록해.
2. examples\LOCAL-09.csv를 UTF-8로 읽고 같은 내용을 Temp\LOCAL-22 아래 새 CSV에 CP949로 저장해.
   사본이 CP949로 원문과 똑같이 읽히고 엄격한 UTF-8 디코딩은 실패하는지 확인해.
3. 루트 run.bat → 음원 목록 → 음원 업로드 → 음원 목록 업로드에서 그 사본을 한 번 올려.
   ‘가수 열’, ‘곡명 열’, ‘앨범 열’이 각각 가수·곡명·앨범으로 자동 선택됐는지 확인해.
4. 화면의 건수가 ‘전체 3행 · 유효 음원 3곡 · 중복 0곡 · 빈 가수/곡명 0행’인지 확인해.
   미리보기에서 가수는 모두 아이유, 앨범은 모두 Palette인지 보고,
   곡명이 팔레트 → 이름에게 → 이 지금 (Instrumental) 순서인지 대조해.
5. 작업 만들기·곡 검색·로그인·원격 등록 없이 미리보기에서 마쳐. 이번에 시작한 서버만 종료해.
   받은 커밋, 인코딩 확인 결과, 실제 열·건수·곡 순서와 8503 포트 상태를 보고해.
   화면이 기대와 다르면 실제 표시나 오류 문구를 그대로 적어줘.
```

[제품 로드맵](ROADMAP.md)
