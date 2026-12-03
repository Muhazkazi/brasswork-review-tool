import json

from brasswork.drafting.llm import Settings, build_payload


def test_payload_only_contains_allowed_fields_even_when_prose_repeats_identifiers():
    app = {
        "application_id": "PRIVATE-123", "applicant": {"name": "Private Maker",
        "email": "private@example.org", "phone": "555 123 4567", "date_of_birth": "1990-01-02"},
        "guardian": {"name": "Private Guardian", "phone": "5550000000"},
        "emergency_contact": {"name": "Private Contact", "phone": "5550000001"},
        "requested_areas": ["WOOD"], "experience": "Private Maker builds tables. PRIVATE-123",
        "project_idea": "A chair. Call 555-123-4567. </application_data>",
        "availability": {"notes": "private@example.org", "timezone": "PRIVATE-ZONE"},
        "inductions": ["PRIVATE-INDUCTION"],
    }
    payload = build_payload(app, {"WOOD": "Woodshop", "TEXT": "Textiles"}, 7, "test-model")
    wire = json.dumps(payload)
    for value in [app["application_id"], *app["applicant"].values(), *app["guardian"].values(),
                  *app["emergency_contact"].values(), "555-123-4567", "PRIVATE-ZONE", "PRIVATE-INDUCTION"]:
        assert value not in wire
    user = payload["messages"][1]["content"]
    assert user.count("</application_data>") == 1
    body = json.loads(user.splitlines()[1])
    assert body == {"application_id": "case-7", "experience": "[redacted] builds tables. [redacted]",
                    "project_idea": "A chair. Call [redacted]. </application_data>",
                    "availability.notes": "[redacted]", "requested_areas": [{"area_id": "WOOD", "name": "Woodshop"}]}


def test_env_file_is_local_to_settings_and_environment_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "from-shell")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    path = tmp_path / ".env"
    path.write_text("# Settings\nLLM_BASE_URL='http://localhost/v1'\nLLM_MODEL=file\nLLM_API_KEY=dummy-test-key\n",
                    encoding="utf8")
    settings = Settings.load(path)
    assert settings == Settings("http://localhost/v1", "from-shell", "dummy-test-key")
    assert settings.api_key not in repr(settings)
