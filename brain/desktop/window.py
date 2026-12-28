"""
BRAIN's own window.

Shown as a real native window via pywebview, which uses whatever web
renderer the operating system already has: WebView2 on Windows (part of
Windows 11 and of an up-to-date Windows 10 - nothing extra to install
for most people), WebKitGTK on Linux, WKWebView on macOS. BRAIN itself
does not launch Edge, Chrome or any other browser as a separate program
any more.

If pywebview is missing, or the window can't be created for any reason
(a PC where none of the above is available, a broken install...), BRAIN
falls back to opening the page in the system's normal default browser
instead of refusing to start - see open_window()'s return value.
"""

import threading
from typing import Callable, Optional

from brain.core import logger

# Window title: also used to identify BRAIN's window.
TITLE = "BRAIN"

_window = None
_lock = threading.Lock()


def available() -> bool:
    """Whether pywebview can be used at all on this installation."""

    try:
        import webview  # noqa: F401
    except Exception:
        return False

    return True


def open_window(
    url: str,
    on_closing: Optional[Callable[[], bool]] = None,
    on_closed: Optional[Callable[[], None]] = None,
):
    """
    Creates BRAIN's window (once) and shows it.

    `on_closing`, if given, is asked right before the window would close:
    returning True lets it close for good; returning False keeps BRAIN
    running with the window merely hidden (used for "keep running in the
    background"). `on_closed` runs once the window has actually gone away.

    Returns the window object on success, or None if it could not be
    created at all - the caller should fall back to a normal browser tab
    in that case.
    """

    global _window

    with _lock:
        if _window is not None:
            show(_window)
            return _window

        try:
            import webview
        except Exception as error:
            logger.error(f"BRAIN's own window is not available (pywebview is not installed: {error}); opening the browser instead.")
            return None

        def _closing():
            if on_closing is None:
                return True

            allowed = bool(on_closing())

            if not allowed:
                hide(window)

            return allowed

        try:
            window = webview.create_window(
                TITLE,
                url,
                width=1320,
                height=860,
                min_size=(900, 600),
                background_color="#111318",
            )
            window.events.closing += _closing

            if on_closed is not None:
                window.events.closed += on_closed
        except Exception as error:
            logger.error(f"BRAIN's own window could not be created ({error}); opening the browser instead.")
            return None

        _window = window
        return window


def show(window) -> None:
    """Brings the window to the front, restoring it if minimized/hidden."""

    if window is None:
        return

    try:
        window.restore()
        window.show()
    except Exception:
        pass


def hide(window) -> None:
    if window is None:
        return

    try:
        window.hide()
    except Exception:
        pass


def has_window() -> bool:
    """True if BRAIN's window exists (even if hidden or minimized)."""

    return _window is not None


def close(window) -> None:
    """Destroys the window for good."""

    global _window

    try:
        if window is not None:
            window.destroy()
    except Exception:
        pass
    finally:
        _window = None


def start(debug: bool = False) -> None:
    """
    Runs pywebview's own event loop.

    Blocks the calling thread until every window has been destroyed - call
    it last, from the main thread, once everything else (server, tray,
    scheduler) is already running in the background. Does nothing if no
    window was ever created (nothing to show, nothing to wait for).
    """

    if _window is None:
        return

    import webview

    webview.start(debug=debug)
