# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import os
import threading
from queue import Empty

import flet as ft


class DocSenseUI:
    def __init__(self, page: ft.Page, ui_queue):
        self.page = page
        self.ui_queue = ui_queue
        self.ds = None
        self.bootstrapper = None

        self.page.title = "DocSense"
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.window_width = 900
        self.page.window_height = 700

        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

        self.main_container = ft.Container(expand=True)
        self._init_views()
        self.build()

        threading.Thread(target=self.check_queue_loop, daemon=True).start()

    def set_manager(self, ds):
        self.ds = ds

    def _init_views(self):
        self.idx_label = ft.Text("", size=12, color="white")
        self.status_lab = ft.Text("Инициализация...", size=16)
        self.pb_loading = ft.ProgressBar(width=400, value=0, color=ft.Colors.CYAN)

        self.loading_view = ft.Column(
            [
                self.status_lab,
                self.pb_loading
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True
        )

        self.txt_search = ft.TextField(
            label="Что ищем?",
            expand=True,
            on_submit=self.handle_search
        )
        self.results_list = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)

        self.search_view = ft.Column(
            [
                ft.Row(
                    [
                        self.txt_search,
                        ft.FloatingActionButton(icon=ft.Icons.SEARCH, on_click=self.handle_search,
                                                bgcolor=ft.Colors.CYAN)
                    ],
                    alignment=ft.MainAxisAlignment.CENTER
                ),
                ft.Divider(height=20),
                self.results_list
            ],
            expand=True
        )

    def build(self):
        self.page.clean()
        self.page.appbar = ft.AppBar(
            leading=ft.IconButton(ft.Icons.INFO_OUTLINE, icon_color="white", on_click=self.show_info),
            title=ft.Text("DocSense"),
            bgcolor=ft.Colors.CYAN,
            center_title=True,
            actions=[ft.Container(content=self.idx_label, padding=ft.padding.only(right=20))]
        )

        self.main_container.content = ft.Container(
            content=self.loading_view,
            alignment=ft.alignment.center,
            expand=True
        )

        self.page.add(self.main_container)
        self.page.update()

    def check_queue_loop(self):
        while True:
            try:
                # Блокируемся на 0.1 сек, ожидая первое сообщение
                msg = self.ui_queue.get(timeout=0.1)

                while True:
                    m_type = msg.get("type")

                    if m_type == "boot_status":
                        self.status_lab.value = msg["text"]
                        self.pb_loading.value = msg.get("progress", 0)
                    elif m_type == "index_status":
                        self.idx_label.value = msg["text"]
                    elif m_type == "boot_complete":
                        self.main_container.content = self.search_view
                    elif m_type == "request_folder":
                        self.page.run_task(self.show_setup_dialog, self.bootstrapper.set_folder)

                    # Если очередь пуста — выходим из внутреннего цикла и обновляем экран
                    if self.ui_queue.empty():
                        break
                    msg = self.ui_queue.get_nowait()

                self.page.update()

            except Empty:
                continue

    def handle_search(self, e):
        query = self.txt_search.value.strip()
        if not query or not self.ds: return
        self.results_list.controls = [ft.ProgressBar(width=float("inf"), color="cyan")]
        self.page.update()

        results = self.ds.search_execute(query)
        self.results_list.controls = []
        for r in results:
            self.results_list.controls.append(
                ft.Card(
                    content=ft.ListTile(
                        title=ft.Text(os.path.basename(r.path)),
                        subtitle=ft.Text(r.content[:160] + "..."),
                        on_click=lambda _, p=r.path: os.startfile(p)
                    )
                )
            )
        self.page.update()

    def show_info(self, e):
        if not self.ds:
            return

        db_path = os.path.abspath(self.ds.config["db_path"])

        def open_db_folder(e):
            os.system(f'explorer /select,"{db_path}"')

        dlg = ft.AlertDialog(
            title=ft.Text("Системная информация"),
            content=ft.Column([
                ft.Text("Путь к базе данных:"),
                ft.Text(db_path, size=12, color=ft.Colors.BLUE_GREY, italic=True),
                ft.Text(
                    "\nЧтобы сбросить все индексы и настройки, закройте программу и удалите этот файл.",
                    size=11,
                    color=ft.Colors.GREY_700
                )
            ], tight=True),
            actions=[
                ft.TextButton(
                    "Открыть в проводнике",
                    icon=ft.Icons.FOLDER_OPEN,
                    on_click=open_db_folder
                ),
                ft.TextButton("Закрыть", on_click=lambda _: self.page.close(dlg))
            ]
        )
        self.page.open(dlg)
        self.page.update()

    async def show_setup_dialog(self, on_folder_selected):
        def on_res(e: ft.FilePickerResultEvent):
            if e.path:
                self.page.close(dlg)
                on_folder_selected(e.path)

        fp = ft.FilePicker(on_result=on_res)
        self.page.overlay.append(fp)
        dlg = ft.AlertDialog(
            title=ft.Text("Настройка"), content=ft.Text("Выберите папку документов"),
            actions=[ft.ElevatedButton("Выбрать", on_click=lambda _: fp.get_directory_path())]
        )
        self.page.open(dlg)
        self.page.update()
