#!/usr/bin/env python3
import sys
import os

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gio

from ui.main_window import MainWindow


class BenderRemoteApp(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id="com.benderremote.app",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

    def do_activate(self):
        win = MainWindow(self)
        win.present()


def main():
    app = BenderRemoteApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
