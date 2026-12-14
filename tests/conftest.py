import importlib
import os
import sys

import boto3
import pytest
from moto import mock_aws

# main.py 를 import 할 수 있도록 프로젝트 루트를 경로에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.update(
    AWS_ACCESS_KEY_ID="testing",
    AWS_SECRET_ACCESS_KEY="testing",
    AWS_SESSION_TOKEN="testing",
    AWS_REGION="ap-northeast-1",
    AWS_DEFAULT_REGION="ap-northeast-1",
    MOVIE_TABLE="movie",
    COUNTER_TABLE="movie_counter",
    S3_BUCKET="test-movie-bucket",
)

REGION = "ap-northeast-1"
BUCKET = "test-movie-bucket"


@pytest.fixture
def aws():
    """모의 AWS 안에서 테이블 2개와 버킷을 만든다."""
    with mock_aws():
        ddb = boto3.client("dynamodb", region_name=REGION)
        for name, key, key_type in [("movie", "id", "N"), ("movie_counter", "name", "S")]:
            ddb.create_table(
                TableName=name,
                KeySchema=[{"AttributeName": key, "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": key, "AttributeType": key_type}],
                BillingMode="PAY_PER_REQUEST",
            )
        s3 = boto3.client("s3", region_name=REGION)
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        yield s3


@pytest.fixture
def app_module(aws):
    """main.py 는 import 시점에 AWS 클라이언트를 만들므로, 모의 AWS가 켜진 뒤 다시 불러온다."""
    import main
    return importlib.reload(main)


@pytest.fixture
def client(app_module):
    from fastapi.testclient import TestClient
    return TestClient(app_module.app)


@pytest.fixture
def s3_keys(aws):
    """현재 버킷에 있는 객체 키 목록을 돌려주는 함수"""
    def _keys():
        return sorted(o["Key"] for o in aws.list_objects_v2(Bucket=BUCKET).get("Contents", []))
    return _keys