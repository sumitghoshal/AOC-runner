
import os
import sys
from pathlib import Path

import requests


# ==================================================
# CONFIGURATION
# ==================================================

OUTPUT_FILE = Path("output/Code_Quality_Report.pdf")

SONAR_HOST_URL = os.getenv("SONAR_HOST_URL", "").rstrip("/")
SONAR_TOKEN = os.getenv("SONAR_TOKEN", "")
SONAR_PROJECT_KEY = os.getenv("SONAR_PROJECT_KEY", "")

REPORT_ACTION = os.getenv("BITEGARDEN_REPORT_ACTION", "pdf")

ALLOWED_ACTIONS = {
    "pdf",
    "pdf_issues_breakdown",
    "pdf_full_issues_breakdown",
}

TIMEOUT = 180


# ==================================================
# VALIDATION
# ==================================================

def validate_configuration():

    missing = []

    if not SONAR_HOST_URL:
        missing.append("SONAR_HOST_URL")

    if not SONAR_TOKEN:
        missing.append("SONAR_TOKEN")

    if not SONAR_PROJECT_KEY:
        missing.append("SONAR_PROJECT_KEY")

    if missing:
        raise RuntimeError(
            "Missing configuration: " + ", ".join(missing)
        )

    if REPORT_ACTION not in ALLOWED_ACTIONS:
        raise RuntimeError(
            f"Invalid report action: {REPORT_ACTION}"
        )


# ==================================================
# SONARQUBE SESSION
# ==================================================

def create_session():

    session = requests.Session()

    session.auth = (SONAR_TOKEN, "")

    session.headers.update({
        "Accept": "application/json",
        "User-Agent": "GitHub-Actions-Bitegarden-Report",
    })

    return session


# ==================================================
# CHECK SONARQUBE
# ==================================================

def check_sonarqube(session):

    print("\nChecking SonarQube connection...")

    response = session.get(
        f"{SONAR_HOST_URL}/api/system/status",
        timeout=30,
    )

    response.raise_for_status()

    status = response.json()

    print("SonarQube status:", status.get("status"))

    if status.get("status") != "UP":
        raise RuntimeError("SonarQube is not UP.")

    version_response = session.get(
        f"{SONAR_HOST_URL}/api/server/version",
        timeout=30,
    )

    version_response.raise_for_status()

    print(
        "SonarQube version:",
        version_response.text.strip()
    )


# ==================================================
# DISCOVER BITEGARDEN API
# ==================================================

def discover_report_action(session):

    print("\nDiscovering Bitegarden reporting API...")

    response = session.get(
        f"{SONAR_HOST_URL}/api/webservices/list",
        timeout=30,
    )

    response.raise_for_status()

    services = response.json().get("webServices", [])

    candidates = []

    for service in services:

        service_path = str(service.get("path", ""))

        if "bitegarden" not in service_path.lower():
            continue

        for action in service.get("actions", []):

            if action.get("key") != REPORT_ACTION:
                continue

            candidates.append({
                "service": service_path,
                "action": action,
            })

    if not candidates:

        raise RuntimeError(
            f"Bitegarden action '{REPORT_ACTION}' was not found. "
            "Check plugin installation and compatibility."
        )

    print("\nMatching API endpoints:")

    for index, candidate in enumerate(candidates, start=1):

        action = candidate["action"]

        print(f"\nCandidate {index}")
        print("Service:", candidate["service"])
        print("Action:", action.get("key"))
        print("HTTP method:", action.get("post", False) and "POST" or "GET")
        print(
            "Parameters:",
            [
                p.get("key")
                for p in action.get("params", [])
            ]
        )

    # Select only when there is exactly one candidate.
    if len(candidates) != 1:

        raise RuntimeError(
            "Multiple Bitegarden endpoints expose the same action. "
            "Endpoint selection requires the actual plugin API "
            "documentation or endpoint configuration. "
            "No endpoint was selected automatically."
        )

    result = candidates[0]

    print("\nSelected service:", result["service"])
    print("Selected action:", REPORT_ACTION)

    return result


# ==================================================
# BUILD PARAMETERS
# ==================================================

def build_report_parameters(action):

    available_params = {
        param.get("key")
        for param in action.get("params", [])
        if param.get("key")
    }

    project_parameter = next(
        (
            name for name in (
                "projectKey",
                "project",
                "key",
            )
            if name in available_params
        ),
        None,
    )

    if not project_parameter:

        raise RuntimeError(
            "No recognized project parameter found. "
            f"Available parameters: {sorted(available_params)}"
        )

    params = {
        project_parameter: SONAR_PROJECT_KEY
    }

    branch = os.getenv("SONAR_BRANCH", "")

    if branch and "branch" in available_params:
        params["branch"] = branch

    pull_request = os.getenv("SONAR_PULL_REQUEST", "")

    if pull_request and "pullRequest" in available_params:
        params["pullRequest"] = pull_request

    return params


# ==================================================
# GENERATE PDF
# ==================================================

def download_report(session, service):

    action = service["action"]

    params = build_report_parameters(action)

    service_path = service["service"]

    report_url = (
        f"{SONAR_HOST_URL}/api/"
        f"{service_path}/{REPORT_ACTION}"
    )

    method = (
        "POST" if action.get("post", False) else "GET"
    )

    print("\n========================================")
    print("BITEGARDEN PDF REPORT")
    print("========================================")

    print("Project:", SONAR_PROJECT_KEY)
    print("Action:", REPORT_ACTION)
    print("Method:", method)
    print("Endpoint:", report_url)

    if method == "POST":

        response = session.post(
            report_url,
            data=params,
            headers={"Accept": "application/pdf"},
            timeout=TIMEOUT,
        )

    else:

        response = session.get(
            report_url,
            params=params,
            headers={"Accept": "application/pdf"},
            timeout=TIMEOUT,
        )

    if not response.ok:

        raise RuntimeError(
            f"Report request failed: HTTP {response.status_code}. "
            f"Response: {response.text[:1000]}"
        )

    if not response.content.startswith(b"%PDF-"):

        raise RuntimeError(
            "Server did not return a valid PDF. "
            f"Content-Type: {response.headers.get('Content-Type')}"
        )

    if len(response.content) < 1000:

        raise RuntimeError(
            "Generated PDF is unexpectedly small."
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

    print("\n========================================")
    print("PDF GENERATED SUCCESSFULLY")
    print("========================================")

    print("File:", OUTPUT_FILE)
    print("Size:", OUTPUT_FILE.stat().st_size, "bytes")


# ==================================================
# MAIN
# ==================================================

def main():

    try:

        validate_configuration()

        session = create_session()

        check_sonarqube(session)

        service = discover_report_action(session)

        download_report(session, service)

    except requests.exceptions.HTTPError as exc:

        status = (
            exc.response.status_code
            if exc.response is not None
            else "Unknown"
        )

        print(f"HTTP ERROR: {status}: {exc}")
        sys.exit(1)

    except requests.exceptions.RequestException as exc:

        print("SONARQUBE CONNECTION ERROR:", exc)
        sys.exit(1)

    except Exception as exc:

        print("PDF GENERATION FAILED:", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
