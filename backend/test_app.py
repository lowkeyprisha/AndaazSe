import subprocess, pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
import core, main, pipeline, worker


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "dbfile", str(tmp_path / "test.db"))
    monkeypatch.setattr(core, "table", None)
    monkeypatch.setattr(main, "table", None)
    monkeypatch.setenv("LOCAL_ONLY", "1")
    return TestClient(main.app)


def draft():
    return core.Draft(
        title="Halwa",
        ingredients=[
            dict(
                name="Ghee",
                quantity="50 g",
                refs=["s0"],
                status="confirmed",
                question="",
            )
        ],
        steps=[
            dict(instruction="Stir in ghee", cue="Glossy", ingredients=[0], refs=["s0"])
        ],
    )


def speech(text):
    return [dict(id="s0", kind="speech", start=2, end=4, text=text, confidence=0.99)]


def test_bounds_and_provenance():
    for quote in [
        "thoda sa ghee",
        "150 g ghee",
        "50 g flour",
        "50 g flour and ghee",
        "about 50 g ghee",
    ]:
        assert (
            pipeline.validate(draft(), speech(quote))["ingredients"][0]["status"]
            == "unknown"
        )
    assert (
        pipeline.validate(draft(), speech("50 g ghee"))["ingredients"][0]["status"]
        == "observed"
    )
    with pytest.raises(ValueError):
        pipeline.validate(draft(), [])
    d = draft()
    d.steps[0].ingredients = [2]
    with pytest.raises(ValueError):
        pipeline.validate(d, speech("thoda sa ghee"))


def test_transcript():
    words = pipeline.utterances(
        {
            "results": {
                "items": [
                    dict(
                        type="pronunciation",
                        start_time=1,
                        end_time=2,
                        alternatives=[dict(content="घी", confidence="0.9")],
                    ),
                    dict(type="punctuation", alternatives=[dict(content="।")]),
                ]
            }
        }
    )
    assert words[0]["text"] == "घी।" and words[0]["start"] == 1


@pytest.mark.parametrize("indexes", [[1], [0, 0]])
def test_visual_agent_rejects_invalid_frame_links(indexes, tmp_path, monkeypatch):
    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"test")
    report = pipeline.VisualReport(
        observations=[dict(index=i, text="Stirring", uncertainty="") for i in indexes]
    )
    monkeypatch.setattr(pipeline, "agent", lambda *a, **kw: report)
    with pytest.raises(ValueError, match="frame reference"):
        pipeline.visual_agent([(1, frame)], [])


def test_validation_agent_can_only_downgrade(monkeypatch):
    checked = pipeline.validate(draft(), speech("50 g ghee"))
    assert checked["ingredients"][0]["status"] == "observed"
    finding = pipeline.Finding(
        target="ingredient",
        index=0,
        issue="contradiction",
        refs=["s0"],
        question="How much ghee did you add?",
    )
    monkeypatch.setattr(
        pipeline, "agent", lambda *a: pipeline.ValidationReport(findings=[finding])
    )
    item = pipeline.validation_agent(checked)["ingredients"][0]
    assert item["status"] == "unknown" and item["quantity"] == ""
    assert item["question"] == finding.question
    finding.refs = ["invented"]
    with pytest.raises(ValueError, match="validation evidence"):
        pipeline.validation_agent(checked)
    finding.index = 10
    with pytest.raises(ValueError, match="review target"):
        pipeline.validation_agent(checked)


def test_version_ownership_and_export(setup):
    j = {
        "id": "one",
        "owner": "local",
        "status": "NEEDS_REVIEW",
        "title": "Halwa",
        "recipe": pipeline.validate(draft(), speech("thoda sa ghee")),
    }
    core.save(j)
    with pytest.raises(HTTPException):
        core.read("one", "else")
    data = setup.get("/jobs/one/recipe").json()
    data.pop("evidence")
    data["ingredients"][0]["quantity"] = "1 tbsp"
    assert setup.patch("/jobs/one/answers", json=data).status_code == 200
    assert setup.patch("/jobs/one/answers", json=data).status_code == 409
    item = setup.get("/jobs/one/export").json()["ingredients"][0]
    assert item["status"] == "confirmed" and item["quantity"] == "1 tbsp"


def test_consent_and_size(setup):
    for size, consent in [(100000001, True), (123, False)]:
        assert (
            setup.post(
                "/jobs",
                json={
                    "size": size,
                    "consent": consent,
                    "language": "mixed",
                    "mime": "video/mp4",
                },
            ).status_code
            == 422
        )


def test_video(tmp_path, setup, monkeypatch):
    path = tmp_path / "input.mp4"
    path.write_bytes(b"not media")
    with pytest.raises(HTTPException):
        core.probe(path)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=orange:s=160x128:r=10:d=31",
            "-c:v",
            "libx264",
            str(path),
        ],
        check=True,
    )
    core.probe(path)
    frames = pipeline.frames(path, tmp_path)
    assert 2 <= len(frames) <= 6
    assert frames[0][0] == 0 and frames[-1][0] >= 30
    assert all(path.exists() for _, path in frames)


def test_claim_once(setup, monkeypatch):
    core.save(dict(id="x", owner="local", status="QUEUED", attempts=0))
    monkeypatch.setattr(
        worker, "run", lambda *args: pipeline.validate(draft(), speech("Ghee"))
    )
    worker.handle("x")
    worker.handle("x")
    assert (
        core.read("x")["attempts"] == 1 and core.read("x")["status"] == "NEEDS_REVIEW"
    )


def test_video_to_export_with_cloud_boundaries_stubbed(tmp_path, setup, monkeypatch):
    from botocore.exceptions import ClientError
    from pathlib import Path
    from io import BytesIO

    class Storage:
        data = {}

        def generate_presigned_url(self, *args, **kwargs):
            return kwargs["Params"]["Key"]

        def head_object(self, Bucket, Key):
            return {"ContentLength": len(self.data[Key]), "ContentType": "video/mp4"}

        def delete_object(self, Bucket, Key):
            self.data.pop(Key, None)

        def get_object(self, Bucket, Key):
            if Key not in self.data:
                raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
            return {"Body": BytesIO(self.data[Key])}

        def put_object(self, Bucket, Key, Body):
            self.data[Key] = Body

        def download_file(self, b, k, p):
            if k not in self.data:
                raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
            Path(p).write_bytes(self.data[k])

        def upload_file(self, p, b, k, **kwargs):
            self.data[k] = Path(p).read_bytes()

    s3 = Storage()
    for module in (pipeline, main):
        monkeypatch.setattr(module, "bucket", "test")
        monkeypatch.setattr(module, "aws", lambda service: s3)
    monkeypatch.setattr(main, "queue", None)
    monkeypatch.setattr(pipeline, "transcribe", lambda j: speech("thoda sa ghee"))
    # Exercise real Strands agents and Bedrock request formatting without network access.
    import json
    from botocore.client import BaseClient

    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    requests = []
    replies = [
        {"translations": [{"id": "s0", "english": "A little ghee"}]},
        {
            "observations": [
                {
                    "index": 0,
                    "text": "Orange frame",
                    "uncertainty": "Ingredient unclear",
                }
            ]
        },
        draft().model_dump(),
        {
            "findings": [
                {
                    "target": "step",
                    "index": 0,
                    "issue": "unsupported",
                    "refs": ["s0", "f0"],
                    "question": "Was the ghee stirred in?",
                }
            ]
        },
    ]

    def converse(client, operation, params):
        assert operation == "Converse"
        payload = replies[len(requests)]
        requests.append(params)
        tools = params.get("toolConfig", {}).get("tools", [])
        if tools:
            name = tools[0]["toolSpec"]["name"]
            content = {"toolUse": {"toolUseId": "call", "name": name, "input": payload}}
        else:
            content = {"text": json.dumps(payload)}
        return {
            "output": {"message": {"role": "assistant", "content": [content]}},
            "stopReason": "tool_use" if tools else "end_turn",
            "usage": {"inputTokens": 10, "outputTokens": 10, "totalTokens": 20},
            "metrics": {"latencyMs": 1},
        }

    monkeypatch.setattr(BaseClient, "_make_api_call", converse)
    source = tmp_path / "video.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=orange:s=160x128:r=10:d=31",
            "-f",
            "lavfi",
            "-i",
            "sine=duration=31",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(source),
        ],
        check=True,
    )
    job = setup.post(
        "/jobs",
        json=dict(
            size=source.stat().st_size, language="mixed", consent=True, mime="video/mp4"
        ),
    ).json()
    s3.data[job["url"]] = source.read_bytes()
    path = "/jobs/" + job["id"]
    assert setup.post(path + "/start").json()["status"] == "QUEUED"
    worker.handle(job["id"])
    result = setup.get(path).json()
    assert result["status"] == "NEEDS_REVIEW", result
    assert len(requests) == 4
    blocks = requests[1]["messages"][0]["content"]
    assert any("thoda sa ghee" in block.get("text", "") for block in blocks)
    assert any(
        block.get("image", {})
        .get("source", {})
        .get("bytes", b"")
        .startswith(b"\xff\xd8")
        for block in blocks
    )
    assert "Ingredient unclear" in result["recipe"]["evidence"][0]["text"]
    assert "Ingredient unclear" in requests[-1]["messages"][0]["content"][0]["text"]
    assert result["recipe"]["findings"] == replies[-1]["findings"]
    assert result["recipe"]["evidence"][0]["kind"] == "frame"
    assert result["recipe"]["ingredients"][0]["status"] == "unknown"
    correction = result["recipe"]
    correction.pop("evidence")
    correction.pop("findings")
    correction["ingredients"][0]["quantity"] = "1 tsp"
    assert setup.patch(path + "/answers", json=correction).status_code == 200
    assert setup.get(path + "/export").json()["ingredients"][0]["quantity"] == "1 tsp"
