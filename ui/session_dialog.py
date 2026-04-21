import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk


class SessionDialog(Gtk.Dialog):
    def __init__(self, parent, title="Nova Sessão", session=None, folders=None):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_default_size(420, 380)
        self.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OK, Gtk.ResponseType.OK,
        )
        self.set_default_response(Gtk.ResponseType.OK)

        self.folders = folders or []
        self._build_ui(session)

    def _build_ui(self, session):
        box = self.get_content_area()
        box.set_spacing(6)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(16)
        box.set_margin_end(16)

        grid = Gtk.Grid(row_spacing=8, column_spacing=12)
        box.pack_start(grid, True, True, 0)

        def lbl(text):
            l = Gtk.Label(label=text, xalign=1)
            return l

        def entry(placeholder=""):
            e = Gtk.Entry()
            e.set_placeholder_text(placeholder)
            e.set_hexpand(True)
            return e

        # Name
        grid.attach(lbl("Nome:"), 0, 0, 1, 1)
        self.name_entry = entry("Ex: Servidor Web PRD")
        grid.attach(self.name_entry, 1, 0, 2, 1)

        # Protocol
        grid.attach(lbl("Protocolo:"), 0, 1, 1, 1)
        self.proto_combo = Gtk.ComboBoxText()
        self.proto_combo.append_text("SSH")
        self.proto_combo.append_text("RDP")
        self.proto_combo.set_active(0)
        self.proto_combo.connect("changed", self._on_proto_changed)
        grid.attach(self.proto_combo, 1, 1, 2, 1)

        # Host
        grid.attach(lbl("Host / IP:"), 0, 2, 1, 1)
        self.host_entry = entry("192.168.1.1")
        grid.attach(self.host_entry, 1, 2, 2, 1)

        # Port
        grid.attach(lbl("Porta:"), 0, 3, 1, 1)
        self.port_entry = entry("22")
        self.port_entry.set_hexpand(False)
        self.port_entry.set_width_chars(8)
        grid.attach(self.port_entry, 1, 3, 1, 1)

        # Username
        grid.attach(lbl("Usuário:"), 0, 4, 1, 1)
        self.user_entry = entry("root")
        grid.attach(self.user_entry, 1, 4, 2, 1)

        # Password
        grid.attach(lbl("Senha:"), 0, 5, 1, 1)
        self.pass_entry = entry("(opcional)")
        self.pass_entry.set_visibility(False)
        self.pass_entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        grid.attach(self.pass_entry, 1, 5, 2, 1)

        # Private key (SSH only)
        grid.attach(lbl("Chave SSH:"), 0, 6, 1, 1)
        key_box = Gtk.Box(spacing=4)
        self.key_entry = entry("~/.ssh/id_rsa  (opcional)")
        key_box.pack_start(self.key_entry, True, True, 0)
        self.key_btn = Gtk.Button(label="…")
        self.key_btn.connect("clicked", self._browse_key)
        key_box.pack_start(self.key_btn, False, False, 0)
        grid.attach(key_box, 1, 6, 2, 1)
        self.key_row_label = lbl("Chave SSH:")
        self.key_row_widgets = [self.key_entry, self.key_btn]

        # Folder
        grid.attach(lbl("Pasta:"), 0, 7, 1, 1)
        self.folder_combo = Gtk.ComboBoxText()
        self.folder_combo.append_text("(raiz)")
        self._folder_ids = [None]
        for (fid, fname, fparent) in self.folders:
            self.folder_combo.append_text(fname)
            self._folder_ids.append(fid)
        self.folder_combo.set_active(0)
        grid.attach(self.folder_combo, 1, 7, 2, 1)

        # Fill existing session data
        if session:
            sid, name, proto, host, port, username, password, private_key, folder_id, extra = session
            self.name_entry.set_text(name or "")
            self.proto_combo.set_active(0 if proto == "SSH" else 1)
            self.host_entry.set_text(host or "")
            self.port_entry.set_text(str(port))
            self.user_entry.set_text(username or "")
            self.pass_entry.set_text(password or "")
            self.key_entry.set_text(private_key or "")
            # Select folder
            if folder_id and folder_id in self._folder_ids:
                self.folder_combo.set_active(self._folder_ids.index(folder_id))

        self._on_proto_changed(self.proto_combo)
        box.show_all()

    def _on_proto_changed(self, combo):
        is_ssh = combo.get_active_text() == "SSH"
        current_port = self.port_entry.get_text()
        if current_port in ("22", "3389", ""):
            self.port_entry.set_text("22" if is_ssh else "3389")
        for w in self.key_row_widgets:
            w.set_sensitive(is_ssh)

    def _browse_key(self, btn):
        dialog = Gtk.FileChooserDialog(
            title="Selecionar chave SSH",
            parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                           Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        home = os.path.expanduser("~/.ssh")
        if os.path.exists(home):
            dialog.set_current_folder(home)
        if dialog.run() == Gtk.ResponseType.OK:
            self.key_entry.set_text(dialog.get_filename())
        dialog.destroy()

    def get_data(self):
        idx = self.folder_combo.get_active()
        folder_id = self._folder_ids[idx] if idx >= 0 else None
        try:
            port = int(self.port_entry.get_text())
        except ValueError:
            port = 22
        return {
            "name": self.name_entry.get_text().strip(),
            "protocol": self.proto_combo.get_active_text(),
            "host": self.host_entry.get_text().strip(),
            "port": port,
            "username": self.user_entry.get_text().strip(),
            "password": self.pass_entry.get_text(),
            "private_key": self.key_entry.get_text().strip(),
            "folder_id": folder_id,
        }


import os
