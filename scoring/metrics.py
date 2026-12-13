"""Deterministic OCR & document-parsing scoring metrics.

Implements the exact formulas documented in docs/METHODOLOGY.md:
- Normalized Edit Distance (NED), CER, WER (OmniDocBench / Nougat / ICDAR)
- Page-scoped unit-test fact checks: present, absent, order, table_cell, math (olmOCR-Bench)
- TEDS-lite & TEDS-S over Markdown/HTML table trees with span attributes & 1-to-1 matching (PubTabNet / OmniDocBench)
- Token-level canonical LaTeX math similarity restricted to math spans (offline CDM complement)
- Bibliography-scoped scholarly reference count recall & same-entry anchor fidelity (GROBID / science)
"""

from __future__ import annotations

import html.parser
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

try:
    from rapidfuzz.distance import Levenshtein as _RFLev
    from rapidfuzz import fuzz as _RFFuzz
    _HAS_RAPIDFUZZ = True
except Exception:
    _HAS_RAPIDFUZZ = False


_LIGATURES = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
    "\ufb03": "ffi", "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00a0": " ",
}

PAGE_BREAK_TOKEN = "<!-- ocr-bench-page-break -->"


def normalize_text(text: str, strip_markdown: bool = True) -> str:
    """NFKC normalize, expand ligatures, optionally strip Markdown syntax, collapse spaces."""
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text)
    for k, v in _LIGATURES.items():
        s = s.replace(k, v)
    if strip_markdown:
        s = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", s)
        s = re.sub(r"[*_`~]+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _levenshtein(a: str, b: str) -> int:
    if _HAS_RAPIDFUZZ:
        return int(_RFLev.distance(a, b))
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def _levenshtein_seq(a: Sequence[str], b: Sequence[str]) -> int:
    if _HAS_RAPIDFUZZ:
        return int(_RFLev.distance(a, b))
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, wa in enumerate(a, 1):
        curr = [i]
        for j, wb in enumerate(b, 1):
            cost = 0 if wa == wb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def compute_ned(pred: str, ref: str) -> float:
    """Normalized Edit Distance in [0, 1]. 0.0 = exact match."""
    p = normalize_text(pred).lower()
    r = normalize_text(ref).lower()
    denom = max(len(p), len(r), 1)
    return round(_levenshtein(p, r) / denom, 4)


def compute_cer(pred: str, ref: str) -> float:
    """Character Error Rate = edit_distance(pred, ref) / max(len(ref), 1)."""
    p = normalize_text(pred).lower()
    r = normalize_text(ref).lower()
    return round(_levenshtein(p, r) / max(len(r), 1), 4)


def compute_wer(pred: str, ref: str) -> float:
    """Word Error Rate = word_edit_distance(pred, ref) / max(len(ref_words), 1)."""
    pw = re.findall(r"\w+", normalize_text(pred).lower())
    rw = re.findall(r"\w+", normalize_text(ref).lower())
    return round(_levenshtein_seq(pw, rw) / max(len(rw), 1), 4)


# ---- Fuzzy span search for olmOCR-Bench checks ------------------------------

def find_fuzzy_span(haystack_norm: str, needle_norm: str, threshold: float = 0.85) -> Tuple[bool, int, float]:
    """Return (matched, first_char_pos, similarity_0_to_1)."""
    if not needle_norm:
        return (True, 0, 1.0)
    if not haystack_norm:
        return (False, -1, 0.0)

    idx = haystack_norm.find(needle_norm)
    if idx != -1:
        return (True, idx, 1.0)

    if len(needle_norm) < 12:
        return (False, -1, 0.0)

    if _HAS_RAPIDFUZZ:
        res = _RFFuzz.partial_ratio_alignment(needle_norm, haystack_norm)
        if res is not None:
            sim = res.score / 100.0
            if sim >= threshold:
                return (True, int(res.dest_start), round(sim, 4))
            return (False, -1, round(sim, 4))

    nlen = len(needle_norm)
    best_sim = 0.0
    best_pos = -1
    step = max(1, nlen // 6)
    for start in range(0, max(1, len(haystack_norm) - nlen + 1), step):
        win = haystack_norm[start : start + nlen]
        sim = 1.0 - (_levenshtein(needle_norm, win) / max(len(needle_norm), len(win), 1))
        if sim > best_sim:
            best_sim = sim
            best_pos = start
            if best_sim >= 0.98:
                break
    return (best_sim >= threshold, best_pos if best_sim >= threshold else -1, round(best_sim, 4))


# ---- Math LaTeX canonicalization & token similarity -------------------------

_MATH_EQUIV = [
    (r"\\left\b|\\right\b|\\big[lrm]?\b|\\Big[lrm]?\b", ""),
    (r"\\(?:mathrm|text|operatorname|mathbf|mathit|boldsymbol|mathcal|mathbb)\{([^{}]*)\}", r"\1"),
    (r"\\cdot\b", "*"),
    (r"\\times\b", "*"),
    (r"\\leq\b|\\le\b", "≤"),
    (r"\\geq\b|\\ge\b", "≥"),
    (r"\\neq\b|\\ne\b", "≠"),
    (r"\\approx\b", "≈"),
    (r"\\pm\b", "±"),
    (r"\\infty\b", "∞"),
    (r"\\sum\b", "∑"),
    (r"\\int\b", "∫"),
    (r"\\partial\b", "∂"),
    (r"\\nabla\b", "∇"),
    (r"\\sqrt\b", "√"),
    (r"\\alpha\b", "α"),
    (r"\\beta\b", "β"),
    (r"\\gamma\b", "γ"),
    (r"\\theta\b", "θ"),
    (r"\\lambda\b", "λ"),
    (r"\\mu\b", "μ"),
    (r"\\rho\b", "ρ"),
    (r"\\sigma\b", "σ"),
    (r"\\phi\b|\\varphi\b", "φ"),
    (r"\\omega\b", "ω"),
    (r"\\quad\b|\\qquad\b|\\,|\\;|\\:|\\!", " "),
]

_MATH_SPAN_RE = re.compile(
    r"\$\$[\s\S]*?\$\$"
    r"|\$[^$\n]+\$"
    r"|\\\([\s\S]*?\\\)"
    r"|\\\[[\s\S]*?\\\]"
    r"|\\begin\{(?:equation|align|gather|multline)\*?\}[\s\S]*?\\end\{(?:equation|align|gather|multline)\*?\}"
)

_LATEX_TOKEN_RE = re.compile(
    r"\\[a-zA-Z]+"          # LaTeX command like \frac, \hat, \softmax
    r"|\d+(?:\.\d+)?"       # Number literal (keeps 12 distinct from 1 and 23!)
    r"|[a-zA-Z]"            # Single math identifier
    r"|[{}()\[\]^_=+\-*/,:;<>|≤≥≠≈±∞∑∫∂∇√αβγθλμρσφω]"
    r"|\S"
)


def normalize_latex(expr: str) -> str:
    """Canonicalize LaTeX while preserving structural braces (e.g. \\frac{12}{3} != \\frac{1}{23}).

    Strips outer delimiters and redundant formatting wrappers, normalizes equivalent
    macros, unwraps only redundant single-token sub/superscript braces (`x^{2}` -> `x^2`)
    and doubly-wrapped braces (`{{a}}` -> `{a}`), and collapses whitespace.
    """
    s = unicodedata.normalize("NFKC", expr or "")
    for k, v in _LIGATURES.items():
        s = s.replace(k, v)
    # Strip outer math delimiters & begin/end wrappers
    s = re.sub(r"\\begin\{(?:equation|align|gather|multline)\*?\}|\\end\{(?:equation|align|gather|multline)\*?\}", "", s)
    s = s.replace("$$", "").replace("$", "").replace(r"\(", "").replace(r"\)", "").replace(r"\[", "").replace(r"\]", "")
    # Apply macro equivalences (loop briefly for nested \mathbf{\mathrm{...}})
    for _ in range(3):
        prev = s
        for pat, repl in _MATH_EQUIV:
            s = re.sub(pat, repl, s)
        if s == prev:
            break
    # Collapse whitespace first
    s = re.sub(r"\s+", " ", s).strip()
    # Remove spaces directly adjacent to braces/operators/scripts
    s = re.sub(r"\s*([{}()\[\]^_=+\-*/,:;])\s*", r"\1", s)
    # Unwrap redundant double braces {{x}} -> {x}
    for _ in range(5):
        nxt = re.sub(r"\{\{([^{}]+)\}\}", r"{\1}", s)
        if nxt == s:
            break
        s = nxt
    # Unwrap redundant single-character sub/superscript braces: x^{2} -> x^2, y_{i} -> y_i
    s = re.sub(r"([_^])\{([A-Za-z0-9αβγθλμρσφω])\}", r"\1\2", s)
    return s.lower()


def _tokenize_latex(norm_expr: str) -> List[str]:
    return _LATEX_TOKEN_RE.findall(norm_expr)


def _best_token_sim(target_toks: List[str], cand_toks: List[str]) -> float:
    if not target_toks:
        return 1.0
    if not cand_toks:
        return 0.0
    nt = len(target_toks)
    nc = len(cand_toks)
    # Exact contiguous token subsequence match inside a multi-equation block
    if nt <= nc:
        for i in range(nc - nt + 1):
            if cand_toks[i : i + nt] == target_toks:
                return 1.0
    # Direct whole-span token similarity
    best = 1.0 - (_levenshtein_seq(target_toks, cand_toks) / max(nt, nc, 1))
    # If candidate math block contains multiple equations (longer than target), check sliding token windows
    if nc > nt:
        for win_len in (nt, min(nc, nt + 2), max(1, nt - 2)):
            for i in range(0, nc - win_len + 1):
                sub = cand_toks[i : i + win_len]
                sim = 1.0 - (_levenshtein_seq(target_toks, sub) / max(nt, len(sub), 1))
                if sim > best:
                    best = sim
                    if best >= 0.99:
                        return round(best, 4)
    return round(max(0.0, best), 4)


def compute_math_check_sim(md_text: str, target_latex: str) -> Tuple[bool, float]:
    """Compare target LaTeX against explicit math spans ONLY using token similarity."""
    target_norm = normalize_latex(target_latex)
    target_toks = _tokenize_latex(target_norm)
    if not target_toks:
        return (True, 1.0)

    candidates = _MATH_SPAN_RE.findall(md_text or "")
    if not candidates:
        return (False, 0.0)

    best = 0.0
    for c in candidates:
        cn = normalize_latex(c)
        ctoks = _tokenize_latex(cn)
        if not ctoks:
            continue
        sim = _best_token_sim(target_toks, ctoks)
        if sim > best:
            best = sim
            if best >= 1.0:
                return (True, 1.0)
    return (best >= 0.80, round(best, 4))


# ---- Table parsing & TEDS-lite (preserving spans + 1-to-1 matching) ---------

@dataclass
class TableCell:
    text: str
    rowspan: int = 1
    colspan: int = 1


class _HTMLTableParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: List[List[List[TableCell]]] = []
        self._in_table = False
        self._cur_table: List[List[TableCell]] = []
        self._cur_row: Optional[List[TableCell]] = None
        self._cur_cell_buf: Optional[List[str]] = None
        self._cur_rowspan: int = 1
        self._cur_colspan: int = 1

    @staticmethod
    def _parse_span(val: Optional[str]) -> int:
        if not val:
            return 1
        try:
            return max(1, int(str(val).strip()))
        except (ValueError, TypeError):
            return 1

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t == "table":
            self._in_table = True
            self._cur_table = []
        elif self._in_table and t == "tr":
            self._cur_row = []
        elif self._in_table and t in ("td", "th"):
            attr_map = {k.lower(): v for k, v in (attrs or [])}
            self._cur_cell_buf = []
            self._cur_rowspan = self._parse_span(attr_map.get("rowspan"))
            self._cur_colspan = self._parse_span(attr_map.get("colspan"))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._cur_cell_buf is not None and self._cur_row is not None:
            cell_txt = normalize_text("".join(self._cur_cell_buf), strip_markdown=False)
            self._cur_row.append(
                TableCell(text=cell_txt, rowspan=self._cur_rowspan, colspan=self._cur_colspan)
            )
            self._cur_cell_buf = None
            self._cur_rowspan = 1
            self._cur_colspan = 1
        elif t == "tr" and self._cur_row is not None:
            if self._cur_row:
                self._cur_table.append(self._cur_row)
            self._cur_row = None
        elif t == "table" and self._in_table:
            if self._cur_table:
                self.tables.append(self._cur_table)
            self._in_table = False
            self._cur_table = []

    def handle_data(self, data: str) -> None:
        if self._cur_cell_buf is not None:
            self._cur_cell_buf.append(data)


def parse_tables_rich(md_text: str) -> List[List[List[TableCell]]]:
    """Extract both HTML <table> (preserving rowspan/colspan) and Markdown pipe tables."""
    tables: List[List[List[TableCell]]] = []
    if "<table" in (md_text or "").lower():
        hp = _HTMLTableParser()
        try:
            hp.feed(md_text)
            tables.extend(hp.tables)
        except Exception:
            pass

    lines = (md_text or "").splitlines()
    buf: List[List[TableCell]] = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
            inner = s.strip("|")
            if re.fullmatch(r"[\s|:\-]+", inner):
                continue
            cells = [TableCell(text=normalize_text(c, strip_markdown=True)) for c in inner.split("|")]
            buf.append(cells)
        else:
            if len(buf) >= 2:
                tables.append(buf)
            buf = []
    if len(buf) >= 2:
        tables.append(buf)
    return tables


def parse_tables(md_text: str) -> List[List[List[str]]]:
    """Extract Markdown pipe tables and HTML <table> blocks as plain 2D cell-text grids."""
    return [
        [[cell.text for cell in row] for row in tbl]
        for tbl in parse_tables_rich(md_text)
    ]


def _coerce_table_rich(tbl: Union[str, Sequence[Sequence[Union[str, TableCell]]]]) -> List[List[TableCell]]:
    if isinstance(tbl, str):
        parsed = parse_tables_rich(tbl)
        return parsed[0] if parsed else []
    out: List[List[TableCell]] = []
    for row in tbl:
        r_cells: List[TableCell] = []
        for c in row:
            if isinstance(c, TableCell):
                r_cells.append(c)
            elif isinstance(c, dict):
                r_cells.append(TableCell(
                    text=normalize_text(str(c.get("text", "")), strip_markdown=True),
                    rowspan=max(1, int(c.get("rowspan", 1))),
                    colspan=max(1, int(c.get("colspan", 1))),
                ))
            else:
                r_cells.append(TableCell(text=normalize_text(str(c), strip_markdown=True)))
        if r_cells:
            out.append(r_cells)
    return out


def _cell_sub_cost(c1: TableCell, c2: TableCell, structure_only: bool = False) -> float:
    span_mismatch = (c1.rowspan != c2.rowspan) or (c1.colspan != c2.colspan)
    if structure_only:
        return 1.0 if span_mismatch else 0.0
    a, b = c1.text.lower(), c2.text.lower()
    text_ned = (_levenshtein(a, b) / max(len(a), len(b), 1)) if (a or b) else 0.0
    if span_mismatch:
        return 0.5 + 0.5 * text_ned
    return text_ned


def _row_cost(r1: List[TableCell], r2: List[TableCell], structure_only: bool = False) -> float:
    m, n = len(r1), len(r2)
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        dp[i][0] = float(i)
    for j in range(1, n + 1):
        dp[0][j] = float(j)
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            sub = _cell_sub_cost(r1[i - 1], r2[j - 1], structure_only=structure_only)
            dp[i][j] = min(dp[i - 1][j] + 1.0, dp[i][j - 1] + 1.0, dp[i - 1][j - 1] + sub)
    return dp[m][n]


def _table_tree_size(tbl: List[List[TableCell]]) -> int:
    return 1 + len(tbl) + sum(len(r) for r in tbl)


def teds_lite_pair(
    pred_tbl: Union[str, Sequence[Sequence[Union[str, TableCell]]]],
    gt_tbl: Union[str, Sequence[Sequence[Union[str, TableCell]]]],
    structure_only: bool = False,
) -> float:
    """Tree-Edit-Distance-based Similarity over canonical table -> tr -> td trees (with span attrs)."""
    p = _coerce_table_rich(pred_tbl)
    g = _coerce_table_rich(gt_tbl)
    if not p and not g:
        return 1.0
    if not p or not g:
        return 0.0
    m, n = len(p), len(g)
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        dp[i][0] = dp[i - 1][0] + 1.0 + len(p[i - 1])
    for j in range(1, n + 1):
        dp[0][j] = dp[0][j - 1] + 1.0 + len(g[j - 1])
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            del_cost = 1.0 + len(p[i - 1])
            ins_cost = 1.0 + len(g[j - 1])
            sub_cost = _row_cost(p[i - 1], g[j - 1], structure_only=structure_only)
            dp[i][j] = min(dp[i - 1][j] + del_cost, dp[i][j - 1] + ins_cost, dp[i - 1][j - 1] + sub_cost)
    denom = max(_table_tree_size(p), _table_tree_size(g), 1)
    return round(max(0.0, 1.0 - (dp[m][n] / denom)), 4)


def _max_one_to_one_match(score_mat: List[List[float]]) -> List[float]:
    """One-to-one assignment of rows (GT tables) to columns (pred tables). Unmatched GT gets 0.0."""
    n_gt = len(score_mat)
    n_pred = len(score_mat[0]) if n_gt else 0
    if n_gt == 0:
        return []
    if n_pred == 0:
        return [0.0] * n_gt

    # Exact DP when small enough; greedy unique assignment otherwise
    if n_gt <= 12 and n_pred <= 12:
        from functools import lru_cache

        @lru_cache(maxsize=None)
        def solve(i: int, used_mask: int) -> Tuple[float, Tuple[int, ...]]:
            if i == n_gt:
                return (0.0, ())
            best_total, best_assign = solve(i + 1, used_mask)
            best_assign = (-1,) + best_assign
            for j in range(n_pred):
                if used_mask & (1 << j):
                    continue
                sub_tot, sub_ass = solve(i + 1, used_mask | (1 << j))
                cand_tot = score_mat[i][j] + sub_tot
                if cand_tot > best_total:
                    best_total = cand_tot
                    best_assign = (j,) + sub_ass
            return (best_total, best_assign)

        _, assignment = solve(0, 0)
        return [score_mat[i][j] if j >= 0 else 0.0 for i, j in enumerate(assignment)]

    # Greedy descending unique pairs
    pairs = sorted(
        ((score_mat[i][j], i, j) for i in range(n_gt) for j in range(n_pred)),
        reverse=True,
    )
    used_gt: set[int] = set()
    used_pred: set[int] = set()
    assigned = [0.0] * n_gt
    for sc, i, j in pairs:
        if i in used_gt or j in used_pred:
            continue
        used_gt.add(i)
        used_pred.add(j)
        assigned[i] = sc
    return assigned


def compute_teds_lite(
    pred_md: str,
    gt_tables: Sequence[Union[str, Sequence[Sequence[Union[str, TableCell]]]]],
) -> Tuple[Optional[float], Optional[float]]:
    """Return (teds_lite, teds_s) via 1-to-1 GT-to-prediction table matching, or (None, None)."""
    gt_rich = [_coerce_table_rich(gt) for gt in (gt_tables or [])]
    gt_rich = [g for g in gt_rich if g]
    if not gt_rich:
        return (None, None)
    pred_tables = parse_tables_rich(pred_md)
    if not pred_tables:
        return (0.0, 0.0)

    full_mat = [
        [teds_lite_pair(pt, gt, structure_only=False) for pt in pred_tables]
        for gt in gt_rich
    ]
    struct_mat = [
        [teds_lite_pair(pt, gt, structure_only=True) for pt in pred_tables]
        for gt in gt_rich
    ]
    full_scores = _max_one_to_one_match(full_mat)
    struct_scores = _max_one_to_one_match(struct_mat)
    return (
        round(sum(full_scores) / len(full_scores), 4),
        round(sum(struct_scores) / len(struct_scores), 4),
    )


# ---- Unit-test check evaluator (olmOCR-Bench style, page-scoped) ------------

def _split_md_pages(md_text: str) -> Optional[List[str]]:
    """Split markdown into pages only when explicit page delimiters exist."""
    if not md_text:
        return None
    if PAGE_BREAK_TOKEN in md_text:
        return [p.strip() for p in md_text.split(PAGE_BREAK_TOKEN)]
    if "\f" in md_text:
        return [p.strip() for p in md_text.split("\f")]
    if "\n\n---\n\n" in md_text:
        return [p.strip() for p in md_text.split("\n\n---\n\n")]
    return None


def _check_table_cell(md_text: str, header_or_row: str, cell: str) -> bool:
    """Require `header_or_row` and `cell` to appear in the SAME table row (or same line)."""
    h_norm = normalize_text(header_or_row).lower()
    c_norm = normalize_text(cell).lower()
    if not h_norm or not c_norm:
        return False
    # 1. Check parsed tables strictly row-by-row
    for tbl in parse_tables(md_text):
        for row in tbl:
            row_cells_low = [normalize_text(rc).lower() for rc in row]
            row_joined = " ".join(row_cells_low)
            h_ok = (h_norm in row_joined) or find_fuzzy_span(row_joined, h_norm, 0.85)[0]
            c_ok = any((c_norm in rc) or find_fuzzy_span(rc, c_norm, 0.85)[0] for rc in row_cells_low)
            if h_ok and c_ok:
                return True
    # 2. Fallback for engines emitting space-aligned flat rows: SAME single line only
    for ln in (md_text or "").splitlines():
        s = normalize_text(ln).lower()
        if not s:
            continue
        h_ok = (h_norm in s) or find_fuzzy_span(s, h_norm, 0.85)[0]
        c_ok = (c_norm in s) or find_fuzzy_span(s, c_norm, 0.85)[0]
        if h_ok and c_ok:
            return True
    return False


def evaluate_checks(
    md_text: str,
    checks: List[Dict[str, Any]],
    page_texts: Optional[List[str]] = None,
    failed_or_empty: bool = False,
    page_index_map: Optional[Dict[int, int]] = None,
) -> Dict[str, Any]:
    """Evaluate olmOCR-Bench-style checks strictly against each check's target page.

    - `page_texts`: 0-indexed list of per-page Markdown strings from the converted PDF.
    - `page_index_map`: optional mapping from 1-indexed original PDF page number -> 0-indexed
      page position in `page_texts` (used when `page_range` trimmed the PDF).
    - `failed_or_empty`: when True, every check fails deterministically (empty output cannot
      earn credit from `absent` checks).

    When the engine gave no page boundaries (no `page_texts`, no delimiter in `md_text`),
    checks are scored against the whole document and the result reports `scope: "document"`.
    """
    unit_checks = [c for c in checks if str(c.get("type", "present")).lower() != "table"]
    if not unit_checks:
        return {
            "total": 0,
            "passed": 0,
            "pass_rate": None,
            "by_type": {},
            "by_type_rates": {},
            "math_score": None,
            "details": [],
            "scope": None,
        }

    # Resolve per-page texts if not explicitly provided
    resolved_pages: Optional[List[str]] = page_texts
    if resolved_pages is None:
        resolved_pages = _split_md_pages(md_text)

    def _page_scope(chk: Dict[str, Any]) -> str:
        p_raw = chk.get("page")
        if p_raw is None:
            return md_text or ""
        pno = int(p_raw)
        if page_index_map is not None:
            pidx = page_index_map.get(pno, -1)
        else:
            pidx = pno - 1
        if resolved_pages is not None:
            if 0 <= pidx < len(resolved_pages):
                return resolved_pages[pidx]
            return ""
        return (md_text or "") if pidx >= 0 else ""

    by_type: Dict[str, Dict[str, int]] = {}
    math_sims: List[float] = []
    details: List[Dict[str, Any]] = []
    passed_total = 0

    for chk in unit_checks:
        ctype = str(chk.get("type", "present")).lower()
        cid = str(chk.get("id", ""))
        passed = False
        sim = 0.0

        if failed_or_empty:
            passed = False
            sim = 0.0
            if ctype == "math":
                math_sims.append(0.0)
        else:
            scope_md = _page_scope(chk)
            scope_norm = normalize_text(scope_md).lower()

            if ctype == "present":
                target = normalize_text(chk.get("text", "")).lower()
                passed, _, sim = find_fuzzy_span(scope_norm, target, threshold=0.85)
            elif ctype == "absent":
                target = normalize_text(chk.get("text", "")).lower()
                if not target:
                    passed = True
                elif not scope_norm:
                    # Page is completely missing/empty -> do not award absent credit on empty page
                    passed = False
                else:
                    passed = target not in scope_norm
                sim = 1.0 if passed else 0.0
            elif ctype == "order":
                b_norm = normalize_text(chk.get("before", "")).lower()
                a_norm = normalize_text(chk.get("after", "")).lower()
                ok_b, pos_b, sb = find_fuzzy_span(scope_norm, b_norm, threshold=0.85)
                ok_a, pos_a, sa = find_fuzzy_span(scope_norm, a_norm, threshold=0.85)
                passed = bool(ok_b and ok_a and pos_b < pos_a)
                sim = round((sb + sa) / 2.0, 4)
            elif ctype == "table_cell":
                passed = _check_table_cell(scope_md, chk.get("header_or_row", ""), chk.get("cell", ""))
                sim = 1.0 if passed else 0.0
            elif ctype == "math":
                passed, sim = compute_math_check_sim(scope_md, chk.get("latex", ""))
                math_sims.append(sim)

        bucket = by_type.setdefault(ctype, {"passed": 0, "total": 0})
        bucket["total"] += 1
        if passed:
            bucket["passed"] += 1
            passed_total += 1
        details.append({"id": cid, "type": ctype, "passed": passed, "sim": sim})

    total = len(unit_checks)
    by_type_rates = {
        t: round(b["passed"] / b["total"], 4) if b["total"] else None
        for t, b in by_type.items()
    }
    return {
        "total": total,
        "passed": passed_total,
        "pass_rate": round(passed_total / total, 4) if total else None,
        "by_type": by_type,
        "by_type_rates": by_type_rates,
        "math_score": round(sum(math_sims) / len(math_sims), 4) if math_sims else None,
        "details": details,
        "scope": "page" if resolved_pages is not None else "document",
    }


# ---- Scholarly reference extraction scoring (science / GROBID) --------------

_REF_HEADER_RE = re.compile(
    r"(?im)^[ \t]*(?:#{1,6}[ \t]*|\*\*|__)?(?:references|bibliography|works[ \t]+cited)(?:\*\*|__)?[ \t]*:?[ \t]*$"
)
_REF_STOP_HEADER_RE = re.compile(
    r"(?im)^[ \t]*(?:#{1,6}[ \t]+)(?:appendix|supplementary|acknowledg(?:e)?ments)\b"
)
_REF_YEAR_RE = re.compile(r"\b(19\d{2}|20[0-2]\d)\b")
_REF_NUM_START_RE = re.compile(r"^[ \t]*(?:\[\d+\]|\(\d+\)|\d+\.)[ \t]+(.+)")
_REF_AUTHOR_START_RE = re.compile(r"^[ \t]*([A-Z][A-Za-z'\-]{2,})(?:,|\s+(?:et\s+al\.|[A-Z]\.))")


def _extract_bibliography_entries(text: str) -> Optional[List[str]]:
    """Extract individual bibliography entries strictly inside a References/Bibliography section.

    Returns `None` if no reference section header is present.
    """
    if not text:
        return None
    matches = list(_REF_HEADER_RE.finditer(text))
    if not matches:
        return None
    # Use the last matching header (avoids Table of Contents entries earlier in the doc)
    tail = text[matches[-1].end():]
    stop_m = _REF_STOP_HEADER_RE.search(tail)
    if stop_m:
        tail = tail[:stop_m.start()]

    lines = tail.splitlines()
    # Strategy 1: numbered entries ([1], 1., (1)) merging continuation lines
    numbered: List[str] = []
    cur: List[str] = []
    for ln in lines:
        s = ln.strip()
        if not s:
            if cur:
                numbered.append(" ".join(cur))
                cur = []
            continue
        m = _REF_NUM_START_RE.match(ln)
        if m:
            if cur:
                numbered.append(" ".join(cur))
            cur = [m.group(1).strip()]
        elif cur:
            cur.append(s)
    if cur:
        numbered.append(" ".join(cur))
    numbered = [e for e in numbered if len(e) >= 12]
    if numbered:
        return numbered

    # Strategy 2: unnumbered author-year entries inside the confirmed References section
    unnumbered: List[str] = []
    cur = []
    for ln in lines:
        s = ln.strip()
        if not s:
            if cur:
                unnumbered.append(" ".join(cur))
                cur = []
            continue
        if _REF_AUTHOR_START_RE.match(s) and cur and _REF_YEAR_RE.search(" ".join(cur)):
            unnumbered.append(" ".join(cur))
            cur = [s]
        else:
            cur.append(s)
    if cur:
        unnumbered.append(" ".join(cur))
    return [e for e in unnumbered if len(e) >= 15 and _REF_YEAR_RE.search(e)]


def _extract_anchors_from_entries(entries: List[str]) -> List[Tuple[str, str]]:
    anchors: List[Tuple[str, str]] = []
    for ent in entries:
        yr_m = _REF_YEAR_RE.search(ent)
        word_m = re.search(r"\b([A-Za-z]{3,})\b", ent)
        if yr_m and word_m:
            anchors.append((word_m.group(1).lower(), yr_m.group(1)))
    return list(dict.fromkeys(anchors))


def compute_reference_score(pred_md: str, ref_text: str) -> Dict[str, Optional[float]]:
    """Score scholarly reference recall & same-entry anchor fidelity inside extracted bibliography.

    Returns `ref_score: None` when ground truth has no bibliography OR when the prediction
    contains no reference section at all.
    """
    gt_entries = _extract_bibliography_entries(ref_text)
    if not gt_entries:
        return {"gt_ref_count": 0, "pred_ref_count": 0, "count_recall": None, "anchor_fidelity": None, "ref_score": None}
    gt_anchors = _extract_anchors_from_entries(gt_entries)
    gt_count = len(gt_entries)
    if not gt_anchors:
        return {"gt_ref_count": 0, "pred_ref_count": 0, "count_recall": None, "anchor_fidelity": None, "ref_score": None}

    pred_entries = _extract_bibliography_entries(pred_md)
    if pred_entries is None:
        return {
            "gt_ref_count": gt_count,
            "pred_ref_count": 0,
            "count_recall": None,
            "anchor_fidelity": None,
            "ref_score": None,
        }

    pred_count = len(pred_entries)
    pred_norm_entries = [normalize_text(e).lower() for e in pred_entries]

    # Match each GT (surname, year) anchor inside the SAME predicted bibliography entry (1-to-1)
    used_pred: set[int] = set()
    hits = 0
    for surname, year in gt_anchors:
        pat_s = re.compile(r"\b" + re.escape(surname) + r"\b")
        pat_y = re.compile(r"\b" + re.escape(year) + r"\b")
        for idx, pent in enumerate(pred_norm_entries):
            if idx in used_pred:
                continue
            if pat_s.search(pent) and pat_y.search(pent):
                used_pred.add(idx)
                hits += 1
                break

    count_recall = min(1.0, pred_count / max(gt_count, 1))
    anchor_fid = hits / len(gt_anchors)
    ref_score = 0.30 * count_recall + 0.70 * anchor_fid
    return {
        "gt_ref_count": gt_count,
        "pred_ref_count": pred_count,
        "count_recall": round(count_recall, 4),
        "anchor_fidelity": round(anchor_fid, 4),
        "ref_score": round(ref_score, 4),
    }
