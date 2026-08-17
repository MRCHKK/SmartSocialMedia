import customtkinter as ctk
import logging

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Prosta normalizacja tekstu do wyszukiwania (małe litery + usunięcie polskich znaków)."""
    t = str(text).lower()
    chars = {
        'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n',
        'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z'
    }
    for k, v in chars.items():
        t = t.replace(k, v)
    return t


class LocationFilterDialog(ctk.CTkToplevel):
    def __init__(self, master, all_locations, selected_locations, location_counts=None, on_change=None, **kwargs):
        super().__init__(master, **kwargs)
        self.title("📍 Filtruj po lokalizacjach")
        self.geometry("560x560")
        self.minsize(420, 380)
        self.resizable(True, True)

        self.all_locations = list(all_locations)
        self.selected_locations = set(selected_locations)
        self.location_counts = location_counts or {}
        self.on_change = on_change

        self.checkbox_items = []  # list of tuples: (location_name, frame, checkbox, var)

        # Centrowanie względem okna nadrzędnego
        self.update_idletasks()
        if master:
            try:
                parent = master.winfo_toplevel()
                px = parent.winfo_rootx()
                py = parent.winfo_rooty()
                pw = parent.winfo_width()
                ph = parent.winfo_height()
                x = px + max(20, (pw // 2) - 280)
                y = py + max(20, (ph // 2) - 280)
                self.geometry(f"560x560+{max(0, x)}+{max(0, y)}")
            except Exception:
                pass

        self.attributes('-topmost', True)
        self.bind("<Escape>", lambda e: self.destroy())

        self._build_ui()

    def _build_ui(self):
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # 1. Nagłówek i wyszukiwarka lokalizacji
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=16, pady=(15, 8))
        header_frame.grid_columnconfigure(0, weight=1)

        title_lbl = ctk.CTkLabel(
            header_frame, text="📍 Wybierz lokalizacje do wyświetlenia",
            font=("Arial", 16, "bold"), text_color="#5cbaf0", anchor="w"
        )
        title_lbl.grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.search_entry = ctk.CTkEntry(
            header_frame, placeholder_text="Szukaj na liście lokalizacji...",
            height=34, font=("Arial", 13)
        )
        self.search_entry.grid(row=1, column=0, sticky="ew")
        self.search_entry.bind("<KeyRelease>", self._on_search_change)

        # 2. Pasek akcji masowych (Zaznacz/Odznacz) i licznik
        actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        actions_frame.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        btn_select_all = ctk.CTkButton(
            actions_frame, text="✓ Zaznacz wszystkie", width=140, height=28,
            font=("Arial", 12, "bold"), fg_color="#2a5b84", hover_color="#1d405c",
            command=self._select_all
        )
        btn_select_all.pack(side="left", padx=(0, 8))

        btn_deselect_all = ctk.CTkButton(
            actions_frame, text="✕ Odznacz wszystkie", width=140, height=28,
            font=("Arial", 12, "bold"), fg_color="#3e444c", hover_color="#2c3036",
            command=self._deselect_all
        )
        btn_deselect_all.pack(side="left")

        self.lbl_selected_count = ctk.CTkLabel(
            actions_frame, text="", font=("Arial", 12, "bold"),
            text_color="#aaaaaa", anchor="e"
        )
        self.lbl_selected_count.pack(side="right")

        # 3. Przewijalna lista lokalizacji z checkboxami
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="#1a2026", corner_radius=8)
        self.scroll_frame.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 10))

        self._populate_list()
        self._update_counter_label()

        # 4. Stopka / Przycisk Gotowe
        footer_frame = ctk.CTkFrame(self, fg_color="transparent")
        footer_frame.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 15))

        btn_close = ctk.CTkButton(
            footer_frame, text="Gotowe", width=120, height=34,
            font=("Arial", 13, "bold"), fg_color="#3a7ebf", hover_color="#296296",
            command=self.destroy
        )
        btn_close.pack(side="right")

    def _populate_list(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.checkbox_items.clear()

        for loc in self.all_locations:
            is_checked = loc in self.selected_locations
            var = ctk.BooleanVar(value=is_checked)

            item_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            item_frame.pack(fill="x", pady=2, padx=2)

            count = self.location_counts.get(loc, None)
            count_str = f" ({count})" if count is not None else ""
            display_text = f"{loc}{count_str}"

            cb = ctk.CTkCheckBox(
                item_frame, text=display_text,
                variable=var,
                font=("Arial", 12),
                command=lambda l=loc, v=var: self._on_checkbox_toggle(l, v)
            )
            cb.pack(side="left", fill="x", expand=True, padx=4, pady=3)

            self.checkbox_items.append((loc, item_frame, cb, var))

    def _on_checkbox_toggle(self, loc, var):
        if var.get():
            self.selected_locations.add(loc)
        else:
            self.selected_locations.discard(loc)

        self._update_counter_label()
        if self.on_change:
            self.on_change(set(self.selected_locations))

    def _select_all(self):
        for loc, _, _, var in self.checkbox_items:
            var.set(True)
            self.selected_locations.add(loc)
        self._update_counter_label()
        if self.on_change:
            self.on_change(set(self.selected_locations))

    def _deselect_all(self):
        for loc, _, _, var in self.checkbox_items:
            var.set(False)
            self.selected_locations.discard(loc)
        self._update_counter_label()
        if self.on_change:
            self.on_change(set(self.selected_locations))

    def _on_search_change(self, event=None):
        query = _normalize_text(self.search_entry.get().strip())
        for loc, frame, cb, var in self.checkbox_items:
            normalized_loc = _normalize_text(loc)
            if not query or query in normalized_loc:
                frame.pack(fill="x", pady=2, padx=2)
            else:
                frame.pack_forget()

    def _update_counter_label(self):
        sel_count = len(self.selected_locations)
        total_count = len(self.all_locations)
        self.lbl_selected_count.configure(text=f"Wybrano: {sel_count} z {total_count}")
