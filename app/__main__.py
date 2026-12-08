import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description="Saypoint desktop alpha")
    parser.add_argument("--smoke-test", action="store_true", help="Offline Qt self-check")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--popup", action="store_true", help="Quick ask and system screen picker")
    modes.add_argument("--app", action="store_true", help="Open full-screen Home without capture")
    modes.add_argument("--demo", action="store_true", help="Offline synthetic practice demo")
    parser.add_argument("--install-desktop", action="store_true", help="Install user menu launcher")
    parser.add_argument("--shortcut", help="Register a GNOME shortcut, e.g. <Super><Alt>v")
    args = parser.parse_args()
    if args.install_desktop or args.shortcut:
        from app.core.desktop import install_launcher, install_shortcut

        try:
            if args.install_desktop:
                install_launcher()
                print("Saypoint application-menu launcher installed.")
            if args.shortcut:
                print("Registered shortcut:", install_shortcut(args.shortcut))
        except (RuntimeError, ValueError, OSError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        return 0
    from app.core.startup import startup_error

    error = startup_error()
    if error:
        print(error, file=sys.stderr)
        return 1
    from PySide6.QtWidgets import QApplication

    from app.ui.window import Window, activate_existing

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Saypoint")
    mode = "app" if args.app else "popup"
    if not args.smoke_test and not args.demo and activate_existing(mode):
        return 0
    if args.demo:
        from app.ui.demo import Window

        window = Window()
        window.show()
        window.practice()
        return app.exec()
    window = Window()
    if args.smoke_test:
        from PySide6.QtCore import QTimer

        window.open_app()
        assert window.isFullScreen()
        assert window.canvas.image is None and not window.jobs
        window.cancel()
        assert window.canvas.image is None
        QTimer.singleShot(50, app.quit)
    elif args.app:
        window.open_app()
    else:
        window.quick_ask()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
