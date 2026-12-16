"""Zero-dependency modern TUI components using pure Python stdlib."""

import ctypes
import os
import re
import sys
import unicodedata

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
DEFAULT_WIDTH = 64


def set_console_title(title="Epic Games Auto-Claimer"):
    """Set the Windows console window title. Safe no-op on non-Windows or GUI builds."""
    if os.name != "nt" or sys.stdout is None:
        return False
    try:
        return bool(ctypes.windll.kernel32.SetConsoleTitleW(str(title)))
    except Exception:
        return False


def enable_ansi_colors():
    """Enable Windows Virtual Terminal Processing (24-bit TrueColor ANSI)."""
    if os.environ.get("NO_COLOR"):
        return False
    if not (sys.stdout and hasattr(sys.stdout, "isatty") and sys.stdout.isatty()):
        return False
    if os.name == "nt":
        try:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
                return True
        except Exception:
            return False
    return True


USE_COLOR = enable_ansi_colors()


class Palette:
    RESET = "\033[0m" if USE_COLOR else ""
    BOLD = "\033[1m" if USE_COLOR else ""
    DIM = "\033[2m" if USE_COLOR else ""
    ACCENT = "\033[38;2;0;120;242m" if USE_COLOR else ""      # #0078F2 Epic Blue
    CYAN = "\033[38;2;56;189;248m" if USE_COLOR else ""       # #38BDF8
    GREEN = "\033[38;2;46;204;113m" if USE_COLOR else ""      # #2ECC71
    AMBER = "\033[38;2;245;158;11m" if USE_COLOR else ""      # #F59E0B
    RED = "\033[38;2;239;68;68m" if USE_COLOR else ""         # #EF4444
    MUTED = "\033[38;2;148;163;184m" if USE_COLOR else ""     # #94A3B8
    WHITE = "\033[38;2;248;250;252m" if USE_COLOR else ""     # #F8FAFC
    BADGE_BLUE = (
        "\033[48;2;0;120;242m\033[1m\033[38;2;248;250;252m" if USE_COLOR else ""
    )


RESET = Palette.RESET
BOLD = Palette.BOLD
DIM = Palette.DIM
ACCENT = Palette.ACCENT
CYAN = Palette.CYAN
GREEN = Palette.GREEN
AMBER = Palette.AMBER
RED = Palette.RED
MUTED = Palette.MUTED
WHITE = Palette.WHITE
BADGE_BLUE = Palette.BADGE_BLUE


def strip_ansi(text):
    """Remove ANSI SGR escape sequences from text."""
    return _ANSI_RE.sub("", str(text))


def _char_width(ch):
    if unicodedata.combining(ch) != 0:
        return 0
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def visible_width(text):
    """Return terminal display cell width, ignoring ANSI codes and combining marks (Thai-safe)."""
    plain = strip_ansi(text)
    return sum(_char_width(ch) for ch in plain)


def pad_right(text, width):
    """Right-pad text with spaces to exact display width using visible_width()."""
    pad = max(0, width - visible_width(text))
    return f"{text}{' ' * pad}"


def truncate_visible(text, max_width, ellipsis="…"):
    """Truncate text to at most max_width display cells while preserving ANSI reset."""
    if visible_width(text) <= max_width:
        return str(text)
    ell_w = visible_width(ellipsis)
    limit = max(0, max_width - ell_w)
    out = []
    cur_w = 0
    has_ansi = False
    pos = 0
    s = str(text)
    n = len(s)
    while pos < n:
        m = _ANSI_RE.match(s, pos)
        if m:
            out.append(m.group(0))
            has_ansi = True
            pos = m.end()
            continue
        ch = s[pos]
        cw = _char_width(ch)
        if cw > 0 and cur_w + cw > limit:
            break
        out.append(ch)
        cur_w += cw
        pos += 1
    result = "".join(out) + ellipsis
    if has_ansi and RESET:
        result += RESET
    return result


def _wrap_line(text, max_width):
    """Wrap a single line to max_width display cells, preserving ANSI codes and combining clusters."""
    s = str(text)
    if max_width <= 0 or visible_width(s) <= max_width:
        return [s]

    # Tokenize into (ansi_or_cluster, width) where combining marks attach to previous cluster
    tokens = []
    pos = 0
    n = len(s)
    while pos < n:
        m = _ANSI_RE.match(s, pos)
        if m:
            tokens.append(("ansi", m.group(0), 0))
            pos = m.end()
            continue
        ch = s[pos]
        cw = _char_width(ch)
        if cw == 0 and tokens and tokens[-1][0] == "char":
            kind, prev_str, prev_w = tokens[-1]
            tokens[-1] = (kind, prev_str + ch, prev_w)
        else:
            tokens.append(("char", ch, cw))
        pos += 1

    lines = []
    cur = []
    cur_w = 0
    active_ansi = ""
    last_space_idx = -1

    for kind, val, w in tokens:
        if kind == "ansi":
            cur.append(val)
            active_ansi = "" if val == "\033[0m" else active_ansi + val
            continue
        if cur_w + w > max_width and cur_w > 0:
            if last_space_idx > 0:
                before = cur[:last_space_idx]
                after = cur[last_space_idx + 1:]
                line_str = "".join(before).rstrip(" ")
                if active_ansi and RESET:
                    line_str += RESET
                lines.append(line_str)
                cur = ([active_ansi] if active_ansi else []) + after
                cur_w = visible_width("".join(after))
                last_space_idx = -1
                for idx_c, piece in enumerate(cur):
                    if piece == " ":
                        last_space_idx = idx_c
                if val == " " and cur_w == 0:
                    continue
                if cur_w + w > max_width and cur_w > 0:
                    line_str2 = "".join(cur)
                    if active_ansi and RESET:
                        line_str2 += RESET
                    lines.append(line_str2)
                    cur = [active_ansi] if active_ansi else []
                    cur_w = 0
                    last_space_idx = -1
            else:
                line_str = "".join(cur)
                if active_ansi and RESET:
                    line_str += RESET
                lines.append(line_str)
                cur = [active_ansi] if active_ansi else []
                cur_w = 0
                last_space_idx = -1
                if val == " ":
                    continue
        if val == " ":
            last_space_idx = len(cur)
        cur.append(val)
        cur_w += w

    if cur or not lines:
        line_str = "".join(cur)
        if active_ansi and RESET and not line_str.endswith(RESET):
            line_str += RESET
        lines.append(line_str)
    return lines


def _safe_print(text):
    if sys.stdout is None:
        return
    try:
        print(text)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        safe = str(text).encode(enc, errors="replace").decode(enc, errors="replace")
        try:
            print(safe)
        except Exception:
            pass


def clear_screen():
    """Clear terminal screen only when running in an interactive TTY."""
    if sys.stdout is None:
        return
    try:
        if sys.stdout.isatty():
            sys.stdout.write("\033[2J\033[H")
            sys.stdout.flush()
    except Exception:
        pass


def draw_header(title, subtitle="", status_pills=None, width=DEFAULT_WIDTH, echo=True):
    """Draw a rounded header card with Epic Blue accent bar and optional status pills."""
    inner = width - 4
    bc = ACCENT
    rows = [f"{bc}╭{'─' * (width - 2)}╮{RESET}"]

    title_line = f"{ACCENT}{BOLD}▎{RESET} {WHITE}{BOLD}{title}{RESET}"
    for wline in _wrap_line(title_line, inner):
        rows.append(f"{bc}│{RESET} {pad_right(wline, inner)} {bc}│{RESET}")

    if subtitle:
        sub_line = f"  {MUTED}{subtitle}{RESET}"
        for wline in _wrap_line(sub_line, inner):
            rows.append(f"{bc}│{RESET} {pad_right(wline, inner)} {bc}│{RESET}")

    if status_pills:
        rows.append(f"{bc}├{'─' * (width - 2)}┤{RESET}")
        pills = []
        items = status_pills.items() if isinstance(status_pills, dict) else status_pills
        for item in items:
            if len(item) == 3:
                label, val, color = item
            else:
                label, val = item
                color = WHITE
            pills.append(f"{MUTED}{label}:{RESET} {color}{val}{RESET}")

        sep = f"  {MUTED}·{RESET}  "
        sep_w = visible_width(sep)
        cur_row = []
        cur_w = 0
        pill_rows = []
        for p in pills:
            pw = visible_width(p)
            if cur_row and cur_w + sep_w + pw > inner:
                pill_rows.append(sep.join(cur_row))
                cur_row = [p]
                cur_w = pw
            else:
                cur_w = pw if not cur_row else cur_w + sep_w + pw
                cur_row.append(p)
        if cur_row:
            pill_rows.append(sep.join(cur_row))

        for prow in pill_rows:
            for wline in _wrap_line(prow, inner):
                rows.append(f"{bc}│{RESET} {pad_right(wline, inner)} {bc}│{RESET}")

    rows.append(f"{bc}╰{'─' * (width - 2)}╯{RESET}")
    rendered = "\n".join(rows)
    if echo:
        _safe_print(rendered)
    return rendered


def draw_stepper(current_step, steps, echo=True):
    """Render a horizontal progress stepper: green ✓ completed, blue ● active, muted ○ upcoming."""
    parts = []
    for idx, label in enumerate(steps, start=1):
        if idx < current_step:
            parts.append(f"{GREEN}✓ {idx}. {label}{RESET}")
        elif idx == current_step:
            parts.append(f"{ACCENT}{BOLD}● {idx}. {label}{RESET}")
        else:
            parts.append(f"{MUTED}○ {idx}. {label}{RESET}")
    connector = f"  {MUTED}─{RESET}  "
    rendered = f"  {connector.join(parts)}"
    if echo:
        _safe_print(f"\n{rendered}\n")
    return rendered


def draw_card(title, lines, border_color=None, width=DEFAULT_WIDTH, echo=True):
    """Draw a rounded card with titled top border and Thai/ANSI-safe aligned right borders."""
    bc = MUTED if border_color is None else border_color
    inner = width - 4

    if title:
        clean_title = truncate_visible(title, max(1, width - 6))
        tw = visible_width(clean_title)
        fill = max(1, width - 5 - tw)
        top = f"{bc}╭─ {WHITE}{BOLD}{clean_title}{RESET}{bc} {'─' * fill}╮{RESET}"
    else:
        top = f"{bc}╭{'─' * (width - 2)}╮{RESET}"

    rows = [top]
    for raw_line in lines:
        sub_lines = str(raw_line).split("\n")
        for sub in sub_lines:
            for wline in _wrap_line(sub, inner):
                rows.append(f"{bc}│{RESET} {pad_right(wline, inner)} {bc}│{RESET}")
    rows.append(f"{bc}╰{'─' * (width - 2)}╯{RESET}")
    rendered = "\n".join(rows)
    if echo:
        _safe_print(rendered)
    return rendered


def draw_option(key, label, desc="", danger=False, recommended=False):
    """Format a single menu option line with colored [key] badge, bold label, and muted description."""
    key_str = str(key)
    if danger:
        badge = f"{RED}{BOLD}[{key_str}]{RESET}"
        lbl = f"{RED}{BOLD}{label}{RESET}"
    elif key_str == "0":
        badge = f"{MUTED}[{key_str}]{RESET}"
        lbl = f"{MUTED}{label}{RESET}"
    else:
        badge = f"{BADGE_BLUE}[{key_str}]{RESET}"
        lbl = f"{WHITE}{BOLD}{label}{RESET}"

    rec = f" {GREEN}★{RESET}" if recommended else ""
    desc_part = f"  {MUTED}{desc}{RESET}" if desc else ""
    return f"{badge} {lbl}{rec}{desc_part}"


def print_badge(kind, msg, echo=True):
    """Print a status line with a colored symbol badge (✓ green, ! amber, ✗ red, i cyan)."""
    k = str(kind).lower()
    if k in ("ok", "success", "+"):
        sym = f"{GREEN}{BOLD}✓{RESET}"
    elif k in ("warn", "warning", "!"):
        sym = f"{AMBER}{BOLD}!{RESET}"
    elif k in ("err", "error", "x"):
        sym = f"{RED}{BOLD}✗{RESET}"
    else:
        sym = f"{CYAN}{BOLD}i{RESET}"
    rendered = f"  {sym} {msg}"
    if echo:
        _safe_print(rendered)
    return rendered
