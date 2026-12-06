import flet as ft
from enum import Enum
from typing import TypedDict, List, Dict, Union, Any
from collections import deque
from SEND_MSG import send_whatsapp_message, send_whatsapp_multi_messages, clear_whatsapp_session
import json
import os
import shutil


class Colors(Enum):
    """
    Enum class to represent different colors.
    """
    FOREST_GREEN = '#228B22'
    BLACK_COLOR = '#000000'
    SIDEBAR_COLOR = "#332C59"
    MAIN_COLOR = "#403967"
    BLUE_COLOR = "#1566e8"
    BUTTON_COLOR = "#29264A"
    ACTIVE_COLOR = "#B56BFA"
    TEXT_COLOR = "#FFFFFF"
    ICON_COLOR = "#E9E5F5"
    TAB_COLOR = "#332E56"
    TAB_ACTIVE_COLOR = "#514875"
    ROW_COLOR = "#332E56"
    ROW_SENT_COLOR = "#3D5A4D"
    INPUT_COLOR = "#29264A"
    HOVER_COLOR = "#3A3560"
    BORDER_COLOR = "#4A4470"
    ERROR_COLOR = "#5A3D45"
    ERROR_TEXT_COLOR = "#FF6B6B"
    WARNING_COLOR = "#5A4D3D"
    DISABLED_COLOR = "#6B6690"
    LINK_COLOR = "#C99BFA"
    RED_COLOR = "#FF0000"
    LOCK_ALL = '#664DD6'
    UNLOCK_ALL = '#0549CB'
    REVERSE = '#3741BC'
    SAVE = '#1072A1'
    SEND_ALL = '#318A6A'


class TabRow(TypedDict):
    student_name: str
    parent_number: str
    message: str
    sent: bool
    locked: bool
    code: str


class Tab(TypedDict):
    name: str
    rows: List[TabRow]


class Gui:
    """
    The class of gui.
    """

    DATA_DIR: str = "tabs_data"  # The Folder name to save file's.

    def ensure_data_dir(self) -> None:
        """
        this method makes sure 'tabs_data' folder is existed if not creates one.
        :return: None
        """
        if not os.path.exists(self.DATA_DIR):
            os.makedirs(self.DATA_DIR)

    @staticmethod
    def safe_filename(name: str) -> str:
        """
        Removes characters that are not allowed in file names,
        so the tab name can be used directly as a file name.
        :return: str
        """

        cleaned = "".join(c for c in name if c not in '<>:"/\\|?*').strip()
        return cleaned if cleaned else "Untitled"

    def tab_file_path(self, tab_name: str) -> str:
        """
        It creates path of  tab name (json) file .
        :param tab_name: name of the tab
        :return: str
        """

        return os.path.join(self.DATA_DIR, f"{Gui.safe_filename(tab_name)}.json")

    def write_tab_file(self, tab: Dict) -> None:
        """
        Writes the current in-memory rows of a tab to disk (safely, through a temp file),
        overwriting the existing file for that tab name.
        :return: None
        """

        self.ensure_data_dir()
        data = {"rows": tab["rows"]}
        path = self.tab_file_path(tab["name"])
        tmp_path = path + ".tmp"

        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        os.replace(tmp_path, path)

    def delete_tab_file(self, tab: Dict) -> None:
        """
        Delete tab.json file if it existed .
        :param tab: Tab to get his file path to del. it.
        :return: None
        """

        path = self.tab_file_path(tab["name"])
        if os.path.exists(path):
            os.remove(path)

    def rename_tab_file(self, old_name: str, new_name: str) -> None:
        """
        Renames the file on disk so the file name keeps
        matching the tab name after a rename.
        :return: None
        """

        self.ensure_data_dir()

        old_path = self.tab_file_path(old_name)
        new_path = self.tab_file_path(new_name)

        if os.path.exists(old_path):
            try:
                os.rename(old_path, new_path)
            except FileExistsError:
                self.show_message("Rename failed: another tab already uses this file name")

    def load_tabs_from_disk(self) -> None:
        """
        Loads tabs from the tabs_data folder, Each .json file
        becomes one tab, with the file name (minus .json) as
        the tab name. If no files exist yet, creates 3 default
        tabs and writes them to disk immediately.
        :return: None
        """

        self.ensure_data_dir()

        files = sorted(f for f in os.listdir(self.DATA_DIR) if f.endswith(".json"))

        if not files:
            self.tabs = [{"name": f"Tab {i}", "rows": []} for i in range(1, 4)]

            for tab in self.tabs:
                self.write_tab_file(tab)

            return

        tabs: List[Tab] = []

        for filename in files:
            name = filename[:-5]
            path = os.path.join(self.DATA_DIR, filename)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (json.decoder.JSONDecodeError, FileNotFoundError, PermissionError, OSError):
                shutil.rmtree('tabs_data', ignore_errors=True)
                self.load_tabs_from_disk()
                return

            rows = data.get("rows", [])

            for row in rows:
                self.normalize_row(row)

            tabs.append({"name": name, "rows": rows})

        self.tabs = tabs

    def normalize_row(self, row: Dict[str, Any]) -> None:
        """
        Converts an old-format row (parent_numbers / messages
        as lists) into the current single-value format
        (parent_number / message as plain strings), so old
        JSON files keep working with the new TextFields.
        """

        if "parent_numbers" in row:
            old_values = row.pop("parent_numbers")
            row.setdefault("parent_number", old_values[0] if old_values else "")

        if "messages" in row:
            old_values = row.pop("messages")
            row.setdefault("message", old_values[0] if old_values else "")

        row.setdefault("parent_number", "")
        row.setdefault("message", "")
        row.setdefault("student_name", "")
        row.setdefault("sent", False)
        row.setdefault("locked", False)
        row.setdefault("code", "")

    def save_tab(self, tab_index: int) -> None:
        """
        Saves one tab to its file right away (called after every change).
        :param tab_index: the index of the tab to save.
        :return: None
        """

        if 0 <= tab_index < len(self.tabs):
            self.write_tab_file(self.tabs[tab_index])

    def __init__(self, page: ft.Page):

        self.page = page
        self.tabs: List[Tab] = []
        self.lock_buttons: List[ft.IconButton] = []
        self.is_sending = False
        self.snack = None
        self.page.padding = 0
        self.page.bgcolor = Colors.MAIN_COLOR.value

        self.selected_index = 0
        self.button_data = [
            ("Home", ft.Icons.HOME_OUTLINED),
            ("Quick View", ft.Icons.DASHBOARD_OUTLINED),
            ("How to use Tool", ft.Icons.HELP_OUTLINE),
            ("Settings", ft.Icons.SETTINGS_OUTLINED),
        ]

        self.buttons = []

        for index, (text, icon) in enumerate(self.button_data):
            button = self.create_sidebar_button(
                index,
                text,
                icon,
            )

            self.buttons.append(button)

        self.sidebar = ft.Container(
            width=230,
            bgcolor=Colors.SIDEBAR_COLOR.value,

            padding=ft.Padding.only(
                left=18,
                right=18,
                top=35,
                bottom=20,
            ),

            content=ft.Column(
                spacing=13,

                controls=[
                    ft.Container(
                        height=50,

                        alignment=ft.Alignment.CENTER_LEFT,

                        padding=ft.Padding.only(
                            left=15,
                        ),

                        content=ft.Text(
                            "",
                            size=20,
                            weight=ft.FontWeight.BOLD,
                            color=Colors.TEXT_COLOR.value,
                        ),
                    ),

                    ft.Container(height=20),

                    *self.buttons,
                ],
            ),
        )

        self.main_content = ft.AnimatedSwitcher(

            content=self.get_page_content(0),

            transition=ft.AnimatedSwitcherTransition.SCALE,

            duration=150,
            reverse_duration=100,

            switch_in_curve=ft.AnimationCurve.EASE_OUT_CUBIC,
            switch_out_curve=ft.AnimationCurve.EASE_IN_CUBIC,

            expand=True,
        )

        self.main = ft.Container(
            expand=True,

            bgcolor=Colors.MAIN_COLOR.value,

            padding=30,

            content=self.main_content,
        )

        self.quick_view_text_field = ft.TextField(

            expand=True,
            multiline=True,
            read_only=True,
            min_lines=1,
            max_lines=None,
            border=ft.InputBorder.NONE,
            bgcolor=Colors.INPUT_COLOR.value,
            color=Colors.TEXT_COLOR.value,
            text_style=ft.TextStyle(size=14),
            content_padding=ft.Padding.all(15),
        )

        self.layout = ft.Row(
            expand=True,

            spacing=0,

            controls=[
                self.sidebar,
                self.main,
            ],
        )

        self.page.add(self.layout)

    def create_sidebar_button(self, index: int, text: str, icon: ft.Icon) -> ft.Container:
        """
         This method creates a sidebar button.
        :param index: The button index to show if this button is selected.
        :param text: The name of button.
        :param icon: The icon show in button.
        :return: Container object.
        """

        is_selected = (index == self.selected_index)

        return ft.Container(

            height=66,

            border_radius=30,

            bgcolor=(
                Colors.ACTIVE_COLOR.value
                if is_selected
                else Colors.BUTTON_COLOR.value
            ),

            padding=ft.Padding.only(
                left=14,
                right=14,
            ),

            animate=ft.Animation(
                duration=400,
                curve=ft.AnimationCurve.EASE_OUT,
            ),

            offset=ft.Offset(
                0.035 if is_selected else 0,
                0,
            ),

            ink=True,

            on_click=lambda e, i=index:
            self.select_button(i),

            content=ft.Row(

                spacing=12,

                vertical_alignment=
                ft.CrossAxisAlignment.CENTER,

                controls=[

                    ft.Icon(
                        icon,
                        size=21,
                        color=Colors.ICON_COLOR.value,
                    ),

                    ft.Text(
                        text,
                        size=14,
                        color=Colors.TEXT_COLOR.value,

                        weight=(
                            ft.FontWeight.BOLD
                            if is_selected
                            else ft.FontWeight.NORMAL
                        ),
                    ),
                ],
            ),
        )

    def select_button(self, index: int) -> None:
        """
        Changes the font and color when it was selected and change the value of
        selected_index to current button index .
        :param index: The button index to change.
        :return: None
        """

        if index == self.selected_index:
            return

        self.selected_index = index

        for i, button in enumerate(self.buttons):
            text = button.content.controls[1]

            if i == index:
                button.bgcolor = Colors.ACTIVE_COLOR.value
                button.offset = ft.Offset(0.035, 0)
                text.weight = ft.FontWeight.BOLD
            else:
                button.bgcolor = Colors.BUTTON_COLOR.value
                button.offset = ft.Offset(0, 0)
                text.weight = ft.FontWeight.NORMAL

            button.update()

        self.main_content.content = (self.get_page_content(index))

        self.main_content.update()

    def get_page_content(self, index: int) -> Union[ft.Container, ft.Row, ft.Column]:
        """
        It returns the page content according to index .
        :param index: the index of page.
        :return: Union[ft.Container, ft.Row, ft.Column]
        """

        if index == 0:
            return self.home_page()

        if index == 1:
            return self.quick_view_page()

        if index == 2:
            return self.how_to_use_page()

        if index == 3:
            return self.settings_page()

    def home_page(self) -> ft.Column:
        """
        loads tabs from the disk only once (first time), then creates the home page content
        [ tabs, action bar], in tabs file name == tab name
        :return: ft.Column
        """

        if not self.tabs:
            self.load_tabs_from_disk()

        self.selected_tab = 0

        self.tab_content = ft.AnimatedSwitcher(

            content=self.create_tab_content(0),

            transition=ft.AnimatedSwitcherTransition.FADE,

            duration=100,

            switch_in_curve=ft.AnimationCurve.EASE_OUT,

            switch_out_curve=ft.AnimationCurve.EASE_IN,

            expand=True,
        )

        self.action_bar = self.create_action_bar()

        self.tabs_row = ft.Row(
            spacing=8,

            scroll=ft.ScrollMode.AUTO,

            vertical_alignment=
            ft.CrossAxisAlignment.CENTER,
        )

        self.refresh_tabs(update=False)

        return ft.Column(

            expand=True,

            spacing=15,

            controls=[

                ft.Container(
                    height=55,

                    padding=ft.Padding.only(
                        left=5,
                        right=5,
                    ),

                    content=self.tabs_row,
                ),

                self.tab_content,

                self.action_bar,
            ],
        )

    def create_action_bar(self) -> ft.Container:
        """
        Creates action bar content and add [LockAll, UnlockAll, Reveres, SendALL] button's to action bar
        and give to button's their function.
        :return: ft.Container
        """

        lock_all_button = ft.Button(
            "Lock All",
            icon=ft.Icons.LOCK,
            width=110,
            height=40,

            style=ft.ButtonStyle(
                color=Colors.TEXT_COLOR.value,

                bgcolor=Colors.LOCK_ALL.value,

                shape=ft.RoundedRectangleBorder(
                    radius=10,
                ),

                padding=ft.Padding.symmetric(
                    horizontal=16,
                ),
            ),

            on_click=self.lock_all,
        )

        unlock_all_button = ft.Button(
            "Unlock All",
            icon=ft.Icons.LOCK_OPEN,
            width=130,
            height=40,

            style=ft.ButtonStyle(
                color=Colors.TEXT_COLOR.value,

                bgcolor=Colors.UNLOCK_ALL.value,

                shape=ft.RoundedRectangleBorder(
                    radius=10,
                ),

                padding=ft.Padding.symmetric(
                    horizontal=16,
                ),
            ),

            on_click=self.unlock_all,

        )

        reverse_button = ft.Button(
            "Reverse",
            icon=ft.Icons.SYNC,
            width=110,
            height=40,

            style=ft.ButtonStyle(
                color=Colors.TEXT_COLOR.value,

                bgcolor=Colors.REVERSE.value,

                shape=ft.RoundedRectangleBorder(
                    radius=10,
                ),

                padding=ft.Padding.symmetric(
                    horizontal=16,
                ),
            ),

            on_click=self.reverse_locks,
        )

        send_all_button = ft.Button(
            "Send All",
            icon=ft.Icons.SEND,
            width=120,
            height=40,
            style=ft.ButtonStyle(
                color=Colors.TEXT_COLOR.value,
                bgcolor=Colors.SEND_ALL.value,
                shape=ft.RoundedRectangleBorder(
                    radius=10,
                ),
                padding=ft.Padding.symmetric(
                    horizontal=16,
                ),

            ),
            on_click=self.send_all_click,

        )

        return ft.Container(

            width=530,
            height=64,

            alignment=ft.Alignment.CENTER,

            bgcolor=Colors.TAB_COLOR.value,

            border=ft.Border.all(
                1,
                Colors.TAB_ACTIVE_COLOR.value,
            ),

            border_radius=14,

            padding=ft.Padding.symmetric(
                horizontal=12,
            ),

            content=ft.Row(

                alignment=ft.MainAxisAlignment.CENTER,

                spacing=8,

                controls=[
                    lock_all_button,
                    unlock_all_button,
                    reverse_button,
                    send_all_button,
                ],
            ),
        )

    async def send_all_click(self, e=None) -> None:
        """
        Send all unlocked msg in selected tab only, shows an error message if some failed.
        :return: None
        """

        if self.is_sending:
            self.show_message("Another sending is still running, please wait")
            return

        self.is_sending = True
        tab = self.tabs[self.selected_tab]

        try:
            failed = await send_whatsapp_multi_messages(tab["rows"])
        except Exception as ex:
            self.show_message(f"Failed to send messages: {ex}")
            return
        finally:
            self.is_sending = False

            if tab in self.tabs:
                self.write_tab_file(tab)

        if failed:
            self.show_message("Failed: " + ", ".join(failed))

        self.update_quick_view()

    def create_tab_content(self, tab_index: int) -> ft.Column:
        """
        Create tab content if file manually changed reset data in tool then create add student button and student row,
        add them to home page .
        :param tab_index: The index of tab.
        :return: ft.Column
        """
        try:
            tab = self.tabs[tab_index]
        except IndexError:
            shutil.rmtree('tabs_data', ignore_errors=True)
            self.ensure_data_dir()
            self.load_tabs_from_disk()
            if tab_index >= len(self.tabs):
                tab_index = 0
            tab = self.tabs[tab_index]

        self.lock_buttons = []

        controls = []

        for row_index in range(len(tab["rows"])):
            controls.append(self.create_student_row(tab_index, row_index))

        add_student_button = ft.Container(

            height=48,

            border_radius=12,

            bgcolor=Colors.TAB_COLOR.value,

            alignment=ft.Alignment.CENTER,

            ink=True,

            on_click=lambda e:
            self.add_student(tab_index),

            content=ft.Row(

                alignment=
                ft.MainAxisAlignment.CENTER,

                spacing=8,

                controls=[

                    ft.Icon(
                        ft.Icons.ADD,
                        size=20,
                        color=Colors.ICON_COLOR.value,
                    ),

                    ft.Text(
                        "Add Student",
                        size=14,
                        color=Colors.TEXT_COLOR.value,
                    ),
                ],
            ),
        )

        controls.append(add_student_button)

        return ft.Column(

            expand=True,

            scroll=ft.ScrollMode.AUTO,

            spacing=8,

            controls=controls,
        )

    def create_student_row(self, tab_index: int, row_index: int) -> ft.Container:
        """
        Create student row add text field to row , each data input updated in row data
        :param tab_index:  The index of tab.
        :param row_index:  the index of row.
        :return: ft.Container
        """

        row_data = self.tabs[tab_index]["rows"][row_index]

        async def on_send(e):
            await self.send_student(tab_index, row_index)

        student_name = ft.TextField(

            value=row_data["student_name"],

            hint_text="Student Name",

            border=ft.InputBorder.NONE,

            bgcolor=Colors.INPUT_COLOR.value,

            color=Colors.TEXT_COLOR.value,

            hint_style=ft.TextStyle(color="#9B96B5"),

            height=42,

            content_padding=ft.Padding.symmetric(horizontal=12),

            expand=True,

            on_change=lambda e:
            self.update_row_data(tab_index, row_index, "student_name", e.control.value, ),
        )

        parent_number = ft.TextField(

            value=row_data["parent_number"],

            hint_text="Parent No.",

            border=ft.InputBorder.NONE,

            bgcolor=Colors.INPUT_COLOR.value,

            color=Colors.TEXT_COLOR.value,

            hint_style=ft.TextStyle(
                color="#9B96B5",
            ),

            height=42,

            content_padding=ft.Padding.symmetric(
                horizontal=12,
            ),

            expand=True,

            on_change=lambda e: self.update_row_data(tab_index, row_index, "parent_number", e.control.value))

        message = ft.TextField(

            value=row_data["message"],

            hint_text="Message",
            multiline=True,
            shift_enter=True,
            min_lines=1,
            max_lines=4,

            border=ft.InputBorder.NONE,

            bgcolor=Colors.INPUT_COLOR.value,

            color=Colors.TEXT_COLOR.value,

            hint_style=ft.TextStyle(
                color="#9B96B5",
            ),

            content_padding=ft.Padding.symmetric(
                horizontal=12,
                vertical=11,
            ),

            expand=True,

            on_change=lambda e: self.update_row_data(tab_index, row_index, "message", e.control.value, ))

        code_text = ft.TextField(
            value=row_data["code"],

            hint_text="code",

            border=ft.InputBorder.NONE,

            bgcolor=Colors.INPUT_COLOR.value,

            color=Colors.TEXT_COLOR.value,

            hint_style=ft.TextStyle(
                color="#9B96B5",
            ),

            height=42,

            content_padding=ft.Padding.symmetric(
                horizontal=12,
            ),
            expand=True,
            on_change=lambda e: self.update_row_data(tab_index, row_index, "code", e.control.value))

        code_container = ft.Container(

            width=90,

            height=42,

            alignment=ft.Alignment.CENTER,

            content=code_text,
        )

        lock_button = ft.IconButton(

            icon=(
                ft.Icons.LOCK
                if row_data["locked"]
                else ft.Icons.LOCK_OPEN_OUTLINED
            ),

            icon_size=19,

            icon_color=Colors.ICON_COLOR.value,

            tooltip=(
                "Unlock"
                if row_data["locked"]
                else "Lock"
            ),

            on_click=lambda e: self.toggle_row_lock(tab_index, row_index, e.control),
        )

        self.lock_buttons.append(lock_button)

        row_container = ft.Container(
            bgcolor=Colors.ROW_COLOR.value,
            border_radius=12,

            padding=ft.Padding.only(
                left=10,
                right=10,
                top=8,
                bottom=8,
            ),

            content=ft.Row(

                spacing=8,

                vertical_alignment=
                ft.CrossAxisAlignment.CENTER,

                controls=[
                    lock_button,

                    ft.IconButton(

                        icon=ft.Icons.CLOSE,

                        icon_size=18,

                        icon_color=Colors.ICON_COLOR.value,

                        tooltip="Delete student",

                        on_click=lambda e: self.delete_student(tab_index, row_index),
                    ),

                    ft.Container(
                        expand=True,

                        content=student_name,
                    ),

                    ft.Container(
                        expand=True,

                        content=parent_number,
                    ),

                    ft.Container(
                        expand=True,

                        content=message,
                    ),

                    code_container,

                    ft.Button(

                        "Send",

                        height=42,

                        style=ft.ButtonStyle(

                            bgcolor="#4C456F",

                            color=Colors.TEXT_COLOR.value,

                            shape=
                            ft.RoundedRectangleBorder(
                                radius=10,
                            ),
                        ),

                        on_click=on_send,
                    ),
                ],
            ),
        )

        return row_container

    def toggle_row_lock(self, tab_index, row_index, lock_button):
        """
        Toggle the lock of one student row and update only its lock icon.
        :param tab_index: the index of the tab.
        :param row_index: the index of the row.
        :param lock_button: the lock button control to update.
        :return: None
        """

        row_data = self.tabs[tab_index]["rows"][row_index]

        row_data["locked"] = not row_data["locked"]

        lock_button.icon = (
            ft.Icons.LOCK
            if row_data["locked"]
            else ft.Icons.LOCK_OPEN_OUTLINED
        )

        lock_button.tooltip = (
            "Unlock"
            if row_data["locked"]
            else "Lock"
        )

        self.save_tab(tab_index)

        lock_button.update()

    def set_all_locks(self, fn) -> None:
        """
        Change the lock state of every row in the selected tab using fn(old_state) -> new_state,
        and update only the lock icons (no rebuild of the rows).
        :param fn: function that takes the old locked value and returns the new one.
        :return: None
        """

        rows = self.tabs[self.selected_tab]["rows"]

        for row_data, button in zip(rows, self.lock_buttons):
            row_data["locked"] = fn(row_data["locked"])

            button.icon = (
                ft.Icons.LOCK
                if row_data["locked"]
                else ft.Icons.LOCK_OPEN_OUTLINED
            )

            button.tooltip = "Unlock" if row_data["locked"] else "Lock"

        self.save_tab(self.selected_tab)

        self.tab_content.update()

    def lock_all(self) -> None:
        """
        Lock all student row's in the selected tab only.
        :return: None
        """

        self.set_all_locks(lambda old: True)

    def unlock_all(self) -> None:
        """
        Unlock all student row's in the selected tab only.
        :return: None
        """

        self.set_all_locks(lambda old: False)

    def reverse_locks(self) -> None:
        """
        Reverse lock state in selected tab only.
        :return: None
        """

        self.set_all_locks(lambda old: not old)

    def add_student(self, tab_index: int) -> None:
        """
        Add student row to tab index is tab_index (adds only the new row, no full rebuild).
        :param tab_index: The index of the tab to add student row to it.
        :return: None
        """

        rows = self.tabs[tab_index]["rows"]

        rows.append({
            "student_name": "",
            "parent_number": "",
            "message": "",
            "sent": False,
            "locked": False,
            "code": "",
        })

        self.save_tab(tab_index)

        if tab_index == self.selected_tab:
            column = self.tab_content.content

            column.controls.insert(
                len(rows) - 1,
                self.create_student_row(tab_index, len(rows) - 1),
                )

            column.update()

    def delete_student(self, tab_index: int, row_index: int) -> None:
        """
        Delete the student row when clicked on 'x' button .
        :param tab_index: the index of the tab to del. student row from it.
        :param row_index: the index of the row to delete.
        :return: None
        """

        rows = self.tabs[tab_index]["rows"]

        if row_index < len(rows):
            rows.pop(row_index)

        self.save_tab(tab_index)

        if tab_index == self.selected_tab:
            self.tab_content.content = (
                self.create_tab_content(
                    tab_index
                )
            )

            self.tab_content.update()

    def update_row_data(self, tab_index: int, row_index: int, key: str, value: str) -> None:
        """
        Update the row info. when data in TextBox change.
        :param tab_index: the index of the tab to update.
        :param row_index: the index of the row to update.
        :param key: the name of dict key to update.
        :param value: the new value to update it as new value.
        :return: None
        """

        self.tabs[tab_index]["rows"][row_index][key] = value

        self.save_tab(tab_index)

    def refresh_current_tab(self):

        self.tab_content.content = (
            self.create_tab_content(
                self.selected_tab
            )
        )

        self.tab_content.update()

    async def send_student(self, tab_index: int, row_index: int) -> None:
        """
        send a student message to the selected student row only.
        :param tab_index: the index of the tab the row of student in it.
        :param row_index: the index of the row to send the message to it.
        :return: None
        """

        if self.is_sending:
            self.show_message("Another sending is still running, please wait")
            return

        row_data = self.tabs[tab_index]["rows"][row_index]

        if row_data["locked"]:
            self.show_message("This student is locked")
            return

        if len(row_data["parent_number"]) != 11:
            self.show_message("Parent number must be 11 digits")
            return

        if not row_data["message"]:
            self.show_message("Message is empty")
            return

        self.is_sending = True

        try:
            ok = await send_whatsapp_message(
                row_data["locked"],
                row_data["parent_number"],
                row_data["message"],
                row_data["student_name"],
                row_data["code"],
            )
        except Exception as e:
            self.show_message(f"Failed to send message: {e}")
            return
        finally:
            self.is_sending = False

        row_data["sent"] = ok

        self.save_tab(tab_index)

        if not ok:
            self.show_message("Failed to send message")

        self.update_quick_view()

    def show_message(self, text: str):
        """
        Shows a floating SnackBar message to the user (only one SnackBar stays in the overlay).
        :param text: the message to display
        :return: None
        """

        if self.snack is not None and self.snack in self.page.overlay:
            self.page.overlay.remove(self.snack)

        self.snack = ft.SnackBar(
            content=ft.Text(text, color=Colors.TEXT_COLOR.value),
            bgcolor=Colors.RED_COLOR.value,
        )

        self.page.overlay.append(self.snack)
        self.snack.open = True
        self.page.update()

    def refresh_tabs(self, update: bool = True) -> None:
        """
        Creates tabs button, 'x' button to del tabs ,
        '+' button to add student row and pencil icon to rename tab
        :param update: if true call tabs_row.update() to refresh ui else pass
        :return: None
        """

        controls = []

        for index, tab in enumerate(self.tabs):

            is_selected = (index == self.selected_tab)

            tab_button = ft.Container(

                height=42,

                padding=ft.Padding.only(left=16, right=6),

                border_radius=12,

                bgcolor=(Colors.TAB_ACTIVE_COLOR.value if is_selected else Colors.TAB_COLOR.value),

                animate=ft.Animation(duration=150, curve=ft.AnimationCurve.EASE_OUT),

                ink=True,

                on_click=lambda e, i=index: self.select_tab(i),

                content=ft.Row(

                    spacing=6,

                    vertical_alignment=ft.CrossAxisAlignment.CENTER,

                    controls=[

                        ft.Text(
                            tab["name"],

                            size=14,

                            color=Colors.TEXT_COLOR.value,

                            weight=(ft.FontWeight.BOLD if is_selected else ft.FontWeight.NORMAL),
                        ),

                        # Rename
                        ft.IconButton(

                            icon=ft.Icons.EDIT_OUTLINED,

                            icon_size=15,

                            icon_color=Colors.ICON_COLOR.value,

                            width=25,

                            height=25,

                            padding=0,

                            tooltip="Rename",

                            on_click=lambda e, i=index:
                            self.rename_tab(i),
                        ),

                        # Delete
                        ft.IconButton(

                            icon=ft.Icons.CLOSE,

                            icon_size=15,

                            icon_color=Colors.ICON_COLOR.value,

                            width=25,

                            height=25,

                            padding=0,

                            tooltip="Delete",

                            on_click=lambda e, i=index:
                            self.delete_tab(i),
                        ),
                    ],
                ),
            )

            controls.append(tab_button)

        add_button = ft.Container(

            width=42,

            height=42,

            border_radius=12,

            bgcolor=Colors.TAB_COLOR.value,

            alignment=ft.Alignment.CENTER,

            ink=True,

            tooltip="Add Tab",

            on_click=self.add_tab,

            content=ft.Icon(
                ft.Icons.ADD,
                size=21,
                color=Colors.ICON_COLOR.value,
            ),
        )

        controls.append(add_button)

        self.tabs_row.controls = controls

        if update:
            self.tabs_row.update()

    def select_tab(self, index):

        if index == self.selected_tab:
            return

        self.selected_tab = index

        self.tab_content.content = (
            self.create_tab_content(index)
        )

        self.refresh_tabs()

        self.tab_content.update()

    def add_tab(self) -> None:
        """
        Create a new tab use when click on '+' tab button .
        :return: None
        """

        number = len(self.tabs) + 1

        new_name = f"Tab {number}"

        existing_names = {t["name"] for t in self.tabs}

        while new_name in existing_names:
            number += 1

            new_name = f"Tab {number}"

        new_tab: Tab = {"name": new_name, "rows": []}

        self.tabs.append(new_tab)

        self.write_tab_file(new_tab)

        self.selected_tab = len(self.tabs) - 1

        self.tab_content.content = (
            self.create_tab_content(
                self.selected_tab
            )
        )

        self.refresh_tabs()

        self.tab_content.update()

    def rename_tab(self, index: int) -> None:
        """
        Renames tab name when click on pencil button show dialog to type a new name on it.
        :param index: the index of the tab to rename.
        :return: None
        """

        name_field = ft.TextField(

            value=self.tabs[index]["name"],

            autofocus=True,

            label="Tab name",
        )

        dialog = ft.AlertDialog(

            title=ft.Text(
                "Rename Tab"
            ),

            content=name_field,

            actions=[

                ft.TextButton(

                    "Cancel",

                    on_click=lambda e:
                    self.close_dialog(dialog),
                ),

                ft.TextButton(

                    "Save",

                    on_click=lambda e:
                    self.save_tab_name(
                        index,
                        name_field,
                        dialog,
                    ),
                ),
            ],
        )

        self.page.show_dialog(dialog)

    def save_tab_name(self, index, name_field: ft.TextField, dialog: ft.AlertDialog) -> None:
        """
        Make sure when rename a tab file name will be safe no collision will happen and saving it .
        :param index: the index of the tab to save.
        :param name_field: name field of the tab to save.
        :param dialog: the dialog to show.
        :return: None
        """

        new_name = (name_field.value or "").strip()

        if not new_name:
            return

        old_name = self.tabs[index]["name"]

        other_names = {
            Gui.safe_filename(t["name"])
            for i, t in enumerate(self.tabs)
            if i != index
        }

        if Gui.safe_filename(new_name) in other_names:
            name_field.error = "This name is already used by another tab"

            name_field.update()

            return

        if new_name != old_name:
            self.rename_tab_file(old_name, new_name)

            self.tabs[index]["name"] = new_name

        dialog.open = False

        self.page.update()

        self.refresh_tabs()

    def close_dialog(self, dialog: ft.AlertDialog) -> None:
        """
        this method close dialog sent .
        :param dialog: the AlertDialog instance
        :return: none
        """
        dialog.open = False
        self.page.update()

    def delete_tab(self, index: int) -> None:
        """
        this method del tab when click on "X" button and can't del. last tab and remove file of tab .
        :param index: index of tab to delete
        :return: None
        """

        if len(self.tabs) == 1:
            return

        removed_tab = self.tabs.pop(index)

        self.delete_tab_file(removed_tab)

        if index < self.selected_tab:

            self.selected_tab -= 1

        elif index == self.selected_tab:

            if self.selected_tab >= len(self.tabs):
                self.selected_tab = (
                        len(self.tabs) - 1
                )

        self.tab_content.content = (
            self.create_tab_content(
                self.selected_tab
            )
        )

        self.refresh_tabs()

        self.tab_content.update()

    def quick_view_page(self) -> ft.Container:
        """
        this method create quick view page a text field of sending msg history.
        :return: ft.Container
        """

        self.update_quick_view()

        return ft.Container(

            expand=True,

            alignment=ft.Alignment.CENTER,

            content=self.quick_view_text_field,
        )

    def update_quick_view(self) -> None:
        """
        this method update quick view page with the last 300 lines of the sending history.
        :return: None
        """

        try:
            with open('PyWhatKit_DB.txt', 'r', encoding="utf-8") as f:
                text = "".join(deque(f, maxlen=300))
        except Exception:
            text = 'No msg sent yet.....'

        self.quick_view_text_field.value = text

        try:
            self.quick_view_text_field.update()
        except RuntimeError:
            pass

    def how_to_use_page(self) -> ft.Container:
        """
        this method create how to use tool page is
         button when click on it  open how_to_use.md file if it not found will raise snack bar
        :return: ft.Container
        """

        return ft.Container(

            expand=True,

            content=ft.Column(
                horizontal_alignment=
                ft.CrossAxisAlignment.CENTER,

                alignment=
                ft.MainAxisAlignment.CENTER,

                controls=[

                    ft.Button(
                        "Click Here To Open File",
                        icon=ft.Icons.RESET_TV_SHARP,
                        width=400,
                        height=300,

                        style=ft.ButtonStyle(
                            color=Colors.TEXT_COLOR.value,
                            bgcolor=Colors.BLUE_COLOR.value,
                            shape=ft.RoundedRectangleBorder(
                                radius=10,
                            ),
                            padding=ft.Padding.symmetric(
                                horizontal=16,
                            ),
                        ),

                        on_click=lambda e: self.open_file()
                    ),
                ],
            ),

        )

    def open_file(self) -> None:
        """
        this method is used to open how_to_use.md file if it not found will raise snack bar
        file is not exist.
        :return: None
        """

        current_dir = os.path.dirname(__file__)
        parent_dir = os.path.dirname(current_dir)
        file_path = os.path.join(parent_dir, "assets", "how_to_use_en.md")

        if os.path.exists(file_path):
            os.startfile(file_path)
        else:
            self.show_message('Sorry file not found, error happend, try to return '
                              '"how_to_use_en.md" file to right folder position in "assets folder"')

    def settings_page(self) -> ft.Container:
        """
        this method create settings page content,
        a rest button del all data in tool when click on it with dialog to make's sure.
        :return: ft.Container
        """

        return ft.Container(

            expand=True,

            alignment=ft.Alignment.CENTER,

            content=ft.Column(

                horizontal_alignment=
                ft.CrossAxisAlignment.CENTER,

                alignment=
                ft.MainAxisAlignment.CENTER,

                controls=[
                    ft.Button(
                        'RESET',
                        icon=ft.Icons.RESET_TV_SHARP,
                        width=400,
                        height=300,

                        style=ft.ButtonStyle(
                            color=Colors.TEXT_COLOR.value,
                            bgcolor=Colors.RED_COLOR.value,
                            shape=ft.RoundedRectangleBorder(
                                radius=10,
                            ),
                            padding=ft.Padding.symmetric(
                                horizontal=16,
                            ),
                        ),
                        on_click=lambda e: self.rest_program()
                    )
                ],
            ),
        )

    def rest_program(self) -> None:
        """
        This method reset tool and del all students
        :return: None
        """

        dialog = ft.AlertDialog(
            title=ft.Text('RESET TOOL!'),
            content=ft.Text('Are You Sure to reset tool'),
            actions=[
                ft.TextButton('NO', on_click=lambda e: self.close_dialog(dialog)),
                ft.TextButton('yes', on_click=lambda e: self.reset_all_data(dialog)),
            ],
        )

        self.page.show_dialog(dialog)

    def reset_all_data(self, dialog: ft.AlertDialog) -> None:
        """
        this method reset all data (students, history, WhatsApp session) and close given dialog .
        :return: None
        """

        shutil.rmtree('tabs_data', ignore_errors=True)

        self.tabs = []

        try:
            os.remove('PyWhatKit_DB.txt')
        except OSError:
            pass

        self.close_dialog(dialog)

        if not clear_whatsapp_session():
            self.show_message("WhatsApp session could not be deleted, close the browser and try again")