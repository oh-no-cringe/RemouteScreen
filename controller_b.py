"""Controller GUI for computer B."""

from __future__ import annotations

import json
import socket
import struct
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk


PROTOCOL_VERSION = 1
MAX_HEADER_BYTES = 64 * 1024
MAX_IMAGE_BYTES = 100 * 1024 * 1024
BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
OUTPUT_DIR = BASE_DIR / "screenshots"
CONFIG_PATH = BASE_DIR / "controller_config.json"


def recv_exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(min(64 * 1024, size - len(data)))
        if not chunk:
            raise ConnectionError("Компьютер А закрыл соединение")
        data.extend(chunk)
    return bytes(data)


def send_json(sock: socket.socket, payload: dict) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sock.sendall(struct.pack("!I", len(raw)) + raw)


def recv_json(sock: socket.socket) -> dict:
    (size,) = struct.unpack("!I", recv_exact(sock, 4))
    if size <= 0 or size > MAX_HEADER_BYTES:
        raise ValueError("Некорректный размер ответа")
    return json.loads(recv_exact(sock, size).decode("utf-8"))


def load_config() -> dict:
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as config_file:
            data = json.load(config_file)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return {}


def save_config(host: str, port: int, token: str) -> None:
    CONFIG_PATH.write_text(
        json.dumps(
            {"host": host, "port": port, "token": token},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


class ControllerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Снимок экрана компьютера А")
        self.root.resizable(False, False)
        config = load_config()

        frame = ttk.Frame(root, padding=16)
        frame.grid(sticky="nsew")

        ttk.Label(frame, text="IP компьютера А:").grid(row=0, column=0, sticky="w", pady=4)
        self.host = ttk.Entry(frame, width=28)
        self.host.insert(0, str(config.get("host", "192.168.1.100")))
        self.host.grid(row=0, column=1, pady=4)

        ttk.Label(frame, text="Порт:").grid(row=1, column=0, sticky="w", pady=4)
        self.port = ttk.Entry(frame, width=28)
        self.port.insert(0, str(config.get("port", "5050")))
        self.port.grid(row=1, column=1, pady=4)

        ttk.Label(frame, text="Токен:").grid(row=2, column=0, sticky="w", pady=4)
        self.token = ttk.Entry(frame, width=28, show="•")
        self.token.insert(0, str(config.get("token", "")))
        self.token.grid(row=2, column=1, pady=4)

        self.button = ttk.Button(frame, text="Сделать снимок компьютера А", command=self.take_screenshot)
        self.button.grid(row=3, column=0, columnspan=2, pady=(14, 8), sticky="ew")

        self.status = ttk.Label(frame, text="Готово", foreground="#555")
        self.status.grid(row=4, column=0, columnspan=2, sticky="w")

        self.root.bind("<Control-Shift-S>", lambda _event: self.take_screenshot())

    def take_screenshot(self) -> None:
        host = self.host.get().strip()
        token = self.token.get().strip()
        try:
            port = int(self.port.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка", "Порт должен быть числом")
            return
        if not host:
            messagebox.showerror("Ошибка", "Укажите IP компьютера А")
            return

        try:
            save_config(host, port, token)
        except OSError as exc:
            messagebox.showwarning("Настройки не сохранены", str(exc))

        self.button.configure(state="disabled")
        self.status.configure(text="Запрос отправляется...")
        threading.Thread(
            target=self._request_worker,
            args=(host, port, token),
            daemon=True,
        ).start()

    def _request_worker(self, host: str, port: int, token: str) -> None:
        try:
            with socket.create_connection((host, port), timeout=10) as sock:
                sock.settimeout(30)
                send_json(
                    sock,
                    {
                        "version": PROTOCOL_VERSION,
                        "command": "screenshot",
                        "token": token,
                    },
                )
                response = recv_json(sock)
                if not response.get("ok"):
                    raise RuntimeError(response.get("error", "Агент А вернул ошибку"))
                size = int(response.get("size", 0))
                if size <= 0 or size > MAX_IMAGE_BYTES:
                    raise ValueError("Некорректный размер снимка")
                image = recv_exact(sock, size)

            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            filename = response.get("filename") or f"screen_{datetime.now():%Y%m%d_%H%M%S}.png"
            safe_name = Path(filename).name
            output_path = OUTPUT_DIR / safe_name
            output_path.write_bytes(image)
            text = f"Сохранено: {output_path.name} ({response.get('width')}x{response.get('height')})"
            self.root.after(0, lambda: self._success(text, output_path))
        except Exception as exc:  # noqa: BLE001 - show network errors to the user
            self.root.after(0, lambda: self._failure(str(exc)))

    def _success(self, text: str, path: Path) -> None:
        self.button.configure(state="normal")
        self.status.configure(text=text)
        try:
            # On Windows this opens the image in the default viewer.
            import os

            os.startfile(path)  # type: ignore[attr-defined]
        except OSError:
            pass

    def _failure(self, error: str) -> None:
        self.button.configure(state="normal")
        self.status.configure(text="Ошибка")
        messagebox.showerror("Не удалось получить снимок", error)


def main() -> None:
    root = tk.Tk()
    ControllerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
