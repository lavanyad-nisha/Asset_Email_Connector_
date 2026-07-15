# assets-email-connector

[![PyPI version](https://img.shields.io/pypi/v/assets-email-connector.svg)](https://pypi.org/project/assets-email-connector/)
[![Python Versions](https://img.shields.io/pypi/pyversions/assets-email-connector.svg)](https://pypi.org/project/assets-email-connector/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

**Python library for securely connecting to IMAP mailboxes and extracting email content.**  
Supports both classic password authentication and modern Azure OAuth2 (XOAUTH2 via MSAL) — purpose-built for automated asset-processing pipelines.

---

## Table of Contents

1. [Why This Library](#why-this-library)
2. [Features](#features)
3. [Architecture Overview](#architecture-overview)
4. [Prerequisites](#prerequisites)
5. [Installation](#installation)
6. [Authentication Flow](#authentication-flow)
7. [Usage Guide](#usage-guide)
   - [Password Authentication](#1-password-authentication)
   - [OAuth2 via Azure AD](#2-oauth2-via-azure-active-directory)
   - [Custom Mailbox & Search Criteria](#3-custom-mailbox--search-criteria)
   - [Safe Disconnect Pattern](#4-safe-disconnect-pattern)
8. [Response Structure](#response-structure)
9. [Error Handling](#error-handling)
10. [Best Practices](#best-practices)
11. [Project Structure](#project-structure)
12. [Dependencies](#dependencies)
13. [Supported Python Versions](#supported-python-versions)
14. [Limitations](#limitations)
15. [Troubleshooting](#troubleshooting)
16. [FAQ](#faq)
17. [Contributing](#contributing)
18. [License](#license)
19. [Author](#author)

---

## Why This Library

Working with IMAP directly requires developers to manage SSL connections, handle raw RFC 822 byte payloads, construct XOAUTH2 authentication strings, and integrate OAuth2 token acquisition — all before a single email can be read.

`assets-email-connector` wraps that complexity into a single, intuitive class (`EnterpriseEmailConnector`) with a consistent interface for:

- Secure IMAP-over-SSL connections
- Both username/password and Azure OAuth2 (Client Credentials) authentication
- Structured email extraction returning subject and plain-text body
- Graceful error logging throughout — no unhandled exceptions propagated to the caller

It is designed for automation scenarios where emails are treated as structured data assets that feed downstream processing pipelines.

---

## Features

| Feature | Details |
|---|---|
| 🔒 Secure IMAP over SSL | Connects via IMAP4_SSL; default port 993 |
| 🔑 Password Authentication | Standard IMAP LOGIN |
| 🏢 Azure OAuth2 / XOAUTH2 | Client Credentials flow via [MSAL](https://github.com/AzureAD/microsoft-authentication-library-for-python) |
| 📬 Mailbox Selection | Target any folder: INBOX, Sent, or custom |
| 🔍 IMAP Search Criteria | Any valid IMAP search string (`ALL`, `UNSEEN`, `FROM "..."`, `SUBJECT "..."`) |
| 📄 Structured Output | Dictionary with total count and per-email `subject` + `body` |
| 🛡️ Robust Parsing | UTF-8 decoding with `errors="ignore"` — no crashes on malformed messages |
| 📝 Built-in Logging | Uses Python's standard `logging` module throughout |

---

## Architecture Overview

```
Your Application
       │
       ▼
EnterpriseEmailConnector
       │
       ├─── connect()
       │         ├── [Password Auth]  IMAP SSL → LOGIN
       │         └── [OAuth2 Auth]    MSAL → XOAUTH2 bearer → IMAP AUTHENTICATE
       │
       ├─── fetch_emails(mailbox, search_criteria)
       │         ├── IMAP SELECT  (read-only)
       │         ├── IMAP SEARCH
       │         ├── IMAP FETCH   (RFC822)
       │         └── Parse → subject + plain-text body
       │
       └─── disconnect()
                 └── IMAP CLOSE + LOGOUT
```

**Key externally observable behaviors:**
- The mailbox is always opened **read-only** — the library never modifies, deletes, or flags messages.
- Only `text/plain` MIME parts are extracted; HTML and attachments are intentionally skipped.
- `connect()` returns a `bool`; errors are logged rather than raised as exceptions.
- `disconnect()` is safe to call regardless of whether `connect()` succeeded.

---

## Prerequisites

### Password Authentication

- An IMAP-enabled account on any standard IMAP server (port 993, SSL)
- The server hostname and your account credentials
- **Note:** Some providers require an application-specific password rather than the account password (for example, Gmail requires an [App Password](https://support.google.com/accounts/answer/185833) when two-factor authentication is enabled)

### OAuth2 Authentication (Azure Active Directory)

The following values are required and are typically provisioned by your organization's Azure administrator:

| Item | Description |
|---|---|
| `tenant_id` | Azure Active Directory Tenant (Directory) ID |
| `client_id` | Application (Client) ID of the registered app |
| `client_secret` | Client secret associated with the app registration |
| Exchange Online permission | `IMAP.AccessAsApp` (Application permission, admin consent required) |

Contact your Azure administrator if these values have not been provided to you.

---

## Installation

Install from [PyPI](https://pypi.org/project/assets-email-connector/):

```bash
pip install assets-email-connector
```

Verify the installation:

```python
from assets_email_connector import EnterpriseEmailConnector
print("Import successful")
```

---

## Authentication Flow

### Password Flow

```
connect() called
    └── Secure SSL connection established to IMAP server
            └── IMAP LOGIN with username and password
                    └── Returns True on success, False on failure
```

### OAuth2 / XOAUTH2 Flow

```
connect() called
    └── Azure AD token acquired via MSAL Client Credentials
            └── XOAUTH2 bearer string constructed
                    └── IMAP AUTHENTICATE with XOAUTH2
                            └── Returns True on success, False on failure
```

> **Note:** OAuth2 through this library uses the **Client Credentials** grant (app-only, no user login prompt). This is the correct flow for unattended server-to-server automation against **Microsoft 365 / Outlook** mailboxes.

---

## Usage Guide

### 1. Password Authentication

```python
import logging
from assets_email_connector import EnterpriseEmailConnector

# Enable logging to see connection and error details
logging.basicConfig(level=logging.INFO)

connector = EnterpriseEmailConnector(
    host="imap.yourmailserver.com",
    username="user@example.com",
    password="your-password",
    port=993  # Default; can be omitted
)

if connector.connect():
    result = connector.fetch_emails(mailbox="inbox", search_criteria="ALL")
    print(f"Total emails fetched: {result['total_emails']}")

    for email in result["emails"]:
        print(f"Subject : {email['subject']}")
        print(f"Body    : {email['body'][:200]}")  # First 200 characters
        print("---")

    connector.disconnect()
else:
    print("Connection failed. Check host, credentials, and logs.")
```

---

### 2. OAuth2 via Azure Active Directory

```python
import logging
from assets_email_connector import EnterpriseEmailConnector

logging.basicConfig(level=logging.INFO)

connector = EnterpriseEmailConnector(
    host="outlook.office365.com",
    username="user@yourdomain.com",
    tenant_id="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
    client_id="yyyyyyyy-yyyy-yyyy-yyyy-yyyyyyyyyyyy",
    client_secret="your-client-secret-value"
)

if connector.connect():
    result = connector.fetch_emails()
    print(f"Total emails: {result['total_emails']}")

    for email in result["emails"]:
        print(f"Subject: {email['subject']}")
        print(f"Body   : {email['body'][:200]}")

    connector.disconnect()
else:
    print("OAuth2 connection failed. Verify credentials and Azure permissions.")
```

---

### 3. Custom Mailbox & Search Criteria

IMAP search criteria follow [RFC 3501](https://tools.ietf.org/html/rfc3501#section-6.4.4). Common examples:

```python
# Fetch only unread emails from the inbox
result = connector.fetch_emails(mailbox="inbox", search_criteria="UNSEEN")

# Fetch emails from a specific sender
result = connector.fetch_emails(search_criteria='FROM "sender@example.com"')

# Fetch emails with a matching subject
result = connector.fetch_emails(search_criteria='SUBJECT "Invoice"')

# Fetch all emails from a non-inbox folder
result = connector.fetch_emails(mailbox="Sent", search_criteria="ALL")
```

---

### 4. Safe Disconnect Pattern

Always call `disconnect()` in a `finally` block to ensure the IMAP session is closed even if an exception occurs during processing:

```python
from assets_email_connector import EnterpriseEmailConnector

connector = EnterpriseEmailConnector(
    host="imap.yourmailserver.com",
    username="user@example.com",
    password="your-password"
)

try:
    if connector.connect():
        result = connector.fetch_emails()
        # ... process result ...
finally:
    connector.disconnect()  # Safe to call even if connect() returned False
```

---

## Response Structure

`fetch_emails()` always returns a dictionary with the following structure:

```python
{
    "total_emails": int,    # Count of successfully parsed emails
    "emails": [
        {
            "subject": str, # Email Subject header (empty string if absent)
            "body": str     # Plain-text body content (HTML parts are skipped)
        },
        # ... one entry per email
    ]
}
```

### Example Response

```python
{
    "total_emails": 2,
    "emails": [
        {
            "subject": "Q3 Asset Report",
            "body": "Please find the quarterly asset report attached.\n\nBest regards,\nFinance Team"
        },
        {
            "subject": "System Alert: Disk Usage High",
            "body": "WARNING: Disk usage on server-01 has exceeded 90%."
        }
    ]
}
```

> If `connect()` was not called, or no emails match the search criteria, `fetch_emails()` returns `{"total_emails": 0, "emails": []}`.

---

## Error Handling

The library uses Python's `logging` module (logger name: `assets_email_connector.client`) and follows a **non-exception** error model — failures are returned as `False` or empty results rather than raising exceptions to the caller.

### `connect()` return values

| Scenario | Returns | Logged |
|---|---|---|
| Connection and authentication successful | `True` | INFO |
| Wrong password / IMAP authentication failure | `False` | ERROR |
| OAuth2 token acquisition failure | `False` | ERROR |
| Missing credentials (neither password nor OAuth2 fields) | `False` | ERROR |
| Network error / unreachable host | `False` | ERROR |

### `fetch_emails()` return values

| Scenario | Returns |
|---|---|
| `connect()` not called first | `{"total_emails": 0, "emails": []}` |
| Mailbox not found or SELECT fails | `{"total_emails": 0, "emails": []}` |
| Search returns no results | `{"total_emails": 0, "emails": []}` |
| Individual email parse error | That email is skipped; others still returned |

### Enabling Log Output

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
```

---

## Best Practices

### Credential Security

Never hardcode credentials in source files. Read them from environment variables at runtime:

```python
import os
from assets_email_connector import EnterpriseEmailConnector

connector = EnterpriseEmailConnector(
    host=os.environ["IMAP_HOST"],
    username=os.environ["IMAP_USERNAME"],
    password=os.environ.get("IMAP_PASSWORD"),
    tenant_id=os.environ.get("AZURE_TENANT_ID"),
    client_id=os.environ.get("AZURE_CLIENT_ID"),
    client_secret=os.environ.get("AZURE_CLIENT_SECRET"),
)
```

For CI/CD pipelines, use your platform's secret management (GitHub Actions Secrets, Azure Key Vault, AWS Secrets Manager, etc.).

### Connection Management

- Always call `disconnect()` in a `finally` block (see [Safe Disconnect Pattern](#4-safe-disconnect-pattern)).
- Do not reuse a connector instance across sessions without calling `disconnect()` first.

### Logging

- Use `logging.INFO` during development to observe the full connection lifecycle.
- In production, use `logging.WARNING` or route logs to a structured logging backend.

---

## Project Structure

```
assets-email-connector/
├── assets_email_connector/
│   ├── __init__.py     # Public API — exports EnterpriseEmailConnector
│   └── client.py       # Core implementation
├── LICENSE             # Apache 2.0
├── README.md
├── pyproject.toml      # Build system configuration
└── setup.py            # Package metadata and dependencies
```

---

## Dependencies

### Runtime Dependency

| Package | Version | Purpose |
|---|---|---|
| [`msal`](https://github.com/AzureAD/microsoft-authentication-library-for-python) | `>= 1.20.0` | Microsoft Authentication Library — OAuth2 token acquisition for XOAUTH2 |

### Standard Library (no installation required)

| Module | Purpose |
|---|---|
| `imaplib` | IMAP4 SSL client |
| `email` | RFC 822 message parsing |
| `logging` | Error and info logging |
| `typing` | Type annotations |

---

## Supported Python Versions

| Python Version | Supported |
|---|---|
| 3.8 | ✅ |
| 3.9 | ✅ |
| 3.10 | ✅ |
| 3.11 | ✅ |
| < 3.8 | ❌ |

---

## Limitations

| Limitation | Detail |
|---|---|
| **Plain text only** | Only `text/plain` MIME parts are extracted. HTML-only emails return an empty `body`. |
| **No attachment access** | Attachments are intentionally skipped during parsing. |
| **Read-only access** | Mailboxes are always opened read-only. No message modification, deletion, or flagging. |
| **No send capability** | This library is IMAP read-only. SMTP / sending is out of scope. |
| **OAuth2 for Microsoft 365 only** | The XOAUTH2 flow targets `outlook.office365.com`. Gmail OAuth2 is not supported. |
| **No async support** | The library is synchronous. |
| **Single mailbox per call** | Each `fetch_emails()` call targets one mailbox folder. |

---

## Troubleshooting

### `connect()` returns `False`

Enable logging (`logging.basicConfig(level=logging.INFO)`) to see the specific error message in the output.

---

### IMAP authentication failure (password auth)

- Verify that IMAP access is enabled on the account in your mail provider's settings.
- Some providers require an application-specific password rather than the account password (for example, Gmail when two-factor authentication is enabled).

---

### OAuth2 token error

Check the logged `error_description`. Common causes:

| Error | Likely Cause |
|---|---|
| `invalid_client` | Incorrect `client_id` or `client_secret` |
| `unauthorized_client` | Admin consent not granted for `IMAP.AccessAsApp` |
| `tenant not found` | Incorrect `tenant_id` |

---

### Empty `body` field

The email likely has no `text/plain` MIME part (HTML-only message). This is a known limitation — see [Limitations](#limitations).

---

### `fetch_emails()` returns zero emails

1. Confirm `connect()` was called and returned `True` before calling `fetch_emails()`.
2. Verify the `mailbox` name matches an existing folder (names are case-sensitive on some servers).
3. Confirm the `search_criteria` matches at least one message (e.g., `"UNSEEN"` will return nothing if all messages are already read).

---

### Connection timeout or unreachable host

- Verify the `host` and `port` values for your provider (default: port 993).
- Confirm that outbound TCP port 993 is permitted by your firewall or network configuration.

---

## FAQ

**Q: Does this library modify or delete emails?**  
A: No. All mailbox access is read-only. The library never modifies, deletes, or flags any messages.

**Q: Can I fetch emails from a folder other than the inbox?**  
A: Yes. Pass the folder name to the `mailbox` parameter: `fetch_emails(mailbox="Sent")`.

**Q: What happens if one email in a batch cannot be parsed?**  
A: The error is logged and that email is skipped. All other emails in the batch are still returned.

**Q: Is this library suitable for production use?**  
A: The current release is `0.1.0`. It is functional and tested, but the API may evolve. Pin the version in production environments: `pip install assets-email-connector==0.1.0`.

---

## Contributing

Contributions are welcome. To contribute:

1. **Fork** the repository on [GitHub](https://github.com/TYN-NIFO/assets-email-connector)
2. **Create a branch** for your change:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. **Make your changes** — keep the public API stable unless a change has been discussed first
4. **Submit a Pull Request** with a clear description of what changed and why

For significant changes, please open an **Issue** first to discuss the approach before implementing.

---

## License

This project is licensed under the **Apache License 2.0**.  
See the [LICENSE](LICENSE) file for full terms.

---

## Author

**TYN-NIFO**  
GitHub: [github.com/TYN-NIFO](https://github.com/TYN-NIFO)  
PyPI: [pypi.org/project/assets-email-connector](https://pypi.org/project/assets-email-connector/)
