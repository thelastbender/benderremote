import gi
import os
import subprocess
import threading

gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Gdk, GLib, Vte, GdkPixbuf, Pango

from db import database as db
from ui.session_dialog import SessionDialog
from importers import mobaxterm
from version import VERSION, APP_NAME


# ── Tree column constants ────────────────────────────────
COL_NAME     = 0
COL_TYPE     = 1   # 'folder' | 'session'
COL_ID       = 2
COL_PROTOCOL = 3
COL_HOST     = 4
COL_ICON     = 5


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=f"{APP_NAME} v{VERSION}")
        self.set_default_size(1200, 750)
        # Use custom icon
        import os
        icon_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "icon.png")
        if os.path.exists(icon_path):
            self.set_icon_from_file(icon_path)
        else:
            self.set_icon_name("benderremote")

        db.init_db()

        self._build_ui()
        self._load_tree()
        self.show_all()
        self._welcome()

    # ── UI Construction ──────────────────────────────────

    def _build_ui(self):
        # Header bar
        hbar = Gtk.HeaderBar(show_close_button=True, title=f"{APP_NAME}", subtitle=f"v{VERSION}")
        self.set_titlebar(hbar)

        btn_new = Gtk.Button(label="＋ Sessão")
        btn_new.connect("clicked", self._on_new_session)
        hbar.pack_start(btn_new)

        btn_folder = Gtk.Button(label="📁 Pasta")
        btn_folder.connect("clicked", self._on_new_folder)
        hbar.pack_start(btn_folder)

        btn_import = Gtk.Button(label="⬇ Importar")
        btn_import.connect("clicked", self._on_import)
        hbar.pack_end(btn_import)

        # Main paned
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.add(paned)

        # ── Left panel: search + session tree ──
        left_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        left_box.set_size_request(260, -1)

        # Search above the tree
        self.search_entry = Gtk.SearchEntry(placeholder_text="Buscar sessão…")
        self.search_entry.set_margin_start(6)
        self.search_entry.set_margin_end(6)
        self.search_entry.set_margin_top(6)
        self.search_entry.connect("search-changed", self._on_search)
        left_box.pack_start(self.search_entry, False, False, 0)

        self.tree_store = Gtk.TreeStore(str, str, int, str, str, str)
        self.tree_filter = self.tree_store.filter_new()
        self.tree_filter.set_visible_func(self._tree_visible_func)

        self.tree_view = Gtk.TreeView(model=self.tree_filter)
        self.tree_view.set_headers_visible(False)
        self.tree_view.connect("row-activated", self._on_row_activated)
        self.tree_view.connect("button-press-event", self._on_tree_click)

        col = Gtk.TreeViewColumn("Sessões")
        icon_cell = Gtk.CellRendererPixbuf()
        text_cell = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        col.pack_start(icon_cell, False)
        col.pack_start(text_cell, True)
        col.add_attribute(icon_cell, "icon-name", COL_ICON)
        col.add_attribute(text_cell, "text", COL_NAME)
        self.tree_view.append_column(col)

        scroll_tree = Gtk.ScrolledWindow()
        scroll_tree.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll_tree.add(self.tree_view)
        left_box.pack_start(scroll_tree, True, True, 0)

        paned.pack1(left_box, False, False)

        # ── Right panel: notebook with terminals ──
        right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.notebook.set_show_border(False)
        right_box.pack_start(self.notebook, True, True, 0)

        paned.pack2(right_box, True, True)
        paned.set_position(260)

    # ── Tree state save/restore ──────────────────────────

    def _save_expanded_paths(self):
        """Returns a set of folder IDs that are currently expanded."""
        expanded = set()
        def collect(model, path, it):
            if self.tree_view.row_expanded(path):
                row_type = model.get_value(it, COL_TYPE)
                row_id   = model.get_value(it, COL_ID)
                if row_type == "folder":
                    expanded.add(row_id)
        self.tree_filter.foreach(collect)
        return expanded

    def _restore_expanded_paths(self, expanded_ids):
        """Re-expands folders whose IDs are in expanded_ids."""
        if not expanded_ids:
            return
        def expand(model, path, it):
            row_type = model.get_value(it, COL_TYPE)
            row_id   = model.get_value(it, COL_ID)
            if row_type == "folder" and row_id in expanded_ids:
                self.tree_view.expand_row(path, False)
        self.tree_filter.foreach(expand)

    # ── Tree Loading ─────────────────────────────────────

    def _load_tree(self, preserve_state=False):
        # Save expanded state before reload
        expanded_ids = self._save_expanded_paths() if preserve_state else set()

        self.tree_store.clear()
        folders = db.get_all_folders()

        folder_iters = {}
        folder_map = {f[0]: f for f in folders}

        def insert_folder(fid):
            if fid in folder_iters:
                return folder_iters[fid]
            _, name, parent_id = folder_map[fid]
            if parent_id and parent_id in folder_map:
                parent_iter = insert_folder(parent_id)
            else:
                parent_iter = None
            it = self.tree_store.append(parent_iter, [name, "folder", fid, "", "", "folder"])
            folder_iters[fid] = it
            return it

        for fid in folder_map:
            insert_folder(fid)

        # Root sessions
        for sid, name, proto, host, port, username in db.get_sessions_in_folder(None):
            icon = "utilities-terminal" if proto == "SSH" else "computer"
            self.tree_store.append(None, [name, "session", sid, proto, host, icon])

        # Sessions in folders
        for fid, it in folder_iters.items():
            for sid, name, proto, host, port, username in db.get_sessions_in_folder(fid):
                icon = "utilities-terminal" if proto == "SSH" else "computer"
                self.tree_store.append(it, [name, "session", sid, proto, host, icon])

        if preserve_state:
            self._restore_expanded_paths(expanded_ids)
        else:
            self.tree_view.collapse_all()

    def _session_matches(self, model, it, query):
        """Returns True if this session node matches the query."""
        val  = model.get_value(it, COL_NAME).lower()
        host = model.get_value(it, COL_HOST).lower()
        return query in val or query in host

    def _folder_has_match(self, model, it, query):
        """Recursively checks if a folder has any matching session descendant."""
        child = model.iter_children(it)
        while child:
            row_type = model.get_value(child, COL_TYPE)
            if row_type == "session":
                if self._session_matches(model, child, query):
                    return True
            elif row_type == "folder":
                if self._folder_has_match(model, child, query):
                    return True
            child = model.iter_next(child)
        return False

    def _tree_visible_func(self, model, it, data):
        query = self.search_entry.get_text().strip().lower()
        if not query:
            return True
        row_type = model.get_value(it, COL_TYPE)
        if row_type == "folder":
            return self._folder_has_match(model, it, query)
        else:
            return self._session_matches(model, it, query)

    def _on_search(self, entry):
        query = entry.get_text().strip()
        self.tree_filter.refilter()
        if query:
            self.tree_view.expand_all()
        else:
            self.tree_view.collapse_all()

    # ── Welcome tab ──────────────────────────────────────

    def _welcome(self):
        if self.notebook.get_n_pages() == 0:
            import os, math

            outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            outer.set_hexpand(True)
            outer.set_vexpand(True)

            # Cream background
            provider_bg = Gtk.CssProvider()
            provider_bg.load_from_data(b"box { background-color: #fdf8f0; }")
            outer.get_style_context().add_provider(provider_bg, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

            # ── LEFT: Robot drawn with Cairo ──
            robot_area = Gtk.DrawingArea()
            robot_area.set_hexpand(False)
            robot_area.set_vexpand(True)
            robot_area.set_size_request(300, 500)

            def draw_robot(widget, cr):
                alloc = widget.get_allocation()
                W, H = alloc.width, alloc.height
                scale = min(W / 320, H / 560)
                cr.translate((W - 320*scale)/2, (H - 560*scale)/2)
                cr.scale(scale, scale)

                # Cream bg for robot area
                cr.set_source_rgb(0.992, 0.973, 0.941)
                cr.paint()

                def rect(x,y,w,h,r,R,G,B):
                    cr.set_source_rgb(R,G,B)
                    cr.move_to(x+r,y); cr.line_to(x+w-r,y)
                    cr.arc(x+w-r,y+r,r,-math.pi/2,0)
                    cr.line_to(x+w,y+h-r)
                    cr.arc(x+w-r,y+h-r,r,0,math.pi/2)
                    cr.line_to(x+r,y+h)
                    cr.arc(x+r,y+h-r,r,math.pi/2,math.pi)
                    cr.line_to(x,y+r)
                    cr.arc(x+r,y+r,r,math.pi,3*math.pi/2)
                    cr.close_path(); cr.fill()

                def circle(x,y,r,R,G,B):
                    cr.set_source_rgb(R,G,B)
                    cr.arc(x,y,r,0,2*math.pi); cr.fill()

                # Shadow
                cr.set_source_rgba(0,0,0,0.08)
                cr.save(); cr.translate(160,545); cr.scale(1,0.2)
                cr.arc(0,0,80,0,2*math.pi); cr.fill(); cr.restore()

                # Legs
                rect(118,440,40,88,8,  0.72,0.75,0.82)
                rect(162,440,40,88,8,  0.72,0.75,0.82)
                rect(108,510,60,22,8,  0.60,0.63,0.69)
                rect(152,510,60,22,8,  0.60,0.63,0.69)

                # Torso
                rect(95,268,130,178,16, 0.80,0.83,0.90)
                rect(108,285,104,94,8,  0.05,0.067,0.09)
                cr.set_source_rgb(0,1,0.53)
                cr.set_line_width(1.2)
                cr.rectangle(108,285,104,94); cr.stroke()
                rect(116,294, 44,13,3, 0,0.67,0.33)
                rect(116,312, 68,9,3,  0.13,0.33,0.73)
                rect(116,326, 56,9,3,  0.73,0.27,0)
                cr.set_source_rgb(0,1,0.53)
                cr.select_font_face("monospace")
                cr.set_font_size(8)
                cr.move_to(116,357); cr.show_text("● 12 sessions active")

                # Left arm (fully to the side, not overlapping terminal)
                rect(49,276,38,106,13, 0.72,0.75,0.82)
                circle(68,390,16, 0.66,0.69,0.75)

                # Right arm raised up-right (short, stays within robot width)
                cr.save()
                cr.translate(228,285); cr.rotate(-0.45)
                rect(0,0,38,88,13, 0.72,0.75,0.82)
                cr.restore()
                circle(252,230,16, 0.66,0.69,0.75)

                # Neck
                rect(143,248,34,24,7, 0.72,0.75,0.82)

                # Head
                rect(92,118,136,134,22, 0.80,0.83,0.90)

                # Antenna
                cr.set_source_rgb(0.54,0.57,0.64)
                cr.set_line_width(4)
                cr.move_to(160,118); cr.line_to(160,80); cr.stroke()
                circle(160,72,10, 1,0.2,0.2)
                circle(160,72,4,  1,0.8,0.8)

                # Side bolts
                circle(92,172,7,  0.66,0.69,0.75)
                circle(228,172,7, 0.66,0.69,0.75)

                # Eye visor
                rect(109,153,102,42,12, 0.05,0.067,0.09)
                cr.set_source_rgb(0,0.53,1)
                cr.set_line_width(2)
                cr.arc(119,174,12,math.pi,3*math.pi/2)
                cr.line_to(199,162); cr.arc(199,174,12,-math.pi/2,0)
                cr.line_to(211,186); cr.arc(199,186,12,0,math.pi/2)
                cr.line_to(119,198); cr.arc(119,186,12,math.pi/2,math.pi)
                cr.close_path(); cr.stroke()

                # Left eye
                circle(138,174,17, 0,0.27,0.73)
                circle(138,174,11, 0,0.53,1)
                circle(138,174,5,  0,0.067,0.2)
                circle(135,171,3,  0.4,0.8,1)

                # Right eye
                circle(182,174,17, 0,0.27,0.73)
                circle(182,174,11, 0,0.53,1)
                circle(182,174,5,  0,0.067,0.2)
                circle(179,171,3,  0.4,0.8,1)

                # Mouth grill
                rect(126,220,68,18,7, 0.05,0.067,0.09)
                cr.set_source_rgb(0,1,0.53)
                cr.set_line_width(2)
                for mx in [136,146,156,166,176,186]:
                    cr.move_to(mx,224); cr.line_to(mx,234); cr.stroke()

                # Cable to right
                cr.set_source_rgb(0.4,0.4,0.4)
                cr.set_line_width(3)
                cr.move_to(252,230)
                cr.curve_to(290,230, 290,175, 320,175)
                cr.stroke()

            robot_area.connect("draw", draw_robot)
            outer.pack_start(robot_area, False, False, 0)

            # ── RIGHT: Terminal panel ──
            term_area = Gtk.DrawingArea()
            term_area.set_hexpand(True)
            term_area.set_vexpand(True)
            term_area.set_margin_top(30)
            term_area.set_margin_bottom(30)
            term_area.set_margin_end(40)
            term_area.set_size_request(400, 400)

            TERM_LINES = [
                ("prompt", "user@benderremote:~ $ ", "ssh root@189.56.44.201"),
                ("green",  "Connected to 189.56.44.201", ""),
                ("gray",   "[root@srv-prd ~]#", ""),
                ("blank",  "", ""),
                ("prompt", "user@benderremote:~ $ ", "./benderremote --version"),
                ("gray",   f"BenderRemote v{VERSION} - by Sergio Luiz Bender", ""),
                ("blank",  "", ""),
                ("prompt", "user@benderremote:~ $ ", "./benderremote --info"),
                ("gray",   "  Gerenciador de conexoes para Linux | SSH e RDP", ""),
                ("blank",  "", ""),
                ("prompt", "user@benderremote:~ $ ", "./benderremote --help"),
                ("gray",   "  Duplo clique  -> conectar a sessao", ""),
                ("gray",   "  + Sessao      -> nova conexao SSH/RDP", ""),
                ("gray",   "  + Pasta       -> organizar sessoes", ""),
                ("gray",   "  Importar      -> MobaXterm / CSV / RDM", ""),
                ("blank",  "", ""),
                ("cursor", "user@benderremote:~ $ ", ""),
            ]

            def rounded_rect(cr, x, y, w, h, r):
                cr.move_to(x+r, y); cr.line_to(x+w-r, y)
                cr.arc(x+w-r, y+r, r, -math.pi/2, 0)
                cr.line_to(x+w, y+h-r)
                cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
                cr.line_to(x+r, y+h)
                cr.arc(x+r, y+h-r, r, math.pi/2, math.pi)
                cr.line_to(x, y+r)
                cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2)
                cr.close_path()

            def draw_terminal(widget, cr):
                alloc = widget.get_allocation()
                W, H = alloc.width, alloc.height
                pad = 18
                lh = 21
                total_h = len(TERM_LINES) * lh + pad*2 + 34
                tw = W - 4
                th = min(H - 20, total_h)
                ty = (H - th) / 2

                # Cream bg
                cr.set_source_rgb(0.992, 0.973, 0.941)
                cr.paint()

                # Shadow
                cr.set_source_rgba(0,0,0,0.12)
                cr.save(); cr.translate(4,4)
                rounded_rect(cr, 0, ty, tw, th, 10)
                cr.fill(); cr.restore()

                # Terminal bg
                cr.set_source_rgb(0.1, 0.1, 0.18)
                rounded_rect(cr, 0, ty, tw, th, 10)
                cr.fill()

                # Title bar
                cr.set_source_rgb(0.18, 0.18, 0.27)
                rounded_rect(cr, 0, ty, tw, 32, 10)
                cr.fill()
                cr.rectangle(0, ty+22, tw, 10)
                cr.fill()

                # Dots
                for i, (R,G,B) in enumerate([(1,0.37,0.34),(0.996,0.737,0.18),(0.157,0.784,0.25)]):
                    cr.set_source_rgb(R,G,B)
                    cr.arc(18+i*20, ty+16, 6, 0, 2*math.pi); cr.fill()

                cr.set_source_rgb(0.4,0.4,0.4)
                cr.select_font_face("monospace")
                cr.set_font_size(11)
                cr.move_to(tw/2 - 75, ty+21)
                cr.show_text("benderremote — terminal")

                cr.set_font_size(13)
                y = ty + 34 + pad
                for kind, a, b in TERM_LINES:
                    if kind == "blank":
                        y += lh//2; continue
                    if kind in ("prompt", "cursor"):
                        cr.set_source_rgb(0, 1, 0.53)
                        cr.move_to(pad, y); cr.show_text(a)
                        w1 = cr.text_extents(a)[4]
                        if b:
                            cr.set_source_rgb(1,1,1)
                            cr.move_to(pad+w1, y); cr.show_text(b)
                        if kind == "cursor":
                            cr.set_source_rgb(0.31,0.76,0.97)
                            cr.move_to(pad+w1, y); cr.show_text("▌")
                    elif kind == "green":
                        cr.set_source_rgb(0.34, 1, 0.53)
                        cr.move_to(pad, y); cr.show_text(a)
                    else:
                        cr.set_source_rgb(0.67, 0.67, 0.67)
                        cr.move_to(pad, y); cr.show_text(a)
                    y += lh

            term_area.connect("draw", draw_terminal)
            outer.pack_start(term_area, True, True, 0)

            tab_ev, tab_lbl = self._make_tab_label("Início", outer)
            self.notebook.append_page(outer, tab_ev)
            self.notebook.show_all()


    # ── Terminal ─────────────────────────────────────────

    def _open_terminal_tab(self, session_id):
        row = db.get_session(session_id)
        if not row:
            return
        sid, name, protocol, host, port, username, password, private_key, folder_id, extra = row
        if self.notebook.get_n_pages() == 1:
            first = self.notebook.get_nth_page(0)
            if isinstance(first, Gtk.Box) and not hasattr(first, "_rdp_proc"):
                # Check if it's the welcome page (has DrawingArea children)
                children = first.get_children()
                if children and isinstance(children[0], Gtk.DrawingArea):
                    self.notebook.remove_page(0)
        if protocol == "SSH":
            self._open_ssh_tab(name, host, port, username, password, private_key)
        else:
            self._open_rdp_tab(name, host, port, username, password)

    def _open_ssh_tab(self, name, host, port, username, password, private_key):
        term = Vte.Terminal()
        term.set_font(Pango.FontDescription("Monospace 10"))
        term.set_scrollback_lines(10000)

        # Fix private key permissions if needed
        if private_key:
            key_path = os.path.expanduser(private_key)
            if os.path.exists(key_path):
                try:
                    os.chmod(key_path, 0o600)
                except Exception:
                    pass

        cmd = ["ssh"]
        if private_key and os.path.exists(os.path.expanduser(private_key)):
            cmd += ["-i", os.path.expanduser(private_key)]
        cmd += ["-p", str(port), "-o", "StrictHostKeyChecking=ask"]
        if username:
            cmd += [f"{username}@{host}"]
        else:
            cmd += [host]

        term.spawn_async(
            Vte.PtyFlags.DEFAULT,
            os.path.expanduser("~"),
            cmd,
            None,
            GLib.SpawnFlags.DEFAULT,
            None, None, -1, None,
            self._on_spawn_done,
            None,
        )
        term.connect("child-exited", lambda t, s: self._on_terminal_exited(t))

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.add(term)

        tab_box, tab_lbl = self._make_tab_label(f"SSH: {name}", scroll, "ssh")
        page = self.notebook.append_page(scroll, tab_box)
        self.notebook.set_tab_reorderable(scroll, True)
        self.show_all()
        self.notebook.set_current_page(page)
        GLib.idle_add(term.grab_focus)

    def _open_rdp_tab(self, name, host, port, username, password):
        raw_user = username or ""
        domain = ""
        user = raw_user
        if "\\" in raw_user:
            domain, user = raw_user.split("\\", 1)
        elif "/" in raw_user:
            domain, user = raw_user.split("/", 1)

        rdp_port = int(port) if port else 3389
        cmd = ["xfreerdp3",
               f"/v:{host}:{rdp_port}",
               "/dynamic-resolution",
               "/cert:ignore",
               "/gdi:hw",
               f"/t:RDP: {name}",
        ]
        if user:
            cmd += [f"/u:{user}"]
        if domain:
            cmd += [f"/d:{domain}"]
        if password:
            cmd += [f"/p:{password}"]

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        vbox.set_halign(Gtk.Align.CENTER)
        vbox.set_valign(Gtk.Align.CENTER)
        icon = Gtk.Image.new_from_icon_name("computer", Gtk.IconSize.DIALOG)
        lbl = Gtk.Label()
        lbl.set_markup(f"<b>RDP:</b> {host}:{rdp_port}\n<small>Sessão ativa em janela separada</small>")
        lbl.set_justify(Gtk.Justification.CENTER)
        btn_focus = Gtk.Button(label="Trazer para frente")
        btn_focus.connect("clicked", lambda b: self._focus_rdp_window(name))
        vbox.pack_start(icon, False, False, 0)
        vbox.pack_start(lbl, False, False, 0)
        vbox.pack_start(btn_focus, False, False, 0)

        tab_box, tab_lbl = self._make_tab_label(f"RDP: {name}", vbox, "rdp")
        page = self.notebook.append_page(vbox, tab_box)
        self.show_all()
        self.notebook.set_current_page(page)

        try:
            proc = subprocess.Popen(cmd)
            vbox._rdp_proc = proc
            GLib.timeout_add(1000, self._check_rdp_alive, vbox)
        except FileNotFoundError:
            self._show_error("xfreerdp3 não encontrado.\nInstale com: sudo apt install freerdp3-x11")
            self._close_rdp_tab(vbox, None)

    def _focus_rdp_window(self, name):
        try:
            subprocess.Popen(["xdotool", "search", "--name", f"RDP: {name}", "windowactivate"])
        except Exception:
            pass

    def _check_rdp_alive(self, vbox):
        proc = getattr(vbox, "_rdp_proc", None)
        if proc and proc.poll() is not None:
            page = self.notebook.page_num(vbox)
            if page >= 0:
                self.notebook.remove_page(page)
            if self.notebook.get_n_pages() == 0:
                self._welcome()
            return False
        return True

    def _close_rdp_tab(self, vbox, proc):
        if proc and proc.poll() is None:
            proc.terminate()
        page = self.notebook.page_num(vbox)
        if page >= 0:
            self.notebook.remove_page(page)
        if self.notebook.get_n_pages() == 0:
            self._welcome()

    def _on_spawn_done(self, terminal, pid, error, data):
        if error:
            terminal.feed(f"\r\n\033[31mErro ao conectar: {error}\033[0m\r\n".encode())

    def _on_terminal_exited(self, terminal):
        page = self.notebook.page_num(terminal.get_parent())
        if page >= 0:
            self.notebook.remove_page(page)
        if self.notebook.get_n_pages() == 0:
            self._welcome()

    # ── Tab labels ───────────────────────────────────────

    def _make_tab_label(self, title, content_widget, proto="ssh"):
        """Tab: label + close button. Right-click = cores. Double-click = renomear."""
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        ev.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

        tab_lbl = Gtk.Label(label=title)

        btn_close = Gtk.Button()
        btn_close.set_relief(Gtk.ReliefStyle.NONE)
        btn_close.set_image(Gtk.Image.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU))
        btn_close.connect("clicked", lambda b: self._close_tab(content_widget))

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        hbox.pack_start(tab_lbl, True, True, 2)
        hbox.pack_start(btn_close, False, False, 0)

        ev.add(hbox)
        ev.show_all()

        ev.connect("button-press-event",
                   lambda w, e: self._on_tab_click(e, tab_lbl, content_widget))

        return ev, tab_lbl

    def _on_tab_click(self, event, tab_lbl, content_widget):
        if event.button == 1 and event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self._rename_tab(tab_lbl)
            return True
        if event.button == 3:
            self._show_tab_color_menu(event, tab_lbl, content_widget)
            return True
        return False

    def _rename_tab(self, tab_lbl):
        dlg = Gtk.Dialog(title="Renomear aba", transient_for=self, modal=True)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                        Gtk.STOCK_OK, Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(12); box.set_margin_bottom(12)
        box.set_margin_start(16); box.set_margin_end(16)
        box.add(Gtk.Label(label="Novo nome:", xalign=0))
        entry = Gtk.Entry()
        entry.set_text(tab_lbl.get_text())
        entry.select_region(0, -1)
        entry.set_activates_default(True)
        box.add(entry)
        box.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            txt = entry.get_text().strip()
            if txt:
                tab_lbl.set_text(txt)
        dlg.destroy()

    def _show_tab_color_menu(self, event, tab_lbl, content_widget=None):
        menu = Gtk.Menu()

        # Rename
        item_rename = Gtk.MenuItem(label="✏  Renomear aba…")
        item_rename.connect("activate", lambda x: self._rename_tab(tab_lbl))
        menu.append(item_rename)

        menu.append(Gtk.SeparatorMenuItem())

        # Color picker
        item_color = Gtk.MenuItem(label="🎨  Cor da aba…")
        item_color.connect("activate", lambda x: self._pick_tab_color(tab_lbl))
        menu.append(item_color)

        item_reset = Gtk.MenuItem(label="↺  Cor padrão")
        item_reset.connect("activate", self._apply_tab_color, tab_lbl, None)
        menu.append(item_reset)

        menu.append(Gtk.SeparatorMenuItem())

        # Close options
        item_close = Gtk.MenuItem(label="Close tab")
        item_close.connect("activate", lambda x: self._close_tab(content_widget) if content_widget else None)
        menu.append(item_close)

        item_close_others = Gtk.MenuItem(label="Close other tabs")
        item_close_others.connect("activate", lambda x: self._close_other_tabs(content_widget) if content_widget else None)
        menu.append(item_close_others)

        item_close_all = Gtk.MenuItem(label="Close all tabs")
        item_close_all.connect("activate", lambda x: self._close_all_tabs())
        menu.append(item_close_all)

        menu.show_all()
        menu.popup_at_pointer(event)

    def _pick_tab_color(self, tab_lbl):
        dlg = Gtk.ColorChooserDialog(title="Escolher cor da aba", transient_for=self)
        dlg.set_use_alpha(False)
        # Pre-select current color if set
        if hasattr(tab_lbl, "_tab_hex_color") and tab_lbl._tab_hex_color:
            from gi.repository import Gdk
            c = Gdk.RGBA()
            c.parse(tab_lbl._tab_hex_color)
            dlg.set_rgba(c)
        if dlg.run() == Gtk.ResponseType.OK:
            rgba = dlg.get_rgba()
            hex_color = "#{:02x}{:02x}{:02x}".format(
                int(rgba.red * 255),
                int(rgba.green * 255),
                int(rgba.blue * 255)
            )
            self._apply_tab_color(None, tab_lbl, hex_color)
        dlg.destroy()

    def _close_other_tabs(self, keep_widget):
        pages_to_remove = []
        for i in range(self.notebook.get_n_pages()):
            w = self.notebook.get_nth_page(i)
            if w != keep_widget:
                pages_to_remove.append(w)
        for w in pages_to_remove:
            # Terminate RDP processes if any
            proc = getattr(w, "_rdp_proc", None)
            if proc and proc.poll() is None:
                proc.terminate()
            page = self.notebook.page_num(w)
            if page >= 0:
                self.notebook.remove_page(page)
        if self.notebook.get_n_pages() == 0:
            self._welcome()

    def _close_all_tabs(self):
        for i in range(self.notebook.get_n_pages() - 1, -1, -1):
            w = self.notebook.get_nth_page(i)
            proc = getattr(w, "_rdp_proc", None)
            if proc and proc.poll() is None:
                proc.terminate()
            self.notebook.remove_page(i)
        self._welcome()

    def _apply_tab_color(self, item, tab_lbl, hex_color):
        ctx = tab_lbl.get_style_context()
        if hasattr(tab_lbl, "_css_provider"):
            ctx.remove_provider(tab_lbl._css_provider)
        css = f"label {{ color: {hex_color}; font-weight: bold; }}" if hex_color else "label { color: inherit; font-weight: normal; }"
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode())
        ctx.add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        tab_lbl._css_provider = provider
        tab_lbl._tab_hex_color = hex_color


    def _close_tab(self, widget):
        page = self.notebook.page_num(widget)
        if page >= 0:
            self.notebook.remove_page(page)
        if self.notebook.get_n_pages() == 0:
            self._welcome()

    # ── Tree Events ──────────────────────────────────────

    def _on_row_activated(self, treeview, path, column):
        model = treeview.get_model()
        it = model.get_iter(path)
        row_type = model.get_value(it, COL_TYPE)
        row_id   = model.get_value(it, COL_ID)
        if row_type == "session":
            self._open_terminal_tab(row_id)

    def _on_tree_click(self, treeview, event):
        if event.button != 3:
            return False
        path_info = treeview.get_path_at_pos(int(event.x), int(event.y))
        if not path_info:
            return False
        path, _, _, _ = path_info
        treeview.set_cursor(path)
        model = treeview.get_model()
        it = model.get_iter(path)
        row_type = model.get_value(it, COL_TYPE)
        row_id   = model.get_value(it, COL_ID)

        menu = Gtk.Menu()

        if row_type == "session":
            item_connect = Gtk.MenuItem(label="Conectar")
            item_connect.connect("activate", lambda x: self._open_terminal_tab(row_id))
            menu.append(item_connect)

            menu.append(Gtk.SeparatorMenuItem())

            item_rename = Gtk.MenuItem(label="Renomear…")
            item_rename.connect("activate", lambda x: self._on_rename_session(row_id))
            menu.append(item_rename)

            item_edit = Gtk.MenuItem(label="Editar propriedades…")
            item_edit.connect("activate", lambda x: self._on_edit_session(row_id))
            menu.append(item_edit)

            menu.append(Gtk.SeparatorMenuItem())

            item_del = Gtk.MenuItem(label="Excluir")
            item_del.connect("activate", lambda x: self._on_delete_session(row_id))
            menu.append(item_del)

        else:  # folder
            item_new_sess = Gtk.MenuItem(label="Nova sessão aqui…")
            item_new_sess.connect("activate", lambda x: self._on_new_session_in_folder(row_id))
            menu.append(item_new_sess)

            item_rename = Gtk.MenuItem(label="Renomear pasta…")
            item_rename.connect("activate", lambda x: self._on_rename_folder(row_id))
            menu.append(item_rename)

            item_del_f = Gtk.MenuItem(label="Excluir pasta")
            item_del_f.connect("activate", lambda x: self._on_delete_folder(row_id))
            menu.append(item_del_f)

        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    # ── CRUD Actions ─────────────────────────────────────

    def _get_all_folders_flat(self):
        return db.get_all_folders()

    def _on_new_session(self, btn=None, folder_id=None):
        folders = self._get_all_folders_flat()
        dlg = SessionDialog(self, "Nova Sessão", folders=folders)
        if folder_id:
            ids = [None] + [f[0] for f in folders]
            if folder_id in ids:
                dlg.folder_combo.set_active(ids.index(folder_id))
        if dlg.run() == Gtk.ResponseType.OK:
            data = dlg.get_data()
            if data["name"] and data["host"]:
                db.create_session(**data)
                self._load_tree(preserve_state=True)
        dlg.destroy()

    def _on_new_session_in_folder(self, folder_id):
        self._on_new_session(folder_id=folder_id)

    def _on_edit_session(self, session_id):
        session = db.get_session(session_id)
        if not session:
            return
        folders = self._get_all_folders_flat()
        dlg = SessionDialog(self, "Editar Sessão", session=session, folders=folders)
        if dlg.run() == Gtk.ResponseType.OK:
            data = dlg.get_data()
            if data["name"] and data["host"]:
                db.update_session(session_id, **data)
                self._load_tree(preserve_state=True)
        dlg.destroy()

    def _on_rename_session(self, session_id):
        import json
        row = db.get_session(session_id)
        if not row:
            return
        sid, name, protocol, host, port, username, password, private_key, folder_id, extra = row

        dlg = Gtk.Dialog(title="Renomear Sessão", transient_for=self, modal=True)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                        Gtk.STOCK_OK, Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        dlg.set_default_size(360, -1)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(12); box.set_margin_bottom(12)
        box.set_margin_start(16); box.set_margin_end(16)
        box.add(Gtk.Label(label="Novo nome:", xalign=0))
        entry = Gtk.Entry()
        entry.set_text(name)
        entry.select_region(0, -1)
        entry.set_activates_default(True)
        box.add(entry)
        box.show_all()

        if dlg.run() == Gtk.ResponseType.OK:
            new_name = entry.get_text().strip()
            if new_name and new_name != name:
                db.update_session(session_id, new_name, protocol, host, port,
                                  username, password, private_key, folder_id,
                                  json.loads(extra) if extra else {})
                self._load_tree(preserve_state=True)
        dlg.destroy()

    def _on_delete_session(self, session_id):
        row = db.get_session(session_id)
        name = row[1] if row else "esta sessão"
        if self._confirm(f"Excluir sessão '{name}'?"):
            db.delete_session(session_id)
            self._load_tree(preserve_state=True)

    def _on_new_folder(self, btn=None):
        name = self._ask_text("Nova Pasta", "Nome da pasta:")
        if name:
            db.create_folder(name.strip())
            self._load_tree(preserve_state=True)

    def _on_rename_folder(self, folder_id):
        name = self._ask_text("Renomear Pasta", "Novo nome:")
        if name:
            db.rename_folder(folder_id, name.strip())
            self._load_tree(preserve_state=True)

    def _on_delete_folder(self, folder_id):
        if self._confirm("Excluir pasta e todas as sessões dentro dela?"):
            db.delete_folder(folder_id)
            self._load_tree(preserve_state=True)

    # ── Import ───────────────────────────────────────────

    def _on_import(self, btn):
        # Format chooser dialog
        fmt_dlg = Gtk.Dialog(title="Importar Sessões", transient_for=self, modal=True)
        fmt_dlg.set_default_size(320, 200)
        fmt_dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                             "Continuar", Gtk.ResponseType.OK)
        fmt_dlg.set_default_response(Gtk.ResponseType.OK)

        box = fmt_dlg.get_content_area()
        box.set_spacing(10)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(20)
        box.set_margin_end(20)
        box.add(Gtk.Label(label="Selecione o formato do arquivo:", xalign=0))

        formats = [
            ("MobaXterm (.mxtsessions)", "mxtsessions"),
            ("CSV (.csv)",               "csv"),
            ("RDM XML (.rdm)",           "rdm"),
        ]
        combo = Gtk.ComboBoxText()
        for label, _ in formats:
            combo.append_text(label)
        combo.set_active(0)
        box.add(combo)
        box.show_all()

        resp = fmt_dlg.run()
        fmt_idx = combo.get_active()
        fmt_dlg.destroy()

        if resp != Gtk.ResponseType.OK:
            return

        fmt_key = formats[fmt_idx][1]
        ext_label, ext_pat = {
            "mxtsessions": ("MobaXterm Sessions (*.mxtsessions)", "*.mxtsessions"),
            "csv":         ("CSV (*.csv)",                        "*.csv"),
            "rdm":         ("RDM XML (*.rdm)",                    "*.rdm"),
        }[fmt_key]

        file_dlg = Gtk.FileChooserDialog(
            title=f"Importar — {ext_label}",
            parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        file_dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                              Gtk.STOCK_OPEN,   Gtk.ResponseType.OK)
        ff = Gtk.FileFilter()
        ff.set_name(ext_label)
        ff.add_pattern(ext_pat)
        file_dlg.add_filter(ff)

        if file_dlg.run() == Gtk.ResponseType.OK:
            path = file_dlg.get_filename()
            file_dlg.destroy()
            try:
                if fmt_key == "mxtsessions":
                    folders_n, sessions_n = mobaxterm.import_to_db(path, db)
                elif fmt_key == "csv":
                    folders_n, sessions_n = self._import_csv(path)
                elif fmt_key == "rdm":
                    folders_n, sessions_n = self._import_rdm(path)
                self._load_tree()
                self._show_info(f"Importação concluída!\n\n{folders_n} pastas e {sessions_n} sessões importadas.")
            except Exception as e:
                self._show_error(f"Erro ao importar:\n{e}")
        else:
            file_dlg.destroy()

    def _import_csv(self, path):
        import csv
        sessions_n = 0
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name     = row.get("Name") or row.get("name") or row.get("Host", "")
                host     = row.get("Host") or row.get("host") or row.get("IP", "")
                protocol = (row.get("Protocol") or row.get("protocol") or "SSH").upper()
                port     = int(row.get("Port") or row.get("port") or (3389 if protocol == "RDP" else 22))
                username = row.get("Username") or row.get("username") or row.get("User") or ""
                password = row.get("Password") or row.get("password") or ""
                folder   = row.get("Group") or row.get("Folder") or row.get("group") or ""
                folder_id = None
                if folder:
                    rows = [r for r in db.get_all_folders() if r[1] == folder]
                    folder_id = rows[0][0] if rows else db.create_folder(folder)
                db.create_session(name=name, protocol=protocol, host=host, port=port,
                                  username=username, password=password, folder_id=folder_id)
                sessions_n += 1
        return 0, sessions_n

    def _import_rdm(self, path):
        import xml.etree.ElementTree as ET
        tree = ET.parse(path)
        root = tree.getroot()
        sessions_n = 0
        folder_cache = {}
        for conn in root.findall("Connection"):
            conn_type = (conn.findtext("ConnectionType") or "").strip()
            name      = (conn.findtext("Name") or "").strip()
            host      = (conn.findtext("Host") or "").strip()
            group     = (conn.findtext("Group") or "").strip()
            username  = (conn.findtext("UserName") or "").strip()
            port_txt  = (conn.findtext("Port") or "").strip()
            if conn_type == "Group" or not host:
                continue
            protocol = "RDP" if "RDP" in conn_type.upper() else "SSH"
            port = int(port_txt) if port_txt.isdigit() else (3389 if protocol == "RDP" else 22)
            folder_id = None
            if group:
                if group not in folder_cache:
                    rows = [r for r in db.get_all_folders() if r[1] == group]
                    folder_cache[group] = rows[0][0] if rows else db.create_folder(group)
                folder_id = folder_cache[group]
            db.create_session(name=name, protocol=protocol, host=host, port=port,
                              username=username, folder_id=folder_id)
            sessions_n += 1
        return len(folder_cache), sessions_n

    # ── Helpers ──────────────────────────────────────────

    def _confirm(self, message):
        dlg = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=message,
        )
        resp = dlg.run()
        dlg.destroy()
        return resp == Gtk.ResponseType.YES

    def _ask_text(self, title, prompt):
        dlg = Gtk.Dialog(title=title, transient_for=self, modal=True)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                        Gtk.STOCK_OK, Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(16)
        box.set_margin_end(16)
        box.add(Gtk.Label(label=prompt))
        entry = Gtk.Entry()
        entry.set_activates_default(True)
        box.add(entry)
        box.show_all()
        result = None
        if dlg.run() == Gtk.ResponseType.OK:
            result = entry.get_text().strip()
        dlg.destroy()
        return result

    def _show_info(self, message):
        dlg = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=message,
        )
        dlg.run()
        dlg.destroy()

    def _show_error(self, message):
        dlg = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text=message,
        )
        dlg.run()
        dlg.destroy()
