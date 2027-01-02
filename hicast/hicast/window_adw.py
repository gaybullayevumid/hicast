"""libadwaita window ("window mode"): the same view of the Controller as window.py, in GNOME style.

window.py stays as the fallback for systems without libadwaita 1.4 (see ui.run_ui).
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk, Pango  # noqa: E402

from . import __version__  # noqa: E402

if not hasattr(Adw, "SwitchRow"):
    raise ImportError("libadwaita 1.4 or newer is needed")


class HicastWindow(Adw.ApplicationWindow):
    def __init__(self, app: Gtk.Application, ctl):
        super().__init__(application=app, title="Screen Share")
        self.ctl = ctl
        self._syncing = False
        self._shown_devices: list | None = None
        self._device_rows: list[Adw.ActionRow] = []
        self._device_radios: list[Gtk.CheckButton] = []
        self.set_default_size(420, 740)
        self.set_size_request(340, 320)

        view = Adw.ToolbarView(bottom_bar_style=Adw.ToolbarStyle.RAISED)
        self.set_content(view)

        header = Adw.HeaderBar()
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Search for receivers")
        refresh.connect("clicked", lambda *_: ctl.refresh())
        header.pack_start(refresh)
        view.add_top_bar(header)

        self.update_banner = Adw.Banner(use_markup=False)
        self.update_banner.connect("button-clicked", lambda *_: ctl.update_action())
        view.add_top_bar(self.update_banner)

        page = Adw.PreferencesPage()
        view.set_content(page)

        self.devices_group = Adw.PreferencesGroup(title="Receivers")
        page.add(self.devices_group)

        sound = Adw.PreferencesGroup(title="Sound")
        self.board_rb = self._radio_row(sound, "On the board", "audio-speakers-symbolic")
        self.laptop_rb = self._radio_row(sound, "On the laptop", "computer-symbolic", self.board_rb)
        self.board_rb.connect("toggled", lambda b: self._ui(b.get_active() and ctl.set_sound, "board"))
        self.laptop_rb.connect("toggled", lambda b: self._ui(b.get_active() and ctl.set_sound, "laptop"))
        page.add(sound)

        options = Adw.PreferencesGroup(title="Options")
        self.cursor_row = Adw.SwitchRow(title="Show mouse pointer")
        self.cursor_row.connect("notify::active", lambda r, _p: self._ui(ctl.set_option, "cursor", r.get_active()))
        self.touch_row = Adw.SwitchRow(title="Touch control",
                                       subtitle="Touches on the board control this computer")
        self.touch_row.connect("notify::active", lambda r, _p: self._ui(ctl.set_option, "touch", r.get_active()))
        self.tray_row = Adw.SwitchRow(title="Top bar only (no window)",
                                      subtitle="Open this window again from the top-bar menu")
        self.tray_row.connect("notify::active", lambda r, _p: self._ui(self._set_mode, r.get_active()))
        for row in (self.cursor_row, self.touch_row, self.tray_row):
            options.add(row)
        page.add(options)

        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10, margin_bottom=10,
                         margin_start=12, margin_end=12)
        buttons = Gtk.Box(spacing=8, homogeneous=True)
        self.pause_btn = Gtk.Button(label="Pause")
        self.pause_btn.set_tooltip_text("Freeze the board on your last picture; keep working on the laptop")
        self.pause_btn.connect("clicked", self._on_pause_clicked)
        self.connect_btn = Gtk.Button(label="Connect", hexpand=True)
        self.connect_btn.connect("clicked", self._on_connect_clicked)
        for btn in (self.pause_btn, self.connect_btn):
            btn.add_css_class("pill")
            buttons.append(btn)
        bottom.append(buttons)

        # Status on the left, version in the bottom-right corner.
        footer = Gtk.Box(spacing=12)
        self.status = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, hexpand=True)
        self.version = Gtk.Label(label=f"v{__version__}", valign=Gtk.Align.END)
        for cls in ("dim-label", "caption"):
            self.version.add_css_class(cls)
        footer.append(self.status)
        footer.append(self.version)
        bottom.append(footer)
        view.add_bottom_bar(bottom)

        self.connect("close-request", self._on_close)
        self.sync()

    @staticmethod
    def _radio_row(group: Adw.PreferencesGroup, title: str, icon: str,
                   radio_group: Gtk.CheckButton | None = None) -> Gtk.CheckButton:
        radio = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        if radio_group:
            radio.set_group(radio_group)
        row = Adw.ActionRow(title=title, activatable_widget=radio)
        row.add_prefix(radio)
        row.add_suffix(Gtk.Image(icon_name=icon))
        group.add(row)
        return radio

    def _ui(self, fn, *args) -> None:
        """Run a controller action for a user change (not for our own sync())."""
        if not self._syncing and fn:
            fn(*args)

    # ---- controller -> window
    def _show_devices(self) -> None:
        for row in self._device_rows:
            self.devices_group.remove(row)
        self._device_rows, self._device_radios = [], []
        # Never shown: gives even a single receiver a radio button (not a check box), and holds the
        # selection while no receiver in the list is chosen.
        self._no_device = Gtk.CheckButton()
        for d in self.ctl.devices:
            radio = Gtk.CheckButton(valign=Gtk.Align.CENTER, group=self._no_device)
            radio.connect("toggled", self._on_device_toggled, d)
            row = Adw.ActionRow(use_markup=False, activatable_widget=radio)
            row.set_title(d.name)  # only after use_markup is off: names may contain & or <
            row.add_prefix(radio)
            row.add_suffix(Gtk.Image(icon_name="video-display-symbolic"))
            self._device_radios.append(radio)
            self._device_rows.append(row)
        if not self.ctl.devices:
            row = Adw.ActionRow(title="Searching for receivers…")
            row.add_prefix(Gtk.Spinner(spinning=True))
            self._device_rows.append(row)
        for row in self._device_rows:
            self.devices_group.add(row)

    def sync(self) -> None:
        c = self.ctl
        self._syncing = True
        try:
            devs = [(d.name, d.ip) for d in c.devices]
            if devs != self._shown_devices:
                self._shown_devices = devs
                self._show_devices()
            target = c.target()
            sel = next((i for i, d in enumerate(c.devices) if target in (d.ip, d.name)), None)
            (self._device_radios[sel] if sel is not None else self._no_device).set_active(True)

            (self.board_rb if c.sound() == "board" else self.laptop_rb).set_active(True)
            self.cursor_row.set_active(c.option("cursor"))
            self.touch_row.set_active(c.option("touch"))
            self.tray_row.set_active(c.mode() == "tray")
            self.tray_row.set_sensitive(c.tray_available)

            live = c.streaming()
            self.connect_btn.set_label("Disconnect" if live else "Connect")
            for cls in ("suggested-action", "destructive-action"):
                self.connect_btn.remove_css_class(cls)
            self.connect_btn.add_css_class("destructive-action" if live else "suggested-action")
            self.connect_btn.set_sensitive(live or bool(target))
            self.pause_btn.set_visible(live)
            self.pause_btn.set_label("Resume" if c.paused else "Pause")
            if c.paused:
                self.pause_btn.add_css_class("suggested-action")
            else:
                self.pause_btn.remove_css_class("suggested-action")
            self.status.set_text(c.status)
            self.update_banner.set_title(c.update_label())
            self.update_banner.set_button_label({"available": "Update", "ready": "Restart",
                                                 "error": "Retry"}.get(c.update_state))
            self.update_banner.set_revealed(bool(c.update_state))
        finally:
            self._syncing = False

    # ---- window -> controller
    def _on_device_toggled(self, radio: Gtk.CheckButton, dev) -> None:
        if radio.get_active():
            self._ui(self.ctl.set_target, dev)

    def _on_pause_clicked(self, _btn) -> None:
        if self.ctl.paused:
            self.ctl.toggle_pause()
            return
        # Get the window out of the picture first, then freeze on the screen behind it.
        self.minimize()
        GLib.timeout_add(700, lambda: (self.ctl.toggle_pause(from_past=False), False)[1])

    def _on_connect_clicked(self, _btn) -> None:
        if self.ctl.streaming():
            self.ctl.disconnect()
        else:
            self.ctl.connect()

    def _set_mode(self, tray_only: bool) -> None:
        self.ctl.set_mode("tray" if tray_only else "window")
        if tray_only:
            self.set_visible(False)  # from now on hicast lives in the top bar only

    def show_window(self) -> None:
        self.set_visible(True)
        self.present()

    def _on_close(self, *_a) -> bool:
        if self.ctl.tray_available:
            self.set_visible(False)  # keep mirroring; the top-bar menu stays
            return True
        self.ctl.quit_cb()  # no top bar to come back to: closing the window quits
        return True
