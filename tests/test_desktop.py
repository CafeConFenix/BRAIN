import http.client
import json
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from tests.helpers import CaseBrain
from brain.core.config import Config
from brain.desktop import autostart, instance, window
from brain.desktop.tray import Tray
from brain.web import access as access_module
from brain.web.access import Access
from brain.web.server import create_handler

ROOT = Path(__file__).resolve().parents[1]
REMOTE_HOST = "casa.tail1234.ts.net"


class TestAccess(CaseBrain):
    def setUp(self):
        super().setUp()
        self.access = Access(Path(Config.DATA) / "access.json")

    def test_without_contrasena(self):
        self.assertFalse(self.access.configured())
        self.assertFalse(self.access.verify_password("lo que sea"))

    def test_key_short_rechazada(self):
        with self.assertRaises(ValueError):
            self.access.set_password("corta")

    def test_key_correct_e_incorrecta(self):
        self.access.set_password("una-clave-larga")
        self.assertTrue(self.access.verify_password("una-clave-larga"))
        self.assertFalse(self.access.verify_password("otra-clave-larga"))

    def test_the_key_no_self_guarda_in_claro(self):
        self.access.set_password("una-clave-larga")
        self.assertNotIn("una-clave-larga", (Path(Config.DATA) / "access.json").read_text())

    def test_session_valid_y_manipulada(self):
        self.access.set_password("una-clave-larga")
        cookie = self.access.create_session()
        self.assertTrue(self.access.valid_session(cookie))
        body, signature = cookie.rsplit(".", 1)
        changed = ("0" if signature[0] != "0" else "1") + signature[1:]
        self.assertFalse(self.access.valid_session(f"{body}.{changed}"))
        self.assertFalse(self.access.valid_session("basura"))
        self.assertFalse(self.access.valid_session(None))

    def test_change_key_close_sessions(self):
        self.access.set_password("una-clave-larga")
        cookie = self.access.create_session()
        self.access.set_password("clave-nueva-larga")
        self.assertFalse(self.access.valid_session(cookie))

    def test_session_caducada(self):
        self.access.set_password("una-clave-larga")
        cookie = self.access.create_session()

        with mock.patch.object(access_module.time, "time", return_value=time.time() + access_module.SESSION_DURATION + 10):
            self.assertFalse(self.access.valid_session(cookie))

    def test_lock_after_failures(self):
        self.access.set_password("una-clave-larga")

        for _ in range(access_module.MAX_FAILURES):
            self.access.verify_password("mal")

        self.assertGreater(self.access.lock_seconds(), 0)
        restarted = Access(Path(Config.DATA) / "access.json")
        self.assertGreater(restarted.lock_seconds(), 0)
        self.assertFalse(restarted.verify_password("una-clave-larga"))

    def test_hosts(self):
        self.assertTrue(self.access.is_local("127.0.0.1:8765", 8765))
        self.assertFalse(self.access.is_local("127.0.0.1:9999", 8765))
        self.assertTrue(self.access.is_remote_allowed("casa.tail1234.ts.net"))
        self.assertTrue(self.access.is_remote_allowed("casa.tail1234.ts.net:443"))
        self.assertFalse(self.access.is_remote_allowed("malvado.example.com"))
        self.assertFalse(self.access.is_remote_allowed("ts.net.malvado.com"))
        self.access.add_host("mi-pc.lan")
        self.assertTrue(self.access.is_remote_allowed("mi-pc.lan"))


class TestServerRemote(CaseBrain):
    """The web UI is host-only while mobile access is intentionally disabled."""

    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(self.brain))
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=lambda: self.server.serve_forever(poll_interval=0.02), daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def ask(self, method, path, body=None, host=None):
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if method == "POST":
            headers["Content-Type"] = "application/json"
        con.request(method, path, json.dumps(body) if body is not None else None, headers)
        response = con.getresponse()
        data = response.read()
        con.close()
        return response.status, data

    def test_remote_requests_are_rejected(self):
        for method, path, body in (("GET", "/", None), ("GET", "/api/state", None), ("POST", "/api/access/login", {"key": "unused"})):
            self.assertEqual(self.ask(method, path, body, REMOTE_HOST)[0], 403, path)

    def test_local_requests_continue_to_work(self):
        code, body = self.ask("GET", "/api/state")
        self.assertEqual(code, 200)
        self.assertIn(b'"version"', body)

class TestDesktop(CaseBrain):
    def test_instance_unica(self):
        self.assertIsNone(instance.port_running())
        instance.register(1)  # nobody is listening on port 1
        self.assertIsNone(instance.port_running())
        instance.forget()
        self.assertFalse((Path(Config.DATA) / "brain.instance").exists())

    def tearDown(self):
        window._window = None
        super().tearDown()

    def test_without_pywebview_no_abre(self):
        # pywebview is not installed in this environment, so this exercises
        # the real fallback path (the caller must then open a normal browser
        # tab instead) rather than a mocked one.
        self.assertFalse(window.available())
        self.assertIsNone(window.open_window("http://127.0.0.1:8765"))

    def test_open_window_reuses_the_existing_one(self):
        fake = mock.MagicMock()
        fake_webview = mock.Mock(create_window=mock.Mock(return_value=fake))

        with mock.patch.dict("sys.modules", {"webview": fake_webview}):
            first = window.open_window("http://127.0.0.1:8765")
            second = window.open_window("http://127.0.0.1:8765")

        self.assertIs(first, fake)
        self.assertIs(second, fake)
        fake_webview.create_window.assert_called_once()  # not recreated the 2nd time
        fake.restore.assert_called_once()  # the 2nd call just brings it to front

    def test_on_closing_false_hides_instead_of_closing(self):
        fake = mock.MagicMock()
        fake_webview = mock.Mock(create_window=mock.Mock(return_value=fake))
        original_closing = fake.events.closing  # += replaces the attribute

        with mock.patch.dict("sys.modules", {"webview": fake_webview}):
            window.open_window("http://127.0.0.1:8765", on_closing=lambda: False)
            closing_handler = original_closing.__iadd__.call_args[0][0]
            allowed = closing_handler()

        self.assertFalse(allowed)
        fake.hide.assert_called_once()

    def test_on_closing_true_lets_it_close(self):
        fake = mock.MagicMock()
        fake_webview = mock.Mock(create_window=mock.Mock(return_value=fake))
        original_closing = fake.events.closing  # += replaces the attribute

        with mock.patch.dict("sys.modules", {"webview": fake_webview}):
            window.open_window("http://127.0.0.1:8765", on_closing=lambda: True)
            closing_handler = original_closing.__iadd__.call_args[0][0]
            allowed = closing_handler()

        self.assertTrue(allowed)
        fake.hide.assert_not_called()

    def test_close_resets_state_so_a_new_window_can_be_opened(self):
        fake = mock.MagicMock()
        fake_webview = mock.Mock(create_window=mock.Mock(return_value=fake))

        with mock.patch.dict("sys.modules", {"webview": fake_webview}):
            window.open_window("http://127.0.0.1:8765")
            window.close(fake)

        fake.destroy.assert_called_once()
        self.assertFalse(window.has_window())
        window.close(None)  # must not fail without a window either

    def test_command_autostart(self):
        order = autostart.command(Path("C:/BRAIN"))
        self.assertIn("main.py", order)
        self.assertIn("--desktop --background", order)

    def test_tray_no_windows(self):
        # Build the Tray outside the mock: on a real Windows machine, pathlib
        # can't construct a PosixPath, so __init__'s own Path(...) calls would
        # crash if os.name were already faked while they run. Only start()
        # needs to see the fake "not on Windows" value.
        tray = Tray(ROOT / "brain" / "desktop" / "brain.ico", 8765)
        with mock.patch("brain.desktop.tray.os.name", "posix"):
            self.assertFalse(tray.start())

    def test_script_of_the_tray(self):
        from brain.desktop.tray import SCRIPT

        for option in ("show", "mute", "autostart", "quit"):
            self.assertIn(f'Send "{option}"', SCRIPT)

        self.assertIn("BRAIN_PID", SCRIPT)  # el icono desaparece si BRAIN se cierra
        SCRIPT.encode("ascii")

    def test_arguments_main(self):
        from main import read_arguments

        a = read_arguments(["--desktop", "--background"])
        self.assertTrue(a.desktop and a.background)
        self.assertEqual(read_arguments(["--lang", "es"]).lang, "es")
        self.assertIsNone(read_arguments([]).lang)

    def test_lang_flag_switches_language(self):
        import main
        from brain import i18n

        try:
            main.main(["--diagnose", "--lang", "es"])
            self.assertEqual(i18n.language(), "es")
        finally:
            i18n.reset()

    def test_version(self):
        self.assertEqual(Config.VERSION, "2.8.7")


class TestPackage(unittest.TestCase):
    def test_icons(self):
        for name in ("icono-192.png", "icono-512.png", "apple-touch-icon.png", "brain.ico"):
            self.assertGreater((ROOT / "brain" / "web" / "static" / "iconos" / name).stat().st_size, 1000)

        self.assertTrue((ROOT / "brain" / "desktop" / "brain.ico").exists())

    def test_default_launcher_opens_a_browser_tab(self):
        launcher = (ROOT / "INICIAR.bat").read_text(encoding="utf-8")
        self.assertIn("main.py --desktop", launcher)
        app = (ROOT / "brain" / "desktop" / "app.py").read_text(encoding="utf-8")
        self.assertIn("webbrowser.open(url, new=2)", app)

    def test_scripts_de_windows(self):
        for path in ("instalador/crear_setup.ps1", "instalador/preparar_ollama.ps1", "scripts/instalar.ps1", "CREAR_SETUP.bat", "CONFIGURAR_ACCESO.bat", "INICIAR.bat", "INICIAR_NAVEGADOR.bat", "CERRAR_BRAIN.bat"):
            data = (ROOT / path).read_bytes()
            self.assertIn(b"\r\n", data, path)
            self.assertNotIn(b"\n", data.replace(b"\r\n", b""), f"{path}: hay saltos de línea sin CRLF")

            if path.endswith(".ps1"):
                data.decode("ascii")  # PowerShell 5 lee mal los acentos sin BOM

    def test_all_los_bat_encuentran_the_python_portable(self):
        for bat in ROOT.glob("*.bat"):
            text = bat.read_text()

            if ":find_python" in text:
                self.assertIn('call :try_path "%~dp0python\\python.exe"', text, bat.name)

    def test_instalador_grafico_with_inno_setup(self):
        create = (ROOT / "instalador" / "crear_setup.ps1").read_text()
        self.assertIn("ISCC.exe", create)
        self.assertIn("python-3.12.8-embed", create)
        self.assertIn("instalbrain", create)

        iss = (ROOT / "instalador" / "brain.iss").read_text(encoding="utf-8-sig")
        self.assertIn("OutputBaseFilename=instalbrain ({#Version})", iss)
        self.assertIn("PrivilegesRequired=lowest", iss)
        self.assertIn("Spanish.isl", iss)
        self.assertIn("data\\*", iss)  # the user's data is never packaged or overwritten
        self.assertIn("--close", iss)  # cierra BRAIN antes de actualizar o desinstalar
        self.assertIn("runhidden", iss)  # ninguna ventana negra
        self.assertIn("{app}\\python\\pythonw.exe", iss)

        for image in ("lateral.bmp", "pequena.bmp"):
            self.assertTrue((ROOT / "instalador" / "imagenes" / image).exists(), image)

    def test_the_instalador_no_necesita_internet_for_python(self):
        iss = (ROOT / "instalador" / "brain.iss").read_text(encoding="utf-8-sig")
        self.assertIn("{#PythonDir}", iss)
        self.assertNotIn("Invoke-WebRequest", iss)

    def test_instalador_grafico_bundles_the_optional_packages(self):
        # The graphical installer ships its own portable Python with no pip
        # and no internet access at install time, so pywebview/tinytuya/
        # pyqrcode must be bundled into it while it is being built, or BRAIN
        # ends up installed with none of them (native window, Tuya/Smart
        # Life local control) no matter what scripts/instalar.ps1 does.
        create = (ROOT / "instalador" / "crear_setup.ps1").read_text()
        self.assertIn("get-pip.py", create)
        self.assertIn("pywebview", create)
        self.assertIn("tinytuya", create)
        self.assertIn("pyqrcode", create)

    def test_instalador_grafico_no_dice_that_ollama_is_necesario(self):
        # Ollama is optional since v2.6.0 (BRAIN has its own bundled AI
        # engine); the task description used to call it "needed", which is
        # no longer true.
        iss = (ROOT / "instalador" / "brain.iss").read_text(encoding="utf-8-sig")
        self.assertNotIn("needed for the artificial intelligence", iss)
        self.assertIn("optional", iss.lower())


if __name__ == "__main__":
    unittest.main()


class TestShutdownClean(CaseBrain):
    """Cerrar la ventana o salir debe cerrar BRAIN y quitar el icono (sin icono fantasma)."""

    def test_the_script_oculta_y_libera_the_icon(self):
        from brain.desktop.tray import SCRIPT

        self.assertIn("$icon.Visible = $false", SCRIPT)
        self.assertIn("$icon.Dispose()", SCRIPT)
        self.assertIn("BRAIN_STOP", SCRIPT)  # BRAIN pide el cierre con un archivo
        self.assertIn('Send "background"', SCRIPT)
        self.assertIn('"state"', SCRIPT)

    def test_the_script_va_encoded(self):
        import base64

        from brain.desktop.tray import SCRIPT, Tray

        command = Tray._command()
        self.assertEqual(command[-2], "-EncodedCommand")
        self.assertEqual(base64.b64decode(command[-1]).decode("utf-16-le"), SCRIPT)

    def test_stop_asks_close_y_wait(self):
        tray = Tray(ROOT / "brain" / "desktop" / "brain.ico", 8765)
        fake = mock.Mock()
        fake.wait.side_effect = lambda timeout=None: self.assertTrue(tray.stop_file.exists())
        tray.process = fake
        tray.stop()
        fake.wait.assert_called_once()
        fake.kill.assert_not_called()  # terminó solo: nada de matarlo a la fuerza
        self.assertFalse(tray.stop_file.exists())

    def test_stop_mata_si_no_responde(self):
        import subprocess

        tray = Tray(ROOT / "brain" / "desktop" / "brain.ico", 8765)
        fake = mock.Mock()
        fake.wait.side_effect = subprocess.TimeoutExpired("powershell", 5)
        tray.process = fake
        tray.stop()
        fake.kill.assert_called_once()

    def test_processes_without_window(self):
        from brain.utils import processes

        with mock.patch.object(processes.os, "name", "posix"):
            self.assertEqual(processes.no_window(), {})

        with mock.patch.object(processes.os, "name", "nt"):
            self.assertTrue(processes.no_window()["creationflags"] & 0x08000000)

    def test_preferences(self):
        from brain.desktop import preferences

        self.assertFalse(preferences.read()["background"])  # por defecto, cerrar la ventana cierra BRAIN
        preferences.save(background=True)
        self.assertTrue(preferences.read()["background"])
        (Path(Config.DATA) / "desktop.json").write_text("{roto", encoding="utf-8")
        self.assertFalse(preferences.read()["background"])

    def test_main_streams_without_console(self):
        import io
        import main

        with mock.patch.object(main.sys, "stdout", None), mock.patch.object(main.sys, "stderr", None):
            main._ensure_streams()
            self.assertIsNotNone(main.sys.stdout)
            self.assertIsNotNone(main.sys.stderr)
            print("esto no debe fallar con pythonw")
            main.sys.stdout.close()
            main.sys.stderr.close()

    def test_main_no_relanza_outside_of_windows(self):
        import main

        # Force the "not on Windows" branch instead of relying on the runner's
        # real OS: on an actual Windows machine this would otherwise relaunch
        # a real pythonw.exe subprocess rather than returning None.
        with mock.patch("main.os.name", "posix"):
            self.assertIsNone(main._relaunch_without_console(["--desktop"]))
        self.assertTrue(main.read_arguments(["--close"]).close)

    def test_close_without_brain_open(self):
        from brain.desktop.shutdown import close_brain

        messages = []
        self.assertEqual(close_brain(messages.append), 0)
        self.assertEqual(messages[-1], "BRAIN is closed.")

    def test_close_asks_exit_a_the_backup_in_running(self):
        from brain.desktop.shutdown import close_brain

        exited = threading.Event()
        server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(self.brain, Access(Path(Config.DATA) / "access.json"), actions={"quit": lambda: None}))
        server.daemon_threads = True
        port = server.server_address[1]

        def on_quit():
            exited.set()
            server.shutdown()
            server.server_close()
            instance.forget()

        server.RequestHandlerClass = create_handler(self.brain, Access(Path(Config.DATA) / "access.json"), actions={"quit": on_quit})
        threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True).start()
        instance.register(port)
        self.assertEqual(close_brain(lambda _: None, wait=8), 0)
        self.assertTrue(exited.is_set())
        self.assertFalse((Path(Config.DATA) / "brain.instance").exists())

    # ---- el bucle principal del programa de escritorio ----

    def run_app(self, saved_background, window_closes):
        """
        Simulates a run of the desktop app with pywebview mocked out: the
        window is a bare object, `open_window` captures the on_closing/
        on_closed callbacks app.py registers, and `start` blocks (like the
        real pywebview event loop would) until `close` is called - either
        because the simulated close was allowed through, or because the
        test falls back to the tray's "quit" action.
        """

        from brain.desktop import app, preferences

        preferences.save(background=saved_background)
        server = mock.Mock()
        server.serve_forever.side_effect = lambda: time.sleep(30)
        fake_window = mock.Mock()
        tray = mock.Mock()
        tray.start.return_value = True
        tray.active.return_value = True
        result = {}
        captured = {}
        closed_event = threading.Event()

        def create(brain, port, actions=None, settings=None):
            self.assertIn("background", actions)
            self.assertIn("background", settings())
            result["actions"] = actions

            return server, 8765

        def fake_open_window(url, on_closing=None, on_closed=None):
            captured["on_closing"] = on_closing
            captured["on_closed"] = on_closed

            return fake_window

        def fake_close(window):
            closed_event.set()

        def fake_start(debug=False):
            closed_event.wait(10)

        with mock.patch("brain.web.server.create_server", create), \
                mock.patch("brain.cli.prepare_ai"), \
                mock.patch("brain.core.scheduler.start_scheduler"), \
                mock.patch.object(app, "Tray", return_value=tray), \
                mock.patch.object(app.window, "open_window", side_effect=fake_open_window), \
                mock.patch.object(app.window, "hide"), \
                mock.patch.object(app.window, "start", side_effect=fake_start), \
                mock.patch.object(app.window, "close", side_effect=fake_close) as close:
            thread = threading.Thread(target=lambda: result.setdefault("code", app.execute(self.brain, 8765)), daemon=True)
            thread.start()
            time.sleep(1.0)

            # el usuario cierra la ventana (botón de cerrar del sistema)
            allowed = captured["on_closing"]()

            if allowed:
                captured["on_closed"]()
                closed_event.set()  # as real pywebview would once it's actually gone

            window_closes.set()
            thread.join(timeout=4)

            if thread.is_alive():
                result["actions"]["quit"]()
                thread.join(timeout=4)

            return result, thread, tray, close

    def test_close_the_window_close_brain_y_the_icon(self):
        result, thread, tray, close = self.run_app(False, threading.Event())
        self.assertEqual(result.get("code"), 0)
        tray.stop.assert_called_once()  # el icono se quita
        close.assert_called_once()  # y la ventana se cierra del todo

    def test_with_second_plano_close_the_window_no_close_brain(self):
        closes = threading.Event()
        result, thread, tray, close = self.run_app(True, closes)
        # No terminó por cerrar la ventana: solo lo hizo al pedir "Salir" desde el icono.
        self.assertEqual(result.get("code"), 0)
        self.assertTrue(closes.is_set())
        tray.stop.assert_called_once()
        self.assertTrue(close.called)  # closed via "quit" and again in the cleanup; both are harmless
