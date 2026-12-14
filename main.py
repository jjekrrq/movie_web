"""
동영상 업로드 서비스 - FastAPI + DynamoDB + S3 (ap-northeast-1)

- 영상 파일(바이너리)  → S3
- 메타데이터(id, movie_name, genre, s3_key 등) → DynamoDB
- id auto increment  → DynamoDB 카운터 테이블의 원자적 증가(ADD)로 구현
"""
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ── 설정: 프로젝트 폴더의 .env 파일에서 읽음 ──────────────────────
# boto3 클라이언트를 만들기 전에 불러와야 AWS 키도 .env에서 읽힌다.
load_dotenv(os.path.join(BASE_DIR, ".env"))

AWS_REGION = os.getenv("AWS_REGION", "ap-northeast-1")
MOVIE_TABLE = os.getenv("MOVIE_TABLE", "movie")
COUNTER_TABLE = os.getenv("COUNTER_TABLE", "movie_counter")
S3_BUCKET = os.getenv("S3_BUCKET", "my-movie-bucket")  # 실제 버킷 이름으로 변경
PRESIGNED_EXPIRES = int(os.getenv("PRESIGNED_EXPIRES", "3600"))  # 재생 URL 유효시간(초)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "500"))

ALLOWED_TYPES = {"video/mp4", "video/webm", "video/quicktime", "video/x-matroska", "video/ogg"}

# ── AWS 클라이언트 ─────────────────────────────────────────────
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
s3 = boto3.client("s3", region_name=AWS_REGION)
movie_table = dynamodb.Table(MOVIE_TABLE)
counter_table = dynamodb.Table(COUNTER_TABLE)

logger = logging.getLogger("uvicorn.error")
app = FastAPI(title="Movie Upload Service")
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


# ── 유틸 ──────────────────────────────────────────────────────
def next_movie_id() -> int:
    """DynamoDB에는 auto increment가 없으므로 카운터 아이템을 원자적으로 +1 한다."""
    res = counter_table.update_item(
        Key={"name": "movie_id"},
        UpdateExpression="ADD seq :inc",
        ExpressionAttributeValues={":inc": 1},
        ReturnValues="UPDATED_NEW",
    )
    return int(res["Attributes"]["seq"])


def presigned_url(key: str) -> str:
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": S3_BUCKET, "Key": key},
        ExpiresIn=PRESIGNED_EXPIRES,
    )


def to_response(item: dict) -> dict:
    """DynamoDB Decimal → int 변환 + 재생용 presigned URL 추가"""
    return {
        "id": int(item["id"]),
        "movie_name": item["movie_name"],
        "genre": item["genre"],
        "file_name": item.get("file_name"),
        "content_type": item.get("content_type"),
        "size": int(item.get("size", 0)),
        "created_at": item.get("created_at"),
        "updated_at": item.get("updated_at"),
        "video_url": presigned_url(item["s3_key"]),
    }


# ── 페이지 ────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def upload_page():
    return FileResponse(os.path.join(BASE_DIR, "static", "upload.html"))


@app.get("/list", include_in_schema=False)
def list_page():
    return FileResponse(os.path.join(BASE_DIR, "static", "list.html"))


@app.get("/edit", include_in_schema=False)
def edit_page():
    return FileResponse(os.path.join(BASE_DIR, "static", "edit.html"))


# ── API ───────────────────────────────────────────────────────
@app.post("/api/videos", status_code=201)
def create_movie(
    movie_name: str = Form(..., min_length=1, max_length=100),
    genre: str = Form(..., min_length=1, max_length=50),
    video: UploadFile = File(...),
):
    if video.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"지원하지 않는 영상 형식입니다: {video.content_type}")

    # 파일 크기 확인
    video.file.seek(0, os.SEEK_END)
    size = video.file.tell()
    video.file.seek(0)
    if size == 0:
        raise HTTPException(400, "빈 파일입니다.")
    if size > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"파일은 최대 {MAX_UPLOAD_MB}MB까지 업로드할 수 있습니다.")

    movie_id = next_movie_id()
    ext = os.path.splitext(video.filename or "")[1].lower() or ".mp4"
    s3_key = f"movies/{movie_id}/{uuid.uuid4().hex}{ext}"

    # 1) S3 업로드 (큰 파일도 자동 멀티파트 업로드)
    try:
        s3.upload_fileobj(
            video.file, S3_BUCKET, s3_key,
            ExtraArgs={"ContentType": video.content_type},
        )
    except ClientError as e:
        logger.exception("S3 업로드 실패 (id=%s, key=%s)", movie_id, s3_key)
        raise HTTPException(500, "영상 업로드에 실패했습니다. 잠시 후 다시 시도해 주세요.")

    # 2) DynamoDB 메타데이터 저장
    item = {
        "id": movie_id,
        "movie_name": movie_name.strip(),
        "genre": genre.strip(),
        "s3_key": s3_key,
        "file_name": video.filename,
        "content_type": video.content_type,
        "size": size,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        movie_table.put_item(Item=item)
    except ClientError as e:
        s3.delete_object(Bucket=S3_BUCKET, Key=s3_key)  # 롤백
        raise HTTPException(500, f"DB 저장 실패: {e}")

    return to_response(item)

@app.get("/api/videos")
def list_movies():
    items, kwargs = [], {}
    while True:  # Scan은 1MB 단위로 끊기므로 페이지네이션
        res = movie_table.scan(**kwargs)
        items.extend(res.get("Items", []))
        if "LastEvaluatedKey" not in res:
            break
        kwargs["ExclusiveStartKey"] = res["LastEvaluatedKey"]
    items.sort(key=lambda x: x["id"], reverse=True)  # 최신순
    return [to_response(i) for i in items]

@app.get("/api/videos/{movie_id}")
def get_movie(movie_id: int):
    res = movie_table.get_item(Key={"id": movie_id})
    item = res.get("Item")
    if not item:
        raise HTTPException(404, "영상을 찾을 수 없습니다.")
    return to_response(item)

@app.delete("/api/videos/{movie_id}", status_code=204)
def delete_movie(movie_id: int):
    # 1) DynamoDB 항목 삭제 (없는 id면 404)
    #    ConditionExpression: 항목이 있을 때만 삭제 → 동시에 두 번 삭제해도 안전
    #    ReturnValues="ALL_OLD": 지운 항목을 돌려받아 s3_key를 알아냄
    try:
        res = movie_table.delete_item(
            Key={"id": movie_id},
            ConditionExpression="attribute_exists(id)",
            ReturnValues="ALL_OLD",
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(404, "영상을 찾을 수 없습니다.")
        raise HTTPException(500, f"DB 삭제 실패: {e}")

    # 2) S3 영상 삭제
    #    DB에서 이미 지워져 목록에는 안 보이므로, S3 삭제가 실패해도 사용자에게는 성공으로 응답하고 로그만 남긴다.
    s3_key = res["Attributes"]["s3_key"]
    try:
        s3.delete_object(Bucket=S3_BUCKET, Key=s3_key)
    except ClientError as e:
        logger.warning("S3 삭제 실패 (id=%s, key=%s): %s", movie_id, s3_key, e)

    return Response(status_code=204)


@app.put("/api/videos/{movie_id}")
def update_movie(
    movie_id: int,
    movie_name: str = Form(..., min_length=1, max_length=100),
    genre: str = Form(..., min_length=1, max_length=50),
    video: Optional[UploadFile] = File(None),
):
    # 0) 기존 항목 확인
    old = movie_table.get_item(Key={"id": movie_id}).get("Item")
    if not old:
        raise HTTPException(404, "영상을 찾을 수 없습니다.")

    now = datetime.now(timezone.utc).isoformat()
    update_expr = "SET movie_name = :n, genre = :g, updated_at = :u"
    values = {":n": movie_name.strip(), ":g": genre.strip(), ":u": now}
    names = {}
    new_key = None

    # 1) 새 영상이 있으면 S3에 먼저 올린다 (파일을 고르지 않았으면 기존 영상 유지)
    if video is not None and video.filename:
        if video.content_type not in ALLOWED_TYPES:
            raise HTTPException(400, f"지원하지 않는 영상 형식입니다: {video.content_type}")
        video.file.seek(0, os.SEEK_END)
        size = video.file.tell()
        video.file.seek(0)
        if size == 0:
            raise HTTPException(400, "빈 파일입니다.")
        if size > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(413, f"파일은 최대 {MAX_UPLOAD_MB}MB까지 업로드할 수 있습니다.")

        ext = os.path.splitext(video.filename)[1].lower() or ".mp4"
        new_key = f"movies/{movie_id}/{uuid.uuid4().hex}{ext}"
        try:
            s3.upload_fileobj(
                video.file, S3_BUCKET, new_key,
                ExtraArgs={"ContentType": video.content_type},
            )
        except ClientError as e:
            raise HTTPException(500, f"S3 업로드 실패: {e}")

        # size는 DynamoDB 예약어라서 #sz 라는 별칭으로 지정해야 한다
        update_expr += ", s3_key = :k, file_name = :f, content_type = :c, #sz = :s"
        values.update({":k": new_key, ":f": video.filename, ":c": video.content_type, ":s": size})
        names["#sz"] = "size"

    # 2) DynamoDB 갱신 (그사이 삭제됐으면 실패 → 404)
    try:
        res = movie_table.update_item(
            Key={"id": movie_id},
            UpdateExpression=update_expr,
            ExpressionAttributeValues=values,
            **({"ExpressionAttributeNames": names} if names else {}),
            ConditionExpression="attribute_exists(id)",
            ReturnValues="ALL_NEW",
        )
    except ClientError as e:
        if new_key:
            s3.delete_object(Bucket=S3_BUCKET, Key=new_key)  # 롤백: 방금 올린 새 영상 삭제
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(404, "영상을 찾을 수 없습니다.")
        raise HTTPException(500, f"DB 수정 실패: {e}")

    # 3) 영상을 교체했다면 기존 영상 삭제 (실패해도 로그만 남김)
    if new_key:
        try:
            s3.delete_object(Bucket=S3_BUCKET, Key=old["s3_key"])
        except ClientError as e:
            logger.warning("기존 영상 삭제 실패 (id=%s, key=%s): %s", movie_id, old["s3_key"], e)

    return to_response(res["Attributes"])