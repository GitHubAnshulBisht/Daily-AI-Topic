"""Deterministic, zero-dependency SVG flowchart renderer for lesson diagrams."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

ROLE_STYLES: dict[str, tuple[str, str, str]] = {
    # role: (fill, stroke, title_color)
    "start": ("#EEF2FF", "#6366F1", "#312E81"),
    "process": ("#F8FAFC", "#3B82F6", "#1E3A8A"),
    "decision": ("#FFFBEB", "#D97706", "#78350F"),
    "store": ("#ECFDF5", "#10B981", "#064E3B"),
    "end": ("#F0FDFA", "#0D9488", "#134E4A"),
}
DEFAULT_STYLE = ROLE_STYLES["process"]

FONT_FAMILY = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


def _wrap(text: str, width: int) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    return textwrap.wrap(cleaned, width=width, break_long_words=True) or [cleaned]


def _box_height(label_lines: list[str], sub_lines: list[str]) -> int:
    h = 24 + max(1, len(label_lines)) * 21
    if sub_lines:
        h += 4 + len(sub_lines) * 16
    return max(60, h)


def _render_node_box(
    x: float,
    y: float,
    w: float,
    h: float,
    node: dict[str, Any],
    label_lines: list[str],
    sub_lines: list[str],
) -> list[str]:
    role = str(node.get("role", "process"))
    fill, stroke, title_color = ROLE_STYLES.get(role, DEFAULT_STYLE)
    rx = 22 if role in ("start", "end") else (6 if role == "decision" else 12)
    parts: list[str] = []
    parts.append(
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="2" />'
    )
    if role == "decision":
        # Subtle left accent pill to mark decision steps cleanly
        parts.append(
            f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="6" height="{h - 2:.1f}" '
            f'rx="3" fill="{stroke}" />'
        )

    total_text_h = len(label_lines) * 21 + (4 + len(sub_lines) * 16 if sub_lines else 0)
    cur_y = y + (h - total_text_h) / 2 + 16
    cx = x + w / 2

    for line in label_lines:
        parts.append(
            f'<text x="{cx:.1f}" y="{cur_y:.1f}" text-anchor="middle" '
            f'font-family="{FONT_FAMILY}" font-size="16" font-weight="700" '
            f'fill="{title_color}">{escape(line)}</text>'
        )
        cur_y += 21

    if sub_lines:
        cur_y += 2
        for line in sub_lines:
            parts.append(
                f'<text x="{cx:.1f}" y="{cur_y:.1f}" text-anchor="middle" '
                f'font-family="{FONT_FAMILY}" font-size="13" font-weight="400" '
                f'fill="#475569">{escape(line)}</text>'
            )
            cur_y += 16
    return parts


def _render_edge_label(x: float, y: float, label: str) -> str:
    txt = label.strip()
    if not txt:
        return ""
    est_w = max(44, len(txt) * 7.4 + 16)
    return (
        f'<rect x="{x - est_w / 2:.1f}" y="{y - 11:.1f}" width="{est_w:.1f}" height="21" '
        f'rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" />'
        f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" '
        f'font-family="{FONT_FAMILY}" font-size="12" font-weight="600" '
        f'fill="#334155">{escape(txt)}</text>'
    )


def _node_map(diagram: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(n["id"]): n for n in diagram.get("nodes", [])}


def _find_edge_label(edges: list[dict[str, Any]], src: str, dst: str) -> str:
    for e in edges:
        if e.get("from") == src and e.get("to") == dst:
            return str(e.get("label", "") or "")
    return ""


def render_diagram_svg(diagram: dict[str, Any]) -> str:
    """Render a validated structured diagram dict into a crisp standalone SVG string."""
    title = str(diagram.get("title", "Concept Diagram")).strip()
    layout = str(diagram.get("layout", "flow"))
    nodes: list[dict[str, Any]] = list(diagram.get("nodes", []))
    edges: list[dict[str, Any]] = list(diagram.get("edges", []))
    if not nodes:
        raise ValueError("Diagram must contain at least one node")

    width = 760
    pad_x = 40
    header_h = 56
    bottom_pad = 32
    body_parts: list[str] = []
    positions: dict[str, tuple[float, float, float, float]] = {}

    if layout == "layers":
        box_w = width - 2 * pad_x
        gap_y = 26
        cur_y = header_h + 10
        for i, node in enumerate(nodes):
            l_lines = _wrap(str(node["label"]), 56)
            s_lines = _wrap(str(node.get("sublabel", "")), 72)
            bh = _box_height(l_lines, s_lines)
            positions[str(node["id"])] = (pad_x, cur_y, box_w, bh)
            if i > 0:
                prev_id = str(nodes[i - 1]["id"])
                px, py, pw, ph = positions[prev_id]
                mx = px + pw / 2
                y1, y2 = py + ph + 1, cur_y - 2
                body_parts.append(
                    f'<line x1="{mx:.1f}" y1="{y1:.1f}" x2="{mx:.1f}" y2="{y2:.1f}" '
                    f'stroke="#64748B" stroke-width="2" marker-end="url(#arrow)" />'
                )
                lbl = _find_edge_label(edges, prev_id, str(node["id"]))
                if lbl:
                    body_parts.append(_render_edge_label(mx, (y1 + y2) / 2, lbl))
            body_parts.extend(_render_node_box(pad_x, cur_y, box_w, bh, node, l_lines, s_lines))
            cur_y += bh + gap_y
        height = int(cur_y - gap_y + bottom_pad)

    elif layout == "branch" and len(nodes) >= 3:
        # First node is hub/root; remaining middle nodes fan out in a row;
        # if >= 4 nodes and last node has >= 2 incoming edges, treat last as merge node.
        ids = [str(n["id"]) for n in nodes]
        in_counts: dict[str, int] = {nid: 0 for nid in ids}
        for e in edges:
            t = str(e.get("to", ""))
            if t in in_counts:
                in_counts[t] += 1

        root = nodes[0]
        merge = nodes[-1] if len(nodes) >= 4 and in_counts.get(ids[-1], 0) >= 2 else None
        branches = nodes[1:-1] if merge is not None else nodes[1:]

        # Root box centered
        root_w = 420
        root_x = (width - root_w) / 2
        rl = _wrap(str(root["label"]), 36)
        rs = _wrap(str(root.get("sublabel", "")), 44)
        rh = _box_height(rl, rs)
        ry = header_h + 10
        positions[str(root["id"])] = (root_x, ry, root_w, rh)

        # Branch row (up to 3 columns per row)
        cols = min(3, len(branches))
        gap_x = 18
        gap_row = 24
        usable_w = width - 2 * pad_x - gap_x * (cols - 1)
        bw = usable_w / cols
        row_start_y = ry + rh + 54
        cur_y = row_start_y

        for row_idx in range(0, len(branches), cols):
            row_nodes = branches[row_idx : row_idx + cols]
            wrapped = [
                (_wrap(str(n["label"]), 20 if cols == 3 else 28), _wrap(str(n.get("sublabel", "")), 24 if cols == 3 else 34))
                for n in row_nodes
            ]
            row_h = max(_box_height(ll, sl) for ll, sl in wrapped)
            row_total_w = len(row_nodes) * bw + (len(row_nodes) - 1) * gap_x
            start_x = (width - row_total_w) / 2
            for j, (n, (ll, sl)) in enumerate(zip(row_nodes, wrapped)):
                nx = start_x + j * (bw + gap_x)
                positions[str(n["id"])] = (nx, cur_y, bw, row_h)
            cur_y += row_h + gap_row

        branches_bottom = cur_y - gap_row

        # Optional merge box centered at bottom
        if merge is not None:
            mw = 420
            mx = (width - mw) / 2
            ml = _wrap(str(merge["label"]), 36)
            ms = _wrap(str(merge.get("sublabel", "")), 44)
            mh = _box_height(ml, ms)
            my = branches_bottom + 54
            positions[str(merge["id"])] = (mx, my, mw, mh)
            height = int(my + mh + bottom_pad)
        else:
            height = int(branches_bottom + bottom_pad)

        # Draw edges underneath nodes
        root_id = str(root["id"])
        rx, r_y, rw, r_h = positions[root_id]
        for b in branches:
            bid = str(b["id"])
            bx, by, b_w, b_h = positions[bid]
            x1, y1 = rx + rw / 2, r_y + r_h
            x2, y2 = bx + b_w / 2, by - 2
            mid_y = (y1 + y2) / 2
            body_parts.append(
                f'<path d="M {x1:.1f} {y1:.1f} L {x1:.1f} {mid_y:.1f} '
                f'L {x2:.1f} {mid_y:.1f} L {x2:.1f} {y2:.1f}" '
                f'fill="none" stroke="#64748B" stroke-width="2" marker-end="url(#arrow)" />'
            )
            lbl = _find_edge_label(edges, root_id, bid)
            if lbl:
                body_parts.append(_render_edge_label(x2, mid_y, lbl))

        if merge is not None:
            mid = str(merge["id"])
            mx, my, mw, mh = positions[mid]
            tx, ty = mx + mw / 2, my - 2
            for b in branches:
                bid = str(b["id"])
                bx, by, b_w, b_h = positions[bid]
                sx, sy = bx + b_w / 2, by + b_h
                elbow_y = (sy + ty) / 2
                body_parts.append(
                    f'<path d="M {sx:.1f} {sy:.1f} L {sx:.1f} {elbow_y:.1f} '
                    f'L {tx:.1f} {elbow_y:.1f} L {tx:.1f} {ty:.1f}" '
                    f'fill="none" stroke="#64748B" stroke-width="2" marker-end="url(#arrow)" />'
                )

        # Draw nodes on top
        for n in nodes:
            nid = str(n["id"])
            nx, ny, nw, nh = positions[nid]
            wrap_l = 36 if nw >= 380 else (20 if cols == 3 else 28)
            wrap_s = 44 if nw >= 380 else (24 if cols == 3 else 34)
            body_parts.extend(
                _render_node_box(nx, ny, nw, nh, n, _wrap(str(n["label"]), wrap_l), _wrap(str(n.get("sublabel", "")), wrap_s))
            )

    else:
        # "flow" or "cycle": vertical top-to-bottom layout (mobile-first readability)
        is_cycle = layout == "cycle"
        box_w = 500 if is_cycle else 560
        box_x = 80 if is_cycle else (width - box_w) / 2
        gap_y = 38
        cur_y = header_h + 12

        node_order = {str(n["id"]): idx for idx, n in enumerate(nodes)}
        for i, node in enumerate(nodes):
            l_lines = _wrap(str(node["label"]), 40)
            s_lines = _wrap(str(node.get("sublabel", "")), 52)
            bh = _box_height(l_lines, s_lines)
            positions[str(node["id"])] = (box_x, cur_y, box_w, bh)
            cur_y += bh + gap_y

        height = int(cur_y - gap_y + bottom_pad)

        # Forward vertical connectors
        for i in range(1, len(nodes)):
            prev_id = str(nodes[i - 1]["id"])
            curr_id = str(nodes[i]["id"])
            px, py, pw, ph = positions[prev_id]
            cx, cy, cw, ch = positions[curr_id]
            mx = px + pw / 2
            y1, y2 = py + ph + 1, cy - 2
            body_parts.append(
                f'<line x1="{mx:.1f}" y1="{y1:.1f}" x2="{mx:.1f}" y2="{y2:.1f}" '
                f'stroke="#64748B" stroke-width="2" marker-end="url(#arrow)" />'
            )
            lbl = _find_edge_label(edges, prev_id, curr_id)
            if lbl:
                body_parts.append(_render_edge_label(mx, (y1 + y2) / 2, lbl))

        # Back-edge loop arrows (for cycle layout or any backward edge)
        loop_offset = 0
        for e in edges:
            src, dst = str(e.get("from", "")), str(e.get("to", ""))
            if src not in node_order or dst not in node_order:
                continue
            if node_order[src] >= node_order[dst]:
                sx, sy, sw, sh = positions[src]
                dx, dy, dw, dh = positions[dst]
                rail_x = sx + sw + 52 + loop_offset * 34
                y_start = sy + sh / 2
                y_end = dy + dh / 2
                body_parts.append(
                    f'<path d="M {sx + sw + 1:.1f} {y_start:.1f} L {rail_x:.1f} {y_start:.1f} '
                    f'L {rail_x:.1f} {y_end:.1f} L {dx + dw + 3:.1f} {y_end:.1f}" '
                    f'fill="none" stroke="#4F46E5" stroke-width="2.2" stroke-dasharray="6,4" '
                    f'marker-end="url(#arrow-loop)" />'
                )
                lbl = str(e.get("label", "") or "")
                if lbl:
                    mid_y = (y_start + y_end) / 2
                    body_parts.append(_render_edge_label(rail_x, mid_y, lbl))
                loop_offset += 1

        # Draw nodes on top
        for n in nodes:
            nx, ny, nw, nh = positions[str(n["id"])]
            body_parts.extend(
                _render_node_box(
                    nx,
                    ny,
                    nw,
                    nh,
                    n,
                    _wrap(str(n["label"]), 40),
                    _wrap(str(n.get("sublabel", "")), 52),
                )
            )

    svg_lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{escape(title)}">',
        "  <defs>",
        '    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '      <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748B" />',
        "    </marker>",
        '    <marker id="arrow-loop" viewBox="0 0 10 10" refX="8" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '      <path d="M 0 1 L 10 5 L 0 9 z" fill="#4F46E5" />',
        "    </marker>",
        "  </defs>",
        f'  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="16" '
        f'fill="#FFFFFF" stroke="#E2E8F0" stroke-width="2" />',
        f'  <text x="{width / 2:.1f}" y="34" text-anchor="middle" '
        f'font-family="{FONT_FAMILY}" font-size="18" font-weight="700" '
        f'fill="#0F172A">{escape(title)}</text>',
        f'  <line x1="28" y1="48" x2="{width - 28}" y2="48" stroke="#F1F5F9" stroke-width="1.5" />',
    ]
    svg_lines.extend(f"  {p}" for p in body_parts)
    svg_lines.append("</svg>")
    return "\n".join(svg_lines) + "\n"


def save_diagram_svg(lesson: dict[str, Any], diagrams_dir: Path) -> str | None:
    """Render lesson['diagram'] to diagrams_dir/<track>/<lesson_id>.svg and return relative path."""
    diagram = lesson.get("diagram")
    if not isinstance(diagram, dict):
        return None
    track = str(lesson["track"])
    lesson_id = str(lesson["id"])
    target_dir = diagrams_dir / track
    target_dir.mkdir(parents=True, exist_ok=True)
    target_file = target_dir / f"{lesson_id}.svg"
    svg_content = render_diagram_svg(diagram)
    tmp_file = target_file.with_suffix(".svg.tmp")
    tmp_file.write_text(svg_content, encoding="utf-8")
    tmp_file.replace(target_file)
    return f"diagrams/{track}/{lesson_id}.svg"
