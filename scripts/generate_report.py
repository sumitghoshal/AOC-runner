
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

BITEGARDEN_RESOURCE = os.getenv(
    "BITEGARDEN_RESOURCE", SONAR_PROJECT_KEY
)

BITEGARDEN_MODE = os.getenv("BITEGARDEN_MODE", "")
BITEGARDEN_TASK_ID = os.getenv("BITEGARDEN_TASK_ID", "")

SONAR_BRANCH = os.getenv("SONAR_BRANCH", "")
SONAR_PULL_REQUEST = os.getenv("SONAR_PULL_REQUEST", "")

TIMEOUT = 180

PROJECT_REPORT_SERVICE = "api/bitegarden/report"

ALLOWED_ACTIONS = {
    "pdf",
    "pdf_issues_breakdown",
    "pdf_full_issues_breakdown",
}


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
            f"Invalid Bitegarden report action: {REPORT_ACTION}"
        )


# ==================================================
# SONARQUBE SESSION
# ==================================================

def create_session():

    session = requests.Session()

    # Use the same Bearer authentication that succeeded
    # in the PowerShell API test.
    session.headers.update({
        "Authorization": f"Bearer {SONAR_TOKEN}",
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

    # Verify the token before report generation.
    auth_response = session.get(
        f"{SONAR_HOST_URL}/api/authentication/validate",
        timeout=30,
    )

    auth_response.raise_for_status()

    if not auth_response.json().get("valid"):
        raise RuntimeError("SonarQube token authentication failed.")

    print("SonarQube authentication: VALID")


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

    matching = []

    for service in services:

        service_path = str(
            service.get("path", "")
        ).strip("/")

        if service_path != PROJECT_REPORT_SERVICE:
            continue

        for action in service.get("actions", []):

            if action.get("key") == REPORT_ACTION:

                matching.append({
                    "service": service_path,
                    "action": action,
                })

    if len(matching) != 1:

        raise RuntimeError(
            "Expected exactly one Bitegarden project-report endpoint. "
            f"Found: {len(matching)}"
        )

    selected = matching[0]

    action = selected["action"]

    print("\nSelected Bitegarden endpoint:")
    print("Service:", selected["service"])
    print("Action:", action.get("key"))

    print(
        "HTTP method:",
        "POST" if action.get("post", False) else "GET"
    )

    print("\nAvailable parameters:")

    for param in action.get("params", []):

        print({
            "key": param.get("key"),
            "required": param.get("required"),
            "description": param.get("description"),
            "possibleValues": param.get("possibleValues"),
        })

    return selected


# ==================================================
# BUILD REPORT PARAMETERS
# ==================================================

def build_report_parameters(action):

    available = {
        param.get("key"): param
        for param in action.get("params", [])
        if param.get("key")
    }

    supplied_values = {
        "resource": BITEGARDEN_RESOURCE,
        "mode": BITEGARDEN_MODE,
        "taskId": BITEGARDEN_TASK_ID,
        "branch": SONAR_BRANCH,
        "pullRequest": SONAR_PULL_REQUEST,
    }

    if "resource" not in available:

        raise RuntimeError(
            "The Bitegarden project-report endpoint "
            "does not expose the resource parameter."
        )

    params = {}

    for key, value in supplied_values.items():

        if key in available and value:
            params[key] = value

    missing_required = []

    for key, definition in available.items():

        if definition.get("required") is True:
            if not params.get(key):
                missing_required.append(key)

    if missing_required:

        raise RuntimeError(
            "Missing required Bitegarden parameters: "
            + ", ".join(missing_required)
        )

    return params


# ==================================================
# GENERATE AND DOWNLOAD PDF
# ==================================================

def download_report(session, service):

    action = service["action"]

    params = build_report_parameters(action)

    service_path = service["service"].strip("/")

    report_url = (
        f"{SONAR_HOST_URL}/{service_path}/{REPORT_ACTION}"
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
    print("Parameters:", params)

    headers = {
        "Accept": "application/pdf"
    }

    if method == "POST":

        response = session.post(
            report_url,
            data=params,
            headers=headers,
            timeout=TIMEOUT,
        )

    else:

        response = session.get(
            report_url,
            params=params,
            headers=headers,
            timeout=TIMEOUT,
        )

    if not response.ok:

        try:
            error_details = response.json()
        except ValueError:
            error_details = response.text[:1000]

        raise RuntimeError(
            f"Bitegarden API failed: HTTP "
            f"{response.status_code}. "
            f"Response: {error_details}"
        )

    if not response.content.startswith(b"%PDF-"):

        raise RuntimeError(
            "Bitegarden did not return a valid PDF. "
            f"Content-Type: "
            f"{response.headers.get('Content-Type')}. "
            f"Response: {response.text[:500]}"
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

        print("\nPIPELINE PDF GENERATION: SUCCESS")

    except requests.exceptions.HTTPError as exc:

        status = (
            exc.response.status_code
            if exc.response is not None
            else "Unknown"
        )

        print(f"HTTP ERROR: {status}: {exc}")

        if exc.response is not None:
            print("Server response:", exc.response.text[:1000])

        sys.exit(1)

    except requests.exceptions.RequestException as exc:

        print("SONARQUBE CONNECTION ERROR:", exc)

        sys.exit(1)

    except Exception as exc:

        print("PDF GENERATION FAILED:", exc)

        sys.exit(1)

    finally:

        print("\nBitegarden report generation finished.")


if __name__ == "__main__":
    main()
