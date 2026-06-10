from pathlib import Path
import re
import sys


src = Path(sys.argv[1])
dst = Path(sys.argv[2])
text = src.read_text(encoding="utf-8")


def read_group(s, i):
    while i < len(s) and s[i].isspace():
        i += 1
    if i >= len(s) or s[i] != "{":
        raise RuntimeError(f"Expected group at offset {i}")
    depth = 0
    start = i + 1
    i += 1
    while i < len(s):
        ch = s[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            if depth == 0:
                return s[start:i], i + 1
            depth -= 1
        i += 1
    raise RuntimeError("Unclosed LaTeX group")


def command_group(s, command):
    m = re.search(r"\\" + re.escape(command) + r"\s*\{", s)
    if not m:
        return ""
    return read_group(s, m.end() - 1)[0]


def command_groups(s, command, group_count):
    out = []
    pos = 0
    pattern = re.compile(r"\\" + re.escape(command) + r"\s*\{")
    while True:
        m = pattern.search(s, pos)
        if not m:
            break
        groups = []
        end = m.end() - 1
        for _ in range(group_count):
            value, end = read_group(s, end)
            groups.append(value)
        out.append(groups)
        pos = end
    return out


def remove_command_with_group(s, command):
    out = []
    pos = 0
    pattern = re.compile(r"\\" + re.escape(command) + r"\s*\{")
    while True:
        m = pattern.search(s, pos)
        if not m:
            out.append(s[pos:])
            break
        out.append(s[pos:m.start()])
        _, end = read_group(s, m.end() - 1)
        pos = end
    return "".join(out)


def remove_command_with_groups(s, command, group_count):
    out = []
    pos = 0
    pattern = re.compile(r"\\" + re.escape(command) + r"\s*\{")
    while True:
        m = pattern.search(s, pos)
        if not m:
            out.append(s[pos:])
            break
        out.append(s[pos:m.start()])
        end = m.end() - 1
        for _ in range(group_count):
            _, end = read_group(s, end)
        pos = end
    return "".join(out)


def clean_text(s):
    s = re.sub(r"\\affil\{([^{}]*)\}", r"^\1^", s)
    s = re.sub(r"\\texttt\{([^{}]*)\}", r"`\1`", s)
    s = re.sub(r"\\url\{([^{}]+)\}", r"<\1>", s)
    s = s.replace(r"\&", "&").replace(r"\%", "%").replace(r"\_", "_")
    s = s.replace(r"\textbackslash{}", "\\")
    s = s.replace("~", " ")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def clean_body_text(s):
    s = re.sub(r"(?m)^\s*%.*$", "", s)
    s = re.sub(r"\\texttt\{([^{}]*)\}", r"`\1`", s)
    s = re.sub(r"\\url\{([^{}]+)\}", r"<\1>", s)
    s = s.replace(r"\&", "&").replace(r"\%", "%").replace(r"\_", "_")
    s = s.replace(r"\textbackslash{}", "\\")
    s = s.replace("~", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def cite_list(keys, textual=False):
    parts = [k.strip() for k in keys.split(",") if k.strip()]
    if not parts:
        return ""
    if textual and len(parts) == 1:
        return "@" + parts[0]
    return "[" + "; ".join("@" + p for p in parts) + "]"


def convert_cites(s):
    s = re.sub(r"\\citeA\s*\{([^{}]+)\}", lambda m: cite_list(m.group(1), True), s)
    s = re.sub(r"\\cite\s*\{([^{}]+)\}", lambda m: cite_list(m.group(1), False), s)
    return s


def collect_equation_numbers(s):
    labels = {}
    counter = 0
    pattern = re.compile(r"\\begin\{(equation|eqnarray)\}(.*?)\\end\{\1\}", re.S)
    for m in pattern.finditer(s):
        env = m.group(1)
        block = m.group(2)
        rows = [block] if env == "equation" else re.split(r"\\\\", block)
        for row in rows:
            if not row.strip():
                continue
            counter += 1
            for label in re.findall(r"\\label\{([^{}]+)\}", row):
                labels[label] = f"S{counter}"
    return labels


def collect_float_numbers(s):
    labels = {}
    figure_counter = 0
    table_counter = 0
    for m in re.finditer(r"\\begin\{(figure|table)\}(.*?)\\end\{\1\}", s, re.S):
        env = m.group(1)
        block = m.group(2)
        label = command_group(block, "label")
        if env == "figure":
            figure_counter += 1
            if label:
                labels[label] = f"S{figure_counter}"
        else:
            table_counter += 1
            if label:
                labels[label] = f"S{table_counter}"
    return labels


def convert_refs(s, eq_numbers, float_numbers):
    def ref_value(m):
        label = m.group(1)
        if label in eq_numbers:
            return eq_numbers[label]
        if label in float_numbers:
            return float_numbers[label]
        if label.startswith("figs"):
            return "S" + label[4:]
        if label.startswith("tab:"):
            return label.split(":", 1)[1].replace("_", " ")
        return label

    s = re.sub(r"Supplementary Table~\\ref\{([^{}]+)\}", lambda m: "Table " + ref_value(m), s)
    s = re.sub(r"Table~\\ref\{([^{}]+)\}", lambda m: "Table " + ref_value(m), s)
    s = re.sub(r"Fig\.~\\ref\{([^{}]+)\}", lambda m: "Fig. " + ref_value(m), s)
    s = re.sub(r"\\ref\{([^{}]+)\}", ref_value, s)
    return s


def convert_inline(s, eq_numbers, float_numbers=None):
    if float_numbers is None:
        float_numbers = {}
    s = convert_cites(s)
    s = convert_refs(s, eq_numbers, float_numbers)
    s = re.sub(r"\\textbf\{([^{}]+)\}", r"**\1**", s)
    s = re.sub(r"\\textit\{([^{}]+)\}", r"*\1*", s)
    s = clean_body_text(s)
    return s


def convert_figure(m):
    block = m.group(1)
    caption = command_group(block, "caption")
    if not caption:
        return "\n\n"
    number = convert_figure.counter
    convert_figure.counter += 1
    return f"\n\n**Figure S{number}.** {convert_inline(caption, {})}\n\n"


convert_figure.counter = 1


def latex_table_to_markdown(tabular):
    tabular = re.sub(r"\\begin\{tabular\}\{[^{}]*\}", "", tabular)
    tabular = re.sub(r"\\end\{tabular\}", "", tabular)
    rows = []
    for row in re.split(r"\\\\", tabular):
        row = re.sub(r"\\hline|\\toprule|\\midrule|\\bottomrule", "", row).strip()
        if not row:
            continue
        cells = [clean_text(c) for c in row.split("&")]
        rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    header = rows[0]
    body = rows[1:] or [[""] * width]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * width) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(lines)


def convert_table(m):
    block = m.group(1)
    caption = command_group(block, "caption")
    number = convert_table.counter
    convert_table.counter += 1
    table_md = ""
    tab_match = re.search(r"\\begin\{tabular\}.*?\\end\{tabular\}", block, re.S)
    if tab_match:
        table_md = "\n\n" + latex_table_to_markdown(tab_match.group(0)) + "\n\n"
    return f"\n\n**Table S{number}.** {convert_inline(caption, {})}{table_md}\n\n"


convert_table.counter = 1


def convert_equations(s, eq_numbers):
    counter = 0

    def repl(m):
        nonlocal counter
        env = m.group(1)
        block = m.group(2)
        rows = [block] if env == "equation" else re.split(r"\\\\", block)
        out = []
        for row in rows:
            row = row.strip()
            if not row:
                continue
            counter += 1
            row = re.sub(r"\\label\{[^{}]+\}", "", row)
            row = row.replace("&", "")
            row = re.sub(r"\s+", " ", row).strip()
            out.append(f"$$ {row} \\qquad (S{counter}) $$")
        return "\n\n" + "\n\n".join(out) + "\n\n"

    return re.sub(r"\\begin\{(equation|eqnarray)\}(.*?)\\end\{\1\}", repl, s, flags=re.S)


title = clean_text(command_group(text, "title"))
authors = clean_text(command_group(text, "authors"))
affiliations = command_groups(text, "affiliation", 2)

doc_match = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", text, re.S)
if not doc_match:
    raise RuntimeError("No document environment found")
body = doc_match.group(1)
body = remove_command_with_group(body, "title")
body = remove_command_with_group(body, "authors")
body = remove_command_with_groups(body, "affiliation", 2)
body = body.replace(r"\begin{article}", "").replace(r"\end{article}", "")
body = re.sub(r"\\bibliography\{[^{}]+\}", "", body)

eq_numbers = collect_equation_numbers(body)
float_numbers = collect_float_numbers(body)

body = re.sub(r"\\begin\{figure\}(.*?)\\end\{figure\}", convert_figure, body, flags=re.S)
body = re.sub(r"\\begin\{table\}(.*?)\\end\{table\}", convert_table, body, flags=re.S)
body = convert_equations(body, eq_numbers)

body = re.sub(r"\\noindent\\textbf\{Text S(\d+)\.\s*([^{}]+)\}", r"\n\n# Text S\1. \2\n\n", body)
body = re.sub(r"\\noindent\\textbf\{Contents of this file\}", r"\n\n# Contents of this file\n\n", body)
body = re.sub(r"\\noindent\\textbf\{Additional Supporting Information \(Files uploaded separately\)\}", r"\n\n# Additional Supporting Information (Files uploaded separately)\n\n", body)
body = re.sub(r"\\noindent\\textbf\{Introduction\}", r"\n\n# Introduction\n\n", body)
body = re.sub(r"\\begin\{enumerate\}", "", body)
body = re.sub(r"\\end\{enumerate\}", "", body)
body = re.sub(r"\\item\s+", "- ", body)
body = re.sub(r"\\centering|\\noindent|\\clearpage|\\newpage", "", body)
body = re.sub(r"\\label\{[^{}]+\}", "", body)
body = body.replace(r"\[", "\n\n$$").replace(r"\]", "$$\n\n")
body = convert_inline(body, eq_numbers, float_numbers)

front = f"**{title}**\n\n"
if authors:
    front += authors + "\n\n"
for number, affiliation in affiliations:
    front += f"{clean_text(number)}. {clean_text(affiliation)}\n\n"

dst.write_text(front + body.strip() + "\n\n# References\n\n", encoding="utf-8")
