# gui/views/main_view.py
import customtkinter as ctk
import threading
import logging

import api_manager

logger = logging.getLogger(__name__)

SORT_ALPHA_ASC = "Alfabetycznie (A → Z)"
SORT_ALPHA_DESC = "Alfabetycznie (Z → A)"
SORT_REVIEWS_DESC = "Opinie: najwięcej"
SORT_REVIEWS_ASC = "Opinie: najmniej"
SORT_RATING_DESC = "Ocena: najwyższa"
SORT_RATING_ASC = "Ocena: najniższa"

SORT_OPTIONS = [
    SORT_ALPHA_ASC,
    SORT_ALPHA_DESC,
    SORT_REVIEWS_DESC,
    SORT_REVIEWS_ASC,
    SORT_RATING_DESC,
    SORT_RATING_ASC,
]


def _parse_count(value) -> int:
    """Konwertuje liczbę opinii na int (brak danych lub błąd traktuje jako 0)."""
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return 0
    return 0


def _parse_rating(value):
    """Konwertuje ocenę na float lub zwraca None przy braku oceny."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _name_key(loc: dict) -> str:
    return (loc.get("display_name") or loc.get("custom_name") or "").casefold()


class MainView(ctk.CTkFrame):
    def __init__(self, master, app_root, **kwargs):
        super().__init__(master, **kwargs)
        self.app_root = app_root
        self.configure(fg_color="transparent")

        self._all_locations: list[dict] = []

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.main_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.main_panel.grid(row=0, column=0, sticky="nsew")

        self._build_panel()
        self.app_root.after(200, self.refresh_locations)

    def _build_panel(self):
        # --- Przycisk akcji ---
        cards_frame = ctk.CTkFrame(self.main_panel, fg_color="transparent")
        cards_frame.pack(fill="x", pady=(0, 20))
        cards_frame.grid_columnconfigure(0, weight=1)

        btn1 = ctk.CTkButton(
            cards_frame,
            text="☁️ Pobierz z Google Business Profile",
            font=("Arial", 15, "bold"), height=80, corner_radius=8,
            fg_color="#2a5b84", hover_color="#1d405c",
            command=self.run_api
        )
        btn1.grid(row=0, column=0, sticky="ew")

        # --- Sekcja Lokalizacji ---
        locations_wrapper = ctk.CTkFrame(self.main_panel, fg_color="#1e1e1e", corner_radius=10)
        locations_wrapper.pack(fill="both", expand=True)

        header_frame = ctk.CTkFrame(locations_wrapper, fg_color="transparent")
        header_frame.pack(fill="x", padx=15, pady=(10, 0))

        self.header_label = ctk.CTkLabel(
            header_frame, text="📍 Zapisane Lokalizacje (Status)",
            font=("Arial", 15, "bold"), text_color="#aaaaaa", anchor="w"
        )
        self.header_label.pack(side="left")

        ctk.CTkButton(
            header_frame, text="Odśwież", width=80, height=28,
            corner_radius=6, fg_color="#444444", hover_color="#333333",
            command=self.refresh_locations
        ).pack(side="right")

        # --- Pasek filtrowania i sortowania ---
        controls_frame = ctk.CTkFrame(locations_wrapper, fg_color="transparent")
        controls_frame.pack(fill="x", padx=15, pady=(8, 4))

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_locations())
        self.search_entry = ctk.CTkEntry(
            controls_frame,
            textvariable=self.search_var,
            placeholder_text="Szukaj lokalizacji...",
            width=220, height=30,
            corner_radius=6
        )
        self.search_entry.pack(side="left", padx=(0, 12))

        self.only_with_reviews_var = ctk.BooleanVar(value=True)
        self.only_with_reviews_checkbox = ctk.CTkCheckBox(
            controls_frame,
            text="Tylko z opiniami",
            variable=self.only_with_reviews_var,
            command=self._render_locations,
            font=("Arial", 13),
            checkbox_width=18, checkbox_height=18
        )
        self.only_with_reviews_checkbox.pack(side="left")

        self.sort_var = ctk.StringVar(value=SORT_ALPHA_ASC)
        self.sort_menu = ctk.CTkOptionMenu(
            controls_frame,
            variable=self.sort_var,
            values=SORT_OPTIONS,
            command=lambda _: self._render_locations(),
            width=190, height=30,
            corner_radius=6,
            fg_color="#2b3036", button_color="#3a4048", button_hover_color="#4a525c"
        )
        self.sort_menu.pack(side="right")

        ctk.CTkLabel(
            controls_frame, text="Sortuj:",
            font=("Arial", 13), text_color="#aaaaaa"
        ).pack(side="right", padx=(0, 8))

        self.locations_frame = ctk.CTkScrollableFrame(locations_wrapper, fg_color="transparent")
        self.locations_frame.pack(fill="both", expand=True, padx=5, pady=5)

    # --- Zadania Asynchroniczne ---
    def run_api(self):
        print("\n--- Rozpoczynam pobieranie z Google Business Profile API ---")
        def task():
            try:
                api_manager.pobierz_z_google()
            except FileNotFoundError as e:
                logger.error(f"Brak client_secrets.json: {e}")
                print("\n[BŁĄD] Brak pliku autoryzacji OAuth2 — wejdź w Ustawienia i skonfiguruj Google Business Profile API.")
            except Exception as e:
                logger.exception("Błąd podczas pobierania z GBP")
                print(f"\n[BŁĄD KRYTYCZNY] {e}")
        threading.Thread(target=task, daemon=True).start()

    def refresh_locations(self):
        self._clear_locations_frame()
        self.header_label.configure(text="📍 Zapisane Lokalizacje (Status)")

        ctk.CTkLabel(
            self.locations_frame,
            text="Pobieranie danych z Google Business Profile API...",
            text_color="#777777"
        ).pack(pady=30)

        def task():
            try:
                dane = api_manager.pobierz_szczegoly_lokalizacji()
                self.app_root.after(0, lambda: self._update_locations_ui(dane))
            except Exception as e:
                logger.exception("Błąd pobierania szczegółów lokalizacji")
                self.app_root.after(0, lambda: self._update_locations_ui(error=str(e)))
        threading.Thread(target=task, daemon=True).start()

    def _clear_locations_frame(self):
        for widget in self.locations_frame.winfo_children():
            widget.destroy()

    def _update_locations_ui(self, dane=None, error=None):
        if error:
            self._all_locations = []
            self._clear_locations_frame()
            self.header_label.configure(text="📍 Zapisane Lokalizacje (Status)")
            ctk.CTkLabel(self.locations_frame, text=f"Błąd: {error}", text_color="#cc4444").pack(pady=20)
            return

        self._all_locations = dane or []
        self._render_locations()

    def _filter_and_sort_locations(self) -> list[dict]:
        query = self.search_var.get().strip().casefold()
        only_with_reviews = self.only_with_reviews_var.get()

        filtered = []
        for loc in self._all_locations:
            if only_with_reviews and _parse_count(loc.get("userRatingCount")) == 0:
                continue
            if query:
                display = (loc.get("display_name") or "").casefold()
                custom = (loc.get("custom_name") or "").casefold()
                if query not in display and query not in custom:
                    continue
            filtered.append(loc)

        sort_mode = self.sort_var.get()
        if sort_mode == SORT_ALPHA_DESC:
            filtered.sort(key=_name_key, reverse=True)
        elif sort_mode == SORT_REVIEWS_DESC:
            filtered.sort(key=lambda loc: (-_parse_count(loc.get("userRatingCount")), _name_key(loc)))
        elif sort_mode == SORT_REVIEWS_ASC:
            filtered.sort(key=lambda loc: (_parse_count(loc.get("userRatingCount")), _name_key(loc)))
        elif sort_mode == SORT_RATING_DESC:
            filtered.sort(key=lambda loc: (
                0 if _parse_rating(loc.get("rating")) is not None else 1,
                -(_parse_rating(loc.get("rating")) or 0.0),
                _name_key(loc),
            ))
        elif sort_mode == SORT_RATING_ASC:
            filtered.sort(key=lambda loc: (
                0 if _parse_rating(loc.get("rating")) is not None else 1,
                _parse_rating(loc.get("rating")) or 0.0,
                _name_key(loc),
            ))
        else:
            filtered.sort(key=_name_key)

        return filtered

    def _render_locations(self):
        self._clear_locations_frame()

        if not self._all_locations:
            self.header_label.configure(text="📍 Zapisane Lokalizacje (0)")
            ctk.CTkLabel(
                self.locations_frame,
                text="Brak skonfigurowanych lokalizacji.\nWejdź w Ustawienia i skonfiguruj Google Business Profile API.",
                text_color="#777777"
            ).pack(pady=20)
            return

        visible = self._filter_and_sort_locations()
        total = len(self._all_locations)
        count_text = f"{len(visible)}" if len(visible) == total else f"{len(visible)} / {total}"
        self.header_label.configure(text=f"📍 Zapisane Lokalizacje ({count_text})")

        if not visible:
            ctk.CTkLabel(
                self.locations_frame,
                text="Brak lokalizacji spełniających wybrane kryteria.",
                text_color="#777777"
            ).pack(pady=20)
            return

        for loc in visible:
            self._create_location_card(loc)

    def _create_location_card(self, loc: dict):
        card = ctk.CTkFrame(self.locations_frame, fg_color="#2b3036", corner_radius=8)
        card.pack(fill="x", pady=6, padx=10)

        info_frame = ctk.CTkFrame(card, fg_color="transparent")
        info_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(
            info_frame, text=loc.get("display_name", "Nieznana"),
            font=("Arial", 16, "bold"), text_color="#ffffff", anchor="w"
        ).pack(fill="x")

        ctk.CTkLabel(
            info_frame, text=f"Opis własny: {loc.get('custom_name', '')}",
            font=("Arial", 12), text_color="#aaaaaa", anchor="w"
        ).pack(fill="x", pady=(2, 0))

        stats_frame = ctk.CTkFrame(card, fg_color="transparent")
        stats_frame.pack(side="right", padx=15, pady=10)

        rating = loc.get("rating", "—")
        count = loc.get("userRatingCount", "—")

        ctk.CTkLabel(
            stats_frame, text=f"{rating} ⭐",
            font=("Arial", 20, "bold"), text_color="#f5c518"
        ).pack()

        ctk.CTkLabel(
            stats_frame, text=f"{count} opinii",
            font=("Arial", 12), text_color="#cccccc"
        ).pack()
