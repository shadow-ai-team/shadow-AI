"""Create the gateway's login file (users.htpasswd) for per-person identity (C19).

    python make_users.py ravi@company.test        (asks for a password; nothing is shown)

Then start the gateway with
    mitmdump -s jasmora_addon.py --listen-port 8080 --proxyauth @users.htpasswd
The browser asks for a username + password once; Jasmora then knows WHO sent each request,
and the backend stores only the keyed id (u-...), never the email.
users.htpasswd holds bcrypt password hashes: it is git-ignored and must never be committed.
"""
import getpass
import sys
from pathlib import Path

import bcrypt

if len(sys.argv) != 2 or "@" not in sys.argv[1] or ":" in sys.argv[1]:
    sys.exit("usage: python make_users.py <work email>")
user = sys.argv[1].strip().lower()
pw = getpass.getpass("Password for the gateway login (8+ characters): ")
if len(pw) < 8:
    sys.exit("Use at least 8 characters.")
path = Path(__file__).with_name("users.htpasswd")
lines = [l for l in (path.read_text("utf-8").splitlines() if path.exists() else [])
         if l.strip() and not l.startswith(user + ":")]
lines.append(f"{user}:{bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()}")
path.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"Saved {user} in {path.name} ({len(lines)} user(s)). Never commit this file.")
