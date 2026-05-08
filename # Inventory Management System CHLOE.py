import tkinter as tk
from tkinter import messagebox, ttk
import re

# ═══════════════════════════════════════════════════════════════════════════════
#  DESIGN TOKENS
# ═══════════════════════════════════════════════════════════════════════════════
C = {
    # Core
    "bg":           "#F2F5F9",
    "card":         "#FFFFFF",
    "sidebar":      "#0F1E2E",
    "sidebar_item": "#162840",
    "sidebar_sel":  "#1A6CA8",

    # Brand
    "primary":      "#1A6CA8",
    "primary_lt":   "#EAF3FB",
    "primary_dk":   "#145585",

    # Semantic
    "success":      "#1AAB5F",
    "success_dk":   "#138A4C",
    "danger":       "#D63B3B",
    "danger_dk":    "#B02E2E",
    "warning":      "#E0961A",
    "warning_lt":   "#FEF3E2",

    # Text
    "text":         "#1C2B3A",
    "subtext":      "#6B7C8F",
    "muted":        "#A8B5C0",

    # Borders / misc
    "border":       "#D8E2EC",
    "row_alt":      "#F7FAFD",
    "treesel":      "#C8E0F4",
    "admin_badge":  "#7B2FBE",
    "user_badge":   "#1AAB5F",
}

F = {
    "display":  ("Segoe UI", 20, "bold"),
    "title":    ("Segoe UI", 14, "bold"),
    "header":   ("Segoe UI", 11, "bold"),
    "body":     ("Segoe UI", 10),
    "small":    ("Segoe UI", 9),
    "micro":    ("Segoe UI", 8),
    "btn":      ("Segoe UI", 10, "bold"),
    "mono":     ("Consolas",  10),
}

# ───────────────────────────────────────────────────────────────────────────────
CREDENTIALS = {
    "admin": {"password": "1234", "role": "admin"},
    "user":  {"password": "1234", "role": "user"},
}


# ═══════════════════════════════════════════════════════════════════════════════
#  HELPER WIDGETS
# ═══════════════════════════════════════════════════════════════════════════════

def flat_btn(parent, text, command, bg, hover,
             fg="white", width=0, font=F["btn"],
             padx=16, pady=7, anchor="center"):
    b = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
        relief="flat", cursor="hand2", bd=0,
        font=font, padx=padx, pady=pady, anchor=anchor,
        **({} if width == 0 else {"width": width})
    )
    b.bind("<Enter>", lambda _: b.config(bg=hover))
    b.bind("<Leave>", lambda _: b.config(bg=bg))
    return b


def styled_entry(parent, show=None):
    e = tk.Entry(
        parent, font=F["body"], relief="flat",
        bg=C["primary_lt"], fg=C["text"],
        highlightbackground=C["border"],
        highlightcolor=C["primary"],
        highlightthickness=1, bd=5,
        insertbackground=C["primary"],
        **({"show": show} if show else {})
    )
    return e


def card(parent, **pack_kw):
    f = tk.Frame(parent, bg=C["card"],
                 highlightbackground=C["border"],
                 highlightthickness=1)
    f.pack(**pack_kw)
    return f


def lbl(parent, text, font=F["body"], fg=None, bg=None, **kw):
    return tk.Label(
        parent, text=text, font=font,
        fg=fg or C["text"],
        bg=bg or C["card"],
        **kw
    )


def separator(parent, bg=C["border"], pady=6):
    tk.Frame(parent, bg=bg, height=1).pack(fill="x", pady=pady)


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ═══════════════════════════════════════════════════════════════════════════════

class InventoryApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Inventory Management System")
        self.root.geometry("640x760")
        self.root.resizable(False, False)
        self.root.configure(bg=C["bg"])

        # State
        self.inventory   = []
        self.low_limit   = 5
        self.role        = None   # "admin" | "user"
        self.username    = None

        # ── Scrollable shell ──────────────────────────────────────────────────
        self._canvas = tk.Canvas(root, bg=C["bg"], highlightthickness=0)
        self._vsb    = ttk.Scrollbar(root, orient="vertical",
                                     command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._vsb.set)
        self._vsb.pack(side="right", fill="y")
        self._canvas.pack(fill="both", expand=True)

        self.shell = tk.Frame(self._canvas, bg=C["bg"])
        self._cwin = self._canvas.create_window(
            (0, 0), window=self.shell, anchor="nw"
        )
        self.shell.bind(
            "<Configure>",
            lambda _: self._canvas.configure(
                scrollregion=self._canvas.bbox("all")
            )
        )
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfig(self._cwin, width=e.width)
        )
        self.shell.bind_all(
            "<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-e.delta / 120), "units")
        )

        # ── Top chrome (hidden until login) ───────────────────────────────────
        self.topbar = tk.Frame(root, bg=C["sidebar"], height=52)
        self._tb_icon  = tk.Label(self.topbar, text="▦  Inventory System",
                                  font=("Segoe UI", 12, "bold"),
                                  bg=C["sidebar"], fg="white")
        self._tb_icon.pack(side="left", padx=16, pady=12)

        self._tb_badge = tk.Label(self.topbar, text="",
                                  font=F["small"], padx=10, pady=3,
                                  bg=C["warning"], fg="white")
        self._tb_user  = tk.Label(self.topbar, text="",
                                  font=F["small"], padx=10, pady=3,
                                  bg=C["sidebar"], fg=C["muted"])
        self._tb_logout = flat_btn(self.topbar, "⎋ Logout", self._logout,
                                   C["sidebar_item"], C["danger"],
                                   padx=10, pady=4, font=F["small"])

        self.show_login()

    # ── Scroll helper ─────────────────────────────────────────────────────────
    def _scroll_top(self):
        self._canvas.yview_moveto(0)

    # ── Topbar management ─────────────────────────────────────────────────────
    def _show_topbar(self):
        self.topbar.pack(fill="x", before=self._canvas)
        self._tb_badge.pack(side="right", padx=4, pady=12)
        self._tb_logout.pack(side="right", padx=4, pady=12)
        self._tb_user.pack(side="right", padx=4, pady=12)

    def _hide_topbar(self):
        self.topbar.pack_forget()

    def _refresh_badge(self):
        low = sum(1 for i in self.inventory if i["quantity"] <= self.low_limit)
        self._tb_badge.config(
            text=f"⚠  {low} Low" if low else "",
            bg=C["warning"] if low else C["sidebar"]
        )

    # ── Clear shell ───────────────────────────────────────────────────────────
    def _clear(self):
        for w in self.shell.winfo_children():
            w.destroy()
        self._scroll_top()

    # ── Screen header strip ───────────────────────────────────────────────────
    def _header(self, title, icon="", subtitle=""):
        bar = tk.Frame(self.shell, bg=C["primary"], height=52)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text=f"{icon}  {title}", font=F["title"],
                 bg=C["primary"], fg="white").pack(side="left", padx=18, pady=12)
        if subtitle:
            tk.Label(bar, text=subtitle, font=F["small"],
                     bg=C["primary"], fg="#A8D4F0").pack(side="right", padx=18)

    # ── Logout ────────────────────────────────────────────────────────────────
    def _logout(self):
        self.role = None
        self.username = None
        self._hide_topbar()
        self.show_login()

    # ══════════════════════════════════════════════════════════════════════════
    #  LOGIN SCREEN
    # ══════════════════════════════════════════════════════════════════════════
    def show_login(self):
        self._clear()

        # Background panel
        bg_panel = tk.Frame(self.shell, bg=C["bg"])
        bg_panel.pack(fill="both", expand=True, padx=0, pady=0)

        # Decorative top band
        tk.Frame(bg_panel, bg=C["sidebar"], height=180).pack(fill="x")

        # Logo inside band
        logo_frame = tk.Frame(bg_panel, bg=C["sidebar"])
        logo_frame.place(x=0, y=0, relwidth=1, height=180)
        tk.Label(logo_frame, text="▦", font=("Segoe UI", 40),
                 bg=C["sidebar"], fg=C["primary"]).pack(pady=(28, 0))
        tk.Label(logo_frame, text="Inventory System",
                 font=("Segoe UI", 16, "bold"),
                 bg=C["sidebar"], fg="white").pack()
        tk.Label(logo_frame, text="Point-of-Sale & Stock Manager",
                 font=F["small"], bg=C["sidebar"], fg=C["muted"]).pack()

        # Login card (floats over the band)
        outer = tk.Frame(bg_panel, bg=C["bg"])
        outer.pack(pady=(130, 30))

        login_card = tk.Frame(outer, bg=C["card"],
                              highlightbackground=C["border"],
                              highlightthickness=1)
        login_card.pack(ipadx=40, ipady=28)

        tk.Label(login_card, text="Sign In",
                 font=("Segoe UI", 15, "bold"),
                 bg=C["card"], fg=C["text"]).pack(pady=(0, 4))
        tk.Label(login_card, text="Enter your credentials to continue",
                 font=F["small"], bg=C["card"], fg=C["subtext"]).pack()

        separator(login_card, pady=10)

        form = tk.Frame(login_card, bg=C["card"])
        form.pack(fill="x")

        # Username
        tk.Label(form, text="Username", font=F["small"],
                 bg=C["card"], fg=C["subtext"]).pack(anchor="w")
        user_entry = styled_entry(form)
        user_entry.pack(fill="x", ipady=5, pady=(2, 10))
        user_entry.focus()

        # Password
        tk.Label(form, text="Password", font=F["small"],
                 bg=C["card"], fg=C["subtext"]).pack(anchor="w")
        pass_entry = styled_entry(form, show="●")
        pass_entry.pack(fill="x", ipady=5, pady=(2, 14))

        err_lbl = tk.Label(form, text="", font=F["small"],
                           bg=C["card"], fg=C["danger"])
        err_lbl.pack()

        def attempt_login(event=None):
            u = user_entry.get().strip().lower()
            p = pass_entry.get().strip()
            if u in CREDENTIALS and CREDENTIALS[u]["password"] == p:
                self.role     = CREDENTIALS[u]["role"]
                self.username = u
                self._tb_user.config(
                    text=f"{'👑' if self.role=='admin' else '👤'}  {u.title()}"
                )
                self._show_topbar()
                self._refresh_badge()
                if self.role == "admin":
                    self.show_admin_dashboard()
                else:
                    self.show_user_dashboard()
            else:
                err_lbl.config(text="⚠  Invalid username or password")
                pass_entry.delete(0, "end")

        pass_entry.bind("<Return>", attempt_login)

        flat_btn(form, "LOGIN", attempt_login,
                 C["success"], C["success_dk"],
                 width=24, pady=9).pack(fill="x", pady=(4, 0))

        # Hint
        hint = tk.Frame(login_card, bg=C["primary_lt"],
                        highlightbackground=C["border"],
                        highlightthickness=1)
        hint.pack(fill="x", pady=(14, 0))
        tk.Label(hint, text="Demo credentials",
                 font=("Segoe UI", 9, "bold"),
                 bg=C["primary_lt"], fg=C["primary"]).pack(anchor="w", padx=10, pady=(8, 2))
        for u, p, badge, bc in [
            ("admin", "1234", "ADMIN", C["admin_badge"]),
            ("user",  "1234", "USER",  C["user_badge"]),
        ]:
            row = tk.Frame(hint, bg=C["primary_lt"])
            row.pack(fill="x", padx=10, pady=2)
            tk.Label(row, text=badge, font=F["micro"], bg=bc, fg="white",
                     padx=5, pady=1).pack(side="left")
            tk.Label(row, text=f"  {u} / {p}", font=F["mono"],
                     bg=C["primary_lt"], fg=C["subtext"]).pack(side="left")
        tk.Frame(hint, bg=C["primary_lt"], height=8).pack()

    # ══════════════════════════════════════════════════════════════════════════
    #  ADMIN DASHBOARD
    # ══════════════════════════════════════════════════════════════════════════
    def show_admin_dashboard(self):
        self._clear()

        # Header
        top = tk.Frame(self.shell, bg=C["sidebar"])
        top.pack(fill="x")
        tk.Label(top, text="▦", font=("Segoe UI", 22),
                 bg=C["sidebar"], fg=C["primary"]).pack(side="left", padx=20, pady=18)
        meta = tk.Frame(top, bg=C["sidebar"])
        meta.pack(side="left", pady=14)
        tk.Label(meta, text="Admin Panel",
                 font=("Segoe UI", 14, "bold"),
                 bg=C["sidebar"], fg="white").pack(anchor="w")
        tk.Label(meta, text=f"{len(self.inventory)} products  •  Full access",
                 font=F["small"], bg=C["sidebar"], fg=C["muted"]).pack(anchor="w")

        badge_row = tk.Frame(top, bg=C["sidebar"])
        badge_row.pack(side="right", padx=20)
        tk.Label(badge_row, text=" ADMIN ", font=("Segoe UI", 8, "bold"),
                 bg=C["admin_badge"], fg="white",
                 padx=6, pady=3).pack()

        pad = tk.Frame(self.shell, bg=C["bg"])
        pad.pack(fill="both", expand=True, padx=28, pady=18)

        # Quick-stat strip
        stats_row = tk.Frame(pad, bg=C["bg"])
        stats_row.pack(fill="x", pady=(0, 14))
        total_val = sum(i["price"] * i["quantity"] for i in self.inventory)
        low_count = sum(1 for i in self.inventory if i["quantity"] <= self.low_limit)
        for icon, lbl_txt, val in [
            ("📦", "Products",    str(len(self.inventory))),
            ("💰", "Stock Value", f"₱{total_val:,.0f}"),
            ("⚠",  "Low Stock",   str(low_count)),
        ]:
            box = tk.Frame(stats_row, bg=C["card"],
                           highlightbackground=C["border"],
                           highlightthickness=1)
            box.pack(side="left", expand=True, fill="x", padx=4, ipady=10)
            tk.Label(box, text=icon, font=("Segoe UI", 16),
                     bg=C["card"]).pack()
            tk.Label(box, text=val, font=("Segoe UI", 13, "bold"),
                     bg=C["card"], fg=C["primary"]).pack()
            tk.Label(box, text=lbl_txt, font=F["small"],
                     bg=C["card"], fg=C["subtext"]).pack()

        separator(pad, bg=C["border"], pady=4)

        # Menu grid
        menus = [
            ("➕  Add Product",    "Add new items to stock",    self.add_screen,          C["primary"],  C["primary_dk"]),
            ("📋  View Inventory", "Browse full product list",  self.view_screen,          C["primary"],  C["primary_dk"]),
            ("🔍  Search",         "Find products by name",     self.search_screen,        C["primary"],  C["primary_dk"]),
            ("⚠   Low Stock",      "Items needing restock",     self.low_stock_screen,     C["warning"],  "#B87A10"),
            ("📊  Total Analysis", "Revenue, profit & value",   self.total_screen,         C["primary"],  C["primary_dk"]),
            ("🛒  Sell Product",   "Process a sale",            self.sell_screen,          C["success"],  C["success_dk"]),
            ("⎋   Logout",         "Sign out of the system",    self._logout,              C["danger"],   C["danger_dk"]),
        ]

        for label, sub, cmd, bg, hv in menus:
            row = tk.Frame(pad, bg=C["card"],
                           highlightbackground=C["border"],
                           highlightthickness=1, cursor="hand2")
            row.pack(fill="x", pady=3)
            row.bind("<Button-1>", lambda _, c=cmd: c())
            row.bind("<Enter>",  lambda _, r=row, hvc=hv: r.config(bg=hvc))
            row.bind("<Leave>",  lambda _, r=row:         r.config(bg=C["card"],
                                                                   highlightbackground=C["border"]))

            accent = tk.Frame(row, bg=bg, width=5)
            accent.pack(side="left", fill="y", ipady=20)

            info = tk.Frame(row, bg=C["card"])
            info.pack(side="left", padx=14, pady=12, fill="x", expand=True)
            info.bind("<Button-1>", lambda _, c=cmd: c())
            tk.Label(info, text=label, font=F["header"],
                     bg=C["card"], fg=C["text"],
                     anchor="w").pack(fill="x")
            tk.Label(info, text=sub, font=F["small"],
                     bg=C["card"], fg=C["subtext"],
                     anchor="w").pack(fill="x")

            tk.Label(row, text="›", font=("Segoe UI", 16),
                     bg=C["card"], fg=C["muted"],
                     padx=14).pack(side="right")

    # ══════════════════════════════════════════════════════════════════════════
    #  USER DASHBOARD
    # ══════════════════════════════════════════════════════════════════════════
    def show_user_dashboard(self):
        self._clear()

        top = tk.Frame(self.shell, bg=C["sidebar_item"])
        top.pack(fill="x")
        tk.Label(top, text="▦", font=("Segoe UI", 22),
                 bg=C["sidebar_item"], fg=C["success"]).pack(side="left", padx=20, pady=18)
        meta = tk.Frame(top, bg=C["sidebar_item"])
        meta.pack(side="left", pady=14)
        tk.Label(meta, text="User Panel",
                 font=("Segoe UI", 14, "bold"),
                 bg=C["sidebar_item"], fg="white").pack(anchor="w")
        tk.Label(meta, text="Limited access — Sales & Viewing only",
                 font=F["small"], bg=C["sidebar_item"], fg=C["muted"]).pack(anchor="w")

        tk.Label(top, text=" USER ", font=("Segoe UI", 8, "bold"),
                 bg=C["user_badge"], fg="white",
                 padx=6, pady=3).pack(side="right", padx=20)

        pad = tk.Frame(self.shell, bg=C["bg"])
        pad.pack(fill="both", expand=True, padx=28, pady=18)

        tk.Label(pad, text="Available Actions",
                 font=F["header"], bg=C["bg"], fg=C["subtext"]).pack(anchor="w", pady=(0, 8))

        menus = [
            ("📋  View Inventory", "Browse current stock",  self.view_screen,   C["primary"], C["primary_dk"]),
            ("🔍  Search Product", "Find a product",        self.search_screen, C["primary"], C["primary_dk"]),
            ("🛒  Sell Product",   "Process a sale",        self.sell_screen,   C["success"], C["success_dk"]),
            ("⎋   Logout",         "Sign out",              self._logout,       C["danger"],  C["danger_dk"]),
        ]

        for label, sub, cmd, bg, hv in menus:
            row = tk.Frame(pad, bg=C["card"],
                           highlightbackground=C["border"],
                           highlightthickness=1, cursor="hand2")
            row.pack(fill="x", pady=3)
            row.bind("<Button-1>", lambda _, c=cmd: c())
            row.bind("<Enter>",  lambda _, r=row, hvc=hv: r.config(bg=hvc))
            row.bind("<Leave>",  lambda _, r=row:         r.config(bg=C["card"]))

            accent = tk.Frame(row, bg=bg, width=5)
            accent.pack(side="left", fill="y", ipady=20)

            info = tk.Frame(row, bg=C["card"])
            info.pack(side="left", padx=14, pady=12, fill="x", expand=True)
            info.bind("<Button-1>", lambda _, c=cmd: c())
            tk.Label(info, text=label, font=F["header"],
                     bg=C["card"], fg=C["text"], anchor="w").pack(fill="x")
            tk.Label(info, text=sub, font=F["small"],
                     bg=C["card"], fg=C["subtext"], anchor="w").pack(fill="x")
            tk.Label(row, text="›", font=("Segoe UI", 16),
                     bg=C["card"], fg=C["muted"], padx=14).pack(side="right")

        # Locked features notice
        notice = tk.Frame(pad, bg=C["warning_lt"],
                          highlightbackground=C["warning"],
                          highlightthickness=1)
        notice.pack(fill="x", pady=(14, 0))
        tk.Label(notice,
                 text="🔒  Admin-only features (Add Product, Analytics, Low Stock) are hidden for this role.",
                 font=F["small"], bg=C["warning_lt"], fg=C["warning"],
                 wraplength=520, justify="left",
                 padx=12, pady=10).pack(anchor="w")

    # ══════════════════════════════════════════════════════════════════════════
    #  ADD PRODUCT  (admin only)
    # ══════════════════════════════════════════════════════════════════════════
    def add_screen(self):
        self._clear()
        self._header("Add Product", "➕", "Admin Only")

        c = card(self.shell, padx=32, pady=24, fill="x", side="top")
        inner = tk.Frame(c, bg=C["card"])
        inner.pack(fill="x")

        tk.Label(inner, text="Product Information",
                 font=F["header"], bg=C["card"], fg=C["text"]).pack(anchor="w", pady=(0, 10))

        def ef(label):
            tk.Label(inner, text=label, font=F["small"],
                     bg=C["card"], fg=C["subtext"]).pack(anchor="w")
            e = styled_entry(inner)
            e.pack(fill="x", ipady=5, pady=(2, 10))
            return e

        name  = ef("Product Name")
        price = ef("Selling Price (₱)")
        cost  = ef("Cost Price (₱)")
        qty   = ef("Quantity")
        name.focus()

        def save():
            n = name.get().strip()
            p = price.get().strip()
            co = cost.get().strip()
            q = qty.get().strip()

            if not n:
                messagebox.showerror("Error", "Product name is required.", parent=self.root); return
            if not re.match(r'^[A-Za-z0-9\s]+$', n) or not re.search(r'[A-Za-z]', n):
                messagebox.showerror("Error", "Invalid product name.", parent=self.root); return
            for i in self.inventory:
                if i["name"].lower() == n.lower():
                    messagebox.showerror("Error", "Product already exists.", parent=self.root); return
            try:
                p = float(p); co = float(co); q = int(q)
                if p <= 0 or co < 0 or q < 0:
                    raise ValueError
            except Exception:
                messagebox.showerror("Error", "Invalid numeric input.", parent=self.root); return

            self.inventory.append({
                "name": n, "price": p, "cost": co, "quantity": q,
                "revenue": 0, "profit": 0
            })
            self._refresh_badge()
            messagebox.showinfo("Success", f"'{n}' added to inventory.", parent=self.root)
            for e in [name, price, cost, qty]:
                e.delete(0, "end")

        br = tk.Frame(inner, bg=C["card"])
        br.pack(fill="x", pady=(4, 0))
        flat_btn(br, "SAVE", save, C["success"], C["success_dk"], width=14).pack(side="left", padx=(0, 8))
        flat_btn(br, "BACK", self.show_admin_dashboard, C["danger"], C["danger_dk"], width=14).pack(side="left")

    # ══════════════════════════════════════════════════════════════════════════
    #  VIEW INVENTORY
    # ══════════════════════════════════════════════════════════════════════════
    def view_screen(self):
        self._clear()
        self._header("View Inventory", "📋",
                     "Full view" if self.role == "admin" else "Limited view")

        w = tk.Frame(self.shell, bg=C["bg"])
        w.pack(fill="both", expand=True, padx=16, pady=12)

        # Stats (admin only)
        if self.role == "admin":
            sr = tk.Frame(w, bg=C["bg"])
            sr.pack(fill="x", pady=(0, 10))
            tv = sum(i["price"] * i["quantity"] for i in self.inventory)
            for icon, l, v in [
                ("📦", "Products",    str(len(self.inventory))),
                ("💰", "Stock Value", f"₱{tv:,.0f}"),
                ("⚠",  "Low Stock",   str(sum(1 for i in self.inventory if i["quantity"] <= self.low_limit))),
            ]:
                b = tk.Frame(sr, bg=C["card"],
                             highlightbackground=C["border"], highlightthickness=1)
                b.pack(side="left", expand=True, fill="x", padx=4, ipady=8)
                tk.Label(b, text=icon, font=("Segoe UI", 14), bg=C["card"]).pack()
                tk.Label(b, text=v, font=("Segoe UI", 12, "bold"),
                         bg=C["card"], fg=C["primary"]).pack()
                tk.Label(b, text=l, font=F["small"], bg=C["card"], fg=C["subtext"]).pack()

        # Treeview style
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Inv.Treeview",
                        background=C["card"], foreground=C["text"],
                        fieldbackground=C["card"], rowheight=30, font=F["body"])
        style.configure("Inv.Treeview.Heading",
                        background=C["sidebar"], foreground="white",
                        font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("Inv.Treeview",
                  background=[("selected", C["treesel"])],
                  foreground=[("selected", C["text"])])

        if self.role == "admin":
            cols = ("Name", "Price", "Cost", "Qty", "Revenue", "Profit")
            widths = [150, 80, 80, 55, 95, 95]
        else:
            cols = ("Name", "Price", "Qty")
            widths = [220, 130, 100]

        tree = ttk.Treeview(w, columns=cols, show="headings",
                            style="Inv.Treeview", height=15)
        for col, wid in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=wid, anchor="center")

        tree.tag_configure("low",  background="#FDECEA", foreground=C["danger"])
        tree.tag_configure("even", background=C["row_alt"])
        tree.tag_configure("odd",  background=C["card"])

        for idx, i in enumerate(self.inventory):
            if i["quantity"] <= self.low_limit:
                tag = "low"
            else:
                tag = "even" if idx % 2 == 0 else "odd"

            if self.role == "admin":
                vals = (i["name"], f"₱{i['price']:,.2f}", f"₱{i['cost']:,.2f}",
                        i["quantity"], f"₱{i['revenue']:,.2f}", f"₱{i['profit']:,.2f}")
            else:
                vals = (i["name"], f"₱{i['price']:,.2f}", i["quantity"])

            tree.insert("", "end", tags=(tag,), values=vals)

        vsb = ttk.Scrollbar(w, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        back_cmd = self.show_admin_dashboard if self.role == "admin" else self.show_user_dashboard
        flat_btn(self.shell, "BACK", back_cmd,
                 C["danger"], C["danger_dk"], width=18).pack(pady=12)

    # ══════════════════════════════════════════════════════════════════════════
    #  SEARCH
    # ══════════════════════════════════════════════════════════════════════════
    def search_screen(self):
        self._clear()
        self._header("Search Product", "🔍")

        top = tk.Frame(self.shell, bg=C["bg"])
        top.pack(fill="x", padx=20, pady=12)

        sv = tk.StringVar()
        e = tk.Entry(top, textvariable=sv, font=("Segoe UI", 11),
                     relief="flat", bg=C["card"], fg=C["text"],
                     highlightbackground=C["primary"],
                     highlightcolor=C["primary"],
                     highlightthickness=2, bd=6,
                     insertbackground=C["primary"])
        e.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        e.focus()

        rf = tk.Frame(self.shell, bg=C["bg"])
        rf.pack(fill="both", expand=True, padx=20)

        def search():
            for w in rf.winfo_children():
                w.destroy()
            q = sv.get().strip().lower()
            if not q:
                messagebox.showerror("Error", "Enter a product name.", parent=self.root)
                return
            res = [i for i in self.inventory if q == i["name"].lower()]
            if not res:
                empty = tk.Frame(rf, bg=C["card"],
                                 highlightbackground=C["border"],
                                 highlightthickness=1)
                empty.pack(fill="x", pady=8, ipady=16)
                tk.Label(empty, text="🔍", font=("Segoe UI", 26),
                         bg=C["card"], fg=C["border"]).pack(pady=(10, 0))
                tk.Label(empty, text="Product not found",
                         font=("Segoe UI", 12, "bold"),
                         bg=C["card"], fg=C["danger"]).pack()
                tk.Label(empty, text=f"No exact match for \"{q}\"",
                         font=F["small"], bg=C["card"], fg=C["subtext"]).pack(pady=(2, 12))
                return

            for item in res:
                c = tk.Frame(rf, bg=C["card"],
                             highlightbackground=C["primary"],
                             highlightthickness=1)
                c.pack(fill="x", pady=6, ipady=8)

                hdr = tk.Frame(c, bg=C["primary_lt"])
                hdr.pack(fill="x")
                tk.Label(hdr, text=item["name"],
                         font=("Segoe UI", 12, "bold"),
                         bg=C["primary_lt"], fg=C["primary"],
                         padx=14, pady=6).pack(side="left")
                qty_bg = C["danger"] if item["quantity"] <= self.low_limit else C["success"]
                tk.Label(hdr, text=f"  {item['quantity']} in stock  ",
                         font=("Segoe UI", 9, "bold"),
                         bg=qty_bg, fg="white",
                         padx=8, pady=4).pack(side="right", padx=10, pady=6)

                chips = tk.Frame(c, bg=C["card"])
                chips.pack(fill="x", padx=14, pady=8)

                fields = [("🏷 Price", f"₱{item['price']:,.2f}")]
                if self.role == "admin":
                    fields += [
                        ("🔖 Cost",    f"₱{item['cost']:,.2f}"),
                        ("💰 Revenue", f"₱{item['revenue']:,.2f}"),
                        ("📈 Profit",  f"₱{item['profit']:,.2f}"),
                    ]
                for lbl_t, val in fields:
                    chip = tk.Frame(chips, bg=C["primary_lt"],
                                    highlightbackground=C["border"],
                                    highlightthickness=1)
                    chip.pack(side="left", padx=4, ipadx=10, ipady=4)
                    tk.Label(chip, text=lbl_t, font=F["small"],
                             bg=C["primary_lt"], fg=C["subtext"]).pack()
                    tk.Label(chip, text=val, font=("Segoe UI", 10, "bold"),
                             bg=C["primary_lt"], fg=C["text"]).pack()

        e.bind("<Return>", lambda _: search())
        flat_btn(top, "SEARCH", search, C["primary"], C["primary_dk"],
                 width=10).pack(side="left")

        back_cmd = self.show_admin_dashboard if self.role == "admin" else self.show_user_dashboard
        flat_btn(self.shell, "BACK", back_cmd,
                 C["danger"], C["danger_dk"], width=18).pack(pady=10)

    # ══════════════════════════════════════════════════════════════════════════
    #  LOW STOCK  (admin only)
    # ══════════════════════════════════════════════════════════════════════════
    def low_stock_screen(self):
        self._clear()
        self._header("Low Stock Alert", "⚠", "Admin Only")

        pad = tk.Frame(self.shell, bg=C["bg"])
        pad.pack(fill="both", expand=True, padx=20, pady=14)

        low_items = [i for i in self.inventory if i["quantity"] <= self.low_limit]

        if not low_items:
            empty = card(pad, fill="x", pady=10)
            empty.pack_configure(ipady=16)
            tk.Label(empty, text="✅", font=("Segoe UI", 30),
                     bg=C["card"], fg=C["success"]).pack(pady=(12, 0))
            tk.Label(empty, text="All stock levels are healthy",
                     font=("Segoe UI", 12, "bold"),
                     bg=C["card"], fg=C["success"]).pack()
            tk.Label(empty, text="No products below threshold of 5 units",
                     font=F["small"], bg=C["card"], fg=C["subtext"]).pack(pady=(2, 12))
        else:
            tk.Label(pad, text=f"{len(low_items)} item(s) require restocking",
                     font=F["small"], bg=C["bg"],
                     fg=C["danger"]).pack(anchor="w", pady=(0, 6))

            for item in low_items:
                row = tk.Frame(pad, bg=C["card"],
                               highlightbackground=C["danger"],
                               highlightthickness=1)
                row.pack(fill="x", pady=4)

                tk.Frame(row, bg=C["danger"], width=6).pack(side="left", fill="y", ipady=20)

                info = tk.Frame(row, bg=C["card"])
                info.pack(side="left", padx=12, pady=10, expand=True, fill="x")
                tk.Label(info, text=item["name"],
                         font=("Segoe UI", 11, "bold"),
                         bg=C["card"], fg=C["text"]).pack(anchor="w")
                tk.Label(info, text=f"₱{item['price']:,.2f}  •  Cost: ₱{item['cost']:,.2f}",
                         font=F["small"], bg=C["card"], fg=C["subtext"]).pack(anchor="w")

                badge_bg = C["danger"] if item["quantity"] == 0 else C["warning"]
                tk.Label(row,
                         text=f"  {item['quantity']} left  ",
                         font=("Segoe UI", 11, "bold"),
                         bg=badge_bg, fg="white",
                         padx=8, pady=4).pack(side="right", padx=12, pady=12)

        flat_btn(self.shell, "BACK", self.show_admin_dashboard,
                 C["danger"], C["danger_dk"], width=18).pack(pady=12)

    # ══════════════════════════════════════════════════════════════════════════
    #  SELL
    # ══════════════════════════════════════════════════════════════════════════
    def sell_screen(self):
        self._clear()
        self._header("Sell Product", "🛒")

        c = card(self.shell, padx=32, pady=24, fill="x", side="top")
        inner = tk.Frame(c, bg=C["card"])
        inner.pack(fill="x")

        tk.Label(inner, text="Sale Details", font=F["header"],
                 bg=C["card"], fg=C["text"]).pack(anchor="w", pady=(0, 10))

        tk.Label(inner, text="Product Name (exact match)",
                 font=F["small"], bg=C["card"], fg=C["subtext"]).pack(anchor="w")
        name = styled_entry(inner)
        name.pack(fill="x", ipady=5, pady=(2, 10))
        name.focus()

        tk.Label(inner, text="Quantity to Sell",
                 font=F["small"], bg=C["card"], fg=C["subtext"]).pack(anchor="w")
        qty = styled_entry(inner)
        qty.pack(fill="x", ipady=5, pady=(2, 12))

        receipt = tk.Label(inner, text="", font=F["body"],
                           bg="#EAF9F1", fg=C["text"],
                           justify="left", anchor="w",
                           padx=14, pady=10, wraplength=420)

        def sell():
            n = name.get().strip().lower()
            q = qty.get().strip()
            product = next((i for i in self.inventory if i["name"].lower() == n), None)
            if not product:
                messagebox.showerror("Error", "Product not found.", parent=self.root); return
            try:
                q = int(q)
                if q <= 0: raise ValueError
            except Exception:
                messagebox.showerror("Error", "Enter a valid positive quantity.", parent=self.root); return
            if q > product["quantity"]:
                messagebox.showerror("Error",
                    f"Only {product['quantity']} units available.", parent=self.root); return

            product["quantity"] -= q
            product["revenue"]  += product["price"] * q
            product["profit"]   += (product["price"] - product["cost"]) * q

            rev = product["price"] * q
            pro = (product["price"] - product["cost"]) * q
            receipt.config(
                text=(f"✔  Sold {q}× {product['name'].title()}\n"
                      f"    Revenue  : ₱{rev:,.2f}\n"
                      f"    Profit   : ₱{pro:,.2f}\n"
                      f"    Remaining: {product['quantity']} units")
            )
            receipt.pack(fill="x", pady=(6, 0))
            self._refresh_badge()

        br = tk.Frame(inner, bg=C["card"])
        br.pack(fill="x", pady=(4, 0))
        flat_btn(br, "SELL", sell, C["success"], C["success_dk"], width=14).pack(side="left", padx=(0, 8))
        back_cmd = self.show_admin_dashboard if self.role == "admin" else self.show_user_dashboard
        flat_btn(br, "BACK", back_cmd, C["danger"], C["danger_dk"], width=14).pack(side="left")

    # ══════════════════════════════════════════════════════════════════════════
    #  TOTAL ANALYSIS  (admin only)
    # ══════════════════════════════════════════════════════════════════════════
    def total_screen(self):
        self._clear()
        self._header("Total Analysis", "📊", "Admin Only")

        c = card(self.shell, padx=32, pady=24, fill="x", side="top")
        inner = tk.Frame(c, bg=C["card"])
        inner.pack(fill="x")

        tk.Label(inner, text="Select Metric", font=F["header"],
                 bg=C["card"], fg=C["text"]).pack(anchor="w", pady=(0, 10))

        choice = tk.StringVar(value="revenue")
        tr = sum(i["revenue"] for i in self.inventory)
        tp = sum(i["profit"]  for i in self.inventory)
        ts = sum(i["price"] * i["quantity"] for i in self.inventory)

        # Radio chip row
        chip_row = tk.Frame(inner, bg=C["card"])
        chip_row.pack(fill="x", pady=(0, 14))
        labels_map = {
            "revenue": ("💰", "Revenue",         tr),
            "profit":  ("📈", "Profit",          tp),
            "stock":   ("🏪", "Inventory Value", ts),
        }
        for val, (icon, lbl_t, amt) in labels_map.items():
            chip = tk.Frame(chip_row, bg=C["primary_lt"],
                            highlightbackground=C["border"],
                            highlightthickness=1)
            chip.pack(side="left", expand=True, fill="x", padx=4, ipady=8)
            tk.Label(chip, text=icon, font=("Segoe UI", 16),
                     bg=C["primary_lt"]).pack()
            tk.Label(chip, text=f"₱{amt:,.0f}",
                     font=("Segoe UI", 11, "bold"),
                     bg=C["primary_lt"], fg=C["text"]).pack()
            tk.Label(chip, text=lbl_t, font=F["small"],
                     bg=C["primary_lt"], fg=C["subtext"]).pack()
            tk.Radiobutton(chip, text="Select", variable=choice, value=val,
                           bg=C["primary_lt"], fg=C["primary"],
                           selectcolor=C["card"], activebackground=C["primary_lt"],
                           font=F["small"]).pack(pady=(4, 0))

        result_box = tk.Frame(inner, bg=C["sidebar"],
                              highlightbackground=C["sidebar"],
                              highlightthickness=1)
        result_box.pack(fill="x", pady=10, ipady=20)
        result_lbl = tk.Label(result_box, text="—",
                              font=("Segoe UI", 30, "bold"),
                              bg=C["sidebar"], fg="white")
        result_lbl.pack()
        result_sub = tk.Label(result_box, text="Press Calculate to see total",
                              font=F["small"], bg=C["sidebar"], fg=C["muted"])
        result_sub.pack()

        def calc():
            v = choice.get()
            total = {"revenue": tr, "profit": tp, "stock": ts}[v]
            result_lbl.config(text=f"₱{total:,.2f}")
            result_sub.config(text=labels_map[v][1])

        flat_btn(inner, "CALCULATE", calc,
                 C["primary"], C["primary_dk"], width=22).pack(pady=(6, 0))
        flat_btn(self.shell, "BACK", self.show_admin_dashboard,
                 C["danger"], C["danger_dk"], width=18).pack(pady=12)


# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    root = tk.Tk()
    app = InventoryApp(root)
    root.mainloop()