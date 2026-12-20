import os, time, json, sqlite3, subprocess
from typing import Literal
from functools import lru_cache
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from pydantic import BaseModel, Field, ConfigDict
from fastapi import HTTPException

bucket = os.getenv("RECIPE_BUCKET")
table = os.getenv("TABLE")
queue = os.getenv("QUEUE_URL")
region = os.getenv("AWS_REGION", "us-east-1")
dbfile = os.getenv("DB", "kitchen.sqlite")
model = os.getenv("MODEL_ID", "us.amazon.nova-2-lite-v1:0")


@lru_cache
def aws(name):
    return boto3.client(
        name,
        region_name=region,
        config=Config(
            signature_version="s3v4" if name == "s3" else "v4",
            retries={"mode": "standard", "total_max_attempts": 4},
            read_timeout=90,
        ),
    )


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Item(Schema):
    name: str = Field(min_length=1, max_length=120)
    quantity: str = Field(max_length=90)
    status: Literal["observed", "estimated", "unknown", "confirmed"]
    question: str = Field(max_length=350)
    refs: list[str] = Field(min_length=1, max_length=10)


class Step(Schema):
    instruction: str = Field(min_length=1, max_length=700)
    cue: str = Field(max_length=400)
    ingredients: list[int]
    refs: list[str] = Field(min_length=1, max_length=12)


class Draft(Schema):
    title: str = Field(min_length=1, max_length=160)
    ingredients: list[Item] = Field(min_length=1, max_length=50)
    steps: list[Step] = Field(min_length=1, max_length=60)


def local():
    c = sqlite3.connect(dbfile, timeout=10)
    c.execute(
        "create table if not exists jobs(id text primary key,rev integer,data text)"
    )
    return c


def read(id, owner=None):
    if table:
        row = (
            aws("dynamodb")
            .get_item(TableName=table, Key={"id": {"S": id}}, ConsistentRead=True)
            .get("Item")
        )
        j = json.loads(row["payload"]["S"]) if row else None
    else:
        with local() as c:
            row = c.execute("select data from jobs where id=?", (id,)).fetchone()
            j = json.loads(row[0]) if row else None
    if not j or owner and j["owner"] != owner:
        raise HTTPException(404, "Recipe not found")
    return j


def listing(owner):
    if not table:
        with local() as c:
            return [
                json.loads(r[0])
                for r in c.execute("select data from jobs")
                if json.loads(r[0])["owner"] == owner
            ]
    result = []
    args = {}
    while True:
        r = aws("dynamodb").query(
            TableName=table,
            IndexName="byOwner",
            KeyConditionExpression="ownerId = :o",
            ExpressionAttributeValues={":o": {"S": owner}},
            **args,
        )
        result.extend(json.loads(i["payload"]["S"]) for i in r["Items"])
        if not r.get("LastEvaluatedKey"):
            return result
        args = {"ExclusiveStartKey": r["LastEvaluatedKey"]}


def save(j, **fields):
    rev = j.get("rev", 0)
    data = dict(j, **fields, rev=rev + 1, updated=int(time.time()))
    payload = json.dumps(data, ensure_ascii=False)
    if len(payload.encode()) > 370000:
        raise HTTPException(413, "Recipe too large. Try a shorter recording.")
    if table:
        try:
            aws("dynamodb").put_item(
                TableName=table,
                Item={
                    "id": {"S": j["id"]},
                    "ownerId": {"S": j["owner"]},
                    "revision": {"N": str(rev + 1)},
                    "payload": {"S": payload},
                },
                ConditionExpression="revision = :r"
                if rev
                else "attribute_not_exists(id)",
                **(
                    {"ExpressionAttributeValues": {":r": {"N": str(rev)}}}
                    if rev
                    else {}
                ),
            )
            ok = True
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            ok = False
    else:
        with local() as c:
            ok = (
                c.execute(
                    "update jobs set data=?, rev=? where id=? and rev=?",
                    (payload, rev + 1, j["id"], rev),
                )
                if rev
                else c.execute(
                    "insert or ignore into jobs values(?,1,?)", (j["id"], payload)
                )
            ).rowcount
    if not ok:
        raise HTTPException(
            409,
            "Version conflict. Discard your local draft to reload the latest version.",
        )
    j.update(data)


def key(j, name):
    return "jobs/" + j["id"] + "/" + name


def probe(path):
    try:
        raw = subprocess.check_output(
            [
                "ffprobe",
                "-protocol_whitelist",
                "file,pipe",
                "-f",
                "mov",
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_streams",
                "-show_format",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
            timeout=12,
        )
        data = json.loads(raw)
        stream = next(s for s in data["streams"] if s["codec_type"] == "video")
        if (
            stream["codec_name"] in ("h264", "hevc", "mpeg4")
            and 30 <= float(data["format"]["duration"]) <= 300
            and stream["width"] * stream["height"] <= 8294400
        ):
            return
    except (ValueError, KeyError, subprocess.SubprocessError, StopIteration):
        pass
    raise HTTPException(
        422,
        "Use a valid 30–300 second MP4 or MOV with H.264, HEVC or MPEG-4 video, up to 4K.",
    )


def cleanup(j):
    s = aws("s3")
    s.delete_object(Bucket=bucket, Key="temporary/" + j["id"])
    for page in s.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix=key(j, "")
    ):
        for obj in page.get("Contents", []):
            s.delete_object(Bucket=bucket, Key=obj["Key"])
    try:
        aws("transcribe").delete_transcription_job(
            TranscriptionJobName="andaaz-" + j["id"]
        )
    except ClientError as e:
        if e.response["Error"]["Code"] not in (
            "BadRequestException",
            "NotFoundException",
        ):
            raise
