"""DynamoDB 테이블 2개와 S3 버킷을 생성하는 1회성 스크립트 (python create_tables.py)"""
import os
import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

AWS_REGION = os.getenv("AWS_REGION", "ap-northeast-1")
MOVIE_TABLE = os.getenv("MOVIE_TABLE", "movie")
COUNTER_TABLE = os.getenv("COUNTER_TABLE", "movie_counter")
S3_BUCKET = os.getenv("S3_BUCKET", "my-movie-bucket")

dynamodb = boto3.client("dynamodb", region_name=AWS_REGION)
s3 = boto3.client("s3", region_name=AWS_REGION)


def create_table(name, key, key_type):
    try:
        dynamodb.create_table(
            TableName=name,
            KeySchema=[{"AttributeName": key, "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": key, "AttributeType": key_type}],
            BillingMode="PAY_PER_REQUEST",
        )
        dynamodb.get_waiter("table_exists").wait(TableName=name)
        print(f"테이블 생성: {name}")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceInUseException":
            print(f"이미 존재: {name}")
        else:
            raise


create_table(MOVIE_TABLE, "id", "N")          # 영상 메타데이터 (id: Number)
create_table(COUNTER_TABLE, "name", "S")      # auto increment 카운터

try:
    s3.create_bucket(
        Bucket=S3_BUCKET,
        CreateBucketConfiguration={"LocationConstraint": AWS_REGION},
    )
    print(f"버킷 생성: {S3_BUCKET}")
except ClientError as e:
    if e.response["Error"]["Code"] in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
        print(f"이미 존재: {S3_BUCKET}")
    else:
        raise