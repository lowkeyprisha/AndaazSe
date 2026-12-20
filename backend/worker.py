import tempfile, time, logging
from pathlib import Path
from fastapi import HTTPException
from botocore.exceptions import ClientError
from core import aws, queue, read, save, listing, cleanup
from pipeline import run

logging.getLogger("strands").setLevel(logging.CRITICAL)


def handle(id):
    try:
        j = read(id)
    except HTTPException:
        return
    if j["status"] in ("DELETING", "FAILED", "NEEDS_REVIEW", "READY", "CREATED"):
        return
    if j["status"] != "QUEUED" and time.time() - j["updated"] < 1800:
        return False
    if j["attempts"] >= 3:
        save(j, status="FAILED", error="Retry limit reached.", retry=False)
        return
    save(j, status="TRANSCRIBING", attempts=j["attempts"] + 1)
    try:
        with tempfile.TemporaryDirectory() as folder:
            r = run(j, Path(folder), lambda status: save(j, status=status))
        save(j, status="NEEDS_REVIEW", recipe=r, title=r["title"])
    except Exception as e:
        try:
            latest = read(id)
        except HTTPException:
            cleanup(j)
            return
        if latest["status"] == "DELETING":
            cleanup(j)
            return
        if latest["rev"] != j["rev"]:
            return
        code = (
            e.response["Error"]["Code"]
            if isinstance(e, ClientError)
            else type(e).__name__
        )
        denied = code in (
            "AccessDenied",
            "AccessDeniedException",
            "UnrecognizedClientException",
        )
        save(
            j,
            status="FAILED",
            error=f"{j['status'].title()} failed ({code}). "
            + ("Check AWS permissions." if denied else "Check the clip or try again."),
            retry=not denied and j["attempts"] < 3,
        )


def poll():
    if not queue:
        for j in listing("local"):
            if j["status"] == "QUEUED" or (
                j["status"] in ("TRANSCRIBING", "EXTRACTING", "ANALYZING", "VALIDATING")
                and time.time() - j["updated"] > 1800
            ):
                handle(j["id"])
        time.sleep(2)
        return
    sqs = aws("sqs")
    for m in sqs.receive_message(
        QueueUrl=queue, WaitTimeSeconds=20, MaxNumberOfMessages=1
    ).get("Messages", []):
        if handle(m["Body"]) is not False:
            sqs.delete_message(QueueUrl=queue, ReceiptHandle=m["ReceiptHandle"])


if __name__ == "__main__":
    while True:
        try:
            poll()
        except Exception as e:
            print("Worker error", type(e).__name__, flush=True)
            time.sleep(10)
