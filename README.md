# 🎬 Movie Upload Service

영상을 업로드하고 조회·수정·삭제하는 웹 서비스입니다.
영상 파일은 **S3**, 메타데이터는 **DynamoDB**에 저장하고, **k3s** 위에서 **GitHub Actions + Argo CD**로 자동 배포합니다.

## 아키텍처

```
[요청]
Browser ──80──▶ Nginx Pod ──▶ FastAPI Pod ×2 ──▶ S3 (영상) / DynamoDB (메타데이터)
Browser ──presigned URL──▶ S3 (영상 직접 재생)

[배포]
git push ──▶ GitHub Actions ──▶ Docker Hub
                 └─ k8s/k8s.yaml 이미지 태그 커밋 ──▶ Argo CD 감지 ──▶ k3s 자동 배포
```
<img width="3144" height="2420" alt="image" src="https://github.com/user-attachments/assets/e8fcdf4c-4b4d-4182-8117-4d6a17fcdedb" />


## 기술 스택

| 구분 | 사용 기술 |
|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn, boto3 |
| Frontend | HTML, CSS, JavaScript |
| Storage | AWS S3, AWS DynamoDB |
| Infra | AWS EC2 (ap-northeast-1), k3s, Nginx, IAM Role |
| Container | Docker, Docker Hub |
| CI/CD | GitHub Actions, Argo CD (GitOps) |

## API

| Method | Endpoint | 설명 |
|---|---|---|
| POST | `/api/videos` | 영상 업로드 (`movie_name`, `genre`, `video`) |
| GET | `/api/videos` | 전체 목록 조회 |
| GET | `/api/videos/{id}` | 단건 조회 |
| PUT | `/api/videos/{id}` | 이름·장르 수정, 영상 교체(선택) |
| DELETE | `/api/videos/{id}` | 삭제 (DynamoDB + S3) |

페이지: `/` 업로드 · `/list` 조회 · `/edit?id={id}` 수정

## 주요 포인트

- **id 자동 증가**: DynamoDB에는 auto increment가 없어서 카운터 테이블(`movie_counter`)의 원자적 증가로 구현
- **영상 재생**: presigned URL로 브라우저가 S3에서 직접 받음 (버킷 비공개 유지)
- **AWS 인증**: 키 없이 EC2 IAM 역할 사용 (파드에서 쓰려면 메타데이터 홉 제한 2)
- **GitOps**: 클러스터 변경은 모두 git으로 하고, Argo CD가 `k8s/` 폴더를 기준으로 동기화

## 프로젝트 구조

```
├── main.py                  # FastAPI 앱 (API + 페이지)
├── static/                  # upload / list / edit 페이지
├── create_tables.py         # DynamoDB 테이블 생성 (최초 1회)
├── Dockerfile
├── k8s/k8s.yaml             # ConfigMap · Deployment · Service (앱 + Nginx)
├── argocd-app.yaml          # Argo CD Application
└── .github/workflows/deploy.yml
```

## 로컬 실행

```bash
pip install -r requirements.txt
cp .env.example .env        # 버킷 이름 등 설정
python create_tables.py
uvicorn main:app --reload   # http://localhost:8000
```
## ArgoCD
<img width="620" height="642" alt="image" src="https://github.com/user-attachments/assets/f2006706-8c33-4176-a0cd-0ffc58e2485e" />
<img width="620" height="642" alt="image" src="https://github.com/user-attachments/assets/3f0745d0-e718-4aea-8ff3-248c39f9001c" />
<img width="1627" height="784" alt="image" src="https://github.com/user-attachments/assets/628296a7-4ab6-4053-af10-fc4b6adb50fd" />



