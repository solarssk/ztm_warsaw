# Security Policy  
*Warsaw Public Transport (`ztm_warsaw`) — custom integration for Home Assistant*

---

## 1. Supported Versions

I actively maintain **only the latest release**.  
Older versions receive *no* patches, even for severe issues.

| Version                                  | Status             | Notes                                                                    |
|------------------------------------------|--------------------|--------------------------------------------------------------------------|
| The latest release (the one HACS offers) | ✅ **Supported**   | See the [Releases](https://github.com/solarssk/ztm_warsaw/releases) page |
| Anything older                           | ❌ **End-of-Life** | Please upgrade                                                           |

If you discover a vulnerability while running an EOL version, upgrade first and confirm it also exists in the latest release before filing a report.

---

## 2. How to Report a Vulnerability

I welcome **co-ordinated disclosure** (a private report followed by a public fix).

| Preferred method       | Where / How                                                                                                   |
|------------------------|----------------------------------------------------------------------------------------------------------------|
| **GitHub Security Advisories** | 1. Go to this repo’s **“Security”** tab. <br>2. Click **“Report a vulnerability”**. <br>3. Fill in the private form. |

> **Why private first?**  
> Public issues trigger bots, forks and mirrors—giving attackers time to weaponise the bug before users can patch.

### 2.1 Information Checklist (what helps me help you)

* **Environment** — Home Assistant version + `ztm_warsaw` version (`manifest.json` shows the number)  
* **Steps to reproduce** — as concise as possible  
* **Impact** — what an attacker could gain (e.g. *“execute arbitrary code”* / *“denial of service”*)  
* **PoC / logs / screenshots** — if available  
* **Patch idea** — optional but appreciated  

> **Tip for newcomers**  
> Unsure whether something is a security problem or just a bug? **Report it anyway**—I’ll triage. You will never be penalised for a false positive.

---

## 3. What Happens Next

| Phase                | Typical timeline                  |
|----------------------|-----------------------------------|
| **Acknowledgement**  | I reply within **72 hours**       |
| **Initial analysis** | Verify and plan a fix   |
| **Status updates**   | At least **every 7 days**         |
| **Fix released**     | ≤ **30 days** for critical issues |
| **Public disclosure**| After a patch is available (or earlier by mutual agreement) |

If I cannot meet the timeline (e.g. complex root cause), I’ll explain why and propose a new date.

---

## 4. Disclosure & Credit

* A security-only release is published and the advisory noted in the **Changelog**.  
* Reporters are **credited** by GitHub username (or “Anonymous”) unless you opt out.  
* No exploit details are revealed until a fixed version is published as a GitHub Release, which is what HACS offers to users.

---

## 5. API Keys and Other Secrets

Version 2.0 uses public transport data without a personal city API key. Migration clears saved city credentials from converted line entries. Older backups and skipped legacy entries may still contain credentials. This includes disabled single-stop entries and those that could not be grouped by line. Revoke any compromised key at the provider.

* **Keep reports private when necessary.** Remove secrets, personal URLs, home coordinates and identifying details from screenshots, logs and diagnostics before sharing.
* **Keep credentials out of the repository.** Use synthetic values in tests and fixtures. Never print real keys in exceptions or workflow logs.
* If you find a credential in the repository’s history, report it privately as described in Section 2 and do not use it.

---

## 6. Security Controls / CI

Automated checks that actually run in this repository. The table is kept honest rather than complete: a control is added the day it runs and removed the day it stops.

| Control | Scope | When | Where |
|---|---|---|---|
| GitHub secret scanning and push protection | Known secret formats in pushed commits | Every push | Repository setting (enabled) |
| gitleaks | Secret scan of the commits of the change | Every pull request and push to `main` | `.github/workflows/ci.yml`, job *Secret scan (gitleaks)* |
| CodeQL | Static analysis of the Python code and the workflow files | Every pull request and weekly | GitHub default setup (the repository's security settings, CodeQL analysis), no workflow file |
| pip-audit | Known vulnerabilities in the four pinned test and lint tools (not in Home Assistant's own dependencies; the integration itself has no third-party runtime requirements) | Every pull request and push to `main` | `.github/workflows/ci.yml`, job *Dependency audit (pip-audit)* |
| actionlint and zizmor | Correctness and safety of the workflow files: template injection, unpinned actions, excessive permissions | Every pull request and push to `main` | `.github/workflows/ci.yml`, job *Lint workflows (actionlint, zizmor)* |
| Dependabot | Updates of GitHub Actions (weekly) and Python tooling (monthly), with a 7-day cooldown; security updates | Scheduled | `.github/dependabot.yml` and a repository setting |
| Branch protection | A pull request and the required status checks (listed in [CONTRIBUTING.md](CONTRIBUTING.md#opening-a-pull-request)) before a change is merged to `main`; not enforced for the repository administrator | Every merge | Repository setting |
| OpenSSF Scorecard | Independent score of the repository's security practices, report only | Push to `main`, weekly | `.github/workflows/scorecard.yml` |
| Sigstore signature of releases | Each Release has `ztm_warsaw.zip` and its keyless signature bundle `ztm_warsaw.zip.sigstore.json`, made by the release workflow. Verify with `cosign verify-blob --bundle ztm_warsaw.zip.sigstore.json --certificate-identity-regexp 'https://github.com/solarssk/ztm_warsaw/.github/workflows/release.yml@.*' --certificate-oidc-issuer https://token.actions.githubusercontent.com ztm_warsaw.zip` | Every tag | `.github/workflows/release.yml` |
| SonarCloud | Code quality and security hotspots, report only | Every pull request that can read secrets (not forks or Dependabot) and every push to `main` | `.github/workflows/ci.yml`, job *Coverage signals (Codecov, SonarCloud)* |

---

## 7. Hall of Fame ❤️

I thank all researchers and users who privately disclosed vulnerabilities and helped make this project safer.

---

## 8. Transport data and privacy

[Transitous](https://transitous.org/sources/) supplies stop search, scheduled departures and live estimates. Queries can contain the search text, public stop coordinates and stop or station identifiers. Use public stop or station names when searching.

Optional vehicle tracking requests the shared Warsaw vehicle position feed from [mkuran.pl](https://mkuran.pl/gtfs/). During a failure the integration requests the Warsaw vehicle positions and trip updates from [Zbiorkom](https://zbiorkom.live/). If both feeds fail, the integration checks the [Warsaw open data portal](https://dane.um.warszawa.pl/) for a maintenance notice at most once every ten minutes. The portal and GPS providers can see the request IP and project version. The check uses no city API key and follows no redirects. Only a fixed status and check time are exposed in diagnostics. The requests exclude home coordinates, configured stops and selected lines. Matching takes place inside Home Assistant. Home Assistant can record entity history according to your Recorder settings.

Report vulnerabilities in a data provider’s service directly to that provider. Report problems in how the integration handles data privately as described in Section 2.

---

*Last updated 2026-12-24* | Maintainer **@solarssk**
