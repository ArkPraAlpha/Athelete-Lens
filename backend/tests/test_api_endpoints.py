"""API integration tests covering OAuth2, RBAC scoping, upload pipeline, progress, report, and coach process."""

from __future__ import annotations

from pathlib import Path


def _auth_header(client, email: str, password: str = "secret123") -> dict[str, str]:
    resp = client.post("/auth/token", data={"username": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_end_to_end_coach_workflow_and_rbac(client, synthetic_video: Path):
    coach_hdr = _auth_header(client, "coach@test.local")
    other_hdr = _auth_header(client, "other@test.local")

    # 1. Create athlete
    ath_resp = client.post(
        "/athletes",
        headers=coach_hdr,
        json={
            "display_name": "Pilot Athlete",
            "sport": "Athletics",
            "age_category": "U-17",
            "training_age_years": 2.0,
            "baseline_cmj_cm": 30.0,
        },
    )
    assert ath_resp.status_code == 201
    athlete_id = ath_resp.json()["id"]

    # RBAC: another coach cannot read this athlete
    assert client.get(f"/athletes/{athlete_id}", headers=other_hdr).status_code == 403

    # 2. Add fitness test & competition result
    ft = client.post(
        f"/athletes/{athlete_id}/fitness-tests",
        headers=coach_hdr,
        json={
            "test_type": "CMJ Jump Mat",
            "value": 30.5,
            "units": "cm",
            "test_date": "2026-02-01",
            "protocol": "cmj_v0.1",
        },
    )
    assert ft.status_code == 201

    comp = client.post(
        f"/athletes/{athlete_id}/competitions",
        headers=coach_hdr,
        json={
            "event": "District Long Jump",
            "competition_date": "2026-02-10",
            "result_value": "5.90 m",
            "level": "District",
        },
    )
    assert comp.status_code == 201

    # 3. Upload standardized CMJ video
    with synthetic_video.open("rb") as fh:
        up = client.post(
            "/sessions",
            headers=coach_hdr,
            data={
                "athlete_id": athlete_id,
                "protocol_version": "cmj_v0.1",
                "camera_view": "side_90deg",
                "camera_angle_deviation_deg": "0",
                "surface": "indoor_track",
            },
            files={"video": ("cmj.mp4", fh, "video/mp4")},
        )
    assert up.status_code == 202
    session_id = up.json()["id"]

    # 4. Inspect completed session (BackgroundTasks runs synchronously in TestClient)
    sess = client.get(f"/sessions/{session_id}", headers=coach_hdr)
    assert sess.status_code == 200
    body = sess.json()
    assert body["status"] == "completed"
    assert body["quality_status"] == "within_protocol"
    assert any(m["metric_id"] == "cmj.height.v1" and m["value"] is not None for m in body["metrics"])

    # 5. Progress, Grounded Report, PDF summary, Rubrics, and Non-Ranking Coach Process Dashboard
    prog = client.get(f"/athletes/{athlete_id}/progress", headers=coach_hdr)
    assert prog.status_code == 200
    assert len(prog.json()["series"]) == 1

    rep = client.post(f"/sessions/{session_id}/report", headers=coach_hdr, json={"language": "en"})
    assert rep.status_code == 200
    assert rep.json()["provider"] == "template"

    pdf = client.get(f"/sessions/{session_id}/summary.pdf", headers=coach_hdr)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"

    rubrics = client.get("/rubrics", headers=coach_hdr)
    assert rubrics.status_code == 200
    assert any(r["rule_id"] == "cmj.landing.v1" and not r["is_evaluable_for_judgement"] for r in rubrics.json())

    proc = client.get("/dashboard/coach-process", headers=coach_hdr)
    assert proc.status_code == 200
    assert "NOT rank coaches" in proc.json()["non_ranking_notice"]
