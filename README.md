# AI Health Web Assignment

## Docker 로 실행하기 (권장)

Docker Desktop 만 설치돼 있으면 아래 두 줄로 API·MySQL·Adminer 가 함께 뜬다.
`.env` 는 없으면 `.env.example` 을 복사해 자동 생성되므로 별도 준비가 필요 없다.

> **최소 요구 버전: Docker Compose v2.24.0 이상** (Docker Desktop 4.27 이상)
> — `env_file` 의 `required: false` 문법을 사용한다. `docker compose version` 으로 확인.

```bash
docker compose up -d --build
docker compose ps          # fastapi, mysql 이 healthy 면 정상
```

- API `http://localhost:8000` · Swagger `http://localhost:8000/docs` · Adminer `http://localhost:8080`
- 시드 관리자 계정: `admin@example.com` / `Passw0rd!!`
- 중지: `docker compose down` (데이터까지 초기화하려면 `docker compose down -v`)


| 문서                                                    | 내용                                |
| ----------------------------------------------------- | --------------------------------- |
| [Docker 환경 설정 가이드](./docs/docker_환경설정_가이드.md)         | Windows / macOS 별 설치·설정·초기화·트러블슈팅 |
| [8일차 Docker Compose 문서](./docs/8일차_docker_compose.md) | 서비스 구성, `/app` 마운트, 자동 리로드, 실행 화면 |


## User API

4일차 과제의 User API는 SQLAlchemy 비동기 세션, Pydantic 검증, Argon2 비밀번호 해싱, JWT 인증을 사용합니다.


| Method   | Endpoint                    | 기능               |
| -------- | --------------------------- | ---------------- |
| `POST`   | `/api/v1/users/signup`      | 회원가입             |
| `POST`   | `/api/v1/users/login`       | 로그인              |
| `POST`   | `/api/v1/users/refresh`     | Access Token 재발급 |
| `POST`   | `/api/v1/users/logout`      | 로그아웃             |
| `GET`    | `/api/v1/users/me`          | 내 정보 조회          |
| `PATCH`  | `/api/v1/users/me`          | 내 정보 수정          |
| `PATCH`  | `/api/v1/users/me/password` | 비밀번호 변경          |
| `DELETE` | `/api/v1/users/me`          | 회원 탈퇴            |
| `GET`    | `/api/v1/admin/users`       | 관리자 사용자 목록 조회    |
| `PATCH`  | `/api/v1/admin/users/role`  | 관리자 사용자 권한 수정    |


### 환경 설정

`.env.example`을 `.env`로 복사한 뒤 DB 접속 정보와 `JWT_SECRET_KEY`를 환경에 맞게 수정합니다. 실제 비밀키는 저장소에 커밋하지 않습니다.

### 실행 및 Swagger 확인

```bash
uv sync --group dev
uv run fastapi dev app/main.py
```

서버 실행 후 [http://localhost:8000/docs](http://localhost:8000/docs)에서 10개 User API를 확인할 수 있습니다.

### 자동 테스트

테스트는 실제 MySQL 데이터에 영향을 주지 않도록 격리된 SQLite DB에서 실행됩니다.

```bash
uv run pytest -q
```

## Alembic Migration Guide

이 프로젝트는 데이터베이스 마이그레이션을 위해 Alembic을 사용합니다.

### 1. 마이그레이션 파일 생성 (자동 생성)

모델(`app/models/`)이 변경된 경우 다음 명령어를 실행하여 마이그레이션 파일을 생성합니다.

```bash
uv run alembic revision --autogenerate -m "변경 내용 설명"
```

### 2. 데이터베이스에 반영

생성된 마이그레이션을 데이터베이스에 적용하려면 다음 명령어를 실행합니다.

```bash
uv run alembic upgrade head
```

### 3. 이전 상태로 되돌리기 (Rollback)

마지막 마이그레이션을 취소하려면 다음 명령어를 실행합니다.

```bash
uv run alembic downgrade -1
```

---

## 프로젝트 과정 총정리

이 프로젝트는 사용자·환자·진료기록을 관리하고 흉부 X-ray 이미지로 폐렴 가능성을
예측하는 AI 헬스케어 웹 서비스를 만드는 과정으로 진행했습니다. 기능 구현뿐 아니라
요구사항 정의, 협업, 아키텍처, 컨테이너 인프라, 배포와 QA까지 실제 서비스 개발의 전체
흐름을 단계별로 경험하는 것을 목표로 했습니다.


| 단계  | 핵심 활동                  | 주요 산출물                               |
| --- | ---------------------- | ------------------------------------ |
| 1   | Team Rule 정의           | 협업 및 Git/GitHub 규칙                   |
| 2   | 사용자 요구사항 정의            | 사용자 역할, 핵심 기능, 예외 조건                 |
| 3   | API 명세서 작성             | 사용자·환자·AI 예측 API 명세                  |
| 4   | Git &amp; GitHub 전략 구성 | 브랜치·커밋·PR 규칙                         |
| 5   | 프로젝트 세팅                | FastAPI, SQLAlchemy, Alembic, MySQL  |
| 6   | API 및 AI 워커 구현         | 계층형 API 코드, 폐렴 예측 워커                 |
| 7   | 아키텍처 설계                | FastAPI, Redis, AI Worker 분리         |
| 8   | Docker 인프라 구성          | Dockerfile, `.dockerignore`, Compose |
| 9   | AWS 배포                 | 이미지 기반 EC2 배포, Nginx 프록시             |
| 10  | QA                     | 기능·권한·인프라·회귀 테스트                     |


### 1. Team Rule 정의

프로젝트 시작 전에 [`docs/1일차_team_rules.md`](./docs/1일차_team_rules.md)에 협업
규칙을 정리했습니다.

- 매일 오후 3시 20분부터 4시까지를 코어 타임으로 정했습니다.
- 휴가·결석·조퇴·외출 등의 이슈는 팀 내에 미리 공유하기로 했습니다.
- `완료한 일`, `진행 중인 일`, `도움이 필요한 일`로 진행 상황을 공유했습니다.
- 일정 지연이나 기술적 문제는 발견 즉시 팀에 공유하도록 했습니다.
- 팀원 간에는 항상 존중하는 말투와 존댓말·쿠션어를 사용하고, 호칭은 "~님"으로 통일했습니다.
- 화가 날 때는 말끝마다 "냥!"을 붙이기로 했습니다 — 감정적인 표현을 누그러뜨리기 위한 팀만의 규칙입니다.
- 피드백은 사람이 아닌 코드와 해결 방법을 중심으로 전달했습니다.
- 결정 사항에는 담당자와 기한을 함께 기록했습니다.

초기에 규칙을 문서화하면서 작업 방식에 관한 반복적인 논의를 줄일 수 있었습니다. 다음
프로젝트에서는 회의록과 의사결정 기록도 함께 남겨 변경 이유까지 추적할 계획입니다.

### 2. 사용자 요구사항 정의

서비스 이용자를 관리자와 일반 사용자로 구분하고 실제 사용 흐름에 따라 요구사항을
세분화했습니다.

- 회원가입, 로그인, 토큰 재발급, 로그아웃과 비밀번호 변경
- 관리자 권한을 통한 사용자 관리
- 환자 등록·조회·수정·삭제
- 환자별 진료기록 등록과 조회
- 흉부 X-ray 업로드 및 폐렴 예측 결과 확인
- 사용자별 데이터 접근 권한과 입력값 검증

중복 휴대전화 번호, 비밀번호 규칙, 인증 만료, 잘못된 환자 접근 등의 예외 상황도
요구사항에 포함했습니다. 요구사항이 바뀌면 모델, API 명세와 권한 정책을 함께 수정해
문서와 코드의 차이를 줄였습니다.

### 3. API 명세서 작성

프론트엔드와 백엔드가 같은 계약을 기준으로 개발할 수 있도록 도메인별 API 명세를
작성했습니다.

- [User API 설계](./docs/4일차_USER_API_설계.md): 인증, 사용자 정보와 관리자 기능
- [환자관리 API 설계](./docs/5일차_환자관리_API_설계.md): 환자 등록·조회·수정·삭제
- [폐렴예측 API 설계](./docs/6일차_폐렴예측_API_설계.md): 이미지 업로드와 AI 분석

각 API에는 HTTP 메서드, URL, 인증 여부, 요청·응답 필드, 상태 코드와 오류 상황을
정의했습니다. 구현 중 필드명이나 권한 조건이 바뀌면 명세도 같은 PR에서 갱신하는 방식을
사용했습니다.

설계 단계에서 팀원별로 어떤 API를 담당할지 분담안을 함께 정리했고, 그 시점에 결론을 내지
못한 항목은 "미확정 사항"으로 남겨 구현하면서 순차적으로 확정했습니다. 폐렴 예측 API는
추론 성능(응답 시간, 처리량)을 별도로 측정해 명세 문서에 검증 결과로 남겼습니다.

### 4. Git &amp; GitHub Branch 전략 구성

Git Flow와 GitHub Flow를 비교한 뒤, 기능 규모가 작고 개발 기간이 짧으며 최종 산출물이
하나의 FastAPI 애플리케이션이라는 점, 문서 작업과 API 구현을 독립된 Pull Request로 나누기
쉽다는 점을 이유로 **GitHub Flow**를 채택했습니다. `main` 브랜치를 항상 실행 가능한
상태로 보호하고 모든 변경은 별도 브랜치와 Pull Request를 통해 반영했습니다.

- 브랜치 이름은 `feature/*`, `fix/*`, `docs/*`, `refactor/*`, `chore/*` 형식을
사용했습니다.
- 커밋에는 `Feat`, `Fix`, `Docs`, `Refactor`, `Chore` 등의 목적을 표시했습니다.
- 하나의 커밋에는 하나의 논리적 변경만 포함했습니다.
- PR 본문에 작업 내용, 확인 방법과 관련 이슈를 기록했습니다.
- 작성자의 자체 검토와 팀원 리뷰 후 `main`에 병합했습니다.
- 충돌이 발생하면 변경 의도를 가장 잘 아는 작성자가 해결하고 다시 테스트했습니다.
- 병합 방식은 과정 증빙과 간결한 `main` 이력을 함께 고려해 **Squash and merge**를
  기본으로 사용했습니다.
- 병합 후에는 원격과 로컬의 작업 브랜치를 정리했습니다.
- `.env`, 비밀번호와 API 키 등 민감정보는 커밋하지 않았습니다.

상세 전략은 [Git 브랜치 전략 문서](./docs/2일차_git_branch_전략.md)에 정리했습니다.

### 5. 프로젝트 세팅

Python과 `uv`를 사용해 의존성을 관리하고 FastAPI 애플리케이션의 기본 구조를
구성했습니다.

- FastAPI 및 Uvicorn 기반 비동기 웹 서버
- SQLAlchemy 비동기 엔진과 MySQL 연결
- Pydantic Settings 기반 환경 변수 관리
- Alembic 데이터베이스 마이그레이션
- 정적 웹 파일과 사용자 업로드 파일 제공 경로
- `/healthcheck` 엔드포인트를 통한 상태 확인

`models`, `schemas`, `repositories`, `services`, `apis` 디렉터리를 역할별로 나누어
기능이 늘어나도 책임이 섞이지 않도록 했습니다. DB 접속 정보와 JWT 비밀키는 코드에
하드코딩하지 않고 환경 변수로 주입했습니다.

### 6. API 및 AI 워커 코드 작성 후 병합

사용자 인증부터 환자 관리와 AI 분석 순서로 기능을 구현했습니다.

1. 사용자 모델과 인증·인가 기능 구현
2. 환자 관리 API와 소유권 검사 구현
3. X-ray 이미지 저장 및 AI 분석 요청 API 구현
4. 폐렴 예측 모델 로딩과 추론 로직 구현
5. Redis 작업 큐를 이용해 AI 추론을 별도 워커로 분리

백엔드는 Router → Service → Repository 구조로 작성했습니다. Router는 HTTP 요청과
응답, Service는 비즈니스 규칙, Repository는 DB 접근을 담당합니다. 기능별 브랜치에서
구현한 뒤 포매팅과 테스트를 거쳐 PR로 병합했으며, 요구사항 변경과 버그 수정도 별도
커밋으로 추적했습니다.

### 7. 아키텍처 설계 및 적용

AI 추론은 처리 시간이 길고 웹 요청과 자원 사용 특성이 다르기 때문에 FastAPI
프로세스에서 분리했습니다.

```text
사용자
  └─ Web UI / FastAPI
      ├─ MySQL: 사용자·환자·진료기록·분석 결과
      ├─ Adminer: 개발용 DB 확인
      └─ Redis: AI 작업 전달
                └─ AI Worker: 모델 로딩 및 폐렴 예측
```

FastAPI는 요청 검증과 작업 등록을 담당하고 AI Worker는 Redis에서 작업을 받아 추론을
수행합니다. MySQL에는 서비스 데이터와 분석 상태를 저장하고 업로드 이미지는 공유 볼륨에
보존합니다. 웹 API와 AI 추론을 분리해 장애를 격리하고 워커만 독립적으로 확장할 수 있는
구조를 만들었습니다.

설계 단계에서는 Redis Pub/Sub과 Redis Streams를 비교했습니다. Pub/Sub은 구독자가 없거나
장애 상태면 메시지가 사라질 수 있는 반면(at-most-once), Streams는 메시지를 저장해두고
Consumer Group으로 나누어 재처리할 수 있어 반드시 처리돼야 하는 AI 분석 작업에 더 적합
하다고 판단했습니다. 분석 상태는 `PENDING` → `PROCESSING` → `COMPLETED`/`FAILED`로
DB에 저장해 진행 상황을 추적하고, 같은 이벤트가 재시도로 중복 처리되더라도 결과가 달라지지
않도록 멱등성을 고려했습니다. 실패한 작업은 최대 3회까지 재시도하고, 잘못된 이미지 형식처럼
재시도해도 의미가 없는 오류는 즉시 `FAILED`로 종료합니다. API 응답도 무거운 작업을 그대로
기다리지 않도록 설계해, 진료기록 생성은 `201 Created`로 즉시 응답하고 분석 상태는 별도
조회 API로 확인하게 했습니다. 관련 설계는
[비동기 아키텍처 문서](./docs/9일차_동시성문제_해결을위한_아키텍처설계.md)에서 확인할 수
있습니다.

### 8. 도커 인프라 관련 파일 작성

개발자마다 다른 실행 환경을 통일하기 위해 서비스들을 컨테이너화했습니다.

- `Dockerfile`, `app/Dockerfile`, `worker/Dockerfile`: 웹과 AI 워커 이미지 정의
- `.dockerignore`: 환경 파일, 캐시, 문서와 IDE 설정 제외
- `docker-compose.yml`: FastAPI, MySQL, Adminer, Redis, AI Worker 구성
- 개발 환경에서 소스 볼륨과 자동 리로드 적용
- MySQL, Redis와 업로드 파일에 named volume 적용
- 서비스별 헬스체크와 재시작 정책 적용

의존성 파일을 먼저 복사해 Docker 레이어 캐시를 활용하고 비밀값은 이미지에 포함하지
않았습니다. MySQL과 Redis의 헬스체크가 성공한 뒤 의존 서비스가 시작되도록 구성했습니다.
`.env` 파일이 없어도 compose 기본값(`${VAR:-기본값}`)과 `env_file: required: false`
설정으로 그대로 실행되도록 만들었고, 컨테이너가 처음 뜰 때 `.env`가 없으면
`.env.example`을 복사해 자동 생성합니다. Windows에서는 바인드 마운트의 파일 변경 이벤트가
컨테이너로 전달되지 않아 `WATCHFILES_FORCE_POLLING`을 켜야 `--reload`가 실제로 동작한다는
점도 확인했습니다. 별도 디렉터리에 저장소를 새로 clone해 설정 없이
`docker compose up -d --build`만 실행했을 때도 `.env` 자동 생성부터 마이그레이션, 시드,
로그인 API 응답까지 정상 동작하는 것을 확인했습니다.
실행 및 문제 해결 방법은 [Docker 환경 설정 가이드](./docs/docker_환경설정_가이드.md)에
정리했습니다.

### 9. AWS 배포

로컬에서 검증한 이미지를 컨테이너 레지스트리에 올리고 AWS EC2에서 내려받아 실행하는
방식으로 배포 과정을 구성했습니다.

1. FastAPI와 AI Worker 이미지를 각각 빌드하고 레지스트리에 push
2. EC2에 Docker와 Compose를 설치하고 보안 그룹 설정
3. 운영 환경 변수와 모델 파일을 서버에 별도로 배치
4. 운영용 Compose로 Web, Worker, MySQL, Redis와 Nginx 실행
5. Alembic 마이그레이션 적용 후 서비스 헬스체크 확인
6. Nginx에서 API 요청을 FastAPI로 전달하고 정적·미디어 파일 제공

개발 환경의 소스 마운트와 자동 리로드가 운영 환경에 포함되지 않도록 개발용·운영용
Compose의 책임을 분리했습니다. 배포 후에는 컨테이너 상태, 애플리케이션 로그,
헬스체크와 외부 접속을 순서대로 확인하도록 절차를 정했습니다.

### 10. QA 진행

QA는 정상 동작뿐 아니라 권한, 예외 처리와 배포 환경까지 포함해 진행했습니다.

- 회원가입·로그인·토큰 재발급·로그아웃 흐름
- 일반 사용자와 관리자의 API 접근 권한
- 환자 CRUD와 사용자별 데이터 격리
- 잘못된 입력, 중복 데이터와 존재하지 않는 리소스의 오류 응답
- 이미지 형식·용량 검증과 AI 분석 상태·결과 확인
- DB 마이그레이션과 컨테이너 재시작 후 데이터 보존
- FastAPI, MySQL, Redis와 AI Worker 상태 확인
- 핵심 기능 변경 후 기존 기능 회귀 테스트

문제는 재현 절차, 기대 결과, 실제 결과와 로그를 함께 기록하고 `fix/*` 브랜치에서
수정했습니다. 수정 후에는 해당 항목뿐 아니라 연관된 인증·권한·데이터 흐름도 다시
확인했습니다.

## 회고 및 개선점

이번 프로젝트를 통해 AI 모델 성능만큼 요구사항, API 계약, 역할 분리와 재현 가능한 배포
환경이 중요하다는 점을 확인했습니다. 요구사항이 변경될 때 모델·명세·권한 정책을 함께
관리해야 하며, AI 작업을 웹 서버와 분리하면 장애 격리와 확장성이 좋아진다는 점도
배웠습니다.

다음 프로젝트에서는 다음 항목을 초기 일정에 포함할 계획입니다.

- 요구사항별 완료 조건, 담당자와 기한을 이슈에 명확히 기록
- API·Service·Repository 계층의 자동 테스트와 CI 필수화
- 개발·스테이징·운영 환경 분리와 비밀값 관리 체계 도입
- 이미지 보안 검사, 로그 수집, 모니터링과 장애 알림 구성
- AI 모델 버전, 입력 데이터와 추론 결과의 추적성 확보
- 배포 전 QA 체크리스트와 롤백 절차 자동화

