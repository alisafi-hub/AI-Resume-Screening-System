from app.models import Candidate


def test_delete_candidate_soft_deletes_record(api_env):
    with api_env.SessionLocal() as db:
        candidate = Candidate(full_name="Test Candidate")
        db.add(candidate)
        db.commit()
        candidate_id = candidate.id

    response = api_env.client.delete(
        f"/api/candidates/{candidate_id}"
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["deleted"] is True

    # Verify the record still exists but is soft-deleted.
    with api_env.SessionLocal() as db:
        candidate = db.get(Candidate, candidate_id)
        assert candidate is not None
        assert candidate.is_deleted is True


def test_delete_candidate_not_found(api_env):
    response = api_env.client.delete("/api/candidates/99999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CANDIDATE_NOT_FOUND"


def test_delete_candidate_twice_returns_404(api_env):
    with api_env.SessionLocal() as db:
        candidate = Candidate(full_name="Test Candidate")
        db.add(candidate)
        db.commit()
        candidate_id = candidate.id

    first_response = api_env.client.delete(
        f"/api/candidates/{candidate_id}"
    )
    second_response = api_env.client.delete(
        f"/api/candidates/{candidate_id}"
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 404








    