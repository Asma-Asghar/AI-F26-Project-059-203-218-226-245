"""Premium Bento-style CustomTkinter application for FindMate."""

from collections import Counter
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date, timedelta
import csv
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
import pandas as pd
from PIL import Image

from agent import FindMateAgent
from config import CATEGORIES, SCORE_WEIGHTS
from matcher import match_strength
from storage import CSVStorage, DuplicateReportError, StorageError
from ui.components.cards import EMERALD, FOREST, MUTED, card, pill, section_title, similarity_ring
from ui.pages import PAGE_NAV_ITEMS
from validators import ValidationError, normalize_text, validate_report


DEEP_EMERALD = "#08754D"
HOVER_GREEN = "#087A52"
LIGHT_BORDER = "#E1EAE0"
DARK_BACKGROUND = "#101E16"
DARK_SURFACE = "#1A2C22"
DARK_HOVER = "#294635"
FOUND_GREEN = "#208B60"
LOST_GREEN = "#658847"
WARM_WHITE = "#FBFCF8"
PASTELS = {
    "mint": ("#E0F5E9", "#244334"),
    "sky": ("#E3F0FF", "#26394A"),
    "peach": ("#FCEBDD", "#49372C"),
    "lemon": ("#F8F1D8", "#463F28"),
}


def weekly_report_counts(reports: list[dict[str, str]], days: list[date]) -> list[int]:
    """Return stored report totals for each displayed calendar day."""
    series = pd.to_datetime([row["date"] for row in reports], errors="coerce").date
    counts = pd.Series(series).value_counts().to_dict()
    return [int(counts.get(day, 0)) for day in days]


def canonical_category(category: str) -> str:
    """Map a category to the configured label or return Other."""
    normalized = normalize_text(category)
    if not normalized:
        return "Other"
    for configured in CATEGORIES:
        if normalize_text(configured) == normalized:
            return configured
    return "Other"


def canonical_location(location: str) -> str:
    """Return a stable, case-insensitive location grouping key."""
    return normalize_text(location)


def analytics_summary(lost: list[dict[str, str]], found: list[dict[str, str]],
                     matches: list[dict[str, str]] | None = None) -> dict[str, int]:
    """Calculate counts using unique resolved lost reports as the resolved cases."""
    del found, matches
    resolved_ids = {
        row["id"] for row in lost
        if row["id"] and row["status"].strip().casefold() == "resolved"
    }
    total = len(lost)
    resolved = len(resolved_ids)
    rate = round(resolved / total * 100) if total else 0
    return {
        "lost": total,
        "resolved": resolved,
        "rate": rate,
    }


class FindMateApp(ctk.CTk):
    """Responsive local-first app with reports, matching, and analytics."""

    NAV_ITEMS = PAGE_NAV_ITEMS

    def __init__(self, storage: CSVStorage | None = None):
        super().__init__()
        self.storage = storage or CSVStorage()
        self.settings = self.storage.load_settings()
        self.agent = FindMateAgent(self.storage, float(self.settings["threshold"]))
        self._match_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="findmate-match")
        ctk.set_appearance_mode(self.settings.get("theme", "light"))
        ctk.set_default_color_theme("green")
        self.title("FindMate · Find What Matters")
        self.geometry("1380x900")
        self.minsize(1000, 680)
        self.configure(fg_color=(WARM_WHITE, DARK_BACKGROUND))
        self.current_page = "Welcome"
        self._images: list[Any] = []
        self._scan_job: str | None = None
        self._scan_animation_job: str | None = None
        self.protocol("WM_DELETE_WINDOW", self._close)
        if self.storage.seed_demo_data():
            for found in self.storage.list_reports("found"):
                self.agent.find_matches(found, "found")
        self._render_welcome()

    def _clear(self) -> None:
        if self._scan_job is not None:
            self.after_cancel(self._scan_job)
            self._scan_job = None
        if self._scan_animation_job is not None:
            self.after_cancel(self._scan_animation_job)
            self._scan_animation_job = None
        for child in self.winfo_children():
            child.destroy()

    def _close(self) -> None:
        self._match_executor.shutdown(wait=False, cancel_futures=True)
        self.destroy()

    def _render_welcome(self) -> None:
        self._clear()
        backdrop = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        backdrop.place(relx=0, rely=0, relwidth=1, relheight=1)
        backdrop.bind("<Configure>", self._draw_welcome_gradient)
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.place(relx=.045, rely=.04, relwidth=.91, relheight=.92)

        top = ctk.CTkFrame(content, fg_color="transparent", height=58)
        top.pack(fill="x")
        top.pack_propagate(False)
        brand = ctk.CTkFrame(top, fg_color="transparent")
        brand.pack(side="left", anchor="center")
        ctk.CTkLabel(brand, text="❧", text_color=EMERALD,
                     font=ctk.CTkFont(size=30, weight="bold")).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(brand, text="FindMate", text_color=FOREST,
                     font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold")).pack(side="left")
        pill(top, "CAMPUS LOST & FOUND", "#DDF2E3").pack(side="right", anchor="center", padx=4)

        hero = ctk.CTkFrame(content, fg_color="transparent")
        hero.pack(fill="both", expand=True, pady=(16, 8))
        hero.grid_columnconfigure(0, weight=11, uniform="welcome")
        hero.grid_columnconfigure(1, weight=10, uniform="welcome")
        hero.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(hero, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(24, 22), pady=20)
        pill(left, "A LITTLE MORE HUMAN. A LOT MORE HELPFUL.", DEEP_EMERALD).pack(anchor="w", pady=(30, 0))
        ctk.CTkLabel(left, text="Good things\nfind their way\nback.", justify="left",
                     text_color=(FOREST, "#F3F8F0"),
                     font=ctk.CTkFont(family="Segoe UI", size=54, weight="bold"),
                     wraplength=520).pack(anchor="w", pady=(22, 13))
        ctk.CTkLabel(
            left,
            text="A calmer, smarter way to reconnect campus belongings with the people who care about them.",
            justify="left", text_color=("#4D6857", "#C0D3C3"),
            font=ctk.CTkFont(family="Segoe UI", size=16), wraplength=480,
        ).pack(anchor="w", pady=(0, 24))
        ctk.CTkButton(
            left, text="Explore FindMate    →", height=50, width=210, corner_radius=15,
            fg_color=EMERALD, hover_color=HOVER_GREEN,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=self._open_dashboard,
        ).pack(anchor="w")
        proof = ctk.CTkFrame(left, fg_color="transparent")
        proof.pack(anchor="w", pady=(25, 0))
        for symbol, label in (("●", "Private & local"), ("✦", "Explainable"), ("✓", "Always free")):
            item = ctk.CTkFrame(proof, fg_color="transparent")
            item.pack(side="left", padx=(0, 16))
            ctk.CTkLabel(item, text=symbol, text_color=EMERALD,
                         font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 5))
            ctk.CTkLabel(item, text=label, text_color=MUTED,
                         font=ctk.CTkFont(size=10)).pack(side="left")

        illustration = ctk.CTkFrame(
            hero, corner_radius=30, fg_color=("#DBF1DE", "#1C3929"),
            border_width=1, border_color=("#C7E4CE", "#31563B"),
        )
        illustration.grid(row=0, column=1, sticky="nsew", padx=(0, 20), pady=(9, 18))
        art_canvas = tk.Canvas(
            illustration, background="#DBF1DE", highlightthickness=0, borderwidth=0
        )
        if ctk.get_appearance_mode() == "Dark":
            art_canvas.configure(background="#1C3929")
        art_canvas.pack(fill="both", expand=True, padx=10, pady=10)
        art_canvas.bind("<Configure>", self._draw_welcome_illustration)
        ctk.CTkLabel(illustration, text="Every item has a way back.",
                     text_color=(FOREST, "#E4F2E3"), font=ctk.CTkFont(size=14, weight="bold")).place(
            relx=.5, rely=.91, anchor="center")

    @staticmethod
    def _draw_welcome_gradient(event) -> None:
        canvas = event.widget
        canvas.delete("all")
        width, height = max(event.width, 1), max(event.height, 1)
        start = (215, 241, 220)
        end = (250, 252, 247)
        bands = 90
        for index in range(bands):
            ratio = index / max(bands - 1, 1)
            color = "#" + "".join(
                f"{round(start[channel] + (end[channel] - start[channel]) * ratio):02x}"
                for channel in range(3)
            )
            x1, x2 = width * index / bands, width * (index + 1) / bands + 1
            canvas.create_rectangle(x1, 0, x2, height, fill=color, outline=color)
        canvas.create_oval(width * .32, -height * .55, width * .85, height * .38,
                           fill="#E4F5E5", outline="")
        canvas.create_oval(-width * .20, height * .72, width * .42, height * 1.35,
                           fill="#E8F5E6", outline="")

    @staticmethod
    def _draw_welcome_illustration(event) -> None:
        canvas = event.widget
        canvas.delete("all")
        width, height = event.width, event.height
        cx, cy = width * .50, height * .48
        scale = min(width, height)
        canvas.create_oval(cx - scale * .32, cy - scale * .30, cx + scale * .32, cy + scale * .32,
                           fill="#CAE8D0", outline="")
        canvas.create_oval(cx - scale * .25, cy - scale * .24, cx + scale * .25, cy + scale * .25,
                           fill="#DFF1DC", outline="")
        canvas.create_oval(cx - scale * .18, cy + scale * .12, cx + scale * .18, cy + scale * .23,
                           fill="#B4D8B7", outline="")
        canvas.create_line(cx - scale * .19, cy + scale * .14, cx - scale * .23, cy - scale * .06,
                           fill="#527E55", width=4, capstyle="round")
        for side, leaf_y in ((-1, -.14), (-1, .0), (1, -.08), (1, .08)):
            leaf_x = cx + side * scale * .23
            y = cy + leaf_y * scale
            canvas.create_oval(
                min(cx, leaf_x) - scale * .065, y - scale * .045,
                max(cx, leaf_x) + scale * .065, y + scale * .045,
                fill="#71A979" if side < 0 else "#4D9665", outline="",
            )
        bag_left, bag_top = cx - scale * .105, cy - scale * .08
        bag_right, bag_bottom = cx + scale * .11, cy + scale * .13
        canvas.create_arc(bag_left + scale * .04, bag_top - scale * .10,
                          bag_right - scale * .04, bag_top + scale * .06,
                          start=0, extent=180, style="arc", outline="#9B6B42", width=4)
        canvas.create_rectangle(bag_left, bag_top, bag_right, bag_bottom,
                                fill="#D29A5B", outline="#B77D49", width=2)
        canvas.create_rectangle(bag_left + scale * .045, bag_top + scale * .045,
                                bag_right - scale * .045, bag_bottom - scale * .045,
                                fill="#F4E4C9", outline="")
        canvas.create_oval(cx + scale * .15, cy - scale * .22, cx + scale * .29, cy - scale * .08,
                           fill="#FDFBF2", outline="#B9D8B7", width=2)
        canvas.create_text(cx + scale * .22, cy - scale * .15, text="✓",
                           fill="#16835A", font=("Segoe UI", max(10, int(scale * .065)), "bold"))
        for x, y, radius, color in ((.19, .29, 10, "#9EC89F"), (.79, .37, 8, "#B9D9B3"),
                                    (.78, .68, 11, "#8AB98D"), (.23, .72, 7, "#C0DDB9")):
            dot_x, dot_y = width * x, height * y
            canvas.create_oval(dot_x - radius, dot_y - radius, dot_x + radius, dot_y + radius,
                               fill=color, outline="")

    def _open_dashboard(self) -> None:
        self._build_shell("Dashboard")

    def _build_shell(self, page: str) -> None:
        self._clear()
        self.current_page = page
        shell = ctk.CTkFrame(self, fg_color="transparent")
        shell.pack(fill="both", expand=True)
        sidebar = ctk.CTkFrame(shell, width=246, corner_radius=0, fg_color=("#087F54", "#123C2C"))
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=21, pady=(25, 4))
        logo = ctk.CTkFrame(brand, width=39, height=39, corner_radius=14, fg_color="#E2F4E7")
        logo.pack(side="left", padx=(0, 10))
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="f", text_color=DEEP_EMERALD,
                     font=ctk.CTkFont(family="Georgia", size=26, weight="bold")).place(relx=.5, rely=.48, anchor="center")
        ctk.CTkLabel(brand, text="FindMate", text_color="#F5FBF5",
                     font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold")).pack(side="left")
        ctk.CTkLabel(sidebar, text="CAMPUS COMPANION", text_color="#B9E2C7",
                     font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w", padx=24, pady=(0, 19))
        groups = {
            "Workspace": self.NAV_ITEMS[:5],
            "Your activity": self.NAV_ITEMS[5:8],
            "Preferences": self.NAV_ITEMS[8:],
        }
        for group, items in groups.items():
            ctk.CTkLabel(sidebar, text=group.upper(), text_color="#B2D8BE",
                         font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w", padx=24, pady=(11, 6))
            for icon, label in items:
                active = label == page
                row = ctk.CTkFrame(sidebar, fg_color="transparent", height=40)
                row.pack(fill="x", padx=11, pady=2)
                row.pack_propagate(False)
                indicator = ctk.CTkFrame(
                    row, width=3, corner_radius=3,
                    fg_color="#BFF2CF" if active else "transparent",
                )
                indicator.pack(side="left", fill="y", padx=(1, 7), pady=8)
                button = ctk.CTkButton(
                    row, text=f"{icon}     {label}", anchor="w", height=38, corner_radius=11,
                    fg_color="#F5FBF4" if active else "transparent",
                    hover_color="#E1F2E3" if active else ("#16875D", "#1A4B37"),
                    text_color=("#155439", "#155439") if active else ("#E4F2E7", "#E4F2E7"),
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold" if active else "normal"),
                    command=lambda selected=label: self._build_shell(selected),
                )
                button.pack(side="left", fill="both", expand=True)
        status = ctk.CTkFrame(sidebar, corner_radius=17, fg_color=("#E1F3E4", "#1D5037"))
        status.pack(side="bottom", fill="x", padx=13, pady=16)
        ctk.CTkLabel(status, text="●  MATCHING AGENT", text_color=("#18754F", "#B6ECCA"),
                     font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w", padx=13, pady=(12, 3))
        ctk.CTkLabel(status, text="Ready · Private · On-device", text_color=("#4D745D", "#C6DDCA"),
                     font=ctk.CTkFont(size=10)).pack(anchor="w", padx=13, pady=(0, 12))

        main = ctk.CTkFrame(shell, fg_color=(WARM_WHITE, DARK_BACKGROUND))
        main.pack(side="left", fill="both", expand=True)
        header = ctk.CTkFrame(main, height=82, corner_radius=0, fg_color="transparent")
        header.pack(fill="x", padx=30, pady=(14, 0))
        header.pack_propagate(False)
        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.pack(side="left", anchor="center")
        ctk.CTkLabel(title_box, text=page, font=ctk.CTkFont(family="Segoe UI", size=23, weight="bold"),
                     text_color=(FOREST, "#F2F7F0")).pack(side="left", anchor="center")
        ctk.CTkButton(header, text="⌕  Find an item", width=128, height=36, corner_radius=11,
                      fg_color=("#E6F2E7", "#20392B"), text_color=(DEEP_EMERALD, "#C2E8CB"),
                      command=lambda: self._build_shell("Explore Items")).pack(side="right", padx=(8, 0))
        ctk.CTkButton(header, text="＋  New report", width=132, height=36, corner_radius=11,
                      fg_color=EMERALD, hover_color=HOVER_GREEN,
                      command=lambda: self._build_shell("Report Lost")).pack(side="right", padx=(8, 0))
        self.page_body = ctk.CTkScrollableFrame(main, fg_color="transparent", corner_radius=0)
        self.page_body.pack(fill="both", expand=True, padx=25, pady=(0, 20))
        self._render_page(page)

    def _render_page(self, page: str) -> None:
        handlers = {
            "Dashboard": self._page_dashboard,
            "Report Lost": lambda: self._page_report("lost"),
            "Report Found": lambda: self._page_report("found"),
            "Explore Items": self._page_explore,
            "Matching Center": self._page_matching,
            "My Reports": self._page_my_reports,
            "Match History": self._page_history,
            "Analytics": self._page_analytics,
            "Settings": self._page_settings,
            "About FindMate": self._page_about,
        }
        handlers.get(page, self._page_dashboard)()

    def _section(self, title: str, subtitle: str = "") -> None:
        section_title(self.page_body, title, subtitle).pack(anchor="w", padx=8, pady=(5, 18))

    def _reports(self, kind: str | None = None) -> list[dict[str, str]]:
        return (self.storage.list_reports(kind) if kind else
                self.storage.list_reports("lost") + self.storage.list_reports("found"))

    def _resolved_case_count(self, matches: list[dict[str, str]] | None = None) -> int:
        del matches
        lost = self.storage.list_reports("lost")
        found = self.storage.list_reports("found")
        return analytics_summary(lost, found)["resolved"]

    def _metric(self, parent, title: str, value: str, note: str, accent: str) -> None:
        if accent == LOST_GREEN:
            tint, icon = ("#EDF3DF", "#2B3B27"), "↗"
        elif accent == FOUND_GREEN:
            tint, icon = ("#E1F4E8", "#214333"), "♧"
        elif accent == EMERALD:
            tint, icon = ("#E1EFFF", "#263B4A"), "◎"
        else:
            tint, icon = ("#FFF0DD", "#463827"), "✓"
        box = card(parent, fg_color=tint, border_color=tint)
        box.pack(side="left", fill="both", expand=True, padx=6)
        top = ctk.CTkFrame(box, fg_color="transparent")
        top.pack(fill="x", padx=15, pady=(13, 1))
        ctk.CTkLabel(top, text=title, text_color=MUTED,
                     font=ctk.CTkFont(size=9, weight="bold")).pack(side="left")
        icon_chip = ctk.CTkFrame(top, width=30, height=30, corner_radius=10,
                                 fg_color=("#FFFFFF", "#1D3227"))
        icon_chip.pack(side="right")
        icon_chip.pack_propagate(False)
        ctk.CTkLabel(icon_chip, text=icon, text_color=accent,
                     font=ctk.CTkFont(size=15, weight="bold")).place(relx=.5, rely=.5, anchor="center")
        ctk.CTkLabel(box, text=value, text_color=(FOREST, "#F0F7EF"),
                     font=ctk.CTkFont(family="Segoe UI", size=34, weight="bold")).pack(
            anchor="w", padx=15, pady=(2, 0))
        ctk.CTkLabel(box, text=note, text_color=MUTED,
                     font=ctk.CTkFont(size=10)).pack(anchor="w", padx=15, pady=(0, 13))

    def _page_dashboard(self) -> None:
        lost = self.storage.list_reports("lost")
        found = self.storage.list_reports("found")
        matches = self.storage.list_matches()
        lost_by_id = {row["id"]: row for row in lost}
        found_by_id = {row["id"]: row for row in found}
        summary = analytics_summary(lost, found, matches)
        resolved = summary["resolved"]
        resolved_pct = summary["rate"]
        total_cases = len(lost)
        banner = ctk.CTkFrame(self.page_body, corner_radius=24,
                              fg_color=("#DDF1E0", "#1F3A2C"), height=132)
        banner.pack(fill="x", padx=5, pady=(2, 14))
        banner.pack_propagate(False)
        welcome = ctk.CTkFrame(banner, fg_color="transparent")
        welcome.pack(side="left", fill="both", expand=True, padx=23, pady=18)
        ctk.CTkLabel(welcome, text="YOUR CAMPUS, CONNECTED", text_color=EMERALD,
                     font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(welcome, text="Good things find their way back.",
                     text_color=(FOREST, "#F1F8EF"),
                     font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold")).pack(anchor="w", pady=(5, 2))
        ctk.CTkLabel(welcome, text="A little detail can make someone’s day.",
                     text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w")
        ctk.CTkButton(banner, text="＋  Report an item", width=150, height=40, corner_radius=12,
                      fg_color=EMERALD, hover_color=HOVER_GREEN,
                      command=lambda: self._build_shell("Report Lost")).pack(side="right", padx=22)
        metrics = ctk.CTkFrame(self.page_body, fg_color="transparent")
        metrics.pack(fill="x", pady=(0, 8))
        self._metric(metrics, "LOST REPORTS", str(len(lost)), "All recorded reports", LOST_GREEN)
        self._metric(metrics, "FOUND REPORTS", str(len(found)), "Items waiting to reconnect", FOUND_GREEN)
        self._metric(metrics, "POTENTIAL MATCHES", str(sum(row["status"] == "suggested" for row in matches)),
                     "Ranked candidates", EMERALD)
        self._metric(metrics, "RESOLVED CASES", str(resolved), f"{resolved_pct}% of lost reports", "#B17A3A")

        lower = ctk.CTkFrame(self.page_body, fg_color="transparent")
        lower.pack(fill="x", pady=(3, 5))
        lower.grid_columnconfigure((0, 1), weight=1, uniform="dashboard-charts")
        chart_card = card(lower)
        chart_card.grid(row=0, column=0, sticky="nsew", padx=5)
        chart_title = ctk.CTkFrame(chart_card, fg_color="transparent")
        chart_title.pack(fill="x", padx=16, pady=(14, 1))
        ctk.CTkLabel(chart_title, text="Resolution pulse", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        pill(chart_title, f"{resolved} resolved", "#DDF2E3").pack(side="right")
        self._draw_donut(chart_card, [resolved, max(0, total_cases - resolved)], ["Resolved", "Open"], [EMERALD, "#E4ECE4"],
                         center=f"{resolved_pct}%")
        activity = card(lower)
        activity.grid(row=0, column=1, sticky="nsew", padx=5)
        chart_title = ctk.CTkFrame(activity, fg_color="transparent")
        chart_title.pack(fill="x", padx=16, pady=(14, 1))
        ctk.CTkLabel(chart_title, text="Reporting rhythm", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        ctk.CTkLabel(chart_title, text="LAST 7 DAYS", text_color=MUTED,
                     font=ctk.CTkFont(size=9, weight="bold")).pack(side="right")
        self._draw_weekly(activity, lost + found)

        lower_panels = ctk.CTkFrame(self.page_body, fg_color="transparent")
        lower_panels.pack(fill="x", pady=(5, 2))
        lower_panels.grid_columnconfigure(0, weight=6, uniform="dashboard-lower")
        lower_panels.grid_columnconfigure(1, weight=4, uniform="dashboard-lower")
        recent = card(lower_panels)
        recent.grid(row=0, column=0, sticky="nsew", padx=5)
        top = ctk.CTkFrame(recent, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 7))
        ctk.CTkLabel(top, text="Match suggestions", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        ctk.CTkButton(top, text="View all  →", width=94, height=28, corner_radius=9,
                      fg_color=("#E7F2E8", DARK_HOVER), text_color=EMERALD,
                      command=lambda: self._build_shell("Matching Center")).pack(side="right")
        for item in sorted(matches, key=lambda row: row["updated_at"], reverse=True)[:3]:
            lost_item = lost_by_id.get(item["lost_id"])
            found_item = found_by_id.get(item["found_id"])
            if not lost_item or not found_item:
                continue
            row = ctk.CTkFrame(recent, corner_radius=13, fg_color=("#F7FAF5", "#20362A"))
            row.pack(fill="x", padx=12, pady=4)
            photo = self._load_photo(found_item.get("image") or lost_item.get("image"), (38, 38))
            if photo:
                ctk.CTkLabel(row, text="", image=photo).pack(side="left", padx=(10, 9), pady=8)
            else:
                ctk.CTkLabel(row, text=self._category_icon(found_item["category"]),
                             text_color=EMERALD, font=ctk.CTkFont(size=19)).pack(side="left", padx=(10, 9), pady=8)
            pair = ctk.CTkFrame(row, fg_color="transparent")
            pair.pack(side="left", fill="x", expand=True, pady=7)
            ctk.CTkLabel(pair, text=f"{lost_item['name']}  ↔  {found_item['name']}",
                         font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w")
            ctk.CTkLabel(pair, text=f"{float(item['score']):.0f}% compatible · {item['status'].title()}",
                         text_color=MUTED, font=ctk.CTkFont(size=9)).pack(anchor="w")
            pill(row, f"{float(item['score']):.0f}% · {item['status'].title()}",
                 "#DDF0E1" if item["status"] == "confirmed" else "#EEF3EA").pack(side="right", padx=8)
        if not matches:
            ctk.CTkLabel(recent, text="Your next great find starts with a report.",
                         text_color=MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w", padx=17, pady=(5, 17))
        timeline = card(lower_panels)
        timeline.grid(row=0, column=1, sticky="nsew", padx=5)
        ctk.CTkLabel(timeline, text="Recent activity", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=17, pady=(14, 5))
        activity_rows = [
            {"kind": "lost", **item} for item in lost
        ] + [
            {"kind": "found", **item} for item in found
        ]
        activity_rows.sort(key=lambda item: item["updated_at"], reverse=True)
        for item in activity_rows[:4]:
            activity = ctk.CTkFrame(timeline, fg_color="transparent")
            activity.pack(fill="x", padx=17, pady=4)
            ctk.CTkLabel(activity, text=self._category_icon(item["category"]),
                         text_color=LOST_GREEN if item["kind"] == "lost" else EMERALD,
                         font=ctk.CTkFont(size=15)).pack(side="left", padx=(0, 8))
            ctk.CTkLabel(activity, text=f"{item['kind'].title()} · {item['name']}",
                         font=ctk.CTkFont(size=10, weight="bold")).pack(side="left")
            ctk.CTkLabel(activity, text=item["updated_at"][:10], text_color=MUTED,
                         font=ctk.CTkFont(size=9)).pack(side="right")
        if not activity_rows:
            ctk.CTkLabel(timeline, text="Your new activity will appear here.",
                         text_color=MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w", padx=16, pady=(5, 15))
        actions = ctk.CTkFrame(self.page_body, fg_color="transparent")
        actions.pack(fill="x", padx=4, pady=(8, 4))
        for title, subtitle, route, tint in (
            ("Report something lost", "Tell the campus community", "Report Lost", LOST_GREEN),
            ("I found an item", "Help it find its owner", "Report Found", EMERALD),
            ("Browse all items", "Search open reports", "Explore Items", "#487E65"),
        ):
            button = ctk.CTkButton(actions, text=f"＋   {title}    ·    {subtitle}", height=42, corner_radius=12,
                                   fg_color=("#FFFFFF", DARK_SURFACE), hover_color=("#E7F2E8", DARK_HOVER),
                                   text_color=(tint, "#E8F3E9"), font=ctk.CTkFont(size=10, weight="bold"),
                                   command=lambda target=route: self._build_shell(target))
            button.pack(side="left", fill="x", expand=True, padx=5)

    def _draw_donut(self, parent, values, labels, colors, center: str = "") -> None:
        figure = Figure(figsize=(3.5, 1.8), dpi=100, facecolor="none")
        axis = figure.add_subplot(111)
        axis.pie(values if sum(values) else [1], colors=colors, startangle=90,
                 wedgeprops={"width": .25, "edgecolor": self._chart_surface(), "linewidth": 2})
        axis.text(0, 0, center, ha="center", va="center", fontsize=18, color=EMERALD, fontweight="bold")
        axis.set_facecolor(self._chart_surface())
        legend = axis.legend(labels, loc="center left", bbox_to_anchor=(1, .5), frameon=False, fontsize=8)
        for label in legend.get_texts():
            label.set_color(self._chart_text())
        axis.set(aspect="equal")
        self._attach_figure(parent, figure, height=170)

    def _draw_weekly(self, parent, reports: list[dict[str, str]] | None = None) -> None:
        reports = reports if reports is not None else self._reports()
        today = date.today()
        dates = [today - timedelta(days=6 - index) for index in range(7)]
        counts = weekly_report_counts(reports, dates)
        figure = Figure(figsize=(4.3, 1.8), dpi=100, facecolor="none")
        axis = figure.add_subplot(111)
        if not any(counts):
            axis.text(.5, .5, "No reports in the last 7 days",
                      ha="center", va="center", transform=axis.transAxes,
                      fontsize=10, color=self._chart_text())
            axis.set_axis_off()
            self._attach_figure(parent, figure, height=170)
            return
        smooth_x, smooth_y = [], []
        for index in range(len(counts) - 1):
            p0 = counts[max(0, index - 1)]
            p1, p2 = counts[index], counts[index + 1]
            p3 = counts[min(len(counts) - 1, index + 2)]
            for step in range(12):
                position = step / 12
                position2, position3 = position * position, position * position * position
                value = .5 * (
                    2 * p1 + (-p0 + p2) * position
                    + (2 * p0 - 5 * p1 + 4 * p2 - p3) * position2
                    + (-p0 + 3 * p1 - 3 * p2 + p3) * position3
                )
                smooth_x.append(index + position)
                smooth_y.append(value)
        smooth_x.append(6)
        smooth_y.append(counts[-1])
        axis.plot(smooth_x, smooth_y, color=EMERALD, linewidth=2.7, solid_capstyle="round")
        axis.scatter(range(7), counts, color=EMERALD, edgecolors=self._chart_surface(),
                     linewidths=1.5, s=30, zorder=3)
        axis.fill_between(smooth_x, smooth_y, color=EMERALD, alpha=.13)
        for index, count in enumerate(counts):
            axis.annotate(str(count), (index, count), xytext=(0, 7),
                          textcoords="offset points", ha="center", va="bottom",
                          fontsize=8, color=self._chart_text())
        axis.set_xticks(range(7), [day.strftime("%a") for day in dates])
        axis.set_ylim(bottom=0, top=max(max(counts, default=1), 1) * 1.25)
        axis.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color(LIGHT_BORDER)
        axis.set_facecolor(self._chart_surface())
        axis.tick_params(colors=self._chart_text())
        axis.tick_params(axis="both", labelsize=8, length=0)
        axis.grid(axis="y", alpha=.13)
        self._attach_figure(parent, figure, height=170)

    def _attach_figure(self, parent, figure: Figure, height: int = 240) -> None:
        holder = ctk.CTkFrame(parent, fg_color="transparent", height=height)
        holder.pack(fill="x", padx=12, pady=(0, 12))
        holder.pack_propagate(False)
        canvas = FigureCanvasTkAgg(figure, master=holder)
        background = self._chart_surface()
        figure.set_facecolor(background)
        for axis in figure.axes:
            axis.set_facecolor(background)
            axis.tick_params(colors=self._chart_text())
            axis.xaxis.label.set_color(self._chart_text())
            axis.yaxis.label.set_color(self._chart_text())
            axis.title.set_color(self._chart_text())
        canvas.draw()
        canvas.get_tk_widget().configure(bg=background, highlightthickness=0)
        canvas.get_tk_widget().pack(fill="both", expand=True)

    @staticmethod
    def _chart_surface() -> str:
        return "#1B2B21" if ctk.get_appearance_mode() == "Dark" else "#FFFFFF"

    @staticmethod
    def _chart_text() -> str:
        return "#DCE9DF" if ctk.get_appearance_mode() == "Dark" else "#42604D"

    def _page_report(self, kind: str) -> None:
        found = kind == "found"
        accent = EMERALD if found else LOST_GREEN
        tint = "#E2F2E6" if found else "#EAF0E3"
        self._section(
            "Share a found item" if found else "Report a lost item",
            "Help an item find its owner." if found else "Tell us what went missing and where you last saw it.",
        )
        if found:
            layout = ctk.CTkFrame(self.page_body, fg_color="transparent")
            layout.pack(fill="x", padx=7)
            banner = ctk.CTkFrame(layout, corner_radius=18, fg_color=("#E4F2E8", "#20392B"))
            banner.pack(fill="x", pady=(0, 13))
            ctk.CTkLabel(banner, text="♧   FOUND SOMETHING?  YOU’RE SOMEONE’S GOOD NEWS.",
                         text_color=(DEEP_EMERALD, "#A9DFBA"),
                         font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=19, pady=(14, 4))
            ctk.CTkLabel(banner, text="Add a few details so our matching agent can help reunite it with its owner.",
                         text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=19, pady=(0, 14))
            form_host = layout
        else:
            layout = ctk.CTkFrame(self.page_body, fg_color="transparent")
            layout.pack(fill="both", expand=True, padx=7)
            left = ctk.CTkFrame(layout, width=208, corner_radius=20, fg_color=("#EAF0E3", "#263927"))
            left.pack(side="left", fill="y", padx=(0, 12))
            left.pack_propagate(False)
            ctk.CTkLabel(left, text="⌕", text_color=LOST_GREEN,
                         font=ctk.CTkFont(size=39, weight="bold")).pack(anchor="w", padx=19, pady=(19, 3))
            ctk.CTkLabel(left, text="Let’s bring it\nback home.", text_color=(FOREST, "#EFF5EA"),
                         justify="left", font=ctk.CTkFont(size=20, weight="bold")).pack(
                anchor="w", padx=19, pady=(2, 8))
            ctk.CTkLabel(left, text="The little details help us notice a match others might miss.",
                         text_color=MUTED, justify="left", wraplength=168,
                         font=ctk.CTkFont(size=11)).pack(anchor="w", padx=19, pady=(0, 16))
            for number, line in (("01", "Describe the item"), ("02", "Add when & where"), ("03", "Review your matches")):
                step = ctk.CTkFrame(left, fg_color="transparent")
                step.pack(fill="x", padx=16, pady=6)
                ctk.CTkLabel(step, text=number, text_color=EMERALD,
                             font=ctk.CTkFont(size=10, weight="bold")).pack(side="left", padx=(0, 8))
                ctk.CTkLabel(step, text=line, text_color=(FOREST, "#DDE9DC"),
                             font=ctk.CTkFont(size=10)).pack(side="left")
            form_host = layout
        form = card(form_host)
        form.pack(side="left" if not found else "top", fill="both" if not found else "x",
                  expand=not found, pady=(0, 3))
        ctk.CTkLabel(form, text="Item details", font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(18, 12))
        fields: dict[str, Any] = {}
        labels = [
            ("name", "Item name *"), ("category", "Category *"), ("color", "Color *"),
            ("location", "Location *"), ("date", "Lost date *" if not found else "Found date *"),
            ("contact", "Contact (optional)"),
        ]
        for index, (key, label) in enumerate(labels):
            row, col = 1 + index // 2, index % 2
            cell = ctk.CTkFrame(form, fg_color="transparent")
            cell.grid(row=row, column=col, sticky="ew", padx=16, pady=6)
            ctk.CTkLabel(cell, text=label, text_color=MUTED,
                         font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", pady=(0, 4))
            if key == "category":
                widget = ctk.CTkComboBox(cell, values=CATEGORIES, height=38, corner_radius=11)
                widget.set(CATEGORIES[0])
            else:
                widget = ctk.CTkEntry(cell, height=38, corner_radius=11,
                                      placeholder_text="YYYY-MM-DD" if key == "date" else "")
                if key == "date":
                    widget.insert(0, date.today().isoformat())
            widget.pack(fill="x")
            fields[key] = widget
        form.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(form, text="Description *", text_color=MUTED,
                     font=ctk.CTkFont(size=11, weight="bold")).grid(row=4, column=0, sticky="w", padx=16, pady=(12, 4))
        description = ctk.CTkTextbox(form, height=88, corner_radius=11)
        description.grid(row=5, column=0, columnspan=2, sticky="ew", padx=16)
        image_state = {"path": ""}
        image_line = ctk.CTkFrame(form, fg_color="transparent")
        image_line.grid(row=6, column=0, columnspan=2, sticky="ew", padx=16, pady=(12, 4))
        image_label = ctk.CTkLabel(image_line, text="No image selected", text_color=MUTED,
                                   font=ctk.CTkFont(size=11))
        image_label.pack(side="left", padx=8)
        preview = ctk.CTkLabel(image_line, text="", width=42, height=42)
        preview.pack(side="left", padx=8)

        def choose_image() -> None:
            path = filedialog.askopenfilename(
                title="Choose item photo",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.webp *.bmp")],
            )
            if not path:
                return
            try:
                saved = self.storage.save_image(path)
                image_state["path"] = saved
                image_label.configure(text=Path(path).name)
                image = ctk.CTkImage(Image.open(saved), size=(42, 42))
                self._images.append(image)
                preview.configure(image=image, text="")
            except (OSError, StorageError) as exc:
                messagebox.showerror("Image upload", str(exc), parent=self)

        ctk.CTkButton(image_line, text="＋ Add photo", width=112, height=30, corner_radius=10,
                      fg_color=tint, hover_color=("#CFE5D2", DARK_HOVER), text_color=accent,
                      command=choose_image).pack(side="right")
        actions = ctk.CTkFrame(form, fg_color="transparent")
        actions.grid(row=7, column=0, columnspan=2, sticky="ew", padx=16, pady=(15, 19))
        feedback = ctk.CTkLabel(actions, text="", text_color=accent, font=ctk.CTkFont(size=11))
        feedback.pack(side="left")

        def reset() -> None:
            for key, widget in fields.items():
                if key == "category":
                    widget.set(CATEGORIES[0])
                else:
                    widget.delete(0, "end")
                    if key == "date":
                        widget.insert(0, date.today().isoformat())
            description.delete("1.0", "end")
            image_state["path"] = ""
            image_label.configure(text="No image selected")
            preview.configure(image=None)
            feedback.configure(text="")

        def submit() -> None:
            raw = {key: widget.get() for key, widget in fields.items()}
            raw["description"] = description.get("1.0", "end").strip()
            raw["image"] = image_state["path"]
            try:
                report, matches = self.agent.submit_report(kind, raw)
            except (ValidationError, DuplicateReportError, StorageError, ValueError) as exc:
                messagebox.showerror("Check your report", str(exc), parent=self)
                return
            detail = f"Report {report['id']} saved."
            detail += f" {len(matches)} candidate match(es) found." if matches else " Saved for future matching."
            messagebox.showinfo("Report submitted", detail, parent=self)
            self._build_shell("Matching Center" if found and matches else "My Reports")

        ctk.CTkButton(actions, text="Reset", width=95, height=36, corner_radius=11,
                      fg_color=("#FFFFFF", DARK_SURFACE), text_color=(FOREST, "#E2EEE2"),
                      border_width=1, border_color=(LIGHT_BORDER, "#3D5544"),
                      command=reset).pack(side="right", padx=7)
        ctk.CTkButton(actions, text="Submit report  →", width=155, height=36, corner_radius=11,
                      fg_color=accent, hover_color=HOVER_GREEN,
                      font=ctk.CTkFont(size=12, weight="bold"), command=submit).pack(side="right")

    def _page_explore(self) -> None:
        self._section("Explore campus items", "Search open lost and found reports. Contact details remain private.")
        reports = [
            {"kind": kind, **row}
            for kind in ("lost", "found")
            for row in self.storage.list_reports(kind)
            if row["status"] != "resolved"
        ]
        filters = ctk.CTkFrame(self.page_body, fg_color="transparent")
        filters.pack(fill="x", padx=6, pady=(0, 12))
        search = ctk.CTkEntry(filters, placeholder_text="Search name, details or location…", height=38, corner_radius=12)
        search.pack(side="left", fill="x", expand=True, padx=(0, 8))
        category = ctk.CTkComboBox(filters, values=["All categories"] + CATEGORIES, width=170, height=38)
        category.set("All categories")
        category.pack(side="left", padx=5)
        locations = ["All locations"] + sorted({row["location"] for row in reports})
        location = ctk.CTkComboBox(filters, values=locations, width=170, height=38)
        location.set("All locations")
        location.pack(side="left", padx=5)
        sort = ctk.CTkComboBox(filters, values=["Newest first", "Name A–Z"], width=140, height=38)
        sort.set("Newest first")
        sort.pack(side="left", padx=5)
        view_mode = ctk.CTkSegmentedButton(filters, values=["Grid", "List"])
        view_mode.set("Grid")
        view_mode.pack(side="left", padx=(8, 0))
        grid_frame = ctk.CTkFrame(self.page_body, fg_color="transparent")
        grid_frame.pack(fill="both", expand=True, padx=3)
        empty = ctk.CTkLabel(self.page_body, text="", text_color=MUTED)

        def update(*_args) -> None:
            for child in grid_frame.winfo_children():
                child.destroy()
            query = search.get().casefold().strip()
            selected_category = category.get()
            selected_location = location.get()
            columns = 1 if view_mode.get() == "List" else 3
            result = [
                row for row in reports
                if (not query or query in " ".join(row[k] for k in ("name", "description", "location", "color")).casefold())
                and (selected_category == "All categories" or row["category"] == selected_category)
                and (selected_location == "All locations" or row["location"] == selected_location)
            ]
            result.sort(key=lambda row: (row["name"].casefold() if sort.get() == "Name A–Z" else row["date"]),
                        reverse=sort.get() != "Name A–Z")
            if empty.winfo_exists():
                empty.configure(text="No items match these filters." if reports else "No open reports yet. Share a lost or found item to get started.")
                if result:
                    empty.pack_forget()
                elif not empty.winfo_manager():
                    empty.pack(pady=25)
            for index, item in enumerate(result):
                box = card(grid_frame)
                box.grid(row=index // columns, column=index % columns, sticky="nsew", padx=5, pady=5)
                grid_frame.grid_columnconfigure(index % columns, weight=1)
                if view_mode.get() == "List":
                    photo = self._load_photo(item.get("image"), (48, 48))
                    if photo:
                        ctk.CTkLabel(box, text="", image=photo).pack(side="left", padx=14, pady=12)
                    else:
                        icon = ctk.CTkFrame(box, width=48, height=48, corner_radius=12,
                                            fg_color="#EAF0E3" if item["kind"] == "lost" else "#E2F2E6")
                        icon.pack(side="left", padx=14, pady=12)
                        icon.pack_propagate(False)
                        ctk.CTkLabel(icon, text=self._category_icon(item["category"]),
                                     font=ctk.CTkFont(size=19)).place(relx=.5, rely=.5, anchor="center")
                    summary = ctk.CTkFrame(box, fg_color="transparent")
                    summary.pack(side="left", fill="x", expand=True, pady=10)
                    ctk.CTkLabel(summary, text=item["name"], font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
                    ctk.CTkLabel(summary, text=f"{item['kind'].title()} · {item['category']} · {item['location']} · {item['date']}",
                                 text_color=MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w")
                    pill(box, item["status"].title(), "#DDF0E1" if item["kind"] == "found" else "#EAF0E3").pack(
                        side="right", padx=10)
                    ctk.CTkButton(box, text="View details", width=95, height=30, corner_radius=10,
                                  fg_color=("#E7F2E8", DARK_HOVER), text_color=EMERALD,
                                  command=lambda selected=item: self._show_report_details(selected)).pack(
                        side="right", padx=7)
                    continue
                is_found = item["kind"] == "found"
                hero = ctk.CTkFrame(
                    box, height=106, corner_radius=14,
                    fg_color=("#DDEEE0" if is_found else "#E9EEDC",
                              "#244332" if is_found else "#33452F"),
                )
                hero.pack(fill="x", padx=12, pady=(12, 3))
                hero.pack_propagate(False)
                pill(hero, item["kind"].upper(), "#16865C" if is_found else "#628343").place(x=10, y=9)
                photo = self._load_photo(item.get("image"), (82, 82))
                if photo:
                    ctk.CTkLabel(hero, text="", image=photo, corner_radius=12).place(
                        relx=.5, rely=.54, anchor="center")
                else:
                    ctk.CTkLabel(
                        hero, text=self._category_icon(item["category"]),
                        text_color=("#376E4B" if is_found else "#687F42", "#A9D5B4"),
                        font=ctk.CTkFont(size=38, weight="bold"),
                    ).place(relx=.5, rely=.53, anchor="center")
                    ctk.CTkLabel(
                        hero, text=item["category"].upper(), text_color=MUTED,
                        font=ctk.CTkFont(size=8, weight="bold"),
                    ).place(relx=.5, rely=.88, anchor="center")
                title_row = ctk.CTkFrame(box, fg_color="transparent")
                title_row.pack(fill="x", padx=14, pady=(6, 3))
                ctk.CTkLabel(title_row, text=item["name"], font=ctk.CTkFont(size=14, weight="bold"),
                             anchor="w").pack(side="left", fill="x", expand=True)
                pill(title_row, item["status"].title(),
                     "#DDF0E1" if is_found else "#EAF0E3").pack(side="right")
                ctk.CTkLabel(box, text=f"{item['category']}  ·  {item['location']}\n{item['date']}",
                             text_color=MUTED, justify="left", anchor="w",
                             font=ctk.CTkFont(size=10)).pack(fill="x", padx=14, pady=(3, 9))
                ctk.CTkButton(box, text="View details", height=30, corner_radius=10,
                              fg_color=("#E7F2E8", DARK_HOVER), text_color=EMERALD,
                              command=lambda selected=item: self._show_report_details(selected)).pack(
                    fill="x", padx=14, pady=(0, 14))
        for widget in (search, category, location, sort):
            widget.bind("<<ComboboxSelected>>", update)
            widget.bind("<KeyRelease>", update)
        view_mode.configure(command=update)
        update()

    @staticmethod
    def _category_icon(category: str) -> str:
        return {
            "Electronics": "⌁", "Books & Stationery": "▤", "Keys": "⚿", "Bags": "▱",
            "Wallets": "▰", "ID & Cards": "▭", "Water Bottles": "♧", "Clothing": "♧",
            "Accessories": "✦",
        }.get(category, "◈")

    def _load_photo(self, path: str | None, size: tuple[int, int]):
        if path and Path(path).is_file():
            try:
                image = ctk.CTkImage(Image.open(path), size=size)
                self._images.append(image)
                return image
            except OSError:
                return None
        return None

    def _show_report_details(self, item: dict[str, str], include_private: bool = False) -> None:
        if include_private:
            details = (
                f"{item.get('kind', 'Item').title()} report · {item['name']}\n\n"
                f"Report ID: {item.get('id', '')}\nDescription: {item['description']}\n\n"
                f"Category: {item['category']}\nColor: {item['color']}\n"
                f"Location: {item['location']}\nDate: {item['date']}\n"
                f"Status: {item['status']}\nContact: {item.get('contact') or 'Not provided'}\n"
                f"Image: {item.get('image') or 'None'}\n"
                f"Created: {item.get('created_at', '')}\nLast updated: {item.get('updated_at', '')}"
            )
        else:
            details = (
                f"{item.get('kind', 'Item').title()} · {item['name']}\n\n{item['description']}\n\n"
                f"Category: {item['category']}\nColor: {item['color']}\n"
                f"Location: {item['location']}\nDate: {item['date']}\n"
                f"Status: {item['status']}\n\nContact information is hidden by default."
            )
        messagebox.showinfo("Item details", details, parent=self)

    def _page_matching(self) -> None:
        self._section("Intelligent matching center",
                      "The local agent ranks compatible reports using visible, weighted similarity factors.")
        lost = [row for row in self.storage.list_reports("lost") if row["status"] != "resolved"]
        if not lost:
            self._empty_state("Nothing to compare yet", "Submit a lost item report to start the matching agent.",
                              "Report lost", lambda: self._build_shell("Report Lost"))
            return
        selector = ctk.CTkFrame(self.page_body, fg_color="transparent")
        selector.pack(fill="x", padx=8, pady=(0, 12))
        ctk.CTkLabel(selector, text="Compare against", text_color=MUTED).pack(side="left", padx=(0, 10))
        options = [f"{row['id']} · {row['name']} — {row['location']}" for row in lost]
        selected = tk.StringVar(value=options[0])
        choice = ctk.CTkComboBox(selector, values=options, variable=selected, width=420, height=38)
        choice.pack(side="left")
        result_area = ctk.CTkFrame(self.page_body, fg_color="transparent")
        result_area.pack(fill="both", expand=True)
        self.match_scanning = ctk.CTkLabel(result_area, text="◌  Scanning compatible reports…",
                                           text_color=EMERALD, font=ctk.CTkFont(size=13, weight="bold"))
        self.match_scanning.pack(pady=20)

        def scan() -> None:
            self._scan_job = None
            if self.current_page != "Matching Center" or not self.match_scanning.winfo_exists():
                return
            identifier = selected.get().split(" · ", 1)[0]
            report = next((row for row in lost if row["id"] == identifier), lost[0])
            future = self._match_executor.submit(self.agent.find_matches, report, "lost")
            self._poll_matching(future, report, result_area, scan)
        choice.configure(command=lambda _value: self._begin_scan(scan))
        self._begin_scan(scan)

    def _begin_scan(self, callback) -> None:
        if self._scan_job is not None:
            self.after_cancel(self._scan_job)
        if self._scan_animation_job is not None:
            self.after_cancel(self._scan_animation_job)
        self.match_scanning.configure(text="◌  Scanning compatible reports…")
        self.match_scanning.pack(pady=20)
        self._scan_job = self.after(180, callback)
        self._animate_scan(0)

    def _animate_scan(self, index: int) -> None:
        if self.current_page != "Matching Center" or not self.match_scanning.winfo_exists():
            return
        frames = ("◌", "◔", "◑", "◕")
        self.match_scanning.configure(text=f"{frames[index % len(frames)]}  Scanning compatible reports…")
        self._scan_animation_job = self.after(90, self._animate_scan, index + 1)

    def _poll_matching(self, future: Future, report: dict[str, str], parent, rescan) -> None:
        if self.current_page != "Matching Center" or not self.match_scanning.winfo_exists():
            return
        if not future.done():
            self._scan_job = self.after(50, self._poll_matching, future, report, parent, rescan)
            return
        self._scan_job = None
        if self._scan_animation_job is not None:
            self.after_cancel(self._scan_animation_job)
            self._scan_animation_job = None
        try:
            candidates = future.result()
        except (StorageError, ValueError) as exc:
            self.match_scanning.configure(text="Matching could not be completed.")
            messagebox.showerror("Matching error", str(exc), parent=self)
            return
        candidates = [candidate for candidate in candidates if candidate.get("match_status") != "rejected"]
        self.match_scanning.pack_forget()
        self._render_matches(parent, report, candidates, rescan)

    def _render_matches(self, parent, lost_item: dict[str, str], candidates: list[dict[str, Any]], rescan) -> None:
        for child in parent.winfo_children():
            if child != self.match_scanning:
                child.destroy()
        if not candidates:
            self._empty_state_in(parent, "No match found yet",
                                 "This report remains saved. New compatible found reports will be compared automatically.",
                                 "Report found item", lambda: self._build_shell("Report Found"))
            return
        selected_candidate = {"item": candidates[0]}
        focus = card(parent)
        focus.pack(fill="x", padx=7, pady=(0, 10))
        photo = self._load_photo(lost_item.get("image"), (54, 54))
        if photo:
            ctk.CTkLabel(focus, text="", image=photo).pack(side="left", padx=(16, 10), pady=12)
        else:
            badge = ctk.CTkFrame(focus, width=48, height=48, corner_radius=14, fg_color="#EAF0E3")
            badge.pack(side="left", padx=(16, 10), pady=12)
            badge.pack_propagate(False)
            ctk.CTkLabel(badge, text=self._category_icon(lost_item["category"]),
                         text_color=LOST_GREEN, font=ctk.CTkFont(size=22)).place(relx=.5, rely=.5, anchor="center")
        focus_text = ctk.CTkFrame(focus, fg_color="transparent")
        focus_text.pack(side="left", fill="x", expand=True, pady=10)
        ctk.CTkLabel(focus_text, text="CURRENTLY COMPARING", text_color=LOST_GREEN,
                     font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(focus_text, text=lost_item["name"], text_color=(FOREST, "#EDF5EC"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", pady=(1, 0))
        ctk.CTkLabel(focus_text, text=f"{lost_item['category']}  ·  {lost_item['location']}  ·  {lost_item['date']}",
                     text_color=MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w")
        pill(focus, "LOST ITEM", "#EAF0E3").pack(side="right", padx=16)
        list_panel = card(parent)
        list_panel.pack(fill="x", padx=7, pady=(0, 12))
        ctk.CTkLabel(list_panel, text=f"{len(candidates)} ranked candidate{'s' if len(candidates) != 1 else ''}",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=16, pady=(14, 7))
        options = ctk.CTkFrame(list_panel, fg_color="transparent")
        options.pack(fill="x", padx=8, pady=(0, 9))
        options.grid_columnconfigure((0, 1), weight=1)
        for index, item in enumerate(candidates):
            button = ctk.CTkButton(
                options, text=f"{item['name']}  ·  {item['score']:.0f}%  ·  {item['strength']}",
                height=38, corner_radius=11, font=ctk.CTkFont(size=11, weight="bold"),
                fg_color=EMERALD if index == 0 else ("#E7F2E8", DARK_HOVER),
                text_color="white" if index == 0 else (DEEP_EMERALD, "#BDE8CC"),
                command=lambda current=item: self._candidate_select(current, selected_candidate, parent,
                                                                       lost_item, candidates, rescan),
            )
            button.grid(row=index // 2, column=index % 2, sticky="ew", padx=4, pady=3)
        comparison = ctk.CTkFrame(parent, fg_color="transparent")
        comparison.pack(fill="x", padx=7, pady=3)
        comparison.grid_columnconfigure((0, 1), weight=1, uniform="item-comparison")
        lost_panel = card(comparison, fg_color=("#F0F4E9", "#213525"))
        lost_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        found_panel = card(comparison, fg_color=("#E7F5E9", "#1D3A2D"))
        found_panel.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self._comparison_column(lost_panel, lost_item, "LOST REPORT", LOST_GREEN)
        self._comparison_column(found_panel, candidates[0], "FOUND REPORT", EMERALD)
        facts = card(parent)
        facts.pack(fill="x", padx=7, pady=(10, 5))
        ctk.CTkLabel(facts, text="Why this could be a match", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=16, pady=(14, 6))
        factor_box = ctk.CTkFrame(facts, fg_color="transparent")
        factor_box.pack(fill="x", padx=12, pady=(0, 8))
        self._fill_factor_breakdown(factor_box, candidates[0])
        buttons = ctk.CTkFrame(facts, fg_color="transparent")
        buttons.pack(fill="x", padx=15, pady=(3, 14))
        feedback = ctk.CTkLabel(buttons, text="Scores are heuristic signals, not probabilities.", text_color=MUTED,
                                font=ctk.CTkFont(size=10))
        feedback.pack(side="left")
        ctk.CTkButton(buttons, text="Reject", width=88, height=34, corner_radius=10,
                      fg_color=("#F0F4EF", "#29392E"), text_color=(FOREST, "#E2EEE2"),
                      command=lambda: self._set_match_status(selected_candidate["item"], "rejected", rescan)).pack(
            side="right", padx=4)
        ctk.CTkButton(buttons, text="Confirm match", width=135, height=34, corner_radius=10,
                      fg_color=EMERALD, hover_color=HOVER_GREEN,
                      command=lambda: self._set_match_status(selected_candidate["item"], "confirmed", rescan)).pack(side="right")

    def _candidate_select(self, item, state, parent, lost, candidates, rescan) -> None:
        state["item"] = item
        for child in parent.winfo_children():
            child.destroy()
        self._render_matches(parent, lost, [item] + [row for row in candidates if row["id"] != item["id"]], rescan)

    def _comparison_column(self, parent, item: dict[str, Any], label: str, accent: str) -> None:
        column = ctk.CTkFrame(parent, fg_color="transparent")
        column.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(column, text=label, text_color=accent,
                     font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w")
        photo = self._load_photo(item.get("image"), (68, 68))
        if photo:
            ctk.CTkLabel(column, text="", image=photo).pack(anchor="w", pady=7)
        else:
            icon = ctk.CTkFrame(column, width=68, height=68, corner_radius=14,
                                fg_color="#EAF0E3" if accent == LOST_GREEN else "#E2F2E6")
            icon.pack(anchor="w", pady=7)
            icon.pack_propagate(False)
            ctk.CTkLabel(icon, text=self._category_icon(item.get("category", "")),
                         font=ctk.CTkFont(size=25)).place(relx=.5, rely=.5, anchor="center")
        ctk.CTkLabel(column, text=item.get("name", ""), font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(column, text=f"{item.get('category')} · {item.get('color')}\n{item.get('location')}\n{item.get('date')}",
                     justify="left", text_color=MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w", pady=(3, 4))
        ctk.CTkLabel(column, text=item.get("description", ""), justify="left", wraplength=280,
                     text_color=("#536A59", "#C5DCC9"), font=ctk.CTkFont(size=10)).pack(anchor="w")
        if label == "FOUND REPORT":
            score = item["score"]
            ring = similarity_ring(column, score, size=118)
            ring.pack(anchor="center", pady=(11, 0))
            strength = ctk.CTkFrame(column, fg_color="transparent")
            strength.pack(anchor="center", pady=(3, 0))
            ctk.CTkLabel(strength, text="●", text_color=EMERALD,
                         font=ctk.CTkFont(size=8)).pack(side="left", padx=(0, 5))
            ctk.CTkLabel(strength, text=item["strength"], text_color=EMERALD,
                         font=ctk.CTkFont(size=10, weight="bold")).pack(side="left")

    def _fill_factor_breakdown(self, parent, candidate) -> None:
        factors = candidate["factors"]
        names = {"name": "Item name", "description": "Description", "category": "Category",
                 "location": "Location", "color": "Color", "date": "Date proximity"}
        for key, weight in SCORE_WEIGHTS.items():
            line = ctk.CTkFrame(parent, fg_color="transparent")
            line.pack(fill="x", pady=3)
            ctk.CTkLabel(line, text=names[key], width=115, anchor="w", text_color=MUTED,
                         font=ctk.CTkFont(size=10)).pack(side="left")
            bar = ctk.CTkProgressBar(line, height=8, corner_radius=6, progress_color=EMERALD)
            bar.pack(side="left", fill="x", expand=True, padx=8)
            bar.set(max(0, min(1, factors.get(key, 0))))
            contribution = factors.get(key, 0) * weight * 100
            ctk.CTkLabel(line, text=f"{contribution:.1f} pts", width=48, anchor="e",
                         font=ctk.CTkFont(size=10, weight="bold")).pack(side="right")

    def _set_match_status(self, item, status, rescan) -> None:
        try:
            self.storage.update_match(item["match_id"], status)
        except (StorageError, ValueError) as exc:
            messagebox.showerror("Match update", str(exc), parent=self)
            return
        if status == "confirmed":
            messagebox.showinfo("Match confirmed", "This match is recorded. Resolve it from My Reports when the item is returned.",
                                parent=self)
            self._build_shell("Match History")
        else:
            messagebox.showinfo("Candidate rejected", "The candidate was removed from this report's active suggestions.",
                                parent=self)
            self._build_shell("Matching Center")

    def _page_my_reports(self) -> None:
        self._section("My reports", "Manage the reports stored on this device. Contact details are never shown on public cards.")
        reports = self._reports()
        controls = ctk.CTkFrame(self.page_body, fg_color="transparent")
        controls.pack(fill="x", padx=7, pady=(0, 10))
        selected_kind = ctk.CTkComboBox(controls, values=["All reports", "Lost", "Found"], width=150, height=36)
        selected_kind.set("All reports")
        selected_kind.pack(side="left")
        selected_status = ctk.CTkComboBox(controls, values=["All statuses", "Open", "Matched", "Resolved"], width=150, height=36)
        selected_status.set("All statuses")
        selected_status.pack(side="left", padx=8)
        editor = ctk.CTkFrame(self.page_body, fg_color="transparent")
        editor.pack(fill="x")
        listing = ctk.CTkFrame(self.page_body, fg_color="transparent")
        listing.pack(fill="both", expand=True)

        def edit_report(kind, report):
            for child in editor.winfo_children():
                child.destroy()
            box = card(editor)
            box.pack(fill="x", padx=7, pady=8)
            ctk.CTkLabel(box, text=f"Edit {report['name']}", font=ctk.CTkFont(size=14, weight="bold")).grid(
                row=0, column=0, columnspan=2, sticky="w", padx=15, pady=12)
            fields = {}
            for idx, key in enumerate(("name", "category", "color", "location", "date", "contact")):
                row, col = 1 + idx // 2, idx % 2
                entry = ctk.CTkEntry(box, placeholder_text=key.title(), height=34)
                entry.insert(0, report.get(key, ""))
                entry.grid(row=row, column=col, sticky="ew", padx=12, pady=4)
                fields[key] = entry
            desc = ctk.CTkTextbox(box, height=64)
            desc.insert("1.0", report["description"])
            desc.grid(row=4, column=0, columnspan=2, sticky="ew", padx=12, pady=5)
            box.grid_columnconfigure((0, 1), weight=1)

            def save() -> None:
                raw = {key: entry.get() for key, entry in fields.items()}
                raw.update(description=desc.get("1.0", "end").strip(), image=report.get("image", ""))
                try:
                    cleaned = validate_report(raw)
                    self.storage.update_report(kind, report["id"], cleaned)
                except (ValidationError, StorageError) as exc:
                    messagebox.showerror("Could not update report", str(exc), parent=self)
                    return
                self._build_shell("My Reports")

            actions = ctk.CTkFrame(box, fg_color="transparent")
            actions.grid(row=5, column=0, columnspan=2, sticky="e", padx=12, pady=(6, 12))
            ctk.CTkButton(actions, text="Save changes", fg_color=EMERALD, command=save).pack(side="right", padx=4)
            ctk.CTkButton(actions, text="Cancel", fg_color=("#F0F4EF", "#29392E"),
                          text_color=(FOREST, "#E2EEE2"),
                          command=lambda: [child.destroy() for child in editor.winfo_children()]).pack(side="right", padx=4)

        def refresh(*_args):
            for child in listing.winfo_children():
                child.destroy()
            kind_filter = selected_kind.get().lower()
            status_filter = selected_status.get().lower()
            filtered = [
                (kind, row) for kind in ("lost", "found") for row in self.storage.list_reports(kind)
                if (kind_filter == "all reports" or kind == kind_filter)
                and (status_filter == "all statuses" or row["status"] == status_filter)
            ]
            if not filtered:
                ctk.CTkLabel(listing, text="No reports in this view.", text_color=MUTED).pack(pady=24)
            for kind, report in filtered:
                row = card(listing)
                row.pack(fill="x", padx=7, pady=4)
                ctk.CTkLabel(row, text=self._category_icon(report["category"]), width=45,
                             font=ctk.CTkFont(size=22), text_color=EMERALD).pack(side="left", padx=10, pady=8)
                summary = ctk.CTkFrame(row, fg_color="transparent")
                summary.pack(side="left", fill="x", expand=True, pady=9)
                ctk.CTkLabel(summary, text=report["name"], font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
                ctk.CTkLabel(summary, text=f"{kind.title()} · {report['category']} · {report['location']} · {report['date']}",
                             text_color=MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w")
                pill(row, report["status"].title(), "#DDF0E1" if report["status"] == "resolved" else "#EAF0E3").pack(
                    side="right", padx=7)
                ctk.CTkButton(row, text="Edit", width=54, height=30, fg_color=("#E7F2E8", DARK_HOVER),
                              text_color=EMERALD, command=lambda k=kind, r=report: edit_report(k, r)).pack(side="right", padx=4)
                ctk.CTkButton(row, text="Resolve" if report["status"] != "resolved" else "Resolved",
                              width=74, height=30, fg_color="#DDF0E1", text_color=DEEP_EMERALD,
                              state="disabled" if report["status"] == "resolved" else "normal",
                              command=lambda k=kind, r=report: self._resolve_report(k, r)).pack(side="right", padx=4)
                ctk.CTkButton(row, text="Delete", width=58, height=30, fg_color=("#FCE8E8", "#462B35"),
                              text_color="#C24153", command=lambda k=kind, r=report: self._delete_report(k, r)).pack(
                    side="right", padx=4)
                ctk.CTkButton(
                    row, text="Open", width=58, height=30, fg_color=("#E7F2E8", DARK_HOVER),
                    text_color=EMERALD,
                    command=lambda k=kind, r=report: self._show_report_details(
                        {"kind": k, **r}, include_private=True
                    ),
                ).pack(side="right", padx=4)
        selected_kind.configure(command=refresh)
        selected_status.configure(command=refresh)
        refresh()

    def _resolve_report(self, kind: str, report: dict[str, str]) -> None:
        if not messagebox.askyesno("Resolve case", f"Mark “{report['name']}” as resolved?", parent=self):
            return
        try:
            matches = [row for row in self.storage.list_matches()
                       if report["id"] in {row["lost_id"], row["found_id"]}
                       and row["status"] in {"confirmed", "suggested"}]
            if matches:
                self.storage.update_match(matches[0]["id"], "resolved")
            else:
                self.storage.update_report(kind, report["id"], {"status": "resolved"})
        except (StorageError, ValueError) as exc:
            messagebox.showerror("Could not resolve case", str(exc), parent=self)
            return
        self._build_shell("My Reports")

    def _delete_report(self, kind: str, report: dict[str, str]) -> None:
        if not messagebox.askyesno("Delete report", f"Permanently delete “{report['name']}” and its related match entries?",
                                   parent=self):
            return
        try:
            self.storage.delete_report(kind, report["id"])
        except StorageError as exc:
            messagebox.showerror("Could not delete report", str(exc), parent=self)
            return
        self._build_shell("My Reports")

    def _page_history(self) -> None:
        self._section("Match history", "A transparent record of suggested, confirmed, rejected, and resolved pairings.")
        actions = ctk.CTkFrame(self.page_body, fg_color="transparent")
        actions.pack(fill="x", padx=7, pady=(0, 12))
        rows = self.storage.list_matches()
        ctk.CTkLabel(actions, text=f"{len(rows)} recorded candidates", text_color=MUTED).pack(side="left")

        def export() -> None:
            path = filedialog.asksaveasfilename(
                title="Export match history", defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")], initialfile="findmate_match_history.csv",
            )
            if not path:
                return
            try:
                self.storage.export_matches(path)
                messagebox.showinfo("Export complete", f"History exported to:\n{path}", parent=self)
            except StorageError as exc:
                messagebox.showerror("Export failed", str(exc), parent=self)

        ctk.CTkButton(actions, text="↓  Export CSV", width=120, height=34, corner_radius=10,
                      fg_color=EMERALD, command=export).pack(side="right")
        if not rows:
            self._empty_state("No match history yet", "Submitted reports will appear here when the agent finds candidates.",
                              "Open matching center", lambda: self._build_shell("Matching Center"))
            return

        lost_by_id = {row["id"]: row for row in self.storage.list_reports("lost")}
        found_by_id = {row["id"]: row for row in self.storage.list_reports("found")}
        valid_rows = []
        orphaned_rows = []
        for item in rows:
            lost = lost_by_id.get(item["lost_id"])
            found = found_by_id.get(item["found_id"])
            if lost and found:
                valid_rows.append((item, lost, found))
            else:
                orphaned_rows.append(item)

        if orphaned_rows:
            ctk.CTkLabel(
                self.page_body,
                text=f"{len(orphaned_rows)} stale history record(s) reference deleted reports.",
                text_color="#C24153",
                font=ctk.CTkFont(size=10),
            ).pack(anchor="w", padx=8, pady=(0, 7))

        if not valid_rows:
            ctk.CTkLabel(self.page_body, text="No readable match history is available.",
                         text_color=MUTED).pack(anchor="w", padx=8, pady=12)
            return

        for item, lost, found in sorted(valid_rows, key=lambda values: values[0]["updated_at"], reverse=True):
            if not lost or not found:
                continue
            box = card(self.page_body)
            box.pack(fill="x", padx=7, pady=5)
            ctk.CTkLabel(box, text=f"{lost['name']}   ↔   {found['name']}",
                         font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=16, pady=(13, 4))
            try:
                factors = json.loads(item["factors"])
                if not isinstance(factors, dict):
                    raise TypeError
                summary_parts = []
                for key, value in factors.items():
                    percentage = float(value) * 100
                    if 0 <= percentage <= 100:
                        summary_parts.append(f"{key}: {percentage:.0f}%")
                summary = " · ".join(summary_parts) if summary_parts else "Factor breakdown unavailable."
            except (json.JSONDecodeError, TypeError, ValueError):
                summary = "Factor breakdown unavailable."
            try:
                score = float(item["score"])
                score_text = f"{score:.1f}%"
            except (TypeError, ValueError):
                score = 0.0
                score_text = "Score unavailable"
            line = ctk.CTkFrame(box, fg_color="transparent")
            line.pack(fill="x", padx=16, pady=(3, 12))
            score_label = (
                f"{score_text} · {match_strength(score)}"
                if score_text != "Score unavailable"
                else score_text
            )
            pill(line, score_label,
                 "#DDF0E1" if score >= 70 else "#EAF0E3").pack(side="left")
            pill(line, item["status"].title(), "#DDF0E1" if item["status"] == "confirmed" else "#EAF0E3").pack(
                side="left", padx=8)
            ctk.CTkLabel(line, text=item["updated_at"][:10], text_color=MUTED,
                         font=ctk.CTkFont(size=10)).pack(side="right")
            ctk.CTkLabel(box, text=summary, text_color=MUTED, font=ctk.CTkFont(size=10)).pack(
                anchor="w", padx=16, pady=(0, 12))

    def _page_analytics(self) -> None:
        lost, found = self.storage.list_reports("lost"), self.storage.list_reports("found")
        matches = self.storage.list_matches()
        summary = analytics_summary(lost, found, matches)
        resolved = summary["resolved"]
        resolved_rate = summary["rate"]
        self._section("Campus insights", "A live view of reports stored on this device — no fabricated or remote statistics.")
        top = ctk.CTkFrame(self.page_body, fg_color="transparent")
        top.pack(fill="x")
        self._metric(top, "LOST", str(len(lost)), "Reports received", LOST_GREEN)
        self._metric(top, "FOUND", str(len(found)), "Items reported", FOUND_GREEN)
        self._metric(top, "RESOLVED", str(resolved), "Confirmed return cases", EMERALD)
        self._metric(top, "RESOLUTION RATE", f"{resolved_rate}%",
                     f"{resolved} resolved of {len(lost)} lost reports", "#B17A3A")
        panels = ctk.CTkFrame(self.page_body, fg_color="transparent")
        panels.pack(fill="x", pady=10)
        compare = card(panels)
        compare.pack(side="left", fill="both", expand=True, padx=5)
        ctk.CTkLabel(compare, text="Lost vs found", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=16, pady=(14, 0))
        self._draw_bar(compare, ["Lost", "Found"], [len(lost), len(found)], [LOST_GREEN, EMERALD])
        categories = card(panels)
        categories.pack(side="left", fill="both", expand=True, padx=5)
        ctk.CTkLabel(categories, text="Category distribution", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=16, pady=(14, 0))
        counts = Counter(canonical_category(row["category"]) for row in lost + found)
        self._draw_category_chart(categories, counts)
        bottom = ctk.CTkFrame(self.page_body, fg_color="transparent")
        bottom.pack(fill="x", pady=4)
        weekly = card(bottom)
        weekly.pack(side="left", fill="both", expand=True, padx=5)
        ctk.CTkLabel(weekly, text="Weekly reporting trend", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=16, pady=(14, 0))
        self._draw_weekly(weekly, lost + found)
        places = card(bottom)
        places.pack(side="left", fill="both", expand=True, padx=5)
        ctk.CTkLabel(places, text="Most reported locations", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=16, pady=(14, 6))
        location_counts = Counter(
            canonical_location(row["location"])
            for row in lost + found
            if canonical_location(row["location"])
        )
        if location_counts:
            for place, amount in location_counts.most_common(5):
                ctk.CTkLabel(places, text=f"◦  {place.title()}  ·  {amount}", text_color=MUTED,
                             font=ctk.CTkFont(size=11)).pack(anchor="w", padx=16, pady=4)
        else:
            ctk.CTkLabel(places, text="Location insights will appear with lost or found reports.",
                         text_color=MUTED).pack(anchor="w", padx=16, pady=12)
        ctk.CTkLabel(places, text="Trends are descriptive, not predictive.", text_color=MUTED,
                     font=ctk.CTkFont(size=9)).pack(anchor="w", padx=16, pady=(7, 13))

    def _draw_bar(self, parent, labels, values, colors) -> None:
        figure = Figure(figsize=(3.8, 2.2), dpi=100, facecolor="none")
        axis = figure.add_subplot(111)
        bars = axis.bar(labels, values, color=colors, width=.46, edgecolor="none")
        axis.bar_label(bars, labels=[str(value) for value in values], padding=3,
                       fontsize=9, color=self._chart_text())
        axis.set_ylim(bottom=0, top=max(values + [1]) * 1.2)
        axis.yaxis.set_major_locator(MaxNLocator(integer=True))
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color(LIGHT_BORDER)
        axis.set_facecolor(self._chart_surface())
        axis.tick_params(axis="both", labelsize=9, length=0)
        axis.tick_params(colors=self._chart_text())
        axis.grid(axis="y", alpha=.14)
        axis.set_axisbelow(True)
        self._attach_figure(parent, figure, 210)

    def _draw_category_chart(self, parent, counts: Counter) -> None:
        figure = Figure(figsize=(3.8, 2.2), dpi=100, facecolor="none")
        axis = figure.add_subplot(111)
        if counts:
            colors = ["#13845B", "#4B8F61", "#83AF76", "#B5CE9B", "#D2A66C", "#416D51", "#A9C798"]
            _, _, percentage_labels = axis.pie(
                list(counts.values()),
                labels=list(counts.keys()),
                colors=colors,
                startangle=90,
                wedgeprops={"width": .36, "edgecolor": self._chart_surface()},
                autopct=lambda percentage: f"{percentage:.0f}% " if percentage >= 5 else "",
                pctdistance=.72,
                labeldistance=1.12,
                textprops={"fontsize": 8, "color": self._chart_text()},
            )
            for percentage_label in percentage_labels:
                percentage_label.set_fontsize(9)
                percentage_label.set_fontweight("bold")
                percentage_label.set_color(self._chart_text())
                percentage_label.set_bbox({
                    "boxstyle": "round,pad=0.15",
                    "facecolor": self._chart_surface(),
                    "edgecolor": "none",
                    "alpha": .88,
                })
        else:
            axis.text(.5, .5, "No category data yet", ha="center", va="center",
                      color=self._chart_text(), fontsize=10)
        axis.set(aspect="equal")
        self._attach_figure(parent, figure, 210)

    def _page_settings(self) -> None:
        self._section("Settings", "Tune FindMate for this device. Your preferences and reports stay local.")
        appearance = card(self.page_body)
        appearance.pack(fill="x", padx=7, pady=6)
        ctk.CTkLabel(appearance, text="Appearance", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=17, pady=(15, 4))
        ctk.CTkLabel(appearance, text="Choose a light or dark workspace.",
                     text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=17, pady=(0, 9))
        theme = ctk.CTkSegmentedButton(appearance, values=["Light", "Dark"], command=self._set_theme)
        theme.set(self.settings.get("theme", "light").title())
        theme.pack(anchor="w", padx=17, pady=(0, 15))
        matching = card(self.page_body)
        matching.pack(fill="x", padx=7, pady=6)
        ctk.CTkLabel(matching, text="Matching threshold", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=17, pady=(15, 3))
        ctk.CTkLabel(matching, text="Minimum heuristic score shown as a candidate (0–100).",
                     text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=17)
        threshold = ctk.CTkSlider(matching, from_=0, to=100, number_of_steps=100,
                                  command=lambda value: value_label.configure(text=f"{value:.0f}"))
        threshold.set(float(self.settings["threshold"]))
        value_label = ctk.CTkLabel(matching, text=str(self.settings["threshold"]),
                                   text_color=EMERALD, font=ctk.CTkFont(size=13, weight="bold"))
        value_label.pack(anchor="w", padx=17, pady=(7, 0))
        threshold.pack(fill="x", padx=17, pady=7)

        def save_threshold() -> None:
            self.settings["threshold"] = int(round(threshold.get()))
            self.storage.save_settings(self.settings)
            self.agent.threshold = float(self.settings["threshold"])
            messagebox.showinfo("Saved", f"Matching threshold set to {self.settings['threshold']}.", parent=self)

        ctk.CTkButton(matching, text="Save threshold", width=130, fg_color=EMERALD,
                      command=save_threshold).pack(anchor="w", padx=17, pady=(4, 15))
        data_card = card(self.page_body)
        data_card.pack(fill="x", padx=7, pady=6)
        ctk.CTkLabel(data_card, text="Local data", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=17, pady=(15, 3))
        ctk.CTkLabel(data_card, text="Export CSV reports or restore the fictional demonstration dataset.",
                     text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=17, pady=(0, 10))

        def export_reports() -> None:
            path = filedialog.asksaveasfilename(
                title="Export all reports", defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
                initialfile="findmate_reports.csv",
            )
            if not path:
                return
            rows = [{"type": kind, **row} for kind in ("lost", "found") for row in self.storage.list_reports(kind)]
            try:
                with Path(path).open("w", newline="", encoding="utf-8-sig") as file:
                    writer = csv.DictWriter(file, fieldnames=["type"] + list(rows[0].keys())[1:] if rows else ["type"])
                    writer.writeheader()
                    writer.writerows(rows)
                messagebox.showinfo("Export complete", f"Exported {len(rows)} reports.", parent=self)
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc), parent=self)

        def reset_demo() -> None:
            if not messagebox.askyesno(
                "Restore demo dataset",
                "This permanently replaces all reports and match history on this device with the fictional FindMate demo dataset. Continue?",
                parent=self,
            ):
                return
            try:
                for kind in ("lost", "found"):
                    for row in self.storage.list_reports(kind):
                        self.storage.delete_report(kind, row["id"])
                self.storage.save_settings({**self.settings, "sample_data_seeded": False})
                self.storage.seed_demo_data()
                self.agent = FindMateAgent(self.storage, float(self.settings["threshold"]))
                for report in self.storage.list_reports("found"):
                    self.agent.find_matches(report, "found")
            except (StorageError, ValueError) as exc:
                messagebox.showerror("Reset failed", str(exc), parent=self)
                return
            messagebox.showinfo("Demo restored", "Fictional demo reports have been restored.", parent=self)
            self._build_shell("Dashboard")

        buttons = ctk.CTkFrame(data_card, fg_color="transparent")
        buttons.pack(fill="x", padx=17, pady=(0, 15))
        ctk.CTkButton(buttons, text="Export all reports", width=145, fg_color=EMERALD,
                      command=export_reports).pack(side="left")
        ctk.CTkButton(buttons, text="Restore demo data", width=145,
                      fg_color=("#FCE8E8", "#462B35"), text_color="#C24153",
                      command=reset_demo).pack(side="left", padx=8)

    def _set_theme(self, theme: str) -> None:
        self.settings["theme"] = theme.casefold()
        self.storage.save_settings(self.settings)
        ctk.set_appearance_mode(theme.casefold())
        self.configure(fg_color=("#F7F8F2", DARK_BACKGROUND))
        self._build_shell("Settings")

    def _page_about(self) -> None:
        self._section("About FindMate", "A student project built to make campus lost-and-found feel a little more human.")
        intro = card(self.page_body)
        intro.pack(fill="x", padx=7, pady=5)
        ctk.CTkLabel(intro, text="Find what matters.", text_color=EMERALD,
                     font=ctk.CTkFont(size=24, weight="bold")).pack(anchor="w", padx=19, pady=(18, 5))
        ctk.CTkLabel(intro, text=("FindMate receives lost and found reports, validates and normalizes their details, "
                                   "compares compatible reports with a transparent rule-based agent, then ranks candidates "
                                   "for a person to review. It does not use machine learning or claim that scores are probabilities."),
                     justify="left", wraplength=900, text_color=MUTED, font=ctk.CTkFont(size=12)).pack(
            anchor="w", padx=19, pady=(0, 17))
        grid = ctk.CTkFrame(self.page_body, fg_color="transparent")
        grid.pack(fill="x")
        for title, body in (
            ("Objectives", "Make reporting simple, preserve unmatched reports for future comparisons, explain candidate rankings, and keep data local."),
            ("Agent architecture", "Perception → validation and normalization → weighted decision → ranked suggestions or saved open report."),
            ("Scoring formula", "Score = 100 × (0.25 name + 0.25 description + 0.20 category + 0.15 location + 0.10 color + 0.05 date)."),
            ("Technology", "Python 3 · CustomTkinter · Pandas · NumPy · Pillow · Matplotlib · CSV · Python standard library."),
        ):
            tile = card(grid)
            tile.pack(side="left", fill="both", expand=True, padx=5, pady=5)
            ctk.CTkLabel(tile, text=title, font=ctk.CTkFont(size=13, weight="bold")).pack(
                anchor="w", padx=15, pady=(14, 4))
            ctk.CTkLabel(tile, text=body, wraplength=260, justify="left", text_color=MUTED,
                         font=ctk.CTkFont(size=10)).pack(anchor="w", padx=15, pady=(0, 15))
        team = card(self.page_body)
        team.pack(fill="x", padx=7, pady=7)
        ctk.CTkLabel(team, text="Project team", font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=17, pady=(14, 6))
        members = [
            ("Abdullah Subhani", "24014119-059"),
            ("Abdul Rehman", "24014119-203"),
            ("Umair Bajwa", "24014119-218"),
            ("Sufyan Ashraf", "24014119-226"),
            ("Asma Asghar", "24014119-245"),
        ]
        for name, roll in members:
            ctk.CTkLabel(team, text=f"✦  {name}   ·   {roll}", text_color=MUTED,
                         font=ctk.CTkFont(size=11)).pack(anchor="w", padx=18, pady=4)
        ctk.CTkLabel(team, text="Initial scoring weights are the explainable heuristics from the approved proposal.",
                     text_color=MUTED, font=ctk.CTkFont(size=9)).pack(anchor="w", padx=18, pady=(8, 14))

    def _empty_state(self, title: str, text: str, button: str, action) -> None:
        self._empty_state_in(self.page_body, title, text, button, action)

    @staticmethod
    def _empty_state_in(parent, title: str, text: str, button: str, action) -> None:
        empty = card(parent)
        empty.pack(fill="x", padx=7, pady=14)
        ctk.CTkLabel(empty, text="❧", text_color="#8CB994",
                     font=ctk.CTkFont(size=42, weight="bold")).pack(pady=(17, 0))
        ctk.CTkLabel(empty, text=title, font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(2, 3))
        ctk.CTkLabel(empty, text=text, text_color=MUTED, font=ctk.CTkFont(size=11)).pack(pady=(0, 12))
        ctk.CTkButton(empty, text=button, fg_color=EMERALD, hover_color=HOVER_GREEN,
                      command=action).pack(pady=(0, 18))
