import tkinter as tk
from tkinter import ttk, messagebox
import datetime
import json
import os
import hashlib
import base64

# Zajistí nalezení souborů ve stejné složce
try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except:
    pass

# ---------- Helpers ----------
def hash_pass(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

# ---------- Managers ----------
class ProductManager:
    def __init__(self):
        self.products = []
        self.categories = ["Pečivo", "Mléčné", "Uzeniny", "Ovo/Zel", "Nápoje", "Ostatní"]

    def add_product(self, name, price, category="Ostatní"):
        if category == "Ovoce a zelenina": category = "Ovo/Zel"
        for p in self.products:
            if p.get("name") == name:
                p["price"] = round(float(price), 2)
                p["category"] = category
                return
        self.products.append({
            "name": name, 
            "price": round(float(price), 2),
            "category": category
        })

class SalesManager:
    def __init__(self):
        self.sales_history = []

    def record_sale(self, items, order_id, date, receipt_txt, payment_type, discount_value):
        items_copy = [{"name": i.get("name"), "price": float(i.get("price", 0)), "count": float(i.get("count", 1))} for i in items]
        self.sales_history.append({
            "order_id": order_id,
            "date": date,
            "items": items_copy,
            "receipt_txt": receipt_txt,
            "payment_type": payment_type,
            "discount": discount_value
        })

# ---------- Dialogs ----------
class EntryForm(tk.Toplevel):
    def __init__(self, parent, title, fields, defaults=None):
        super().__init__(parent)
        self.title(title)
        self.result = None
        self.vars = {}
        defaults = defaults or {}

        container = ttk.Frame(self, padding=20)
        container.pack(fill="both", expand=True)
        
        for field in fields:
            val = defaults.get(field, "")
            if val is None: val = ""
            var = tk.StringVar(value=str(val))
            self.vars[field] = var
            ttk.Label(container, text=field + ":").pack(anchor="w", pady=(5,0))
            entry = ttk.Entry(container, textvariable=var)
            entry.pack(fill="x", pady=(0, 5))
        
        ttk.Button(container, text="Uložit", command=self.save).pack(pady=15, fill="x")
        self.geometry("400x400")
        self.grab_set()

    def save(self):
        self.result = {k: v.get() for k, v in self.vars.items()}
        self.destroy()

class UserManagementDialog(tk.Toplevel):
    def __init__(self, parent, users_db, save_callback):
        super().__init__(parent)
        self.title("Správa uživatelů")
        self.geometry("700x500")
        self.users_db = users_db
        self.save_callback = save_callback
        self.grab_set()

        main_frame = ttk.Frame(self, padding=10)
        main_frame.pack(fill="both", expand=True)

        left_frame = ttk.LabelFrame(main_frame, text="Registrovaní uživatelé", padding=10)
        left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self.tree = ttk.Treeview(left_frame, columns=("User", "Role"), show="headings")
        self.tree.heading("User", text="Jméno")
        self.tree.heading("Role", text="Role")
        self.tree.column("User", width=120)
        self.tree.column("Role", width=80)
        self.tree.pack(fill="both", expand=True, pady=5)
        
        ttk.Button(left_frame, text="Smazat označeného", command=self.delete_user).pack(fill="x", pady=5)

        right_frame = ttk.LabelFrame(main_frame, text="Přidat nového", padding=10)
        right_frame.pack(side="right", fill="both", expand=True)
        
        ttk.Label(right_frame, text="Jméno:").pack(anchor="w")
        self.u_var = tk.StringVar()
        ttk.Entry(right_frame, textvariable=self.u_var).pack(fill="x", pady=(0, 10))

        ttk.Label(right_frame, text="Heslo:").pack(anchor="w")
        self.p_var = tk.StringVar()
        ttk.Entry(right_frame, textvariable=self.p_var, show="*").pack(fill="x", pady=(0, 10))

        ttk.Label(right_frame, text="Role:").pack(anchor="w")
        self.r_var = tk.StringVar(value="pokladni")
        ttk.Combobox(right_frame, textvariable=self.r_var, values=["pokladni", "admin"], state="readonly").pack(fill="x", pady=(0, 20))

        ttk.Button(right_frame, text="Registrovat uživatele", command=self.add_user).pack(fill="x")
        self.refresh_list()

    def refresh_list(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        for u in self.users_db:
            self.tree.insert("", "end", values=(u["username"], u["role"]))

    def add_user(self):
        u = self.u_var.get().strip().lower()
        p = self.p_var.get().strip()
        r = self.r_var.get()
        if not u or not p:
            messagebox.showerror("Chyba", "Vyplňte jméno a heslo.")
            return
        for existing in self.users_db:
            if existing["username"] == u:
                messagebox.showerror("Chyba", "Uživatel již existuje.")
                return
        self.users_db.append({"username": u, "password": hash_pass(p), "role": r})
        self.save_callback()
        self.refresh_list()
        self.u_var.set("")
        self.p_var.set("")
        messagebox.showinfo("OK", f"Uživatel {u} přidán.")

    def delete_user(self):
        sel = self.tree.selection()
        if not sel: return
        item = self.tree.item(sel[0])
        uname = item['values'][0]
        if uname == "user": 
             if not messagebox.askyesno("Pozor", "Mažete hlavního admina 'user'. Opravdu?"): return
        if messagebox.askyesno("Smazat", f"Smazat uživatele {uname}?"):
            self.users_db[:] = [u for u in self.users_db if u['username'] != uname]
            self.save_callback()
            self.refresh_list()

class AdminAuthDialog(tk.Toplevel):
    def __init__(self, parent, users_db):
        super().__init__(parent)
        self.title("Autorizace Resetu")
        self.geometry("350x250")
        self.result = False
        self.users_db = users_db
        self.grab_set()
        ttk.Label(self, text="Pro reset systému je nutné schválení admina.", font=("Segoe UI", 9, "bold"), foreground="red", wraplength=300).pack(pady=10)
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Vyberte admina:").pack(anchor="w")
        admins = [u["username"] for u in self.users_db if u.get("role") == "admin"]
        self.admin_var = tk.StringVar()
        cb = ttk.Combobox(f, textvariable=self.admin_var, values=admins, state="readonly")
        if admins: cb.current(0)
        cb.pack(fill="x", pady=5)
        ttk.Label(f, text="Heslo:").pack(anchor="w")
        self.pass_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.pass_var, show="*").pack(fill="x", pady=5)
        ttk.Button(f, text="Potvrdit SMAZÁNÍ", command=self.verify).pack(pady=15)
    def verify(self):
        user = self.admin_var.get()
        pwd = self.pass_var.get()
        pwd_hash = hash_pass(pwd)
        for u in self.users_db:
            if u["username"] == user and u["password"] == pwd_hash and u["role"] == "admin":
                self.result = True; self.destroy(); return
        messagebox.showerror("Chyba", "Nesprávné heslo admina!")

class ProductForm(tk.Toplevel):
    def __init__(self, parent, title, categories, default_data=None):
        super().__init__(parent)
        self.title(title)
        self.result = None
        default_data = default_data or {}
        frm = ttk.Frame(self, padding=15)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Název produktu:").pack(anchor="w")
        self.name_var = tk.StringVar(value=default_data.get("name", ""))
        ttk.Entry(frm, textvariable=self.name_var).pack(fill="x", pady=(0, 10))
        ttk.Label(frm, text="Cena (CZK):").pack(anchor="w")
        self.price_var = tk.StringVar(value=str(default_data.get("price", "")))
        ttk.Entry(frm, textvariable=self.price_var).pack(fill="x", pady=(0, 10))
        ttk.Label(frm, text="Kategorie:").pack(anchor="w")
        self.cat_var = tk.StringVar(value=default_data.get("category", "Ostatní"))
        ttk.Combobox(frm, textvariable=self.cat_var, values=categories, state="readonly").pack(fill="x", pady=(0, 15))
        ttk.Button(frm, text="Uložit", command=self.save).pack(fill="x")
        self.geometry("350x300")
        self.grab_set()
    def save(self):
        name = self.name_var.get().strip()
        try: price = float(self.price_var.get())
        except: return
        self.result = {"name": name, "price": price, "category": self.cat_var.get()}
        self.destroy()

class OrderDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Dokončení")
        self.geometry("360x240")
        self.result = None
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Typ platby:").pack(anchor="w", pady=(0,6))
        payment_var = tk.StringVar(value="Hotově")
        ttk.Combobox(frm, textvariable=payment_var, values=["Hotově", "Kartou", "Převodem"], state="readonly").pack(fill="x", pady=9)
        ttk.Label(frm, text="Sleva (CZK):").pack(anchor="w", pady=(0,3))
        discount_var = tk.StringVar(value="0.0")
        ttk.Entry(frm, textvariable=discount_var).pack(fill="x", pady=12)
        btns = ttk.Frame(frm)
        btns.pack(pady=6)
        ttk.Button(btns, text="Potvrdit", command=self.save).pack(side="left", padx=8, expand=True)
        ttk.Button(btns, text="Zrušit", command=self.cancel).pack(side="left", padx=8, expand=True)
        self.payment_var = payment_var
        self.discount_var = discount_var
        self.grab_set()
    def save(self):
        self.result = {"payment_type": self.payment_var.get(), "discount": self.discount_var.get()}
        self.destroy()
    def cancel(self): self.destroy()

class ReceiptWindow(tk.Toplevel):
    def __init__(self, parent, text_content):
        super().__init__(parent)
        self.title("Účtenka - Náhled")
        self.geometry("450x550")
        self.txt = tk.Text(self, font=("Consolas", 10), padx=10, pady=10)
        self.txt.insert("1.0", text_content)
        self.txt.configure(state="disabled")
        self.txt.pack(fill="both", expand=True)
        btn_frame = ttk.Frame(self, padding=10)
        btn_frame.pack(fill="x")
        ttk.Button(btn_frame, text="Vytisknout (TXT)", command=lambda: self.print_receipt(text_content)).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Zavřít", command=self.destroy).pack(side="right", padx=5)
    def print_receipt(self, content):
        try:
            filename = f"uctenka_{int(datetime.datetime.now().timestamp())}.txt"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(content)
            messagebox.showinfo("Tisk", f"Účtenka uložena do souboru:\n{filename}")
        except Exception as e: messagebox.showerror("Chyba", str(e))

class DeleteProductsDialog(tk.Toplevel):
    def __init__(self, parent, products, delete_callback):
        super().__init__(parent)
        self.title("Smazat produkty")
        self.geometry("400x400")
        self.products = products
        self.delete_callback = delete_callback
        self.grab_set()
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Vyberte produkt:").pack(anchor="w")
        scrollbar = ttk.Scrollbar(frm, orient="vertical")
        self.lb = tk.Listbox(frm, selectmode="single", yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.lb.yview)
        self.lb.pack(side="left", fill="both", expand=True, pady=5)
        scrollbar.pack(side="right", fill="y", pady=5)
        self._refresh_list()
        btnf = ttk.Frame(self, padding=10)
        btnf.pack(fill="x")
        ttk.Button(btnf, text="Smazat", command=self._delete_selected).pack(side="left", padx=5)
        ttk.Button(btnf, text="Zavřít", command=self.destroy).pack(side="right", padx=5)
    def _refresh_list(self):
        self.lb.delete(0, 'end')
        for p in self.products: self.lb.insert('end', f"{p['name']} ({p['price']} Kč)")
    def _delete_selected(self):
        sel = self.lb.curselection()
        if not sel: return
        p = self.products[sel[0]]
        if messagebox.askyesno("Smazat", f"Smazat {p['name']}?"):
            if self.delete_callback(p): self._refresh_list()

# ---------- NumericPad (Kompaktní pro 13") ----------
class NumericPad(ttk.Frame):
    def __init__(self, parent, on_confirm_callback):
        super().__init__(parent, padding=2)
        self.on_confirm = on_confirm_callback
        self.display_var = tk.StringVar(value="0")
        self.info_var = tk.StringVar(value="")
        self.active_product = None
        self.edit_index = None
        self.active = False
        self._seqs = []
        
        df = ttk.Frame(self)
        df.pack(fill="x", pady=(0, 2))
        ttk.Label(df, textvariable=self.info_var, anchor="w", font=("Segoe UI", 9)).pack(side="top", fill="x")
        
        entry_frame = ttk.Frame(df)
        entry_frame.pack(fill="x")
        tk.Label(entry_frame, textvariable=self.display_var, font=("Consolas", 20), anchor="e", bg="white", relief="sunken", bd=1).pack(side="left", fill="x", expand=True)
        ttk.Button(entry_frame, text="CLR", command=self._clear, width=5).pack(side="left", padx=(2,0), fill="y")

        # Compact Grid
        bf = ttk.Frame(self)
        bf.pack(pady=2, fill="both", expand=True)
        keys = [
            ("7", 0, 0), ("8", 0, 1), ("9", 0, 2),
            ("4", 1, 0), ("5", 1, 1), ("6", 1, 2),
            ("1", 2, 0), ("2", 2, 1), ("3", 2, 2),
            (".", 3, 0), ("0", 3, 1), ("⌫", 3, 2),
        ]
        # PADDINGY (ipady) pro kompaktnost
        for k, r, c in keys:
            if k == "⌫": cmd = self._back
            elif k == ".": cmd = lambda: self._press(".")
            else: cmd = lambda x=k: self._press(x)
            b = ttk.Button(bf, text=k, command=cmd, width=5)
            # IPADY menší
            b.grid(row=r, column=c, padx=2, pady=2, ipady=3, sticky="nsew")
        
        # Styl pro Enter
        s = ttk.Style()
        s.configure("Enter.TButton", font=("Arial", 14, "bold")) 
        ok_btn = ttk.Button(bf, text="↵", command=self._confirm, style="Enter.TButton", width=5)
        ok_btn.grid(row=0, column=3, rowspan=4, padx=(5,0), pady=2, sticky="nsew")
        
        bf.columnconfigure(0, weight=1); bf.columnconfigure(1, weight=1); bf.columnconfigure(2, weight=1); bf.columnconfigure(3, weight=1)
        bf.rowconfigure(0, weight=1); bf.rowconfigure(1, weight=1); bf.rowconfigure(2, weight=1); bf.rowconfigure(3, weight=1)

    def _activate(self):
        if self.active: return
        p = self.winfo_toplevel()
        for k in "0123456789": 
            s=f"<KeyPress-{k}>"
            p.bind(s, lambda e,x=k: self._press(x))
            self._seqs.append(s)
        p.bind(".", lambda e: self._press("."))
        self._seqs.append(".")
        p.bind(",", lambda e: self._press("."))
        self._seqs.append(",")
        p.bind("<BackSpace>", lambda e: self._back())
        self._seqs.append("<BackSpace>")
        p.bind("<Return>", lambda e: self._confirm())
        self._seqs.append("<Return>")
        self.active = True
    def _deactivate(self):
        if not self.active: return
        p = self.winfo_toplevel()
        for s in self._seqs: 
            try: p.unbind(s)
            except: pass
        self._seqs.clear(); self.active = False
    def start_for_product(self, product, edit_index=None, initial="0"):
        self.active_product = product; self.edit_index = edit_index
        n = product.get("name","")
        self.info_var.set(f"{n}")
        try: val = float(initial); self.display_var.set(str(int(val)) if val.is_integer() else str(val))
        except: self.display_var.set("0")
        self._activate()
    def _press(self, ch):
        c = self.display_var.get()
        if ch=="." and "." in c: return
        if c=="0" and ch!=".": c=""
        if len(c)>8: return
        self.display_var.set(c+ch)
    def _back(self):
        c = self.display_var.get()
        self.display_var.set(c[:-1] if len(c)>1 else "0")
    def _clear(self): self.display_var.set("0")
    def _confirm(self):
        try:
            v = float(self.display_var.get())
            if v<0: raise ValueError
            if self.on_confirm: self.on_confirm(self.active_product, v, self.edit_index)
            self._clear(); self.info_var.set(""); self.active_product=None; self._deactivate()
        except: pass

# ---------- Main App ----------
class PokladniSystem:
    def __init__(self, root):
        self.root = root
        self.root.title("PSystem")
        # Výška 650 je pro 1366x768 bezpečná
        self.root.geometry("1000x650") 
        try: self.root.configure(bg="#f0f0f0")
        except: pass
        
        self.product_manager = ProductManager()
        self.sales_manager = SalesManager()
        self.shopping_list = []
        self.company_info = {"name":"Potraviny","address":"","tel":"","email":"","footer":"Děkujeme za nákup"}
        self.logged_username = None; self.logged_role = None
        self.current_category = None 
        self.search_var = tk.StringVar(); self.status_var = tk.StringVar()
        self.cat_btns = {}
        
        self.users = self.load_login_data()
        self.load_data()
        self._init_styles()
        self.login_screen()
        self.root.bind("<F4>", lambda e: self.complete_order())
        
    def _init_styles(self):
        s = ttk.Style()
        try: s.theme_use("clam")
        except: pass
        s.configure(".", font=("Segoe UI", 10))
        s.configure("Category.TButton", font=("Segoe UI", 10))
        s.configure("SelectedCategory.TButton", font=("Segoe UI", 10, "bold"), background="#90caf9")
        s.configure("Treeview", rowheight=24, font=("Segoe UI", 10))
        s.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
    
    def create_menu(self):
        self.menubar = tk.Menu(self.root)
        if self.logged_role == "admin":
            self.admin_menu = tk.Menu(self.menubar, tearoff=0)
            self.admin_menu.add_command(label="Nový produkt", command=self.add_prod_diag)
            self.admin_menu.add_command(label="Smazat produkt (DB)", command=self.del_prod_diag)
            self.admin_menu.add_separator()
            self.admin_menu.add_command(label="Firemní údaje", command=self.set_company)
            self.admin_menu.add_command(label="Export JSON", command=self.export_json)
            self.admin_menu.add_command(label="Import JSON", command=self.import_json)
            self.menubar.add_cascade(label="Správa", menu=self.admin_menu)
        self.root.config(menu=self.menubar)
    
    def load_login_data(self):
        default_user = {"username": "user", "password": hash_pass("pass"), "role": "admin"}
        file_path = "login_data.json"
        
        if os.path.exists(file_path):
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)
                    res = []
                    if isinstance(data, list) and len(data) > 0:
                        for u in data:
                            try:
                                nm = base64.b64decode(u["username"]).decode().lower()
                            except:
                                nm = u["username"].lower()
                            res.append({"username": nm, "password": u["password"], "role": u.get("role", "pokladni")})
                        return res
            except: pass
        
        try: 
            encoded_user = {
                "username": base64.b64encode(default_user["username"].encode()).decode(),
                "password": default_user["password"],
                "role": default_user["role"]
            }
            with open(file_path, "w") as f:
                json.dump([encoded_user], f, indent=2)
        except: pass
        
        return [default_user]
        
    def save_login_data(self):
        o = []
        for u in self.users:
            o.append({"username":base64.b64encode(u["username"].encode()).decode(), "password":u["password"], "role":u.get("role","pokladni")})
        with open("login_data.json","w") as f: json.dump(o,f,indent=2)
        
    def login_screen(self):
        for w in self.root.winfo_children(): w.destroy()
        self.root.config(menu=tk.Menu(self.root))
        
        f = ttk.Frame(self.root, padding=40)
        f.place(relx=0.5, rely=0.5, anchor="center")
        
        tk.Label(f, text="PSystem Login", font=("Segoe UI", 24)).pack(pady=20)
        
        u_frame = ttk.Frame(f); u_frame.pack(pady=5, fill="x")
        ttk.Label(u_frame, text="Uživatel:").pack(anchor="w")
        u_ent = ttk.Entry(u_frame, width=30)
        u_ent.pack(pady=5)
        u_ent.focus()
        
        p_frame = ttk.Frame(f); p_frame.pack(pady=5, fill="x")
        ttk.Label(p_frame, text="Heslo:").pack(anchor="w")
        p_ent = ttk.Entry(f, show="*", width=30)
        p_ent.pack(pady=5)
        
        lbl = ttk.Label(f, text="", foreground="red"); lbl.pack(pady=5)
        
        def login():
            un = u_ent.get().lower()
            p = hash_pass(p_ent.get())
            for u in self.users:
                if u["username"]==un and u["password"]==p:
                    self.logged_username = un; self.logged_role = u.get("role","pokladni")
                    self.main_screen(); return
            lbl["text"] = "Chyba: Nesprávné údaje"
            
        ttk.Button(f, text="Přihlásit", command=login).pack(pady=20, fill="x", ipady=5)
        p_ent.bind("<Return>", lambda e: login())
    
    def main_screen(self):
        for w in self.root.winfo_children(): w.destroy()
        self.create_menu()
        
        # Header
        h = ttk.Frame(self.root, padding=5)
        h.pack(fill="x")
        ttk.Label(h, text=f"Obsluha: {self.logged_username}", font=("Segoe UI", 10, "bold")).pack(side="left", padx=5)
        
        # Admin Tlačítka nahoře
        if self.logged_role == "admin":
            admin_bar = ttk.Frame(h)
            admin_bar.pack(side="right")
            ttk.Button(admin_bar, text="Odhlásit", command=self.logout).pack(side="right", padx=2)
            ttk.Button(admin_bar, text="Firma", command=self.set_company).pack(side="right", padx=2)
            ttk.Button(admin_bar, text="Smazat", command=self.del_prod_diag).pack(side="right", padx=2)
            ttk.Button(admin_bar, text="Nový prod.", command=self.add_prod_diag).pack(side="right", padx=2)
        else:
            ttk.Button(h, text="Odhlásit", command=self.logout).pack(side="right", padx=5)

        # Main Split
        paned = ttk.Panedwindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill="both", expand=True, padx=5, pady=5)
        
        # LEFT SIDE
        left = ttk.Frame(paned)
        paned.add(left, weight=5)
        
        # Categories
        cat_f = ttk.Frame(left)
        cat_f.pack(fill="x", pady=(0, 5))
        self.cat_btns[None] = ttk.Button(cat_f, text="VŠE", style="Category.TButton", command=lambda: self.filter_cat(None))
        self.cat_btns[None].pack(side="left", padx=1, fill="x", expand=True)
        for c in self.product_manager.categories:
            b = ttk.Button(cat_f, text=c[:10], style="Category.TButton", command=lambda x=c: self.filter_cat(x))
            b.pack(side="left", padx=1, fill="x", expand=True)
            self.cat_btns[c] = b
            
        # Search
        sf = ttk.Frame(left)
        sf.pack(fill="x", pady=(0, 5))
        ttk.Entry(sf, textvariable=self.search_var, font=("Segoe UI", 11)).pack(side="left", fill="x", expand=True, padx=(0,5))
        ttk.Button(sf, text="Vyčistit", command=lambda: (self.search_var.set(""), self.update_prods())).pack(side="left")
        self.search_var.trace("w", lambda *a: self.update_prods())
        
        # Product Grid
        prod_container = ttk.Frame(left)
        prod_container.pack(fill="both", expand=True)
        self.prod_canvas = tk.Canvas(prod_container, bg="#f9f9f9")
        self.prod_scrollbar = ttk.Scrollbar(prod_container, orient="vertical", command=self.prod_canvas.yview)
        self.prod_frame = ttk.Frame(self.prod_canvas)
        self.prod_frame.bind("<Configure>", lambda e: self.prod_canvas.configure(scrollregion=self.prod_canvas.bbox("all")))
        self.prod_canvas.create_window((0, 0), window=self.prod_frame, anchor="nw")
        self.prod_canvas.configure(yscrollcommand=self.prod_scrollbar.set)
        self.prod_canvas.pack(side="left", fill="both", expand=True)
        self.prod_scrollbar.pack(side="right", fill="y")
        
        def _on_mousewheel(event):
            self.prod_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        self.prod_canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        # RIGHT SIDE (Cart)
        right = ttk.Frame(paned, padding=(5,0,0,0))
        paned.add(right, weight=3)
        
        # ZMĚNA POŘADÍ PACKINGU PRO PRAVOU STRANU (Bottom-up přístup)
        # Aby tlačítko ZAPLATIT bylo vždy vidět dole
        
        # 1. ZAPLATIT BUTTON (Bottom) - Dáváme ho první od spodu
        pay_btn = tk.Button(right, text="ZAPLATIT (F4)", bg="#4CAF50", fg="white", font=("Segoe UI", 14, "bold"), command=self.complete_order)
        pay_btn.pack(side="bottom", fill="x", ipady=5, padx=5, pady=5)
        
        # 2. Celková cena (Nad tlačítkem zaplatit)
        self.lbl_tot = ttk.Label(right, text="0.00 Kč", font=("Segoe UI", 16, "bold"), anchor="center", background="#e0e0e0", padding=5)
        self.lbl_tot.pack(side="bottom", fill="x", pady=(0, 5))
        
        # 3. Numpad (Nad cenou)
        self.numpad = NumericPad(right, self.numpad_ok)
        self.numpad.pack(side="bottom", fill="x", pady=2)
        
        # 4. Controls (Historie, Odebrat) - Nad numpadem
        ctrl = ttk.Frame(right)
        ctrl.pack(side="bottom", fill="x", pady=2)
        ttk.Button(ctrl, text="Odebrat", command=self.rem_item).pack(side="left", fill="x", expand=True, padx=1)
        if self.logged_role == "admin":
            ttk.Button(ctrl, text="Reset", command=self.reset_auth).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(ctrl, text="Historie", command=self.hist).pack(side="left", fill="x", expand=True, padx=1)
        
        # 5. Tabulka (Zabere zbytek místa nahoře)
        tf = ttk.Frame(right)
        tf.pack(side="top", fill="both", expand=True)
        cols = ("N", "K", "C", "T")
        self.tree = ttk.Treeview(tf, columns=cols, show="headings")
        self.tree.heading("N", text="Položka"); self.tree.column("N", width=110)
        self.tree.heading("K", text="Ks"); self.tree.column("K", width=35, anchor="e")
        self.tree.heading("C", text="Cena/ks"); self.tree.column("C", width=55, anchor="e")
        self.tree.heading("T", text="Celkem"); self.tree.column("T", width=55, anchor="e")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self.tree_dbl)
        self.tree.bind("<Button-3>", self.tree_rclick)
        
        self.filter_cat(None)
        self.update_cart()
        
    def filter_cat(self, cat):
        self.current_category = cat
        for c, b in self.cat_btns.items():
            try: b.configure(style="SelectedCategory.TButton" if c==cat else "Category.TButton")
            except: pass
        self.update_prods()
    
    def update_prods(self):
        for w in self.prod_frame.winfo_children(): w.destroy()
        q = self.search_var.get().lower()
        cols = 3
        items = [p for p in self.product_manager.products if (not self.current_category or p.get("category")==self.current_category) and (not q or q in p["name"].lower())]
        
        for i, p in enumerate(items):
            r, c = i//cols, i%cols
            # Modernější vzhled karty produktu
            f = tk.Frame(self.prod_frame, bg="#f9f9f9", bd=1, relief="solid")
            f.grid(row=r, column=c, padx=3, pady=3, sticky="nsew")
            self.prod_frame.grid_columnconfigure(c, weight=1, minsize=110)
            
            txt = f"{p['name']}\n{p['price']:.2f} Kč"
            b = tk.Button(f, text=txt, font=("Segoe UI", 10), bg="#ffffff", relief="flat", command=lambda x=p: self.prod_click(x))
            b.pack(fill="both", expand=True, ipadx=5, ipady=10)
            
        self.prod_frame.update_idletasks()
        self.prod_canvas.configure(scrollregion=self.prod_canvas.bbox("all"))
    
    def prod_click(self, p): self.numpad.start_for_product(p, initial="0")
    
    def numpad_ok(self, p, val, idx):
        if idx is None:
            if val>0: self.add_to_cart(p, val)
        else:
            if val==0: del self.shopping_list[int(idx)]
            else: self.shopping_list[int(idx)]["count"] = val
            self.update_cart()
    
    def add_to_cart(self, p, val):
        for i in self.shopping_list:
            if i["name"]==p["name"]: i["count"]+=val; self.update_cart(); return
        self.shopping_list.append({"name":p["name"], "price":p["price"], "count":val}); self.update_cart()
    
    def update_cart(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        tot = 0
        for i in self.shopping_list:
            c = float(i["count"]); p = float(i["price"]); t = c*p
            cs = str(int(c)) if c.is_integer() else f"{c:.3f}"
            self.tree.insert("", "end", values=(i["name"], cs, f"{p:.2f}", f"{t:.2f}")); tot+=t
        self.lbl_tot.config(text=f"Celkem: {tot:.2f} Kč")
    
    def tree_dbl(self, e):
        s = self.tree.focus()
        if not s: return
        idx = self.tree.index(s)
        self.numpad.start_for_product(self.shopping_list[idx], idx, str(self.shopping_list[idx]["count"]))
    
    def tree_rclick(self, e):
        iid = self.tree.identify_row(e.y)
        if iid: 
            m = tk.Menu(self.root, tearoff=0)
            m.add_command(label="Smazat", command=lambda: (self.shopping_list.pop(self.tree.index(iid)), self.update_cart()))
            m.post(e.x_root, e.y_root)
            
    def rem_item(self):
        s = self.tree.selection()
        if s: 
            del self.shopping_list[self.tree.index(s[0])]
            self.update_cart()
    
    def complete_order(self):
        if not self.shopping_list: return
        dlg = OrderDialog(self.root); self.root.wait_window(dlg)
        if not dlg.result: return
        disc = 0.0
        try: disc = float(dlg.result["discount"])
        except: pass
        oid = f"OBJ-{int(datetime.datetime.now().timestamp())}"; now = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        
        lines = []
        c_name = self.company_info.get("name", "")
        if c_name: lines.append(c_name)
        c_addr = self.company_info.get("address", "")
        if c_addr: lines.append(c_addr)
        c_tel = self.company_info.get("tel", "")
        if c_tel: lines.append(f"Tel: {c_tel}")
        c_mail = self.company_info.get("email", "")
        if c_mail: lines.append(f"Email: {c_mail}")
        
        lines.append("")
        lines += ["ÚČTENKA", f"ID: {oid}", f"Datum: {now}", "-"*30]
        
        tot = 0
        for i in self.shopping_list:
            c = i["count"]; p = i["price"]; sub = c*p; tot+=sub
            cs = str(int(c)) if c.is_integer() else f"{c:.3f}"
            lines.append(f"{i['name']}"); lines.append(f"  {cs} x {p:.2f} = {sub:.2f}")
        lines.append("-" * 30); lines.append(f"Celkem: {tot:.2f} Kč"); lines.append(f"Sleva:  {disc:.2f} Kč"); lines.append(f"K úhradě: {max(0, tot-disc):.2f} Kč")
        
        footer = self.company_info.get("footer", "")
        if footer:
            lines.append("-" * 30)
            lines.append(footer)
            
        txt = "\n".join(lines)
        try: 
            with open("receipt.txt","w",encoding="utf-8") as f:
                f.write(txt)
        except: pass
        self.sales_manager.record_sale(self.shopping_list, oid, now, txt, dlg.result["payment_type"], disc)
        self.save_data()
        ReceiptWindow(self.root, txt)
        self.shopping_list.clear()
        self.update_cart()
        
    def save_data(self):
        d = {"products":self.product_manager.products, "history":self.sales_manager.sales_history, "company":self.company_info}
        try:
            with open("pokladna_data.json","w",encoding="utf-8") as f: json.dump(d,f,ensure_ascii=False,indent=2)
        except: pass
        
    def load_data(self):
        if os.path.exists("pokladna_data.json"):
            try:
                with open("pokladna_data.json","r",encoding="utf-8") as f:
                    d = json.load(f)
                    self.product_manager.products = d.get("products",[])
                    for p in self.product_manager.products:
                        if p.get("category") == "Ovoce a zelenina": p["category"] = "Ovo/Zel"
                        p["price"] = float(p.get("price", 0))
                    self.sales_manager.sales_history = d.get("history",[])
                    self.company_info = d.get("company", self.company_info)
            except: pass
            
    def manage_users(self): UserManagementDialog(self.root, self.users, self.save_login_data)
    
    def reset_auth(self): 
        auth = AdminAuthDialog(self.root, self.users)
        self.root.wait_window(auth)
        if auth.result:
            if messagebox.askyesno("Potvrzení", "Opravdu smazat produkty a košík?"): 
                self.product_manager.products=[]
                self.shopping_list=[]
                self.save_data()
                self.update_prods()
                self.update_cart()
                messagebox.showinfo("Hotovo", "Systém resetován.")
                
    def set_company(self): 
        f = EntryForm(self.root, "Firma", ["name","address","tel","email","footer"], self.company_info)
        self.root.wait_window(f) 
        if f.result:
            self.company_info = f.result
            self.save_data()
    
    def set_receipt_format(self): EntryForm(self.root, "Šablona účtenky (Info)", ["header","footer"])
    
    def export_json(self): self.save_data(); messagebox.showinfo("OK", "Uloženo pokladna_data.json")
    
    def import_json(self): self.load_data(); self.update_prods(); messagebox.showinfo("OK", "Načteno")
    
    def add_prod_diag(self):
        f = ProductForm(self.root, "Nový", self.product_manager.categories)
        self.root.wait_window(f)
        if f.result: 
            self.product_manager.add_product(f.result["name"], f.result["price"], f.result["category"])
            self.save_data()
            self.update_prods()
            
    def del_prod_diag(self):
        def cb(p): 
            self.product_manager.products = [x for x in self.product_manager.products if x["name"]!=p["name"]]
            self.save_data()
            self.update_prods()
            return True
        DeleteProductsDialog(self.root, self.product_manager.products, cb)
        
    def hist(self): 
        t=tk.Toplevel(self.root)
        t.title("Historie")
        t.geometry("500x400")
        tr=ttk.Treeview(t,columns=("ID", "D","C"),show="headings")
        tr.heading("ID", text="ID"); tr.heading("D",text="Datum"); tr.heading("C",text="Cena")
        tr.pack(fill="both",expand=True)
        for s in reversed(self.sales_manager.sales_history):
            sum_p = sum([i["price"]*i["count"] for i in s["items"]]) - s.get("discount",0)
            tr.insert("","end",values=(s["order_id"], s["date"], f"{sum_p:.2f}"))
        def open_detail(e):
            sel = tr.selection()
            if not sel: return
            oid = tr.item(sel[0])['values'][0]
            for sale in self.sales_manager.sales_history:
                if sale["order_id"] == str(oid): ReceiptWindow(t, sale["receipt_txt"]); return
        tr.bind("<Double-1>", open_detail)
        
    def logout(self): self.logged_username = None; self.shopping_list.clear(); self.login_screen()

if __name__=="__main__":
    root = tk.Tk()
    app = PokladniSystem(root)
    root.mainloop()