# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import multiprocessing
import threading

import flet as ft

from core.bootstrapper import AppBootstrapper
from ui.ds_manager_ui import DocSenseUI


def main(page: ft.Page):
    page.data = {}
    ui_queue = multiprocessing.Queue()

    ui = DocSenseUI(page, ui_queue)
    bootstrapper = AppBootstrapper(ui_queue)
    ui.bootstrapper = bootstrapper

    def on_close(e):
        if e.data == "close":
            bootstrapper.stop()
            page.window.destroy()

    page.window.prevent_close = True
    page.window.on_event = on_close

    threading.Thread(target=bootstrapper.run, args=(ui,), daemon=True).start()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    ft.app(target=main)
