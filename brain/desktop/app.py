"""BRAIN as a program: local server, browser tab, tray icon and background notices."""

import signal
import threading
import webbrowser
from pathlib import Path

from brain.core import logger
from brain.desktop import autostart, instance, preferences, window
from brain.desktop.tray import Tray

ROOT = Path(__file__).resolve().parents[2]
ICON = Path(__file__).with_name("brain.ico")


def execute(brain, port: int, background: bool = False) -> int:
    from brain.cli import prepare_ai
    from brain.core.scheduler import start_scheduler
    from brain.web.server import create_server

    running = instance.port_running()

    if running:
        # Reuse the existing server. A desktop-mode instance handles the
        # request by opening a browser tab; a browser-only instance has no
        # tray action, so open its existing URL directly.
        if not background and not instance.ask_show(running):
            webbrowser.open(f"http://127.0.0.1:{running}", new=2)

        return 0

    state = {"window": None, "with_tray": False}
    quit_app = threading.Event()
    lock = threading.Lock()

    def on_closing() -> bool:
        # Returning False keeps BRAIN running with the window just hidden
        # (reopened from the tray icon); True lets it really close.
        has_icon = state["with_tray"] and tray.active()

        if has_icon and preferences.read()["background"]:
            logger.system("Window closed; BRAIN keeps running in the background")
            return False

        quit_app.set()
        return True

    def on_closed() -> None:
        quit_app.set()

    def show() -> None:
        # BRAIN's main interface belongs in the user's regular browser, not
        # in a second, tab-less WebView window. The tray app/server remains
        # alive when the tab is closed and can open a fresh tab on demand.
        with lock:
            if state["with_tray"]:
                webbrowser.open(url, new=2)
            else:
                # Without a tray there would be no way to reopen or quit a
                # browser-only session, so retain the native fallback.
                state["window"] = window.open_window(url, on_closing=on_closing, on_closed=on_closed)

    def mute() -> None:
        notices = brain.modules.get("notices")

        if notices is not None:
            notices.configure(mute=not notices.config()["mute"])

    def toggle_autostart() -> None:
        if autostart.enabled():
            autostart.disable()
        else:
            autostart.enable(ROOT)

    def toggle_background() -> None:
        preferences.save(background=not preferences.read()["background"])

    def settings() -> dict:
        notices = brain.modules.get("notices")

        return {
            "mute": bool(notices.config()["mute"]) if notices is not None else False,
            "background": preferences.read()["background"],
            "autostart": autostart.enabled(),
            "autostart_available": autostart.available(),
        }

    server, port = create_server(
        brain,
        port,
        actions={
            "show": show,
            "mute": mute,
            "autostart": toggle_autostart,
            "background": toggle_background,
            "quit": lambda: (quit_app.set(), window.close(state["window"])),
        },
        settings=settings,
    )
    url = f"http://127.0.0.1:{port}"

    instance.register(port)
    start_scheduler()
    threading.Thread(target=server.serve_forever, name="brain-web", daemon=True).start()
    logger.system(f"Desktop BRAIN started at {url}")

    # The AI gets ready separately so the window appears right away.
    threading.Thread(target=lambda: prepare_ai(brain, interactive=False), name="brain-ai", daemon=True).start()

    # Logging out of Windows, Ctrl+C or "terminate" should not leave the icon or window hanging.
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)

        if sig is not None:
            try:
                signal.signal(sig, lambda *_: (quit_app.set(), window.close(state["window"])))
            except (ValueError, OSError):
                pass  # only works from the main thread

    tray = Tray(ICON, port)
    with_tray = tray.start()
    state["with_tray"] = with_tray

    if not background or not with_tray:
        show()
    else:
        # Starting silently in the tray: the window is still created (hidden)
        # so pywebview's loop below has something to run, but nothing pops up
        # and no browser tab opens if pywebview itself isn't available.
        state["window"] = window.open_window(url, on_closing=on_closing, on_closed=on_closed)
        window.hide(state["window"])

    try:
        if state["window"] is not None:
            window.start()  # blocks here (main thread) until the window is destroyed
        else:
            quit_app.wait()
    except KeyboardInterrupt:
        pass
    finally:
        # First the icon (hidden gracefully), then the window, then the server.
        tray.stop()
        window.close(state["window"])
        server.shutdown()
        server.server_close()
        instance.forget()

        # If the bundled local AI spawned its own llama-server process,
        # stop it too instead of leaving it running after BRAIN closes.
        stop_ai = getattr(brain.ai.ollama, "stop", None)

        if stop_ai is not None:
            stop_ai()

        logger.system("Desktop BRAIN closed")

    return 0
