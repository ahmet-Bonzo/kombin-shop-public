"""Create local development settings once. Never overwrite an existing file."""
import os
import secrets
from pathlib import Path

def main():
    root = Path(__file__).resolve().parent
    target = root / ".env"
    template = (root / ".env.example").read_text(encoding="utf-8")
    template = template.replace("DJANGO_SECRET_KEY=", "DJANGO_SECRET_KEY=" + secrets.token_urlsafe(64))
    template = template.replace("POSTGRES_PASSWORD=", "POSTGRES_PASSWORD=" + secrets.token_urlsafe(32))
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print("Existing .env preserved.")
        return
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(template)
    print("Created local .env. Keep it private.")

if __name__ == "__main__":
    main()
