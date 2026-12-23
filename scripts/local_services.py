"""Windows 无 Docker 环境下的本地基础服务启动脚本（PostgreSQL+pgvector / Redis）。

优先推荐使用 Docker Compose；本脚本用于未安装 Docker 的 Windows 开发机：
  1. 使用 services/api 虚拟环境中的 pgserver 自带 PostgreSQL 16 + pgvector 二进制；
  2. 复制到纯 ASCII 路径（%LOCALAPPDATA%/HairBee/pg）避免 Windows 中文路径下 initdb 失败；
  3. 监听 127.0.0.1:55432，创建 hairbee / hairbee_test 数据库并启用 vector 扩展；
  4. 启动 tools/redis 下的 Redis（端口 56379，需自行下载 Windows 版 Redis 到该目录）。

用法（项目根目录）：
  services/api/.venv/Scripts/python.exe scripts/local_services.py
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE_DIR = ROOT / "services" / "api"
VENV_SITE = SERVICE_DIR / ".venv" / "Lib" / "site-packages"
PG_BUNDLE = VENV_SITE / "pgserver" / "pginstall"

LOCAL = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "HairBee"
PG_DIR = LOCAL / "pg"
PG_BIN = PG_DIR / "bin"
PG_DATA = LOCAL / "pgdata"
PG_LOG = LOCAL / "pg.log"
PG_PORT = 55432

REDIS_DIR = ROOT / "tools" / "redis"
REDIS_PORT = 56379

GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"


def info(msg: str) -> None:
    print(f"{GREEN}[local-services]{RESET} {msg}")


def warn(msg: str) -> None:
    print(f"{YELLOW}[local-services]{RESET} {msg}")


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def ensure_pg_binaries() -> None:
    if (PG_BIN / "pg_ctl.exe").exists() and (PG_DIR / "share" / "postgresql" / "extension" / "vector.control").exists():
        return
    if not PG_BUNDLE.exists():
        raise SystemExit(
            "未找到 pgserver 自带 PostgreSQL 二进制。请先在 services/api 目录执行 uv pip install pgserver 或直接使用 Docker Compose。"
        )
    info("复制 PostgreSQL + pgvector 二进制到 ASCII 路径并初始化数据目录…")
    if PG_DIR.exists():
        shutil.rmtree(PG_DIR)
    shutil.copytree(PG_BUNDLE, PG_DIR)
    PG_DATA.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "LC_ALL": "C", "LANG": "C"}
    subprocess.run(
        [
            str(PG_BIN / "initdb.exe"),
            "-D",
            str(PG_DATA),
            "--auth=trust",
            "--encoding=UTF8",
            "--locale=C",
            "-U",
            "postgres",
        ],
        cwd=str(PG_BIN),
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def ensure_postgres() -> None:
    PG_DATA.mkdir(parents=True, exist_ok=True)
    if not (PG_DATA / "PG_VERSION").exists():
        if not PG_BIN.exists():
            ensure_pg_binaries()
        env = {**os.environ, "LC_ALL": "C", "LANG": "C"}
        subprocess.run(
            [
                str(PG_BIN / "initdb.exe"),
                "-D",
                str(PG_DATA),
                "--auth=trust",
                "--encoding=UTF8",
                "--locale=C",
                "-U",
                "postgres",
            ],
            cwd=str(PG_BIN),
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    if not port_open(PG_PORT):
        info(f"启动 PostgreSQL 16（端口 {PG_PORT}）…")
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(
            [
                str(PG_BIN / "pg_ctl.exe"),
                "-D",
                str(PG_DATA),
                "-l",
                str(PG_LOG),
                "-o",
                f"-p {PG_PORT} -c listen_addresses=127.0.0.1",
                "start",
            ],
            cwd=str(PG_BIN),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        for _ in range(30):
            if port_open(PG_PORT):
                break
            time.sleep(0.5)
        else:
            raise SystemExit(f"PostgreSQL 启动失败，请查看日志：{PG_LOG}")
    info(f"PostgreSQL 已就绪：127.0.0.1:{PG_PORT}")

    psql = str(PG_BIN / "psql.exe")
    createdb = str(PG_BIN / "createdb.exe")
    common = ["-h", "127.0.0.1", "-p", str(PG_PORT), "-U", "postgres"]
    subprocess.run(
        [
            psql,
            *common,
            "-d",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            "DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='hairbee') THEN CREATE ROLE hairbee LOGIN PASSWORD 'hairbee_dev' SUPERUSER; ELSE ALTER ROLE hairbee WITH LOGIN PASSWORD 'hairbee_dev' SUPERUSER; END IF; END $$;",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    existing = subprocess.run(
        [psql, *common, "-d", "postgres", "-tAc", "SELECT datname FROM pg_database WHERE datname IN ('hairbee','hairbee_test')"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    for db in ("hairbee", "hairbee_test"):
        if db not in existing:
            subprocess.run([createdb, *common, "-O", "hairbee", db], check=True)
            info(f"已创建数据库 {db}")
        subprocess.run(
            [psql, "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", "hairbee", "-d", db, "-c", "CREATE EXTENSION IF NOT EXISTS vector;"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    info("数据库 hairbee / hairbee_test 已就绪，pgvector 扩展已启用")


def ensure_redis() -> None:
    if port_open(REDIS_PORT):
        info(f"Redis 已就绪：127.0.0.1:{REDIS_PORT}")
        return
    exe = REDIS_DIR / "redis-server.exe"
    if not exe.exists():
        warn(f"未找到 {exe}。请从 https://github.com/tporadowski/redis/releases 下载 Windows 版 Redis 解压到 tools/redis，或改用 Docker Compose。")
        return
    info(f"启动 Redis（端口 {REDIS_PORT}）…")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(
        [str(exe), "--port", str(REDIS_PORT), "--save", "", "--appendonly", "no"],
        cwd=str(REDIS_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    for _ in range(20):
        if port_open(REDIS_PORT):
            break
        time.sleep(0.3)
    else:
        warn("Redis 启动超时，请手动检查")
        return
    info(f"Redis 已就绪：127.0.0.1:{REDIS_PORT}")


def main() -> None:
    if not PG_BUNDLE.exists() and not (PG_BIN / "pg_ctl.exe").exists():
        warn("未检测到 pgserver 二进制，尝试直接使用已有 PostgreSQL 数据目录")
    ensure_pg_binaries()
    ensure_postgres()
    ensure_redis()
    info("本地基础服务准备完成。下一步：cd services/api && .venv/Scripts/python.exe -m alembic upgrade head && .venv/Scripts/python.exe scripts/seed.py")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"命令执行失败：{exc}", file=sys.stderr)
        sys.exit(1)
