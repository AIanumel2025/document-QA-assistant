"""Explicitly opt-in Phase 4 checks. Skips are NOT a pass and must be reported separately."""
import json
import os
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen
import pytest

@pytest.mark.live_api
def test_running_authenticated_api_with_real_pipeline():
    if os.getenv("RUN_LIVE_API_TEST") != "1": pytest.skip("set RUN_LIVE_API_TEST=1; skip is not a PASS")
    base=os.environ.get("LIVE_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    token=os.environ.get("API_BEARER_TOKEN")
    if not token: pytest.fail("API_BEARER_TOKEN is required for live API integration")
    body=json.dumps({"question":os.environ.get("LIVE_API_QUESTION", "What outcome was reported?")}).encode()
    request=Request(base+"/api/questions", data=body, method="POST", headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urlopen(request, timeout=90) as response: result=json.load(response)
    assert result["status"] == "answered", result
    assert result.get("claims") and all(c.get("citations") for c in result["claims"]), result
    assert all(citation["page_number"] >= 1 for claim in result["claims"] for citation in claim["citations"])

@pytest.mark.live_drive
def test_genuinely_configured_approved_drive_folder():
    if os.getenv("RUN_LIVE_DRIVE_TEST") != "1": pytest.skip("set RUN_LIVE_DRIVE_TEST=1; skip is not a PASS")
    from src.drive import DriveIngestor, GoogleDriveAdapter
    folder=os.environ.get("GOOGLE_DRIVE_FOLDER_ID"); credentials=os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if not folder or not credentials: pytest.fail("Drive folder and service-account file are required")
    with tempfile.TemporaryDirectory() as directory:
        report=DriveIngestor(GoogleDriveAdapter(Path(credentials)), folder, Path(directory), int(os.getenv("DRIVE_MAX_FILE_BYTES", str(25*1024*1024)))).sync()
        assert report.listed > 0, report
        assert report.downloaded + report.unchanged > 0, report
        assert not report.failures, report
