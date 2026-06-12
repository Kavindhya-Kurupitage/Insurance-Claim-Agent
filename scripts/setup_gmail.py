"""One-time Gmail OAuth setup — opens browser to authorize access."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.email_client import GmailClient


def main() -> None:
    print("Starting Gmail OAuth flow...")
    print(f"Credentials file expected at: {config.GMAIL_CREDENTIALS_FILE}")
    print()

    if not config.GMAIL_CREDENTIALS_FILE.exists():
        print("ERROR: credentials.json not found.")
        print()
        print("Steps:")
        print("  1. Go to https://console.cloud.google.com/")
        print("  2. Create a project → Enable Gmail API")
        print("  3. OAuth consent screen → add your Gmail as test user")
        print("  4. Credentials → Create OAuth Client ID → Desktop app")
        print(f"  5. Download JSON and save as: {config.GMAIL_CREDENTIALS_FILE}")
        sys.exit(1)

    GmailClient()
    print(f"Success! Token saved to: {config.GMAIL_TOKEN_FILE}")
    print("You can now run: python main.py run")


if __name__ == "__main__":
    main()
