"""Local-only launcher for the public server edition."""
import getpass
import os
from pathlib import Path
import sys


def main():
    private = Path.home().resolve() / ".power-ate-server"
    private.mkdir(mode=0o700, exist_ok=True)
    if private.is_symlink():
        raise SystemExit("Use a private, non-symlink runtime directory")
    for key in ("CONFIG", "DATA", "STATE", "LOG"):
        os.environ[f"POWERTEST_{key}_DIR"] = str(private)
    for key in ("AUTH_LAN_BIND", "AUTH_LAN_CIDRS", "AUTH_TOKEN", "EXTERNAL_URL"):
        os.environ.pop("POWERTEST_" + key, None)
    password_file = private / ".web_login_password"
    os.environ.update(POWERTEST_REQUIRE_AUTH="1", POWERTEST_AUTO_CONNECT="0",
                      POWERTEST_PLUG_SCHEDULE="0", POWERTEST_TRUSTED_PROXY_COUNT="0",
                      POWERTEST_LOGIN_PASSWORD_FILE=str(password_file))
    if not password_file.exists():
        from src.web.auth import initialize_login_password
        password = getpass.getpass("设置本机登录密码（至少 12 位）: ")
        if len(password) < 12 or password != getpass.getpass("再次输入: "):
            raise SystemExit("密码长度不足或输入不一致")
        initialize_login_password(password_file, password)
    os.execv(sys.executable, [sys.executable, "-m", "src.main", "--server",
                              "--host", "127.0.0.1", "--no-auto-connect"])


if __name__ == "__main__":
    main()
