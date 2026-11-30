
import os
import sys
from pathlib import Path

import requests


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

OUTPUT_FILE = Path("output/Code_Quality_Report.pdf")

SONAR_HOST_URL = os.getenv("SONAR_HOST_URL", "").rstrip("/")
SONAR_TOKEN = os.getenv("SONAR_TOKEN", "")
SONAR_PROJECT_KEY = os.getenv("SONAR_PROJECT_KEY", "")

# Available actions:
# pdf
# pdf_issues_breakdown
# pdf_full_issues_breakdown

REPORT_ACTION = os.getenv("BITEGARDEN_REPORT_ACTION", "pdf")

ALLOWED_ACTIONS = {
    "pdf",
    "pdf_issues_breakdown",
    "pdf_full_issues_breakdown",
}

TIMEOUT = 180


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def validate_configuration():

    if not SONAR_HOST_URL:
        raise RuntimeError("SONAR_HOST_URL is missing.")

    if not SONAR_TOKEN:
        raise RuntimeError("SONAR_TOKEN is missing.")

    if not SONAR_PROJECT_KEY:
        raise RuntimeError("SONAR_PROJECT_KEY is missing.")

    if REPORT_ACTION not in ALLOWED_ACTIONS:
        raise RuntimeError(
            f"Invalid BITEGARDEN_REPORT_ACTION: {REPORT_ACTION}. "
            f"Allowed values: {', '.join(sorted(ALLOWED_ACTIONS))}"
        )


# --------------------------------------------------
# SONARQUBE SESSION
# --------------------------------------------------

def create_session():

    session = requests.Session()

    # SonarQube token authentication
    session.auth = (SONAR_TOKEN, "")

    session.headers.update({
        "Accept": "application/json, application/pdf",
        "User-Agent": "GitHub-Actions-Bitegarden-Report",
    })

    return session


# --------------------------------------------------
# DISCOVER BITeGARDEN API PARAMETERS
# --------------------------------------------------

def discover_report_parameters(session):

    metadata_url = (
        f"{SONAR_HOST_URL}/api/webservices/show"
    )

    params = {
        "controller": "api/bitegarden/report",
        "action": REPORT_ACTION,
    }

    print("Checking bitegarden report API metadata...")

    response = session.get(
        metadata_url,
        params=params,
        timeout=30,
    )

    response.raise_for_status()

    metadata = response.json()

    web_service = metadata.get("webService", {})

    actions = web_service.get("actions", [])

    action = next(
        (
            item for item in actions
            if item.get("key") == REPORT_ACTION
        ),
        None,
    )

    if not action:
        raise RuntimeError(
            f"bitegarden action '{REPORT_ACTION}' "
            "was not found in SonarQube API metadata."
        )

    available_params = {
        item.get("key")
        for item in action.get("params", [])
        if item.get("key")
    }

    print(
        "Available bitegarden parameters:",
        ", ".join(sorted(available_params)),
    )

    return available_params


# --------------------------------------------------
# BUILD REPORT PARAMETERS
# --------------------------------------------------

def build_report_parameters(available_params):

    # Support different parameter names exposed by
    # different bitegarden plugin releases.

    project_candidates = [
        "projectKey",
        "project",
        "key",
    ]

    project_parameter = next(
        (
            name for name in project_candidates
            if name in available_params
        ),
        None,
    )

    if not project_parameter:
        raise RuntimeError(
            "Could not identify the project parameter "
            "for the bitegarden report endpoint. "
            "Check the API metadata returned by "
            "/api/webservices/show."
        )

    params = {
        project_parameter: SONAR_PROJECT_KEY
    }

    # Include branch only when the plugin exposes it.
    branch = os.getenv("SONAR_BRANCH", "")

    if branch and "branch" in available_params:
        params["branch"] = branch

    # Include pull request only when supported.
    pull_request = os.getenv("SONAR_PULL_REQUEST", "")

    if pull_request and "pullRequest" in available_params:
        params["pullRequest"] = pull_request

    return params


# --------------------------------------------------
# DOWNLOAD BITeGARDEN PDF
# --------------------------------------------------

def download_report(session, report_params):

    report_url = (
        f"{SONAR_HOST_URL}/api/bitegarden/report/"
        f"{REPORT_ACTION}"
    )

    print("----------------------------------------")
    print("BITEGARDEN PDF REPORT GENERATION")
    print("----------------------------------------")

    print(f"SonarQube URL: {SONAR_HOST_URL}")
    print(f"Project key: {SONAR_PROJECT_KEY}")
    print(f"Report type: {REPORT_ACTION}")

    response = session.get(
        report_url,
        params=report_params,
        headers={"Accept": "application/pdf"},
        timeout=TIMEOUT,
    )

    if not response.ok:
        raise RuntimeError(
            f"bitegarden report request failed. "
            f"HTTP status: {response.status_code}. "
            f"Response: {response.text[:1000]}"
        )

    # Validate that the server actually returned a PDF.
    if not response.content.startswith(b"%PDF-"):
        content_type = response.headers.get(
            "Content-Type",
            "Unknown",
        )

        raise RuntimeError(
            "The bitegarden endpoint did not return a valid PDF. "
            f"Content-Type: {content_type}. "
            f"Response: {response.text[:1000]}"
        )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_file = OUTPUT_FILE.with_suffix(".tmp")

    try:
        temporary_file.write_bytes(response.content)
        temporary_file.replace(OUTPUT_FILE)

    finally:
        if temporary_file.exists():
            temporary_file.unlink()

    print("----------------------------------------")
    print("PDF REPORT GENERATED SUCCESSFULLY")
    print("----------------------------------------")

    print(f"Output: {OUTPUT_FILE}")
    print(f"File size: {OUTPUT_FILE.stat().st_size} bytes")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    try:
        validate_configuration()

        session = create_session()

        available_params = discover_report_parameters(
            session
        )

        report_params = build_report_parameters(
            available_params
        )

        download_report(
            session,
            report_params,
        )

    except requests.exceptions.RequestException as exc:
        print(f"SonarQube connection error: {exc}")
        sys.exit(1)

    except Exception as exc:
        print(f"PDF generation failed: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
