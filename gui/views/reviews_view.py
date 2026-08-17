import customtkinter as ctk
import pandas as pd
import os
import datetime
from tkinter import ttk

import config_manager
import threading
import logging
import api_manager
from gui.components.location_filter_dialog import LocationFilterDialog

logger = logging.getLogger(__name__)


class ReviewsView(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.configure(fg_color="transparent")
        
        os.makedirs("data", exist_ok=True)
        
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Stan danych i filtrów
        self.df = None
        self.df_filtered = None
        self.current_selected_review = None
        self.all_locations = []
        self.selected_locations = set()
        self._location_dialog = None
        
        # --- 1. HEADER (Tytuł + Przycisk Pobierz) ---
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=(10, 4))
        
        ctk.CTkLabel(
            header_frame, text="🔎 Wewnętrzna Baza Opinii", 
            font=("Arial", 20, "bold"), text_color="#5cbaf0"
        ).pack(side="left")

        self.btn_reload = ctk.CTkButton(
            header_frame, text="Pobierz nowe opinie", width=160, height=35,
            fg_color="#444", hover_color="#333",
            font=("Arial", 13, "bold"),
            command=self.refresh_data_from_api
        )
        self.btn_reload.pack(side="right")

        # --- 2. FILTER BAR (Wyszukiwarka + Filtrowanie po wielu lokalizacjach + Statystyki) ---
        filter_bar = ctk.CTkFrame(self, fg_color="#1e2226", corner_radius=8, height=50)
        filter_bar.grid(row=1, column=0, sticky="ew", padx=15, pady=(4, 8))
        filter_bar.grid_columnconfigure(3, weight=1)

        # Wyszukiwarka tekstowa
        self.search_entry = ctk.CTkEntry(
            filter_bar, placeholder_text="Szukaj po treści / autorze / dziale...", 
            width=260, height=34, font=("Arial", 12)
        )
        self.search_entry.grid(row=0, column=0, padx=(10, 8), pady=8, sticky="w")
        self.search_entry.bind("<KeyRelease>", self._filter_data)

        # Przycisk filtrowania po lokalizacjach
        self.btn_locations = ctk.CTkButton(
            filter_bar, text="📍 Wszystkie lokalizacje ▾", width=220, height=34,
            fg_color="#2b3036", hover_color="#3a424e",
            font=("Arial", 12, "bold"),
            command=self._open_location_filter_dialog
        )
        self.btn_locations.grid(row=0, column=1, padx=(0, 8), pady=8, sticky="w")

        # Przycisk resetowania filtrów
        self.btn_clear_filters = ctk.CTkButton(
            filter_bar, text="✕ Resetuj filtry", width=110, height=34,
            fg_color="#3a2525", hover_color="#4a2f2f", text_color="#e09090",
            font=("Arial", 12, "bold"),
            command=self._reset_all_filters
        )
        self.btn_clear_filters.grid(row=0, column=2, padx=(0, 8), pady=8, sticky="w")

        # Licznik przefiltrowanych opinii
        self.lbl_stats = ctk.CTkLabel(
            filter_bar, text="Ładowanie bazy...", font=("Arial", 12),
            text_color="#888888"
        )
        self.lbl_stats.grid(row=0, column=3, padx=(10, 15), pady=8, sticky="e")

        # --- 3. DATA GRID (TREEVIEW) ---
        style = ttk.Style()
        style.theme_use("default")
        
        # Dark mode styling dla Treeview
        style.configure(
            "Treeview", 
            background="#2b2b2b", foreground="#e0e0e0", 
            rowheight=30, fieldbackground="#2b2b2b",
            borderwidth=0, bordercolor="#1e1e1e"
        )
        style.configure("Treeview.Heading", background="#1e1e1e", foreground="#ffffff", font=("Arial", 11, "bold"), borderwidth=0)
        style.map("Treeview", background=[('selected', '#3a7ebf')])
        style.map("Treeview.Heading", background=[('active', '#333')])

        grid_wrapper = ctk.CTkFrame(self, fg_color="transparent")
        grid_wrapper.grid(row=2, column=0, sticky="nsew", padx=15, pady=(0, 10))

        columns = ("Lokalizacja", "Autor", "Ocena", "Data", "Kategoria", "ReviewID")
        self.tree = ttk.Treeview(grid_wrapper, columns=columns, show="headings", selectmode="browse")
        
        # Konfiguracja kolumn
        for col in columns:
            self.tree.heading(col, text=col)
            
        self.tree.column("Lokalizacja", width=130)
        self.tree.column("Autor", width=140)
        self.tree.column("Ocena", width=55, anchor="center")
        self.tree.column("Data", width=115)
        self.tree.column("Kategoria", width=130)
        # Ukryta kolumna ID do celów technicznych
        self.tree.column("ReviewID", width=0, stretch=False)
        self.tree.heading("ReviewID", text="")

        # Scrollbar dla tabeli (nowoczesny, ciemny CTkScrollbar)
        scrollbar = ctk.CTkScrollbar(grid_wrapper, orientation="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(fill="both", expand=True)
        
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # --- 4. PANEL SZCZEGÓŁÓW NA DOLE ---
        self.details_frame = ctk.CTkFrame(self, fg_color="#1f2226", corner_radius=10, height=180)
        self.details_frame.grid(row=3, column=0, sticky="ew", padx=15, pady=(0, 15))
        self.details_frame.grid_propagate(False)
        self.details_frame.grid_columnconfigure(0, weight=1)
        self.details_frame.grid_rowconfigure(1, weight=1)
        
        # Tresc opinii
        ctk.CTkLabel(self.details_frame, text="Treść opinii klienta:", text_color="#5cbaf0", font=("Arial", 13, "bold")).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        self.txt_tresc = ctk.CTkTextbox(self.details_frame, fg_color="#181a1d", text_color="#ccc")
        self.txt_tresc.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

    def load_data(self):
        config = config_manager.load_config()
        db_path = config.get("CSV_DATABASE", "database_opinie.csv")
        
        if not os.path.exists(db_path):
            self._display_message("Brak pliku z bazą opinii (CSV). Pobierz opinie z Google by go zbudować.")
            self.lbl_stats.configure(text="Brak bazy CSV")
            return

        try:
            self.df = pd.read_csv(db_path, on_bad_lines='skip')
            if 'ReviewID' not in self.df.columns:
                self.df['ReviewID'] = ''
            
            if 'Lokalizacja' not in self.df.columns:
                self.df['Lokalizacja'] = 'Nieznana'
            else:
                self.df['Lokalizacja'] = self.df['Lokalizacja'].fillna('Nieznana')
            
            # Dynamiczna naprawa starszych wpisów z "Ogólne"
            if 'Kategoria' in self.df.columns:
                self.df['Kategoria'] = self.df['Kategoria'].replace('Ogólne', 'BEZ WSKAZANIA DZIAŁU')
                
            # Sortowanie po dacie (od najnowszych)
            self.df['Data_dt'] = pd.to_datetime(self.df['Data'], format="%d.%m.%Y %H:%M", errors='coerce')
            self.df = self.df.sort_values(by='Data_dt', ascending=False)
            self.df = self.df.drop(columns=['Data_dt'])

            # Wyznaczanie listy lokalizacji
            config_locs = [str(x).strip() for x in config.get("LOKALIZACJE", {}).values() if str(x).strip()]
            valid_locs = set(config_locs)

            if config_locs:
                locs_list = sorted(list(valid_locs))
                # Sprawdzamy, czy w bazie są opinie spoza konfiguracji (np. starsze lub inne)
                other_count = int((~self.df['Lokalizacja'].astype(str).isin(valid_locs)).sum())
                if other_count > 0:
                    locs_list.append("Inne / Nieskategoryzowane")
                self.all_locations = locs_list
            else:
                unique_df_locs = [
                    str(x).strip() for x in self.df['Lokalizacja'].dropna().unique()
                    if str(x).strip() and len(str(x).strip()) < 120 and '\n' not in str(x)
                ]
                self.all_locations = sorted(list(set(unique_df_locs))) if unique_df_locs else ["Nieznana"]

            # Zachowaj zaznaczone lokalizacje jeśli nadal istnieją, w przeciwnym razie zaznacz wszystkie
            if self.selected_locations:
                valid_selected = {l for l in self.selected_locations if l in self.all_locations}
                if valid_selected:
                    self.selected_locations = valid_selected
                else:
                    self.selected_locations = set(self.all_locations)
            else:
                self.selected_locations = set(self.all_locations)

            self._update_location_btn_text()
            self._filter_data()
            self._clear_details()
        except Exception as e:
            logger.exception("Błąd odczytu bazy opinii")
            self._display_message(f"Błąd odczytu bazy: {e}")
            self.lbl_stats.configure(text="Błąd odczytu")

    def refresh_data_from_api(self):
        self.btn_reload.configure(state="disabled", text="Pobieranie...")
        def task():
            try:
                api_manager.pobierz_z_google()
            except Exception as e:
                logger.exception("Błąd pobierania opinii z poziomu widoku")
            finally:
                self.after(0, self._on_refresh_done)
        threading.Thread(target=task, daemon=True).start()

    def _on_refresh_done(self):
        self.btn_reload.configure(state="normal", text="Pobierz nowe opinie")
        self.load_data()

    def _render_tree(self, df):
        self.tree.delete(*self.tree.get_children())
        if df is None or df.empty:
            return
            
        for idx, row in df.iterrows():
            ocena = f"{str(row.get('Ocena', ''))} ⭐"
            values = (
                str(row.get('Lokalizacja', '')),
                str(row.get('Autor', '')),
                ocena,
                str(row.get('Data', '')),
                str(row.get('Kategoria', '')),
                str(row.get('ReviewID', ''))
            )
            self.tree.insert("", "end", iid=str(idx), values=values)

    def _filter_data(self, event=None):
        if self.df is None:
            return

        query = self.search_entry.get().lower().strip()
        filtered = self.df

        # 1. Filtrowanie po zapytaniu tekstowym (treść, autor, kategoria, lokalizacja)
        if query:
            filtered = filtered[
                filtered['Tresc'].astype(str).str.lower().str.contains(query, na=False) |
                filtered['Autor'].astype(str).str.lower().str.contains(query, na=False) |
                filtered['Kategoria'].astype(str).str.lower().str.contains(query, na=False) |
                filtered['Lokalizacja'].astype(str).str.lower().str.contains(query, na=False)
            ]

        # 2. Filtrowanie po wielu lokalizacjach
        if self.all_locations:
            if not self.selected_locations:
                # Żadna lokalizacja nie została zaznaczona -> 0 wyników
                filtered = filtered.iloc[0:0]
            elif len(self.selected_locations) < len(self.all_locations):
                config = config_manager.load_config()
                valid_cfg_locs = set([str(x).strip() for x in config.get("LOKALIZACJE", {}).values() if str(x).strip()])
                
                standard_selected = self.selected_locations - {"Inne / Nieskategoryzowane"}
                has_other_selected = "Inne / Nieskategoryzowane" in self.selected_locations
                
                if standard_selected and has_other_selected and valid_cfg_locs:
                    loc_mask = filtered['Lokalizacja'].astype(str).isin(standard_selected) | (~filtered['Lokalizacja'].astype(str).isin(valid_cfg_locs))
                elif standard_selected:
                    loc_mask = filtered['Lokalizacja'].astype(str).isin(standard_selected)
                elif has_other_selected and valid_cfg_locs:
                    loc_mask = ~filtered['Lokalizacja'].astype(str).isin(valid_cfg_locs)
                else:
                    loc_mask = filtered['Lokalizacja'].astype(str).isin(self.selected_locations)
                    
                filtered = filtered[loc_mask]

        self.df_filtered = filtered
        self._render_tree(self.df_filtered)

        total_count = len(self.df)
        filtered_count = len(self.df_filtered)
        self.lbl_stats.configure(text=f"Wyświetlono: {filtered_count} / {total_count} opinii")
        self._update_clear_button_style()

    def _open_location_filter_dialog(self):
        if self._location_dialog is not None and self._location_dialog.winfo_exists():
            self._location_dialog.lift()
            self._location_dialog.focus_force()
            return

        # Obliczanie liczby opinii per lokalizacja
        counts = {}
        if self.df is not None and not self.df.empty:
            config = config_manager.load_config()
            valid_cfg_locs = set([str(x).strip() for x in config.get("LOKALIZACJE", {}).values() if str(x).strip()])
            for loc in self.all_locations:
                if loc == "Inne / Nieskategoryzowane" and valid_cfg_locs:
                    counts[loc] = int((~self.df['Lokalizacja'].astype(str).isin(valid_cfg_locs)).sum())
                else:
                    counts[loc] = int((self.df['Lokalizacja'].astype(str) == loc).sum())

        self._location_dialog = LocationFilterDialog(
            master=self,
            all_locations=self.all_locations,
            selected_locations=self.selected_locations,
            location_counts=counts,
            on_change=self._on_locations_changed
        )

    def _on_locations_changed(self, new_selected_locations):
        self.selected_locations = set(new_selected_locations)
        self._update_location_btn_text()
        self._filter_data()

    def _update_location_btn_text(self):
        total = len(self.all_locations)
        selected = len(self.selected_locations)

        if total == 0:
            self.btn_locations.configure(
                text="📍 Brak lokalizacji",
                fg_color="#2b3036", hover_color="#3a424e"
            )
        elif selected == total:
            self.btn_locations.configure(
                text=f"📍 Wszystkie lokalizacje ({total}) ▾",
                fg_color="#2b3036", hover_color="#3a424e"
            )
        elif selected == 0:
            self.btn_locations.configure(
                text="📍 Brak wybranych (0) ▾",
                fg_color="#4d2c2c", hover_color="#633838"
            )
        elif selected == 1:
            loc_name = list(self.selected_locations)[0]
            short_name = (loc_name[:18] + "..") if len(loc_name) > 20 else loc_name
            self.btn_locations.configure(
                text=f"📍 {short_name} ▾",
                fg_color="#1f538d", hover_color="#14375e"
            )
        else:
            self.btn_locations.configure(
                text=f"📍 Lokalizacje: {selected}/{total} ▾",
                fg_color="#1f538d", hover_color="#14375e"
            )

    def _reset_all_filters(self):
        self.search_entry.delete(0, "end")
        self.selected_locations = set(self.all_locations)
        self._update_location_btn_text()

        if self._location_dialog is not None and self._location_dialog.winfo_exists():
            self._location_dialog._select_all()

        self._filter_data()

    def _update_clear_button_style(self):
        is_search_active = bool(self.search_entry.get().strip())
        is_loc_filter_active = len(self.selected_locations) < len(self.all_locations)
        is_active = is_search_active or is_loc_filter_active

        if is_active:
            self.btn_clear_filters.configure(
                fg_color="#5a2323", hover_color="#732e2e", text_color="#ff9999"
            )
        else:
            self.btn_clear_filters.configure(
                fg_color="#2c3036", hover_color="#383e46", text_color="#888888"
            )

    def _on_select(self, event):
        selected = self.tree.selection()
        if not selected:
            self._clear_details()
            return

        iid = selected[0]
        try:
            row_idx = int(iid)
            if self.df is not None and row_idx in self.df.index:
                self.current_selected_review = self.df.loc[row_idx].to_dict()
                tresc = str(self.current_selected_review.get('Tresc', 'Brak treści'))
                
                self.txt_tresc.configure(state="normal")
                self.txt_tresc.delete("1.0", "end")
                self.txt_tresc.insert("end", tresc)
                self.txt_tresc.configure(state="disabled")
        except Exception as e:
            logger.error(f"Błąd podczas wybierania opinii z DataFrame: {e}")

    def _clear_details(self):
        self.current_selected_review = None
        
        self.txt_tresc.configure(state="normal")
        self.txt_tresc.delete("1.0", "end")
        self.txt_tresc.configure(state="disabled")

    def _display_message(self, msg):
        self.tree.delete(*self.tree.get_children())
        self.tree.insert("", "end", values=(msg, "", "", "", "", ""))
