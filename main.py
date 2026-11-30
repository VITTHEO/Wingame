import sys
import os
import ctypes

# Add current workspace directory to python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _is_running_as_msix() -> bool:
    """Returns True when Wingame is running as a Microsoft Store (MSIX) package."""
    try:
        # 1. Explicit Store build marker file (guarantees no UAC even during Store test harnesses)
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(sys.executable)
            if os.path.exists(os.path.join(exe_dir, "store_build.flag")):
                return True
        # 2. Official Windows AppModel API: GetCurrentPackageFullName
        kernel32 = ctypes.windll.kernel32
        length = ctypes.c_uint32(0)
        rc = kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        # 0 = ERROR_SUCCESS, 122 = ERROR_INSUFFICIENT_BUFFER (both mean packaged MSIX);
        # 15700 = APPMODEL_ERROR_NO_PACKAGE (unpackaged Win32 / GitHub build)
        return rc in (0, 122)
    except Exception:
        return False


def _ensure_admin_privileges():
    """Relaunches Wingame with Administrator privileges for unpackaged GitHub builds only."""
    if "--no-uac" in sys.argv or _is_running_as_msix():
        return
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return
        extra_args = " ".join(f'"{a}"' if " " in a else a for a in sys.argv[1:])
        if getattr(sys, "frozen", False):
            exe = sys.executable
            params = extra_args
        else:
            script = os.path.abspath(sys.argv[0])
            params = f'"{script}" {extra_args}'.strip()
            exe = sys.executable
            if exe.lower().endswith("python.exe"):
                pythonw = exe[:-10] + "pythonw.exe"
                if os.path.exists(pythonw):
                    exe = pythonw
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        if ret > 32:
            sys.exit(0)
    except Exception:
        pass


_ensure_admin_privileges()

from core.logger_engine import install_exception_hooks
install_exception_hooks()

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.splash_screen import SplashScreen
from ui.main_window import MainWindow

def main():
    # Ensure Windows Taskbar displays Wingame's custom logo instead of Python's icon
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Wingame.Optimizer.App")
    except Exception:
        pass

    # Enable High DPI scaling
    if hasattr(Qt.ApplicationAttribute, "AA_EnableHighDpiScaling"):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    if hasattr(Qt.ApplicationAttribute, "AA_UseHighDpiPixmaps"):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    # Use Fusion style so Windows 11 dark-mode system chrome never overrides Light/Mint QComboBox popups
    app.setStyle("Fusion")
    app.setApplicationName("Wingame")
    app.setOrganizationName("Wingame")

    # If launched with --minimized (e.g. from Windows boot startup), run silently in tray
    if "--minimized" in sys.argv:
        window = MainWindow()
        sys.exit(app.exec())

    # If user opted to skip the startup splash animation in Settings
    from config import ConfigManager
    if ConfigManager().get("skip_splash", False):
        window = MainWindow()
        window.show()
        sys.exit(app.exec())

    # 1. Instantiate and display modern animated splash screen
    splash = SplashScreen()
    splash.show()

    # Hold reference to prevent garbage collection
    container = {}

    def on_loading_finished():
        window = MainWindow()
        container["window"] = window
        window.show()

    splash.start_animation(on_finish_callback=on_loading_finished)

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
