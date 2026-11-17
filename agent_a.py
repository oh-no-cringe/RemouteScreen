"""Headless screenshot agent for computer A.

The process has no user interface. Computer B connects to it over the local
network, sends an authenticated screenshot command, and receives a PNG file.
"""

from __future__ import annotations

import argparse
import json
import logging
import socket
import struct
import threading
from datetime import datetime
from pathlib import Path

from mss import mss, tools


PROTOCOL_VERSION = 1
MAX_HEADER_BYTES = 64 * 1024
MAX_IMAGE_BYTES = 100 * 1024 * 1024


def recv_exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(min(64 * 1024, size - len(data)))
        if not chunk:
            raise ConnectionError("Соединение закрыто до получения всех данных")
        data.extend(chunk)
    return bytes(data)


def recv_json(sock: socket.socket) -> dict:
    raw_size = recv_exact(sock, 4)
    (size,) = struct.unpack("!I", raw_size)
    if size <= 0 or size > MAX_HEADER_BYTES:
        raise ValueError("Некорректный размер заголовка")
    return json.loads(recv_exact(sock, size).decode("utf-8"))


def send_json(sock: socket.socket, payload: dict) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sock.sendall(struct.pack("!I", len(raw)) + raw)


def capture_screen() -> tuple[bytes, tuple[int, int]]:
    # monitors[0] is the complete virtual desktop, including all monitors.
    with mss() as screen:
        monitor = screen.monitors[0]
        shot = screen.grab(monitor)
        png = tools.to_png(shot.rgb, shot.size)
        return png, shot.size


def handle_client(
    client: socket.socket,
    address: tuple[str, int],
    token: str,
    no_auth: bool,
    logger: logging.Logger,
) -> None:
    with client:
        client.settimeout(30)
        try:
            request = recv_json(client)
            if request.get("version") != PROTOCOL_VERSION:
                raise PermissionError("Неподдерживаемая версия протокола")
            if not no_auth and request.get("token") != token:
                raise PermissionError("Неверный токен")
            if request.get("command") != "screenshot":
                raise ValueError("Неизвестная команда")

            png, (width, height) = capture_screen()
            if len(png) > MAX_IMAGE_BYTES:
                raise ValueError("Снимок слишком большой")

            filename = f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            send_json(
                client,
                {
                    "version": PROTOCOL_VERSION,
                    "ok": True,
                    "filename": filename,
                    "size": len(png),
                    "width": width,
                    "height": height,
                },
            )
            client.sendall(png)
            logger.info("Снимок отправлен компьютеру Б (%s), %dx%d", address[0], width, height)
        except Exception as exc:  # noqa: BLE001 - keep the headless agent alive
            logger.warning("Запрос от %s отклонён: %s", address, exc)
            try:
                send_json(client, {"version": PROTOCOL_VERSION, "ok": False, "error": str(exc)})
            except OSError:
                pass


def run(bind: str, port: int, token: str, log_file: Path | None, no_auth: bool) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
    )
    logger = logging.getLogger("agent_a")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((bind, port))
        server.listen(5)
        logger.info("Агент А запущен на %s:%d", bind, port)
        while True:
            client, address = server.accept()
            thread = threading.Thread(
                target=handle_client,
                args=(client, address, token, no_auth, logger),
                daemon=True,
            )
            thread.start()


def main() -> None:
    parser = argparse.ArgumentParser(description="Фоновый агент снимков экрана для компьютера А")
    parser.add_argument("--bind", default="0.0.0.0", help="Адрес прослушивания, по умолчанию вся локальная сеть")
    parser.add_argument("--port", type=int, default=5050, help="TCP-порт, по умолчанию 5050")
    parser.add_argument(
        "--token",
        default="",
        help="Общий секретный токен с компьютером Б; если не указан, включается тестовый режим без авторизации",
    )
    parser.add_argument(
        "--no-auth",
        action="store_true",
        help="Тестовый режим без проверки токена; использовать только в доверенной сети",
    )
    parser.add_argument("--log-file", type=Path, help="Необязательный путь к файлу журнала")
    args = parser.parse_args()
    token = args.token.strip()
    no_auth = args.no_auth or not token
    run(args.bind, args.port, token, args.log_file, no_auth)


if __name__ == "__main__":
    main()
