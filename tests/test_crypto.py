from app.crypto import decrypt, encrypt
from app.db import get_connection
from app.services.incident_service import create
from conftest import create_user


def test_incident_narrative_is_encrypted_at_rest_and_decrypts(database):
    member = create_user("Member", "reporter_member")
    narrative = "Fictional incident narrative."
    incident_id = create(member, narrative)
    with get_connection() as connection:
        stored = connection.execute(
            "SELECT narrative FROM incident_reports WHERE id=?", (incident_id,)
        ).fetchone()["narrative"]
    assert stored != narrative
    assert decrypt(stored) == narrative
    assert decrypt(encrypt(narrative)) == narrative
