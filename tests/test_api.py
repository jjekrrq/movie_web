from botocore.exceptions import ClientError


def upload(client, name="인셉션", genre="SF", filename="a.mp4", body=b"\0" * 1024, ctype="video/mp4"):
    return client.post(
        "/api/videos",
        data={"movie_name": name, "genre": genre},
        files={"video": (filename, body, ctype)},
    )


# ── 페이지 ─────────────────────────────────────────────────
def test_pages(client):
    for path in ["/", "/list", "/edit?id=1"]:
        assert client.get(path).status_code == 200


# ── POST /api/videos ───────────────────────────────────────
def test_upload_and_get(client, s3_keys):
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["id"] == 1
    assert body["movie_name"] == "인셉션"
    assert body["video_url"].startswith("https://")
    assert len(s3_keys()) == 1

    r = client.get("/api/videos/1")
    assert r.status_code == 200
    assert r.json()["genre"] == "SF"


def test_upload_rejects_non_video(client, s3_keys):
    r = upload(client, filename="a.txt", body=b"hello", ctype="text/plain")
    assert r.status_code == 400
    assert s3_keys() == []


def test_upload_rejects_empty_file(client, s3_keys):
    r = upload(client, body=b"")
    assert r.status_code == 400
    assert s3_keys() == []


def test_upload_requires_name(client):
    r = upload(client, name="")
    assert r.status_code == 422


# ── GET /api/videos ────────────────────────────────────────
def test_list_is_newest_first(client):
    upload(client, name="첫 번째")
    upload(client, name="두 번째")
    r = client.get("/api/videos")
    assert r.status_code == 200
    assert [m["id"] for m in r.json()] == [2, 1]


def test_get_missing_returns_404(client):
    assert client.get("/api/videos/99").status_code == 404


# ── PUT /api/videos/{id} ───────────────────────────────────
def test_update_name_and_genre_keeps_video(client, s3_keys):
    upload(client)
    before = s3_keys()

    r = client.put("/api/videos/1", data={"movie_name": "인셉션 (감독판)", "genre": "액션"})
    assert r.status_code == 200
    assert r.json()["movie_name"] == "인셉션 (감독판)"
    assert r.json()["updated_at"]
    assert s3_keys() == before


def test_update_with_empty_file_part_keeps_video(client, s3_keys):
    """브라우저는 파일을 안 골라도 빈 파일 칸을 보낼 수 있다."""
    upload(client)
    before = s3_keys()
    r = client.put(
        "/api/videos/1",
        data={"movie_name": "인셉션", "genre": "SF"},
        files={"video": ("", b"", "application/octet-stream")},
    )
    assert r.status_code == 200
    assert s3_keys() == before


def test_update_replaces_video_and_deletes_old(client, s3_keys):
    upload(client)
    old = s3_keys()

    r = client.put(
        "/api/videos/1",
        data={"movie_name": "인셉션", "genre": "SF"},
        files={"video": ("new.webm", b"\1" * 4096, "video/webm")},
    )
    assert r.status_code == 200
    assert r.json()["file_name"] == "new.webm"
    assert r.json()["size"] == 4096
    new = s3_keys()
    assert len(new) == 1 and new != old


def test_update_missing_returns_404(client):
    r = client.put("/api/videos/99", data={"movie_name": "x", "genre": "y"})
    assert r.status_code == 404


# ── DELETE /api/videos/{id} ────────────────────────────────
def test_delete_removes_item_and_video(client, s3_keys):
    upload(client)
    r = client.delete("/api/videos/1")
    assert r.status_code == 204
    assert client.get("/api/videos/1").status_code == 404
    assert s3_keys() == []

    # 이미 지운 영상을 다시 지우면 404
    assert client.delete("/api/videos/1").status_code == 404


def test_deleted_id_is_not_reused(client):
    upload(client)
    client.delete("/api/videos/1")
    assert upload(client).json()["id"] == 2


# ── 오류 응답에 내부 정보가 나가지 않는지 ─────────────────────
def test_s3_failure_returns_generic_message(client, app_module, monkeypatch, s3_keys):
    def broken_upload(*args, **kwargs):
        raise ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "arn:aws:iam::123456789012:role/secret"}},
            "PutObject",
        )

    monkeypatch.setattr(app_module.s3, "upload_fileobj", broken_upload)
    r = upload(client)
    assert r.status_code == 500
    detail = r.json()["detail"]
    assert "arn:aws" not in detail and "AccessDenied" not in detail