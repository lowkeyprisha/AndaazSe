import uuid, tempfile
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse
from mangum import Mangum
from core import (
    aws,
    bucket,
    table,
    queue,
    local,
    read,
    save,
    listing,
    probe,
    key,
    cleanup,
    Draft,
    Schema,
    Field,
    Literal,
    os,
)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
handler = Mangum(app, lifespan="off")


def owner(request: Request):
    if not table and os.getenv("LOCAL_ONLY") == "1":
        return "local"
    claims = (
        request.scope.get("aws.event", {})
        .get("requestContext", {})
        .get("authorizer", {})
        .get("jwt", {})
        .get("claims", {})
    )
    if claims.get("token_use") != "id" or not claims.get("sub"):
        raise HTTPException(401, "Sign in again")
    return claims["sub"]


class Upload(Schema):
    language: Literal["hi-IN", "en-IN", "mixed"]
    consent: Literal[True]
    mime: Literal["video/mp4", "video/quicktime"]
    size: int = Field(gt=0, le=100000000)


class Answers(Draft):
    version: int


def public(j):
    return {
        k: j[k]
        for k in ("id", "title", "status", "updated", "error", "retry")
        if k in j
    }


@app.get("/jobs")
def jobs(user=Depends(owner)):
    return sorted([public(j) for j in listing(user)], key=lambda j: -j["updated"])


@app.post("/jobs")
def create(data: Upload, user=Depends(owner)):
    if not bucket:
        raise HTTPException(
            503,
            "Connect a private AWS bucket to process videos. The sample recipe works offline.",
        )
    j = dict(
        id=uuid.uuid4().hex,
        owner=user,
        title="Cooking video",
        status="CREATED",
        attempts=0,
        **data.model_dump(),
    )
    url = aws("s3").generate_presigned_url(
        "put_object",
        Params=dict(
            Bucket=bucket,
            Key="temporary/" + j["id"],
            ContentType=data.mime,
            ContentLength=data.size,
        ),
        ExpiresIn=600,
    )
    save(j)
    return dict(id=j["id"], url=url, mime=data.mime)


@app.post("/jobs/{id}/start")
def start(id: str, user=Depends(owner)):
    j = read(id, user)
    if j["status"] == "CREATED":
        s3 = aws("s3")
        args = dict(Bucket=bucket, Key="temporary/" + j["id"])
        info = s3.head_object(**args)
        if info["ContentLength"] != j["size"] or info["ContentType"] != j["mime"]:
            raise HTTPException(422, "Upload size or format mismatch")
        with tempfile.TemporaryDirectory() as tmp:
            path = tmp + "/video"
            s3.download_file(bucket, args["Key"], path)
            probe(path)
            s3.upload_file(path, bucket, key(j, "original"))
        s3.delete_object(**args)
    elif j["status"] == "FAILED" and j.get("retry"):
        pass
    elif j["status"] != "QUEUED":
        return public(j)
    if j["status"] != "QUEUED":
        save(j, status="QUEUED", error="", retry=False)
    if queue:
        try:
            aws("sqs").send_message(QueueUrl=queue, MessageBody=id)
        except Exception:
            save(
                j, status="FAILED", error="Queue unavailable. Please retry.", retry=True
            )
    return public(j)


@app.get("/jobs/{id}")
def status(id: str, user=Depends(owner)):
    j = read(id, user)
    result = public(j)
    if "recipe" in j:
        result.update(
            recipe=j["recipe"],
            media=aws("s3").generate_presigned_url(
                "get_object",
                Params=dict(Bucket=bucket, Key=key(j, "source.mp4")),
                ExpiresIn=3600,
            ),
        )
    return result


@app.get("/jobs/{id}/recipe")
@app.get("/jobs/{id}/export")
def recipe(id: str, user=Depends(owner)):
    j = read(id, user)
    if "recipe" not in j:
        raise HTTPException(409, "Recipe not ready")
    return JSONResponse(j["recipe"], headers={"Cache-Control": "no-store"})


@app.patch("/jobs/{id}/answers")
def answer(id: str, data: Answers, user=Depends(owner)):
    j = read(id, user)
    old = j.get("recipe")
    if (
        j["status"] not in ("READY", "NEEDS_REVIEW")
        or not old
        or data.version != old["version"]
    ):
        raise HTTPException(
            409, "Version conflict. Discard your local edits to reload."
        )
    r = data.model_dump()
    for group in ("ingredients", "steps"):
        if len(r[group]) != len(old[group]):
            raise HTTPException(422, "Unexpected recipe structure")
        for a, b in zip(r[group], old[group]):
            if a["refs"] != b["refs"] or a.get("ingredients") != b.get("ingredients"):
                raise HTTPException(422, "Source references cannot change")
            if group == "ingredients":
                if a["quantity"] != b["quantity"] or a["status"] != b["status"]:
                    a["status"] = "confirmed" if a["quantity"] else "unknown"
                a["question"] = "" if a["status"] == "confirmed" else b["question"]
    r.update(evidence=old["evidence"], version=data.version + 1)
    save(j, recipe=r, title=data.title, status="READY")
    return r


@app.delete("/jobs/{id}")
def delete(id: str, user=Depends(owner)):
    j = read(id, user)
    save(j, status="DELETING", retry=False)
    cleanup(j)
    if table:
        aws("dynamodb").delete_item(TableName=table, Key={"id": {"S": id}})
    else:
        with local() as c:
            c.execute("delete from jobs where id=?", (id,))
    return {"deleted": True}
