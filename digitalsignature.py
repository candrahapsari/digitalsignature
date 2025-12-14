import tkinter as tk
from tkinter import filedialog, messagebox, Canvas, Scrollbar, ttk, Text, END
import fitz 
import hashlib
import json
import os
import qrcode
import random
import difflib
from PIL import Image, ImageTk

# PALET WARNA
COLOR_BG_SIDEBAR = "#2C3E50"  
COLOR_BG_MAIN = "#F7F9F9"     
COLOR_CARD_BG = "#FFFFFF"     
COLOR_BTN_PRIMARY = "#3498DB" 
COLOR_BTN_SUCCESS = "#2ECC71" 
COLOR_BTN_WARNING = "#F39C12" 
COLOR_BTN_DANGER = "#E74C3C"  
COLOR_TEXT_LIGHT = "#ECF0F1"  
COLOR_TEXT_DARK = "#2C3E50"   

# ==========================================
# KONFIGURASI DAN LOGIKA KRIPTOGRAFI
# ==========================================

# Daftar bilangan prima untuk pembuatan kunci RSA
PRIMES_LIST = [
    61, 53, 47, 59, 67, 71, 73, 79, 83, 89, 97, 101, 103, 107, 109, 113, 
    127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179, 181, 191, 193,
    197, 199, 211, 223, 227, 229, 233, 239, 241, 251, 257, 263, 269, 271
]

def gcd(a, b):
    while b != 0: a, b = b, a % b
    return a

def multiplicative_inverse(e, phi):
    d, x1, x2, y1 = 0, 0, 1, 1
    temp_phi = phi
    while e > 0:
        temp1 = temp_phi // e
        temp2 = temp_phi - temp1 * e
        temp_phi, e = e, temp2
        x = x2 - temp1 * x1
        y = d - temp1 * y1
        x2, x1 = x, x
        d, y1 = y, y
    if temp_phi == 1: return d + phi

def generate_keypair(p, q):
    n = p * q
    phi = (p - 1) * (q - 1)
    e = 65537 
    d = multiplicative_inverse(e, phi)
    return ((e, n), (d, n))

# ==========================================
# LOGIKA GENERATOR QR
# ==========================================
def create_high_res_qr(data, logo_path):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=20, border=1)
    qr.add_data(data)
    qr.make(fit=True)
    img_qr = qr.make_image(fill_color="black", back_color="white").convert('RGB')
    if logo_path and os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path)
            logo_size = int(img_qr.size[0] * 0.20) 
            logo = logo.resize((logo_size, logo_size), Image.Resampling.LANCZOS)
            pos = ((img_qr.size[0] - logo.size[0]) // 2, (img_qr.size[1] - logo.size[1]) // 2)
            img_qr.paste(logo, pos)
        except: pass
    img_qr.save("temp_qr_hd.png")
    return "temp_qr_hd.png"

# =================
# GUI UTAMA
# =================

class ThreeTabApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SISTEM DIGITAL SIGNATURE KELOMPOK 2")
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = int(screen_width * 0.8)
        window_height = int(screen_height * 0.8)
        x_position = (screen_width - window_width) // 2
        y_position = (screen_height - window_height) // 2
        
        self.root.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
        self.root.minsize(900, 600)
        self.root.configure(bg=COLOR_BG_MAIN)

        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TNotebook', background=COLOR_BG_MAIN, borderwidth=0)
        style.configure('TNotebook.Tab', font=('Segoe UI', 11, 'bold'), padding=[20, 10], background="#E9F2F7") 
        style.map('TNotebook.Tab', background=[('selected', COLOR_BG_MAIN)]) 

        self.tabs = ttk.Notebook(root)
        self.tab_sign = tk.Frame(self.tabs, bg=COLOR_BG_MAIN)
        self.tab_valid = tk.Frame(self.tabs, bg=COLOR_BG_MAIN)
        self.tab_forensic = tk.Frame(self.tabs, bg=COLOR_BG_MAIN)
        
        self.tabs.add(self.tab_sign, text=' ✒️ SIGNER ')
        self.tabs.add(self.tab_valid, text=' 🔐 VALIDATOR ')
        self.tabs.add(self.tab_forensic, text=' 🕵️ CEK KEASLIAN FILE ')
        self.tabs.pack(expand=1, fill="both")

        self.doc = None
        self.scale = 1.0
        self.pdf_path = ""
        self.logo_path = ""
        self.qr_item_id = None
        self.generated_key_data = None 
        self.current_file_hash = ""
        self.FIXED_QR_SIZE_PT = 50 
        self.val_pdf_path = ""
        self.val_key_path = ""
        self.val_doc = None
        self.val_page_index = 0
        self.for_suspect_path = ""
        self.for_original_path = ""
        self.for_orig_doc = None
        self.for_susp_doc = None
        self.for_orig_page_index = 0
        self.for_susp_page_index = 0
        self.for_orig_zoom = 1.0  
        self.for_susp_zoom = 1.0  
        self.for_susp_zoom = 1.0  
        self.val_zoom = 1.0
        self.page_index = 0  

        self.setup_signer_ui()
        self.setup_validator_ui()
        self.setup_forensic_ui()
        self._resize_after_id = None
        self.root.bind("<Configure>", self._on_root_configure)

    def _on_root_configure(self, event):
        try:
            if self._resize_after_id:
                self.root.after_cancel(self._resize_after_id)
        except Exception:
            pass
        self._resize_after_id = self.root.after(180, self._handle_resize)

    def _handle_resize(self):
        try:
            self.show_page()
        except Exception:
            pass
        try:
            self.show_val_pdf_page()
        except Exception:
            pass
        try:
            self.show_for_preview()
        except Exception:
            pass

    def create_group_label(self, parent, text):
        tk.Label(parent, text=text.upper(), font=("Segoe UI", 10, "bold"), bg=COLOR_BG_SIDEBAR, fg="#BDC3C7").pack(anchor="w", padx=20, pady=(15, 5))
    
    def create_flat_button(self, parent, text, command, color, font_size=10):
        btn = tk.Button(parent, text=text, command=command, bg=color, fg="white", 
                        font=("Segoe UI", font_size, "bold"), relief="flat", 
                        activebackground=color, activeforeground="white", bd=0, 
                        cursor="hand2")
        return btn
        
    def create_file_label(self, parent, text_var):
        lbl = tk.Label(parent, text=text_var, bg="#ECEFF1", fg=COLOR_TEXT_DARK, bd=1, relief="groove", anchor="w", padx=8, pady=5, font=("Segoe UI", 9))
        return lbl

    # ========================
    # TAB 1: SIGNER
    # ========================
    def setup_signer_ui(self):
        # Main container 
        main_container = tk.Frame(self.tab_sign, bg=COLOR_BG_MAIN)
        main_container.pack(fill="both", expand=True)
        main_container.grid_columnconfigure(0, weight=0, minsize=300)  # Sidebar
        main_container.grid_columnconfigure(1, weight=1)  # Main area
        main_container.grid_rowconfigure(0, weight=1)

        # Sidebar 
        sidebar = tk.Frame(main_container, width=300, bg=COLOR_BG_MAIN)
        sidebar.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        sidebar.grid_propagate(False)
        sidebar_canvas = tk.Canvas(sidebar, bg=COLOR_BG_SIDEBAR, highlightthickness=0)
        sidebar_vbar = Scrollbar(sidebar, orient="vertical", command=sidebar_canvas.yview)
        sidebar_canvas.configure(yscrollcommand=sidebar_vbar.set)
        sidebar_canvas.pack(side="left", fill="both", expand=True)
        sidebar_vbar.pack(side="right", fill="y")
        sidebar_inner = tk.Frame(sidebar_canvas, bg=COLOR_BG_SIDEBAR)
        sidebar_window = sidebar_canvas.create_window((0, 0), window=sidebar_inner, anchor="nw")

        def _on_sidebar_inner_config(e):
            sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all"))
            try:
                sidebar_canvas.itemconfig(sidebar_window, width=sidebar_canvas.winfo_width())
            except Exception:
                pass

        sidebar_inner.bind("<Configure>", _on_sidebar_inner_config)
        sidebar_canvas.bind("<Configure>", lambda e: sidebar_canvas.itemconfig(sidebar_window, width=e.width))
        sidebar_canvas.after(50, lambda: sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all")))

        def _on_sidebar_scroll(event):
            try:
                if hasattr(event, 'delta'):
                    if event.delta > 0:
                        sidebar_canvas.yview_scroll(-5, "units")
                    elif event.delta < 0:
                        sidebar_canvas.yview_scroll(5, "units")
                elif hasattr(event, 'num'):
                    if event.num == 4:
                        sidebar_canvas.yview_scroll(-5, "units")
                    elif event.num == 5:
                        sidebar_canvas.yview_scroll(5, "units")
            except Exception:
                pass
            return "break"

        sidebar_canvas.focus_set()
        sidebar_canvas.bind("<MouseWheel>", _on_sidebar_scroll)
        sidebar_canvas.bind("<Button-4>", _on_sidebar_scroll)
        sidebar_canvas.bind("<Button-5>", _on_sidebar_scroll)
        sidebar_canvas.bind("<Enter>", lambda e: sidebar_canvas.focus_set())

        def _bind_all_widgets_scroll(widget):
            """Bind scroll to all widgets recursively"""
            try:
                widget.bind("<MouseWheel>", _on_sidebar_scroll)
                widget.bind("<Button-4>", _on_sidebar_scroll)
                widget.bind("<Button-5>", _on_sidebar_scroll)
            except Exception:
                pass
            try:
                for child in widget.winfo_children():
                    _bind_all_widgets_scroll(child)
            except Exception:
                pass

        self._sidebar_bind_func = lambda: _bind_all_widgets_scroll(sidebar_inner)
        sidebar_inner.after(100, self._sidebar_bind_func)

        tk.Label(sidebar_inner, text="PANEL KONTROL SIGNER", font=("Segoe UI", 18, "bold"), bg=COLOR_BG_SIDEBAR, fg=COLOR_TEXT_LIGHT).pack(pady=(25, 20))

        # DOKUMEN & KUNCI
        self.create_group_label(sidebar_inner, "DOKUMEN & KUNCI")
        btn_frame_1 = tk.Frame(sidebar_inner, bg=COLOR_BG_SIDEBAR); btn_frame_1.pack(fill="x", padx=20)
        self.create_flat_button(btn_frame_1, "📁 Upload File PDF", self.load_pdf, COLOR_BTN_PRIMARY).pack(fill="x", pady=5, ipady=5)
        
        self.lbl_pdf = tk.Label(btn_frame_1, text="Belum ada file...", font=("Segoe UI", 9), bg=COLOR_BG_SIDEBAR, fg=COLOR_TEXT_LIGHT, anchor="w", wraplength=300)
        self.lbl_pdf.pack(fill="x", pady=(0, 10))

        tk.Label(btn_frame_1, text="Status Kunci (RSA):", font=("Segoe UI", 10, "bold"), bg=COLOR_BG_SIDEBAR, fg=COLOR_TEXT_LIGHT).pack(anchor="w", pady=(5,0))
        self.lbl_key_status = tk.Label(btn_frame_1, text="Menunggu File...", font=("Segoe UI", 9, "italic"), bg=COLOR_BG_SIDEBAR, fg="#F1C40F", anchor="w", justify="left", wraplength=300)
        self.lbl_key_status.pack(fill="x", pady=(0, 15))
        
        # OPSI QR
        self.create_group_label(sidebar_inner, "OPSI QR (Tanda Tangan)")
        qr_frame = tk.Frame(sidebar_inner, bg=COLOR_BG_SIDEBAR); qr_frame.pack(fill="x", padx=20)
        self.create_flat_button(qr_frame, "🖼️Upload Logo (Opsional)", self.load_logo, COLOR_BTN_WARNING).pack(fill="x", pady=5, ipady=5)
        
        # EKSEKUSI
        self.create_group_label(sidebar_inner, "EKSEKUSI FINAL")
        act_frame = tk.Frame(sidebar_inner, bg=COLOR_BG_SIDEBAR); act_frame.pack(fill="x", padx=20, pady=5)
        
        self.create_flat_button(act_frame, "PROSES TANDA TANGAN", self.sign_process, "#8E44AD", font_size=12).pack(fill="x", pady=5, ipady=8)
        self.create_flat_button(act_frame, "💾 SIMPAN HASIL PDF FINAL & KUNCI", self.save_pdf_and_key, COLOR_BTN_SUCCESS, font_size=12).pack(fill="x", pady=10, ipady=8)

        info_box = tk.LabelFrame(sidebar_inner, text=" Petunjuk ", bg=COLOR_BG_SIDEBAR, fg="#BDC3C7")
        info_box.pack(fill="x", padx=20, pady=30, side="bottom")
        tk.Label(info_box, text="• 2 Jari: Scroll \n• Ctrl+Scroll: Zoom In/Out\n• Drag: Geser QR", bg=COLOR_BG_SIDEBAR, fg="#95A5A6", font=("Segoe UI", 8), justify="left", anchor="w").pack(padx=10, pady=10, fill="x")

        # Main Area (Pratinjau)
        main_area = tk.Frame(main_container, bg=COLOR_BG_MAIN)
        main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        main_area.grid_columnconfigure(0, weight=1)
        main_area.grid_rowconfigure(1, weight=1)
        
        tk.Label(main_area, text="PRATINJAU DOKUMEN", font=("Segoe UI", 10, "bold"), bg=COLOR_BG_MAIN, fg=COLOR_TEXT_DARK).grid(row=0, column=0, sticky="w", pady=(0, 5))
        
        canvas_frame = tk.Frame(main_area, bd=1, relief="solid", bg="#D5DBDB") 
        canvas_frame.grid(row=1, column=0, sticky="nsew")
        canvas_frame.grid_columnconfigure(0, weight=1)
        canvas_frame.grid_rowconfigure(0, weight=1)
        
        self.v_bar = Scrollbar(canvas_frame, orient="vertical")
        self.h_bar = Scrollbar(canvas_frame, orient="horizontal")
        self.canvas = Canvas(canvas_frame, bg="white", highlightthickness=0, yscrollcommand=self.v_bar.set, xscrollcommand=self.h_bar.set)
        
        self.v_bar.config(command=self.canvas.yview); self.h_bar.config(command=self.canvas.xview)
        self.v_bar.grid(row=0, column=1, sticky="ns"); self.h_bar.grid(row=1, column=0, sticky="ew")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.bind_navigation()
        
        # Navigation Frame (Prev, Next, Page Label)
        nav_frame = tk.Frame(main_area, bg=COLOR_BG_MAIN)
        nav_frame.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        
        self.create_flat_button(nav_frame, "◀ Prev", self.sign_prev_page, "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=10, ipady=3)
        self.create_flat_button(nav_frame, "Next ▶", self.sign_next_page, "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=10, ipady=3)
        self.lbl_sign_page = tk.Label(nav_frame, text="Page: - / -", font=("Segoe UI", 9), bg=COLOR_BG_MAIN)
        self.lbl_sign_page.pack(side="left", padx=15)

    # =================================================================
    # TAB 2: VALIDATOR
    # =================================================================
    def setup_validator_ui(self):
        # Main container 
        container = tk.Frame(self.tab_valid, bg=COLOR_BG_MAIN)
        container.pack(fill="both", expand=True, padx=10, pady=10)
        container.grid_columnconfigure(0, weight=0, minsize=250)  # Kiri (Fitur)
        container.grid_columnconfigure(1, weight=1)  # Kanan (Preview)
        container.grid_rowconfigure(0, weight=1)

        # LEFT PANEL: INPUT & KONTROL
        left_panel = tk.Frame(container, bg=COLOR_CARD_BG, bd=1, relief="flat", padx=12, pady=12)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left_panel.grid_propagate(False)

        tk.Label(left_panel, text="SISTEM VERIFIKASI FILE", font=("Segoe UI", 18, "bold"), bg=COLOR_CARD_BG, fg=COLOR_TEXT_DARK).pack(pady=(0, 10))
        tk.Label(left_panel, text="Upload File PDF dan Kunci", font=("Segoe UI", 10), bg=COLOR_CARD_BG, fg="gray").pack(pady=(0, 10))

        # Input Section - Gunakan Frame untuk kontrol layout
        input_frame = tk.Frame(left_panel, bg=COLOR_CARD_BG)
        input_frame.pack(fill="both", pady=5)

        # PDF Upload Section
        tk.Label(input_frame, text="PDF File:", font=("Segoe UI", 12, "bold"), bg=COLOR_CARD_BG, fg=COLOR_TEXT_DARK).pack(anchor="w", pady=(0, 3))
        self.create_flat_button(input_frame, "📂 Upload PDF", self.load_val_pdf, COLOR_BTN_PRIMARY, font_size=10).pack(fill="x", pady=3, ipady=2)
        self.lbl_val_pdf = self.create_file_label(input_frame, "Belum dipilih..."); 
        self.lbl_val_pdf.pack(fill="x", pady=(1, 8))

        # Key Upload Section
        tk.Label(input_frame, text="Key File:", font=("Segoe UI", 12, "bold"), bg=COLOR_CARD_BG, fg=COLOR_TEXT_DARK).pack(anchor="w", pady=(0, 3))
        self.create_flat_button(input_frame, "🔑 Upload Key", self.load_val_key, COLOR_BTN_WARNING, font_size=10).pack(fill="x", pady=3, ipady=2)
        self.lbl_val_key = self.create_file_label(input_frame, "Belum dipilih..."); 
        self.lbl_val_key.pack(fill="x", pady=(1, 8))

        # Tombol Verifikasi
        self.create_flat_button(input_frame, "VERIFIKASI", self.run_validation, "#34495E", font_size=10).pack(fill="x", pady=5, ipady=4)

        # Hasil Validasi
        self.lbl_val_result = tk.Label(left_panel, text="MENUNGGU INPUT...", font=("Segoe UI", 10, "bold"), bg="#BDC3C7", fg="white", wraplength=280, justify="center", padx=5, pady=5)
        self.lbl_val_result.pack(fill="x", pady=8)

        # Metadata Box 
        meta_box = tk.LabelFrame(left_panel, text="METADATA", font=("Segoe UI", 10, "bold"), bg=COLOR_CARD_BG, fg=COLOR_TEXT_DARK, padx=5, pady=5)
        meta_box.pack(fill="both", expand=True, pady=5)
        
        self.txt_meta = Text(meta_box, height=6, bg="#ECEFF1", relief="flat", font=("Consolas", 10), padx=3, pady=3)
        self.txt_meta.pack(fill="both", expand=True)
        self.txt_meta.config(state="disabled")

        # RIGHT PANEL: PRATINJAU PDF
        right_panel = tk.Frame(container, bg=COLOR_CARD_BG, bd=1, relief="flat", padx=15, pady=15)
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(1, weight=1)

        tk.Label(right_panel, text="PRATINJAU DOKUMEN", font=("Segoe UI", 12, "bold"), bg=COLOR_CARD_BG, fg=COLOR_TEXT_DARK).grid(row=0, column=0, sticky="w", pady=(0, 10))
        canvas_container = tk.Frame(right_panel, bg="#D5DBDB", bd=1, relief="sunken")
        canvas_container.grid(row=1, column=0, sticky="nsew")
        canvas_container.grid_columnconfigure(0, weight=1)
        canvas_container.grid_rowconfigure(0, weight=1)

        self.val_vbar = Scrollbar(canvas_container, orient="vertical")
        self.val_hbar = Scrollbar(canvas_container, orient="horizontal")
        self.val_canvas = Canvas(canvas_container, bg="#F7F9F9", highlightthickness=1, highlightbackground="#BDC3C7",
                     yscrollcommand=self.val_vbar.set, xscrollcommand=self.val_hbar.set)
        self.val_vbar.config(command=self.val_canvas.yview)
        self.val_hbar.config(command=self.val_canvas.xview)
        self.val_canvas.grid(row=0, column=0, sticky="nsew")
        self.val_vbar.grid(row=0, column=1, sticky="ns")
        self.val_hbar.grid(row=1, column=0, sticky="ew")

        self.val_canvas.bind("<Enter>", lambda e: self.val_canvas.focus_set())
        self.val_canvas.bind("<MouseWheel>", self.on_val_scroll); self.val_canvas.bind("<Button-4>", self.on_val_scroll); self.val_canvas.bind("<Button-5>", self.on_val_scroll)
        self.val_canvas.bind("<Shift-MouseWheel>", self.on_val_hscroll); self.val_canvas.bind("<Shift-Button-4>", self.on_val_hscroll); self.val_canvas.bind("<Shift-Button-5>", self.on_val_hscroll)
        self.val_canvas.bind("<Control-MouseWheel>", self.on_val_zoom); self.val_canvas.bind("<Control-Button-4>", self.on_val_zoom); self.val_canvas.bind("<Control-Button-5>", self.on_val_zoom)
        self.val_canvas.bind("<ButtonPress-1>", self.on_val_button_press)
        self.val_canvas.bind("<B1-Motion>", self.on_val_drag)

        # Navigation Frame
        nav = tk.Frame(right_panel, bg=COLOR_CARD_BG)
        nav.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        
        self.create_flat_button(nav, "◀ Prev", self.val_prev_page, "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=8, ipady=2)
        self.create_flat_button(nav, "Next ▶", self.val_next_page, "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=8, ipady=2)
        self.lbl_val_page = tk.Label(nav, text="Page: - / -", font=("Segoe UI", 9), bg=COLOR_CARD_BG)
        self.lbl_val_page.pack(side="left", padx=10)

    # =================================================================
    # TAB 3: CEK DOKUMEN
    # =================================================================
    def setup_forensic_ui(self):
        outer_frame = tk.Frame(self.tab_forensic, bg=COLOR_BG_MAIN)
        outer_frame.pack(fill="both", expand=True)
        outer_frame.grid_rowconfigure(0, weight=1)
        outer_frame.grid_columnconfigure(0, weight=1)

        forensic_canvas = tk.Canvas(outer_frame, bg=COLOR_BG_MAIN, highlightthickness=0)
        forensic_vbar = Scrollbar(outer_frame, orient="vertical", command=forensic_canvas.yview)
        forensic_canvas.configure(yscrollcommand=forensic_vbar.set)
        forensic_canvas.grid(row=0, column=0, sticky="nsew")
        forensic_vbar.grid(row=0, column=1, sticky="ns")
        container = tk.Frame(forensic_canvas, bg=COLOR_BG_MAIN)
        forensic_window = forensic_canvas.create_window((0, 0), window=container, anchor="nw")

        def _on_forensic_container_config(e):
            forensic_canvas.configure(scrollregion=forensic_canvas.bbox("all"))
            try:
                forensic_canvas.itemconfig(forensic_window, width=forensic_canvas.winfo_width())
            except Exception:
                pass

        container.bind("<Configure>", _on_forensic_container_config)
        forensic_canvas.bind("<Configure>", lambda e: forensic_canvas.itemconfig(forensic_window, width=e.width))

        def _on_forensic_scroll(event):
            try:
                if hasattr(event, 'delta'):
                    if event.delta > 0:
                        forensic_canvas.yview_scroll(-3, "units")
                    elif event.delta < 0:
                        forensic_canvas.yview_scroll(3, "units")
                elif hasattr(event, 'num'):
                    if event.num == 4:
                        forensic_canvas.yview_scroll(-3, "units")
                    elif event.num == 5:
                        forensic_canvas.yview_scroll(3, "units")
            except Exception:
                pass
            return "break"

        forensic_canvas.bind("<MouseWheel>", _on_forensic_scroll)
        forensic_canvas.bind("<Button-4>", _on_forensic_scroll)
        forensic_canvas.bind("<Button-5>", _on_forensic_scroll)

        def _on_canvas_enter(e):
            forensic_canvas.focus_set()
        forensic_canvas.bind("<Enter>", _on_canvas_enter)

        # Header
        header = tk.Frame(container, bg=COLOR_BG_MAIN)
        header.pack(fill="x", pady=5, padx=20)
        tk.Label(header, text="ANALISIS KEASLIAN DOKUMEN", font=("Segoe UI", 18, "bold"), bg=COLOR_BG_MAIN, fg=COLOR_TEXT_DARK).pack(anchor="w")
        tk.Label(header, text="Bandingkan dua versi PDF untuk menemukan perbedaan file", font=("Segoe UI", 10), bg=COLOR_BG_MAIN, fg="gray").pack(anchor="w", pady=(0, 15))

        input_frame = tk.Frame(container, bg=COLOR_CARD_BG, bd=1, relief="flat", padx=10, pady=10)
        input_frame.pack(fill="both", pady=5, expand=True, padx=20)
        input_frame.grid_columnconfigure(0, weight=1)
        input_frame.grid_columnconfigure(1, weight=1)

        # Kolom Asli (Kiri)
        f1 = tk.Frame(input_frame, bg=COLOR_CARD_BG)
        f1.grid(row=0, column=0, sticky="nsew", padx=5)
        f1.grid_rowconfigure(0, weight=0)
        f1.grid_rowconfigure(1, weight=0)
        f1.grid_rowconfigure(2, weight=0)
        f1.grid_rowconfigure(3, weight=1)
        f1.grid_rowconfigure(4, weight=0)
        f1.grid_columnconfigure(0, weight=1)

        tk.Label(f1, text="Dokumen ASLI (Original)", font=("Segoe UI", 11, "bold"), bg=COLOR_CARD_BG, fg="#2ECC71").grid(row=0, column=0, sticky="w", pady=(0, 5))
        self.create_flat_button(f1, "📂 File Asli", self.load_for_orig, "#2ECC71", font_size=10).grid(row=1, column=0, sticky="ew", pady=5)
        self.lbl_for_orig = self.create_file_label(f1, "-")
        self.lbl_for_orig.grid(row=2, column=0, sticky="ew")

        # Canvas + Scrollbar 
        f1_canvas_frame = tk.Frame(f1, bg="#D5DBDB", bd=1, relief="sunken")
        f1_canvas_frame.grid(row=3, column=0, sticky="nsew", pady=5)
        f1_canvas_frame.grid_rowconfigure(0, weight=1); f1_canvas_frame.grid_columnconfigure(0, weight=1)

        f1_scrollbar_v = Scrollbar(f1_canvas_frame, orient="vertical")
        f1_scrollbar_h = Scrollbar(f1_canvas_frame, orient="horizontal")
        self.for_orig_preview = Canvas(f1_canvas_frame, bg="white", highlightthickness=0, yscrollcommand=f1_scrollbar_v.set, xscrollcommand=f1_scrollbar_h.set)
        f1_scrollbar_v.config(command=self.for_orig_preview.yview)
        f1_scrollbar_h.config(command=self.for_orig_preview.xview)
        self.for_orig_preview.grid(row=0, column=0, sticky="nsew")
        f1_scrollbar_v.grid(row=0, column=1, sticky="ns")
        f1_scrollbar_h.grid(row=1, column=0, sticky="ew")

        self.for_orig_preview.bind("<MouseWheel>", self.on_for_orig_scroll); self.for_orig_preview.bind("<Button-4>", self.on_for_orig_scroll); self.for_orig_preview.bind("<Button-5>", self.on_for_orig_scroll)
        self.for_orig_preview.bind("<Shift-MouseWheel>", self.on_for_orig_hscroll); self.for_orig_preview.bind("<Shift-Button-4>", self.on_for_orig_hscroll); self.for_orig_preview.bind("<Shift-Button-5>", self.on_for_orig_hscroll)
        self.for_orig_preview.bind("<Control-MouseWheel>", self.on_for_orig_zoom); self.for_orig_preview.bind("<Control-Button-4>", self.on_for_orig_zoom); self.for_orig_preview.bind("<Control-Button-5>", self.on_for_orig_zoom)
        self.for_orig_preview.bind("<ButtonPress-1>", self.on_for_orig_button_press)
        self.for_orig_preview.bind("<B1-Motion>", self.on_for_orig_drag)
        self.for_orig_preview.bind("<Enter>", lambda e: self.for_orig_preview.focus_set())

        orig_nav = tk.Frame(f1, bg=COLOR_CARD_BG)
        orig_nav.grid(row=4, column=0, sticky="ew", pady=5)
        self.create_flat_button(orig_nav, "◀ Prev", lambda: self.change_for_orig_page(-1), "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=10, ipady=0)
        self.create_flat_button(orig_nav, "Next ▶", lambda: self.change_for_orig_page(1), "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=10, ipady=0)
        self.lbl_for_orig_page = tk.Label(orig_nav, text="Page: - / -", font=("Segoe UI", 8), bg=COLOR_CARD_BG, fg="gray")
        self.lbl_for_orig_page.pack(side="left", padx=10)

        # Kolom Suspect (Kanan)
        f2 = tk.Frame(input_frame, bg=COLOR_CARD_BG)
        f2.grid(row=0, column=1, sticky="nsew", padx=5)
        f2.grid_rowconfigure(0, weight=0)
        f2.grid_rowconfigure(1, weight=0)
        f2.grid_rowconfigure(2, weight=0)
        f2.grid_rowconfigure(3, weight=1)
        f2.grid_rowconfigure(4, weight=0)
        f2.grid_columnconfigure(0, weight=1)

        tk.Label(f2, text="Dokumen SUSPECT (Palsu/Edit)", font=("Segoe UI", 11, "bold"), bg=COLOR_CARD_BG, fg="#E74C3C").grid(row=0, column=0, sticky="w", pady=(0, 5))
        self.create_flat_button(f2, "📂 File Suspect", self.load_for_susp, "#E74C3C", font_size=10).grid(row=1, column=0, sticky="ew", pady=5)
        self.lbl_for_susp = self.create_file_label(f2, "-")
        self.lbl_for_susp.grid(row=2, column=0, sticky="ew")

        # Canvas + Scrollbar (Suspect)
        f2_canvas_frame = tk.Frame(f2, bg="#D5DBDB", bd=1, relief="sunken")
        f2_canvas_frame.grid(row=3, column=0, sticky="nsew", pady=5)
        f2_canvas_frame.grid_rowconfigure(0, weight=1); f2_canvas_frame.grid_columnconfigure(0, weight=1)

        f2_scrollbar_v = Scrollbar(f2_canvas_frame, orient="vertical")
        f2_scrollbar_h = Scrollbar(f2_canvas_frame, orient="horizontal")
        self.for_susp_preview = Canvas(f2_canvas_frame, bg="white", highlightthickness=0, yscrollcommand=f2_scrollbar_v.set, xscrollcommand=f2_scrollbar_h.set)
        f2_scrollbar_v.config(command=self.for_susp_preview.yview)
        f2_scrollbar_h.config(command=self.for_susp_preview.xview)
        self.for_susp_preview.grid(row=0, column=0, sticky="nsew")
        f2_scrollbar_v.grid(row=0, column=1, sticky="ns")
        f2_scrollbar_h.grid(row=1, column=0, sticky="ew")

        self.for_susp_preview.bind("<MouseWheel>", self.on_for_susp_scroll); self.for_susp_preview.bind("<Button-4>", self.on_for_susp_scroll); self.for_susp_preview.bind("<Button-5>", self.on_for_susp_scroll)
        self.for_susp_preview.bind("<Shift-MouseWheel>", self.on_for_susp_hscroll); self.for_susp_preview.bind("<Shift-Button-4>", self.on_for_susp_hscroll); self.for_susp_preview.bind("<Shift-Button-5>", self.on_for_susp_hscroll)
        self.for_susp_preview.bind("<Control-MouseWheel>", self.on_for_susp_zoom); self.for_susp_preview.bind("<Control-Button-4>", self.on_for_susp_zoom); self.for_susp_preview.bind("<Control-Button-5>", self.on_for_susp_zoom)
        self.for_susp_preview.bind("<ButtonPress-1>", self.on_for_susp_button_press)
        self.for_susp_preview.bind("<B1-Motion>", self.on_for_susp_drag)
        self.for_susp_preview.bind("<Enter>", lambda e: self.for_susp_preview.focus_set())

        susp_nav = tk.Frame(f2, bg=COLOR_CARD_BG)
        susp_nav.grid(row=4, column=0, sticky="ew", pady=5)
        self.create_flat_button(susp_nav, "◀ Prev", lambda: self.change_for_susp_page(-1), "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=10, ipady=0)
        self.create_flat_button(susp_nav, "Next ▶", lambda: self.change_for_susp_page(1), "#95A5A6", font_size=9).pack(side="left", padx=5, ipadx=10, ipady=0)
        self.lbl_for_susp_page = tk.Label(susp_nav, text="Page: - / -", font=("Segoe UI", 8), bg=COLOR_CARD_BG, fg="gray")
        self.lbl_for_susp_page.pack(side="left", padx=10)

        # Tombol Compare 
        btn_compare_frame = tk.Frame(container, bg=COLOR_BG_MAIN)
        btn_compare_frame.pack(fill="x", pady=(5, 0), padx=20)
        btn_compare = tk.Button(btn_compare_frame, text="🔍 BANDINGKAN TEKS", command=self.run_forensic, bg="#34495E", fg="white", 
                                font=("Segoe UI", 11, "bold"), height=1, width=25, relief="flat", cursor="hand2")
        btn_compare.pack(pady=5, ipadx=10, ipady=3) 

        # Result Area
        tk.Label(container, text="DETAIL PERUBAHAN TEKS:", font=("Segoe UI", 12, "bold"), bg=COLOR_BG_MAIN, fg=COLOR_TEXT_DARK).pack(anchor="w", pady=(15, 5), padx=20)
        self.txt_diff = Text(container, font=("Consolas", 10), bg="#ECEFF1", relief="sunken", padx=10, pady=10)
        self.txt_diff.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.txt_diff.tag_config("tambah", background="#D5F5E3", foreground="#1E8449")
        self.txt_diff.tag_config("hapus", background="#FADBD8", foreground="#C0392B")
        self.txt_diff.tag_config("info", foreground="#2980B9", font=("Consolas", 10, "bold"))
        self.tab_forensic.bind("<Configure>", lambda e: self.show_for_preview())

        def _bind_scroll_recursive(widget, scroll_func):
            """Recursively bind scroll events to all widgets"""
            try:
                widget.bind("<MouseWheel>", scroll_func)
                widget.bind("<Button-4>", scroll_func)
                widget.bind("<Button-5>", scroll_func)
                widget.bind("<Enter>", lambda e: forensic_canvas.focus_set())
            except Exception:
                pass
            try:
                for child in widget.winfo_children():
                    _bind_scroll_recursive(child, scroll_func)
            except Exception:
                pass

        _bind_scroll_recursive(container, _on_forensic_scroll)

    # LOGIKA NAVIGASI DAN FUNGSI UTAMA
    def bind_navigation(self):
        self.canvas.bind("<MouseWheel>", self.on_vertical_scroll)
        self.canvas.bind("<Button-4>", self.on_vertical_scroll); self.canvas.bind("<Button-5>", self.on_vertical_scroll)
        self.canvas.bind("<Shift-MouseWheel>", self.on_horizontal_scroll)
        self.canvas.bind("<Shift-Button-4>", self.on_horizontal_scroll); self.canvas.bind("<Shift-Button-5>", self.on_horizontal_scroll)
        self.canvas.bind("<Control-MouseWheel>", self.on_zoom)
    def on_vertical_scroll(self, event):
        if event.state & 0x0004: return 
        if event.num == 4 or event.delta > 0: self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0: self.canvas.yview_scroll(1, "units")
    def on_horizontal_scroll(self, event):
        if event.num == 4 or event.delta > 0: self.canvas.xview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0: self.canvas.xview_scroll(1, "units")
    def on_zoom(self, event):
        if event.delta > 0: self.do_zoom(1.1)
        else: self.do_zoom(0.9)
    def do_zoom(self, factor):
        if not self.doc: return
        new_scale = self.scale * factor
        if new_scale < 0.2: new_scale = 0.2
        if new_scale > 5.0: new_scale = 5.0
        self.scale = new_scale
        self.show_page()
    def load_pdf(self):
        f = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if f:
            self.pdf_path = f
            self.lbl_pdf.config(text=os.path.basename(f), fg="#2ECC71") 
            self.doc = fitz.open(self.pdf_path)
            self.show_page()
            self.auto_generate_exclusive_key()
    def auto_generate_exclusive_key(self):
        try:
            with open(self.pdf_path, "rb") as f: data = f.read()
            self.current_file_hash = hashlib.sha256(data).hexdigest()
            p = random.choice(PRIMES_LIST); q = random.choice(PRIMES_LIST)
            while p == q: q = random.choice(PRIMES_LIST)
            pub, priv = generate_keypair(p, q)
            self.generated_key_data = {
                "d": priv[0], "n": priv[1],
                "target_hash": "PENDING_SAVE",
                "target_filename": os.path.basename(self.pdf_path)
            }
            self.lbl_key_status.config(text=f"Kunci Hash Siap.\n(Hash Awal: {self.current_file_hash[:8]}...)\nPublic Key N: {priv[1]}", fg="#2ECC71")
        except Exception as e: messagebox.showerror("Error", str(e))
    def load_logo(self):
        f = filedialog.askopenfilename(filetypes=[("IMG", "*.png *.jpg")])
        if f: self.logo_path = f; 
        if self.qr_item_id: self.sign_process()
    def show_page(self):
        self.canvas.delete("all")
        if not self.doc: return
        page = self.doc[self.page_index]  # Gunakan page_index, bukan [0]
        pix = page.get_pixmap(matrix=fitz.Matrix(self.scale, self.scale))
        pix.save("temp_view.png")
        self.img_ref = tk.PhotoImage(file="temp_view.png")
        self.page_pix_w, self.page_pix_h = pix.width, pix.height
        canvas_width = self.canvas.winfo_width() or 1
        canvas_height = self.canvas.winfo_height() or 1
        cx = canvas_width // 2
        cy = canvas_height // 2
        self.page_canvas_left = cx - (self.page_pix_w // 2)
        self.page_canvas_top = cy - (self.page_pix_h // 2)
        self.canvas.create_image(cx, cy, image=self.img_ref, anchor="center")
        self.canvas.config(scrollregion=self.canvas.bbox("all"))
        self.lbl_sign_page.config(text=f"Page: {self.page_index+1} / {self.doc.page_count}")  # Update label
        if self.qr_item_id: self.sign_process()
    def sign_process(self):
        if not self.generated_key_data: return messagebox.showwarning("!", "Buka PDF dulu.")
        try:
            h = self.current_file_hash
            qr_txt = f"VALID\nFile: {os.path.basename(self.pdf_path)}\nKeyID: {str(self.generated_key_data['n'])[:5]}..."
            create_high_res_qr(qr_txt, self.logo_path)
            img_hd = Image.open("temp_qr_hd.png")
            img_preview = img_hd.resize((int(50*self.scale), int(50*self.scale))) 
            self.qr_ref = ImageTk.PhotoImage(img_preview)
            if self.qr_item_id: self.canvas.delete(self.qr_item_id)
            start_x = self.canvas.canvasx(100); start_y = self.canvas.canvasy(100)
            self.qr_item_id = self.canvas.create_image(start_x, start_y, image=self.qr_ref, anchor="nw", tags="qr")
            self.canvas.tag_bind("qr", "<ButtonPress-1>", self.qr_drag_start)
            self.canvas.tag_bind("qr", "<B1-Motion>", self.qr_drag_move)
        except Exception as e: messagebox.showerror("Err", str(e))
    def qr_drag_start(self, e):
        self.qr_start_x = self.canvas.canvasx(e.x); self.qr_start_y = self.canvas.canvasy(e.y)
    def qr_drag_move(self, e):
        cur_x = self.canvas.canvasx(e.x); cur_y = self.canvas.canvasy(e.y)
        dx = cur_x - self.qr_start_x; dy = cur_y - self.qr_start_y
        self.canvas.move("qr", dx, dy)
        self.qr_start_x = cur_x; self.qr_start_y = cur_y
    def save_pdf_and_key(self):
        if not self.qr_item_id: return messagebox.showwarning("!", "Silakan lakukan 'PROSES TANDA TANGAN' dulu.")
        try:
            file_base = os.path.splitext(os.path.basename(self.pdf_path))[0]
            pdf_save_path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"{file_base}_SIGNED.pdf", title="Simpan Hasil PDF")
            if not pdf_save_path: return
            # koordinat QR pada canvas 
            x1, y1 = self.canvas.coords(self.qr_item_id)
            page_left = getattr(self, "page_canvas_left", 0)
            page_top = getattr(self, "page_canvas_top", 0)
            pdf_x = (x1 - page_left) / (self.scale or 1.0)
            pdf_y = (y1 - page_top) / (self.scale or 1.0)
            page = self.doc[0]
            page.insert_image(fitz.Rect(pdf_x, pdf_y, pdf_x + self.FIXED_QR_SIZE_PT, pdf_y + self.FIXED_QR_SIZE_PT), filename="temp_qr_hd.png")
            self.doc.save(pdf_save_path)
            with open(pdf_save_path, "rb") as f: final_data = f.read()
            final_hash = hashlib.sha256(final_data).hexdigest()
            self.generated_key_data["target_hash"] = final_hash
            self.generated_key_data["target_filename"] = os.path.basename(pdf_save_path)
            key_save_path = os.path.join(os.path.dirname(pdf_save_path), f"{file_base}_PRIVATE_KEY.json")
            with open(key_save_path, "w") as f: json.dump(self.generated_key_data, f, indent=4)
            messagebox.showinfo("SUKSES", f"PDF & Key Tersimpan!\nKey terkunci pada file: {os.path.basename(pdf_save_path)}")
        except Exception as e:
            messagebox.showerror("Error", str(e))
    
    def load_val_pdf(self):
        f = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if f:
            self.val_pdf_path = f; self.lbl_val_pdf.config(text=os.path.basename(f), fg="#34495E")
            try:
                self.val_doc = fitz.open(self.val_pdf_path)
                self.val_page_index = 0
                self.show_val_pdf_page()
                self.populate_val_metadata()
            except Exception as e: messagebox.showerror("Error", str(e))
    def show_val_pdf_page(self):
        if not self.val_doc: return
        page = self.val_doc[self.val_page_index]
        try:
            mat = fitz.Matrix(self.val_zoom, self.val_zoom)
            pix = page.get_pixmap(matrix=mat)
            pix.save("temp_val_page.png")
            img = Image.open("temp_val_page.png").convert("RGBA")
            img_w, img_h = img.size
            self.val_img_ref = ImageTk.PhotoImage(img)
            self.val_canvas.delete("all")
            self.val_canvas.create_image(0, 0, image=self.val_img_ref, anchor="nw")
            self.val_canvas.config(scrollregion=(0, 0, img_w, img_h))
            self.lbl_val_page.config(text=f"Page: {self.val_page_index+1} / {self.val_doc.page_count}")
        except Exception as e:
            print("Validator preview error:", e)
    def val_prev_page(self):
        if not self.val_doc: return
        if self.val_page_index > 0:
            self.val_page_index -= 1
            self.show_val_pdf_page()
    def val_next_page(self):
        if not self.val_doc: return
        if self.val_page_index < self.val_doc.page_count - 1:
            self.val_page_index += 1
            self.show_val_pdf_page()

    # Validator preview interactions: scroll, pan, zoom
    def on_val_scroll(self, event):
        if event.num == 4 or event.delta > 0: self.val_canvas.yview_scroll(-3, "units")
        elif event.num == 5 or event.delta < 0: self.val_canvas.yview_scroll(3, "units")

    def on_val_hscroll(self, event):
        if event.num == 4 or event.delta > 0: self.val_canvas.xview_scroll(-3, "units")
        elif event.num == 5 or event.delta < 0: self.val_canvas.xview_scroll(3, "units")

    def on_val_button_press(self, event):
        try:
            self.val_canvas.scan_mark(event.x, event.y)
        except Exception:
            pass

    def on_val_drag(self, event):
        try:
            self.val_canvas.scan_dragto(event.x, event.y, gain=1)
        except Exception:
            pass

    def on_val_zoom(self, event):
        if hasattr(event, 'delta') and event.delta > 0:
            self.do_val_zoom(1.15)
        else:
            self.do_val_zoom(0.85)

    def do_val_zoom(self, factor):
        if not self.val_doc: return
        new_zoom = self.val_zoom * factor
        if new_zoom < 0.2: new_zoom = 0.2
        if new_zoom > 4.0: new_zoom = 4.0
        self.val_zoom = new_zoom
        # re-render current page
        self.show_val_pdf_page()
    def sign_prev_page(self):
        if not self.doc: return
        if self.page_index > 0:
            self.page_index -= 1
            self.show_page()
    
    def sign_next_page(self):
        if not self.doc: return
        if self.page_index < self.doc.page_count - 1:
            self.page_index += 1
            self.show_page()
    def populate_val_metadata(self):
        try:
            stat = os.stat(self.val_pdf_path)
            with open(self.val_pdf_path, 'rb') as f: h = hashlib.sha256(f.read()).hexdigest()
            m = self.val_doc.metadata
            meta_text = (
                f"Filename: {os.path.basename(self.val_pdf_path)}\n"
                f"Size: {stat.st_size} bytes\n"
                f"Pages: {self.val_doc.page_count}\n"
                f"SHA256: {h}\n"
                f"Title: {m.get('title', 'N/A')}\n"
                f"Author: {m.get('author', 'N/A')}\n"
                f"Producer: {m.get('producer', 'N/A')}\n"
            )
            self.txt_meta.config(state="normal")
            self.txt_meta.delete(1.0, END)
            self.txt_meta.insert(END, meta_text)
            self.txt_meta.config(state="disabled")
        except Exception as e: messagebox.showerror("Error", str(e))
    def load_val_key(self):
        f = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if f: self.val_key_path = f; self.lbl_val_key.config(text=os.path.basename(f), fg="#34495E")
    def run_validation(self):
        if not self.val_pdf_path or not self.val_key_path:
            return messagebox.showwarning("!", "Masukkan PDF & Key.")
        try:
            with open(self.val_pdf_path, "rb") as f: current_hash = hashlib.sha256(f.read()).hexdigest()
            with open(self.val_key_path, "r") as f: key_data = json.load(f)
            target_hash = key_data.get("target_hash", "")
            self.populate_val_metadata()
            if current_hash == target_hash:
                self.lbl_val_result.config(text="VALID FILE DAN KUNCI COCOK", bg="#2ECC71")
                messagebox.showinfo("VALID", "Tanda tangan valid. Dokumen otentik.")
            else:
                self.lbl_val_result.config(text="INVALID HASH TIDAK COCOK", bg="#E74C3C")
                messagebox.showwarning("GAGAL", "Hash tidak cocok! File mungkin telah diedit atau kunci salah.\n\nSilakan ke Tab 3 (Cek Keaslian File) untuk melihat detail perubahan.")
        except Exception as e: messagebox.showerror("Error", str(e))
    def load_for_orig(self):
        f = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if f:
            self.for_original_path = f; self.lbl_for_orig.config(text=os.path.basename(f), fg="#2ECC71")
            try:
                self.for_orig_doc = fitz.open(self.for_original_path)
                self.for_orig_page_index = 0
                self.show_for_preview()
            except Exception as e: messagebox.showerror("Error", str(e))
    def load_for_susp(self):
        f = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if f:
            self.for_suspect_path = f; self.lbl_for_susp.config(text=os.path.basename(f), fg="#E74C3C")
            try:
                self.for_susp_doc = fitz.open(self.for_suspect_path)
                self.for_susp_page_index = 0
                self.show_for_preview()
            except Exception as e: messagebox.showerror("Error", str(e))
    def show_for_preview(self):
        try:
            # ORIGINAL preview
            if self.for_orig_doc:
                p = self.for_orig_doc[self.for_orig_page_index]
                mat = fitz.Matrix(self.for_orig_zoom, self.for_orig_zoom)
                pix = p.get_pixmap(matrix=mat)
                pix.save("temp_for_orig.png")
                img = Image.open("temp_for_orig.png").convert("RGBA")
                img_w, img_h = img.size
                self.for_orig_img_ref = ImageTk.PhotoImage(img)
                self.for_orig_preview.delete("all")
                self.for_orig_preview.create_image(0, 0, image=self.for_orig_img_ref, anchor="nw")
                self.for_orig_preview.config(scrollregion=(0, 0, img_w, img_h))
                cw = self.for_orig_preview.winfo_width() or 1
                ch = self.for_orig_preview.winfo_height() or 1
                if img_w < cw or img_h < ch:
                    xoff = max(0, (cw - img_w)//2)
                    yoff = max(0, (ch - img_h)//2)
                    self.for_orig_preview.xview_moveto(0)
                    self.for_orig_preview.yview_moveto(0)
                self.lbl_for_orig_page.config(text=f"Page: {self.for_orig_page_index+1} / {self.for_orig_doc.page_count}")

            # SUSPECT preview
            if self.for_susp_doc:
                p2 = self.for_susp_doc[self.for_susp_page_index]
                mat2 = fitz.Matrix(self.for_susp_zoom, self.for_susp_zoom)
                pix2 = p2.get_pixmap(matrix=mat2)
                pix2.save("temp_for_susp.png")
                img2 = Image.open("temp_for_susp.png").convert("RGBA")
                img2_w, img2_h = img2.size
                self.for_susp_img_ref = ImageTk.PhotoImage(img2)
                self.for_susp_preview.delete("all")
                self.for_susp_preview.create_image(0, 0, image=self.for_susp_img_ref, anchor="nw")
                self.for_susp_preview.config(scrollregion=(0, 0, img2_w, img2_h))
                cw2 = self.for_susp_preview.winfo_width() or 1
                ch2 = self.for_susp_preview.winfo_height() or 1
                if img2_w < cw2 or img2_h < ch2:
                    self.for_susp_preview.xview_moveto(0)
                    self.for_susp_preview.yview_moveto(0)
                self.lbl_for_susp_page.config(text=f"Page: {self.for_susp_page_index+1} / {self.for_susp_doc.page_count}")
        except Exception as e:
            print("Preview error:", e)
    
    # Panning handlers (click + drag) for previews
    def on_for_orig_button_press(self, event):
        try:
            self.for_orig_preview.scan_mark(event.x, event.y)
        except Exception:
            pass

    def on_for_orig_drag(self, event):
        try:
            self.for_orig_preview.scan_dragto(event.x, event.y, gain=1)
        except Exception:
            pass

    def on_for_susp_button_press(self, event):
        try:
            self.for_susp_preview.scan_mark(event.x, event.y)
        except Exception:
            pass

    def on_for_susp_drag(self, event):
        try:
            self.for_susp_preview.scan_dragto(event.x, event.y, gain=1)
        except Exception:
            pass
    def run_forensic(self):
        if not self.for_original_path or not self.for_suspect_path:
            return messagebox.showwarning("!", "Masukkan kedua file.")
        try:
            doc1 = fitz.open(self.for_original_path)
            doc2 = fitz.open(self.for_suspect_path)
            pages1 = [p.get_text() for p in doc1]
            pages2 = [p.get_text() for p in doc2]
            self.txt_diff.config(state="normal")
            self.txt_diff.delete(1.0, END)
            if "".join(pages1).strip() == "".join(pages2).strip():
                self.txt_diff.insert(END, "FILE IDENTIK \nTidak ada perubahan yang ditemukan.", "info")
                return
            self.txt_diff.insert(END, "Detail Perubahan tiap Halaman\n\n", "info")
            maxp = max(len(pages1), len(pages2))
            found_first_change = False
            for i in range(maxp):
                t1 = pages1[i] if i < len(pages1) else ""
                t2 = pages2[i] if i < len(pages2) else ""
                if t1.strip() == t2.strip(): continue
                self.txt_diff.insert(END, f"--- Halaman {i+1} ---\n", "info")
                diff = difflib.ndiff(t1.splitlines(), t2.splitlines())
                changes = 0
                for line in diff:
                    if line.startswith('- '):
                        self.txt_diff.insert(END, f"❌ DIHAPUS : {line[2:].strip()}\n", "hapus")
                        changes += 1
                    elif line.startswith('+ '):
                        self.txt_diff.insert(END, f"➕ DITAMBAH: {line[2:].strip()}\n", "tambah")
                        changes += 1
                self.txt_diff.insert(END, "\n")
                if not found_first_change:
                    self.for_orig_page_index = i
                    self.for_susp_page_index = i
                    found_first_change = True
            self.txt_diff.config(state="disabled")
            self.for_orig_doc = doc1
            self.for_susp_doc = doc2
            self.show_for_preview()
        except Exception as e: messagebox.showerror("Error", str(e))
    def on_for_orig_scroll(self, event):
        if event.num == 4 or event.delta > 0: self.for_orig_preview.yview_scroll(-3, "units")
        elif event.num == 5 or event.delta < 0: self.for_orig_preview.yview_scroll(3, "units")
    def on_for_orig_hscroll(self, event):
        if event.num == 4 or event.delta > 0: self.for_orig_preview.xview_scroll(-3, "units")
        elif event.num == 5 or event.delta < 0: self.for_orig_preview.xview_scroll(3, "units")
    def on_for_susp_scroll(self, event):
        if event.num == 4 or event.delta > 0: self.for_susp_preview.yview_scroll(-3, "units")
        elif event.num == 5 or event.delta < 0: self.for_susp_preview.yview_scroll(3, "units")
    def on_for_susp_hscroll(self, event):
        if event.num == 4 or event.delta > 0: self.for_susp_preview.xview_scroll(-3, "units")
        elif event.num == 5 or event.delta < 0: self.for_susp_preview.xview_scroll(3, "units")
    def change_for_orig_page(self, step):
        if not self.for_orig_doc: return
        new_idx = self.for_orig_page_index + step
        if 0 <= new_idx < self.for_orig_doc.page_count:
            self.for_orig_page_index = new_idx
            self.show_for_preview()
            self.lbl_for_orig_page.config(text=f"Page: {self.for_orig_page_index+1} / {self.for_orig_doc.page_count}")
    def change_for_susp_page(self, step):
        if not self.for_susp_doc: return
        new_idx = self.for_susp_page_index + step
        if 0 <= new_idx < self.for_susp_doc.page_count:
            self.for_susp_page_index = new_idx
            self.show_for_preview()
            self.lbl_for_susp_page.config(text=f"Page: {self.for_susp_page_index+1} / {self.for_susp_doc.page_count}")
    def on_for_orig_zoom(self, event):
        if event.delta > 0: self.do_for_orig_zoom(1.1)
        else: self.do_for_orig_zoom(0.9)
    
    def do_for_orig_zoom(self, factor):
        if not self.for_orig_doc: return
        new_zoom = self.for_orig_zoom * factor
        if new_zoom < 0.5: new_zoom = 0.5
        if new_zoom > 3.0: new_zoom = 3.0
        self.for_orig_zoom = new_zoom
        self.show_for_preview()
    
    def on_for_susp_zoom(self, event):
        if event.delta > 0: self.do_for_susp_zoom(1.1)
        else: self.do_for_susp_zoom(0.9)
    
    def do_for_susp_zoom(self, factor):
        if not self.for_susp_doc: return
        new_zoom = self.for_susp_zoom * factor
        if new_zoom < 0.5: new_zoom = 0.5
        if new_zoom > 3.0: new_zoom = 3.0
        self.for_susp_zoom = new_zoom
        self.show_for_preview()

if __name__ == "__main__":
    root = tk.Tk()
    app = ThreeTabApp(root)
    root.mainloop()