"""Thread-safe East Indian chart rendering with Matplotlib's OO API."""
import base64
import io

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from chart_engine.models import ZodiacSign


class ChartDrawer:
    @staticmethod
    def draw_east_indian_chart(
        chart_name: str,
        planets_by_sign: dict[str, list[str]],
        theme: str = "dark",
    ) -> str:
        """Render an East Indian chart as base64 PNG without pyplot state."""
        if theme not in {"dark", "light"}:
            raise ValueError("theme must be 'dark' or 'light'")
        fig = Figure(figsize=(6, 6), constrained_layout=False)
        FigureCanvasAgg(fig)
        ax = fig.add_subplot(111)
        ax.set_xlim(-0.05, 3.05)
        ax.set_ylim(-0.05, 3.05)
        ax.set_aspect("equal")
        ax.axis("off")

        if theme == "dark":
            line_color, bg_color, text_color, number_color = "#00f0ff", "#0d1117", "#e6edf3", "#8b949e"
        else:
            line_color, bg_color, text_color, number_color = "#34495e", "#ffffff", "#17202a", "#85929e"
        fig.patch.set_facecolor(bg_color)
        ax.set_facecolor(bg_color)

        ax.add_patch(Rectangle((0, 0), 3, 3, fill=False, lw=2, edgecolor=line_color))
        ax.plot([1, 1], [0, 3], color=line_color, lw=2)
        ax.plot([2, 2], [0, 3], color=line_color, lw=2)
        ax.plot([0, 3], [1, 1], color=line_color, lw=2)
        ax.plot([0, 3], [2, 2], color=line_color, lw=2)
        ax.plot([1, 0], [2, 3], color=line_color, lw=2)
        ax.plot([2, 3], [2, 3], color=line_color, lw=2)
        ax.plot([2, 3], [1, 0], color=line_color, lw=2)
        ax.plot([1, 0], [1, 0], color=line_color, lw=2)

        # East-Indian anti-clockwise sign layout. Corner anchors sit nearer
        # the centroids of their triangular cells, away from the border.
        anchors = {
            "Aries": (1.5, 2.5), "Taurus": (0.67, 2.67),
            "Gemini": (0.33, 2.33), "Cancer": (0.5, 1.5),
            "Leo": (0.33, 0.67), "Virgo": (0.67, 0.33),
            "Libra": (1.5, 0.5), "Scorpio": (2.33, 0.33),
            "Sagittarius": (2.67, 0.67), "Capricorn": (2.5, 1.5),
            "Aquarius": (2.67, 2.33), "Pisces": (2.33, 2.67),
        }
        sign_numbers = {sign.value: str(i + 1) for i, sign in enumerate(ZodiacSign)}
        ax.text(1.5, 1.5, chart_name, ha="center", va="center",
                color=line_color, fontsize=12, alpha=0.3, fontweight="bold")

        for sign, (x, y) in anchors.items():
            nx = min(2.9, max(0.1, x - 0.27))
            ny = min(2.9, max(0.1, y - 0.30))
            ax.text(nx, ny, sign_numbers[sign], color=number_color, fontsize=7,
                    alpha=0.7, ha="center", va="center")
            labels = [str(label) for label in planets_by_sign.get(sign, [])]
            if labels:
                if len(labels) > 4:
                    split = (len(labels) + 1) // 2
                    rows = ["  ".join(labels[:split]), "  ".join(labels[split:])]
                else:
                    rows = labels
                fontsize = max(6, 10 - max(0, len(labels) - 2) * 0.65)
                ax.text(x, y, "\n".join(rows), ha="center", va="center",
                        color=text_color, fontsize=fontsize, fontweight="bold")

        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight",
                    facecolor=fig.get_facecolor(), pad_inches=0.04)
        fig.clear()
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    @staticmethod
    def draw_chart_from_state(
        chart_state,
        varga_key: str = "D1_Main",
        theme: str = "dark",
    ) -> str:
        """Render any stored varga matrix from the canonical ChartState."""
        if varga_key not in chart_state.divisional_charts:
            raise KeyError(f"Unknown varga key: {varga_key}")
        matrix = chart_state.divisional_charts[varga_key]
        by_sign: dict[str, list[str]] = {}
        for planet, position in matrix.items():
            label = str(planet)
            if label == "Ascendant":
                label = "Asc"
            if label.endswith(".SUN"):
                label = "Sun"
            if label.endswith(".MOON"):
                label = "Moon"
            if label.endswith(".RAHU"):
                label = "Rahu"
            if label.endswith(".KETU"):
                label = "Ketu"
            if label in chart_state.planetary_positions:
                position_state = chart_state.planetary_positions[label]
                if position_state.is_retrograde:
                    label += " (R)"
            by_sign.setdefault(str(position), []).append(label)
        return ChartDrawer.draw_east_indian_chart(varga_key, by_sign, theme=theme)
