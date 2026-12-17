"""Small reusable layout helpers for the FindMate interface."""

import customtkinter as ctk


EMERALD = "#0B9361"
FOREST = "#143D2B"
MUTED = ("#60786A", "#AEC3B4")
SURFACE = ("#FFFEFB", "#1A2C22")


def card(parent, **kwargs):
    kwargs.setdefault("corner_radius", 22)
    kwargs.setdefault("border_width", 1)
    kwargs.setdefault("border_color", ("#E5EEE5", "#2C4835"))
    kwargs.setdefault("fg_color", SURFACE)
    return ctk.CTkFrame(
        parent,
        **kwargs,
    )


def section_title(parent, title: str, subtitle: str = "") -> ctk.CTkFrame:
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    ctk.CTkLabel(
        frame,
        text=title,
        text_color=(FOREST, "#F0F6F0"),
        font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"),
    ).pack(anchor="w")
    if subtitle:
        ctk.CTkLabel(
            frame, text=subtitle, text_color=MUTED,
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", pady=(5, 0))
    return frame


def pill(parent, text: str, color: str = EMERALD) -> ctk.CTkLabel:
    if color.startswith("#") and len(color) == 7:
        red, green, blue = (int(color[index:index + 2], 16) for index in (1, 3, 5))
        brightness = (red * .299 + green * .587 + blue * .114) / 255
        text_color = "#FFFFFF" if brightness < .48 else FOREST
    else:
        text_color = "#FFFFFF"
    return ctk.CTkLabel(
        parent, text=text, corner_radius=20, fg_color=color, text_color=text_color,
        font=ctk.CTkFont(size=10, weight="bold"), padx=11, pady=5,
    )


def similarity_ring(parent, score: float, size: int = 102) -> ctk.CTkFrame:
    """Draw a compact, theme-aware circular similarity score."""
    dark = ctk.get_appearance_mode() == "Dark"
    background = "#1B2B21" if dark else "#FFFFFF"
    track = "#2D4938" if dark else "#E1EDE4"
    accent = "#58CF91" if dark else EMERALD
    ring = ctk.CTkFrame(parent, width=size, height=size, corner_radius=size // 2, fg_color=background)
    ring.pack_propagate(False)
    canvas = ctk.CTkCanvas(
        ring, width=size, height=size, background=background, borderwidth=0, highlightthickness=0
    )
    canvas.pack(fill="both", expand=True)
    inset = 9
    canvas.create_oval(inset, inset, size - inset, size - inset, outline=track, width=8)
    canvas.create_arc(
        inset, inset, size - inset, size - inset,
        start=90, extent=-360 * max(0, min(100, score)) / 100,
        style="arc", outline=accent, width=8,
    )
    canvas.create_text(
        size / 2, size / 2, text=f"{score:.0f}%", fill=accent,
        font=("Segoe UI", 18, "bold"),
    )
    return ring
