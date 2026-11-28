import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

report = Path("output/Code_Quality_Report.pdf")
required = ["SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "EMAIL_FROM", "MANAGER_EMAIL"]
missing = [key for key in required if not os.getenv(key)]
if missing:
    raise SystemExit("Missing GitHub secrets: " + ", ".join(missing))
if not report.exists():
    raise SystemExit("PDF report does not exist")

actor = os.getenv("GITHUB_ACTOR", "")
try:
    email_map = json.loads(os.getenv("DEV_EMAIL_MAP", "{}"))
except json.JSONDecodeError as exc:
    raise SystemExit(f"DEV_EMAIL_MAP must be valid JSON: {exc}")

developer_email = email_map.get(actor)
if not developer_email:
    raise SystemExit(
        f"No developer email configured for GitHub actor '{actor}'. "
        "Add this username to the DEV_EMAIL_MAP secret."
    )

recipients = sorted(set([developer_email, os.environ["MANAGER_EMAIL"]]))
repo = os.getenv("GITHUB_REPOSITORY", "repository")
branch = os.getenv("GITHUB_REF_NAME", "branch")
run_url = (
    f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/"
    f"{repo}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"
)

msg = EmailMessage()
msg["Subject"] = f"Code Quality Report | {repo} | {branch}"
msg["From"] = os.environ["EMAIL_FROM"]
msg["To"] = ", ".join(recipients)
msg.set_content(
    f"""Hello,

The automated code-quality workflow has completed.

Repository: {repo}
Branch: {branch}
Triggered by: {actor}
Workflow run: {run_url}

The Code Quality PDF report is attached.

Regards,
GitHub Actions - Code Quality Automation
"""
)
msg.add_attachment(report.read_bytes(), maintype="application", subtype="pdf",
                   filename="Code_Quality_Report.pdf")

with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"]), timeout=30) as server:
    server.starttls()
    server.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
    server.send_message(msg)

print("Report emailed to: " + ", ".join(recipients))
