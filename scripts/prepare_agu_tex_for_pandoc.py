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
        raise RuntimeError(f"Expected '{{' at offset {i}")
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


def clean_tex_text(s):
    s = s.replace(r"\&", "&").replace(r"\%", "%").replace(r"\_", "_")
    s = s.replace(r"\textbackslash{}", "\\")
    s = s.replace("~", " ")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def latex_author_text(authors):
    authors = re.sub(r"\\affil\{([^{}]*)\}", r"^\1^", authors)
    return clean_tex_text(authors).strip(" ,")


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


def convert_refs(s, eq_numbers):
    def ref_value(m):
        label = m.group(1)
        if label in eq_numbers:
            return str(eq_numbers[label])
        if label.startswith("FIG"):
            return label.replace("FIG", "")
        if label.startswith("fig:"):
            return label[4:]
        if label.startswith("TAB"):
            return label.replace("TAB", "")
        return label

    s = re.sub(r"Fig\.~\\ref\{([^{}]+)\}", lambda m: "Fig. " + ref_value(m), s)
    s = re.sub(r"Table~\\ref\{([^{}]+)\}", lambda m: "Table " + ref_value(m), s)
    s = re.sub(r"\\ref\{([^{}]+)\}", ref_value, s)
    return s


def convert_inline(s, eq_numbers):
    s = convert_cites(s)
    s = convert_refs(s, eq_numbers)
    s = re.sub(r"\\url\{([^{}]+)\}", r"<\1>", s)
    s = s.replace(r"$\sim$", r"$\sim$")
    s = s.replace(r"H$_2$O", r"H~2~O")
    s = s.replace(r"$V_{\mathrm{S}}$", r"$V_{\mathrm{S}}$")
    s = s.replace(r"$V_{\mathrm{s}}$", r"$V_{\mathrm{s}}$")
    s = s.replace(r"$V_{\mathrm{P}}$", r"$V_{\mathrm{P}}$")
    s = s.replace(r"$V_{\mathrm{p}}$", r"$V_{\mathrm{p}}$")
    s = s.replace(r"\%", "%").replace(r"\&", "&").replace(r"\_", "_")
    s = s.replace(r"\textbackslash{}", "\\")
    s = s.replace("~", " ")
    return s


def convert_figure(m):
    block = m.group(1)
    idx = block.find(r"\caption")
    if idx < 0:
        return "\n\n"
    idx += len(r"\caption")
    while idx < len(block) and block[idx].isspace():
        idx += 1
    if idx < len(block) and block[idx] == "[":
        close = block.find("]", idx)
        if close >= 0:
            idx = close + 1
    caption, _ = read_group(block, idx)
    label = command_group(block, "label")
    caption = convert_inline(caption, {})
    prefix = f"**Figure {label}.** " if label else "**Figure.** "
    return "\n\n" + prefix + caption + "\n\n"


def unnumbered_section(match):
    title = match.group(1)
    return f"\n\n# {title} {{.unnumbered}}\n\n"


heading_counts = {"section": 0, "subsection": 0, "subsubsection": 0}


def numbered_section(match):
    level = match.group(1)
    title = match.group(2)
    if level == "section":
        heading_counts["section"] += 1
        heading_counts["subsection"] = 0
        heading_counts["subsubsection"] = 0
        return f"\n\n# {heading_counts['section']} {title}\n\n"
    if level == "subsection":
        heading_counts["subsection"] += 1
        heading_counts["subsubsection"] = 0
        return f"\n\n## {heading_counts['section']}.{heading_counts['subsection']} {title}\n\n"
    heading_counts["subsubsection"] += 1
    return (
        f"\n\n### {heading_counts['section']}.{heading_counts['subsection']}."
        f"{heading_counts['subsubsection']} {title}\n\n"
    )


def collect_equation_numbers(s):
    labels = {}
    counter = 0
    for m in re.finditer(r"\\begin\{equation\}(.*?)\\end\{equation\}", s, re.S):
        counter += 1
        label = command_group(m.group(1), "label")
        if label:
            labels[label] = counter
    return labels


def convert_equations(s, eq_numbers):
    counter = 0

    def repl(m):
        nonlocal counter
        counter += 1
        eq = re.sub(r"\\label\{[^{}]+\}", "", m.group(1)).strip()
        eq = re.sub(r"\s+", " ", eq)
        return f"\n\n$$ {eq} \\qquad ({counter}) $$\n\n"

    return re.sub(r"\\begin\{equation\}(.*?)\\end\{equation\}", repl, s, flags=re.S)


title = clean_tex_text(command_group(text, "title"))
authors = latex_author_text(command_group(text, "authors"))
affiliations = command_groups(text, "affiliation", 2)
corresponding = command_groups(text, "correspondingauthor", 2)

doc_match = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", text, re.S)
if not doc_match:
    raise RuntimeError("No document environment found")
body = doc_match.group(1)
eq_numbers = collect_equation_numbers(body)

for command in ["title", "authors", "journalname"]:
    body = remove_command_with_group(body, command)
for command in ["correspondingauthor", "affiliation"]:
    body = remove_command_with_groups(body, command, 2)

body = re.sub(r"\\linenumbers|\\draftfalse", "", body)
body = re.sub(r"\\bibliography\{[^{}]+\}", "", body)
body = re.sub(r"\\begin\{linenomath\*\}|\\end\{linenomath\*\}", "", body)
body = re.sub(r"\\begin\{figure\}(.*?)\\end\{figure\}", convert_figure, body, flags=re.S)
body = re.sub(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", r"\n\n# Abstract {.unnumbered}\n\n\1\n\n", body, flags=re.S)
body = re.sub(
    r"\\begin\{keypoints\}(.*?)\\end\{keypoints\}",
    lambda m: "\n\n# Key Points {.unnumbered}\n\n" + re.sub(r"\\item\s*", "- ", m.group(1).strip()) + "\n\n",
    body,
    flags=re.S,
)
body = body.replace(r"\acknowledgments", "\n\n# Acknowledgments {.unnumbered}\n\n")
body = re.sub(r"\\section\*\{([^{}]+)\}", unnumbered_section, body)
body = re.sub(
    r"\\(section|subsection|subsubsection)\{([^{}]+)\}(?:\\label\{[^{}]+\})?",
    numbered_section,
    body,
)
body = convert_equations(body, eq_numbers)
body = body.replace(r"\[", "\n\n$$").replace(r"\]", "$$\n\n")
body = re.sub(r"\\label\{[^{}]+\}", "", body)
body = convert_inline(body, eq_numbers)

front = f"**{title}**\n\n"
if authors:
    front += authors + "\n\n"
for number, affiliation in affiliations:
    front += f"{clean_tex_text(number)}. {clean_tex_text(affiliation)}\n\n"
for name, email in corresponding:
    front += f"Corresponding author: {clean_tex_text(name)} ({clean_tex_text(email)})\n\n"

dst.write_text(front + body.strip() + "\n\n# References {.unnumbered}\n\n", encoding="utf-8")
