# GitHub Actions + SonarQube + PDF Email Reporting

Automates Java/Maven build, JUnit tests, JaCoCo coverage, SonarQube analysis,
Quality Gate evaluation, PDF report generation, and email delivery.

## 1. Architecture

Developer push (`feat/**`, `feature/**`, `rc/**`) or pull request to `main`
-> GitHub Actions -> Maven build/tests -> JaCoCo -> SonarQube analysis and
Quality Gate -> PDF report -> email to developer + manager -> PDF artifact.

A failed build/test/Quality Gate still proceeds to report generation and email
where possible. The final workflow job is then marked failed.

## 2. Prerequisites

- GitHub repository with Actions enabled.
- Java 17 Maven project (adapt the Maven configuration for your application).
- SonarQube Server reachable by GitHub-hosted runners, or a compatible SonarQube
  Cloud setup with its correct URL and project key.
- SonarQube project and analysis token.
- SMTP account that is allowed to send mail from the workflow.
- A valid email address for each GitHub username and the manager.

For a private/on-premises SonarQube server, GitHub-hosted runners must be able
to reach it. If it is only on a private network, use a self-hosted runner with
network access; do not expose SonarQube publicly just for this workflow.

## 3. SonarQube setup

1. Sign in to SonarQube.
2. Create a project, for example `my-java-app`.
3. Generate a project analysis token.
4. Keep the token private. Do not commit it to Git.
5. Confirm the runner can reach the SonarQube URL.

Set these GitHub repository variables:

| Variable | Example |
|---|---|
| `SONAR_HOST_URL` | `https://sonarqube.example.com` |
| `SONAR_PROJECT_KEY` | `my-java-app` |

For SonarQube Cloud, use the Cloud URL and organization/project configuration
required by your SonarQube Cloud account; the workflow may need the
`sonar.organization` property.

## 4. GitHub secrets

Open repository -> Settings -> Secrets and variables -> Actions -> New
repository secret.

Create:

| Secret | Meaning |
|---|---|
| `SONAR_TOKEN` | SonarQube analysis token |
| `SMTP_HOST` | SMTP server hostname |
| `SMTP_PORT` | Usually `587` for STARTTLS |
| `SMTP_USERNAME` | SMTP login username |
| `SMTP_PASSWORD` | SMTP password or provider app password |
| `EMAIL_FROM` | Sender email address |
| `MANAGER_EMAIL` | Manager recipient |
| `DEV_EMAIL_MAP` | JSON mapping GitHub usernames to developer emails |

Example `DEV_EMAIL_MAP` value (replace with real addresses):

```json
{
  "developer1": "developer1@example.com",
  "developer2": "developer2@example.com",
  "sumitghoshal": "sumit@example.com"
}
```

The workflow uses `github.actor` to find the developer email. Every person
who can trigger the workflow must have an entry. The manager is included on
every email. Never put SMTP credentials or tokens in source files.

For Gmail SMTP, use an account configured for SMTP and an app password where
Google account policy permits it. For Microsoft 365 or another provider, use
the SMTP host, port, and authentication method approved by your organization.
Some organizations disable basic SMTP authentication; use an approved mail
relay or authenticated provider integration in that case.

## 5. Add files to your repository

Copy the files in this project into the root of your Java/Maven repository:

- `.github/workflows/code-quality.yml`
- `pom.xml` (merge plugin/dependency configuration into an existing POM; do not
  overwrite a working application POM blindly)
- `sonar-project.properties`
- `scripts/generate_report.py`
- `scripts/email_report.py`

The `src/` files are a small demo application and tests. If you already have an
application, keep your source code and adapt the sample tests as needed.

## 6. Push and test

```bash
git checkout -b feat/sonarqube-report
git add .
git commit -m "Add automated SonarQube PDF reporting"
git push -u origin feat/sonarqube-report
```

Open GitHub -> Actions -> Automated Code Quality Report.

Expected output:
1. Maven compilation and tests.
2. JaCoCo XML coverage report.
3. SonarQube analysis and Quality Gate wait.
4. PDF generated at `output/Code_Quality_Report.pdf`.
5. PDF uploaded as a workflow artifact.
6. Email with PDF attachment sent to developer and manager.

To test the release-candidate trigger:

```bash
git checkout -b rc/v1.0
git push -u origin rc/v1.0
```

You can also run it manually using Actions -> workflow -> Run workflow.

## 7. PDF contents

- Repository, branch, commit, triggering GitHub username and run ID.
- Build/test/analysis command status.
- SonarQube Quality Gate status.
- Bugs, vulnerabilities, code smells, coverage and duplication metrics.
- Up to 20 open issues with type, severity, component and message.
- SonarQube dashboard reference.

The PDF is a point-in-time summary, not a replacement for the SonarQube
dashboard or a security audit.

## 8. Important implementation notes

- The Quality Gate check uses `-Dsonar.qualitygate.wait=true`. The Maven step
  captures its exit code so the PDF and email steps can still run after a
  failed gate or build.
- SonarQube API access requires a valid token and appropriate project access.
- If analysis never reaches SonarQube, metrics may show as unavailable; the
  report includes API notes where possible.
- The email step requires an email mapping for the triggering GitHub username.
- Pull-request workflows may have restricted secrets for forked repositories.
  Do not send secrets to untrusted fork workflows. Consider running secret-
  dependent analysis only for trusted branches or internal pull requests.
- GitHub Actions `pull_request` uses the PR merge ref; the push event is the
  requested feature/release branch execution.
- Pin third-party Actions to reviewed commit SHAs for stricter supply-chain
  security in production.

## 9. Troubleshooting

### SonarQube connection failure
Check `SONAR_HOST_URL`, DNS/network reachability from the runner, TLS
certificate trust, firewall rules, and token validity.

### Project not found / unauthorized
Check `SONAR_PROJECT_KEY`, token permissions, and project access.

### Quality Gate failed
Open the SonarQube project -> Quality Gate. Review the failed conditions.
The workflow is expected to fail at its final step after the PDF/email attempt.

### PDF says metrics unavailable
Confirm the analysis completed, then verify the token can call the project
Measures, Issues, and Quality Gate APIs. Confirm the project key.

### Email not sent
Check SMTP host/port, credentials, sender authorization, provider SMTP policy,
and `DEV_EMAIL_MAP`. Confirm the GitHub actor has an exact username mapping.

### No report artifact
Open the PDF generation step logs. Check Python dependency installation and
the SonarQube API errors.

## 10. Before production rollout

- Test first in a non-production repository.
- Confirm manager/developer recipients and report data classification.
- Restrict who can edit workflows and repository Actions secrets.
- Protect `main` with required pull-request reviews and required status checks.
- Decide whether a failed Quality Gate should block merges (recommended).
- Review Action versions and pin them to immutable SHAs.
