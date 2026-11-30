
import json
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path


# 1. PDF report path
report = Path("output/Code_Quality_Report.pdf")


# 2. Validate required GitHub secrets
required = [
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "EMAIL_FROM",
    "MANAGER_EMAIL"
]

missing = [key for key in required if not os.getenv(key)]

if missing:
    raise SystemExit(
        "Missing GitHub secrets: " + ", ".join(missing)
    )

if not report.exists():
    raise SystemExit("PDF report does not exist: " + str(report))


# 3. Get GitHub workflow information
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


# 4. Prepare email recipients
recipients = sorted(
    set([
        developer_email,
        os.environ["MANAGER_EMAIL"]
    ])
)

repo = os.getenv("GITHUB_REPOSITORY", "repository")
branch = os.getenv("GITHUB_REF_NAME", "branch")

run_url = (
    f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/"
    f"{repo}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"
)


# 5. Create email message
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


# 6. Attach PDF report
msg.add_attachment(
    report.read_bytes(),
    maintype="application",
    subtype="pdf",
    filename="Code_Quality_Report.pdf"
)


# 7. SMTP configuration
smtp_host = os.environ["SMTP_HOST"]
smtp_port = int(os.environ["SMTP_PORT"])
smtp_username = os.environ["SMTP_USERNAME"]
smtp_password = os.environ["SMTP_PASSWORD"]

context = ssl.create_default_context()


# 8. Send email using STARTTLS
try:
    print(f"Connecting to SMTP server: {smtp_host}:{smtp_port}")

    with smtplib.SMTP(
        smtp_host,
        smtp_port,
        timeout=30
    ) as server:

        server.set_debuglevel(1)

        server.ehlo()

        print("Starting secure TLS connection...")

        server.starttls(context=context)

        server.ehlo()

        print("TLS connection established.")
        print("Authenticating SMTP account...")

        server.login(
            smtp_username,
            smtp_password
        )

        print("SMTP authentication successful.")

        server.send_message(msg)

        print("Email sent successfully.")

except smtplib.SMTPAuthenticationError as exc:
    print(f"SMTP authentication failed: {exc}")
    raise

except smtplib.SMTPServerDisconnected as exc:
    print(f"SMTP server disconnected: {exc}")
    print("Check SMTP host, port, TLS configuration and network.")
    raise

except (smtplib.SMTPException, OSError) as exc:
    print(f"SMTP sending error: {type(exc).__name__}: {exc}")
    raise


# 9. Final status
print("Report emailed to: " + ", ".join(recipients))
