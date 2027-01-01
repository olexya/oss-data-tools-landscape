"""Remplit les blocs automatiques des pages à partir des catalogues, puis contrôle l'ensemble.

Un bloc s'écrit : <!-- auto:NOM arguments --> ... <!-- /auto -->
Les modes (ou usages) de chaque outil viennent de classification.json, avec leur source.
Usage : build_pages.py            écrit les pages puis contrôle
        build_pages.py --check    contrôle seulement (échoue si une page n'est pas à jour)
"""
import json
import re
import sys
from pathlib import Path

CATALOGS = sorted(Path(".").glob("0[1-5].*.md"))
PAGES = [*sorted(Path(".").glob("0[6-9].*.md")), *sorted(Path("company").glob("*.md"))]
BLOCK = re.compile(r"(<!-- auto:(\w+)(?: ([^\n]*?))? -->\n).*?(<!-- /auto -->)", re.S)
DATE = re.compile(r"\d{2}/\d{2}/\d{4}$")
CONFIG = json.loads(Path("classification.json").read_text(encoding="utf-8"))
MODES = CONFIG["modes"]


def read_catalogs():
    tools = []
    for path in CATALOGS:
        text = path.read_text(encoding="utf-8")
        title = re.sub(r" Tools$", "", re.search(r"^# (.+)$", text, re.M).group(1).strip())
        descriptions = dict(re.findall(r"^\d+\. \*\*(.+?)\*\*: (.+)$", text, re.M))
        section = None
        for line in text.split("\n"):
            if line.startswith("### "):
                section = line[4:].strip()
            if not line.startswith("| ") or line.startswith("| Tool |"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            created, stars, forks, people, release, commit, criteria, license_, link = cells[-9:]
            tools.append({
                "file": path.name, "category": title, "section": section, "tool": cells[0],
                "created": created, "numbers": [stars, forks, people], "release": release,
                "commit": commit, "criteria": criteria, "license": license_, "link": link,
                "description": descriptions.get(cells[0], ""),
                "modes": CONFIG["tools"].get(cells[0], {}).get("modes", []),
            })
    return tools


def groups(tools, key):
    result = {}
    for tool in tools:
        result.setdefault(tool[key], []).append(tool)
    return result


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows])


def block_mode(tools, mode):
    """Outils d'un mode, par catégorie."""
    parts = []
    for category, items in groups([t for t in tools if mode in t["modes"]], "category").items():
        parts.append(f"#### {category} ({len(items)})\n\n" + table(
            ["Solution", "Subcategory", "Description"],
            [[f"**{t['tool']}**", t["section"], t["description"]] for t in items]))
    return "\n\n".join(parts)


def block_matrix(tools, category):
    """Matrice d'une catégorie : une ligne par outil, une colonne par mode."""
    parts = []
    for section, items in groups([t for t in tools if t["file"].startswith(category) and t["modes"]], "section").items():
        parts.append(f"### {section}\n\n" + table(
            ["Solution", *MODES.values()],
            [[f"**{t['tool']}**", *("●" if mode in t["modes"] else " " for mode in MODES)] for t in items]))
    return "\n\n".join(parts)


def block_counts(tools, _):
    """Nombre d'outils par catégorie et par mode."""
    rows = [[f"**{category}**", *(sum(mode in t["modes"] for t in items) for mode in MODES), len(items)]
            for category, items in groups(tools, "category").items()]
    rows.append(["**Total**", *(sum(row[i] for row in rows) for i in range(1, len(MODES) + 2))])
    return table(["Category", *MODES.values(), "Listed in the catalogue"], rows)


def block_years(tools, _):
    """Dépôts listés, cumulés par année de création sur GitHub."""
    years = [int(t["created"][-4:]) for t in tools]
    return table(["Year", "Listed repositories created by the end of the year"],
                 [[year, sum(y <= year for y in years)] for year in range(min(years), max(years) + 1)])


def block_licenses(tools, pattern):
    """Outils dont la licence correspond au motif."""
    found = groups([t for t in tools if re.search(pattern, t["license"])], "license")
    return "\n".join(f"- **{name}:** " + ", ".join(f"{t['tool']} ({t['file'][:2]})" for t in items) + "."
                     for name, items in sorted(found.items())) or "- None."


def block_stack(tools, names):
    """Tableau d'outils recommandés, décrits comme dans le catalogue."""
    rows = []
    for name in names.split("; "):
        tool = next((t for t in tools if t["tool"] == name), None)
        if tool is None:
            sys.exit(f"Outil recommandé absent des catalogues : {name}")
        if "Archived by" in tool["description"] or "No longer actively" in tool["description"]:
            print(f"::warning::Outil recommandé qui n'est plus maintenu : {name}")
        rows.append([tool["section"], f"[{name}]({tool['link']})", tool["description"], tool["license"]])
    return table(["Function", "Tool", "What it does", "License"], rows)


def check(tools):
    """Renvoie la liste des informations manquantes ou incohérentes."""
    errors = []
    for tool in tools:
        where = f"{tool['file']} / {tool['tool']}"
        if not tool["description"]:
            errors.append(f"{where} : description absente")
        if not all(number.isdigit() for number in tool["numbers"]):
            errors.append(f"{where} : compteur illisible {tool['numbers']}")
        if not DATE.match(tool["created"]) or not DATE.match(tool["commit"]):
            errors.append(f"{where} : date absente")
        if not DATE.match(tool["release"]) and tool["release"] != "No release":
            errors.append(f"{where} : version illisible « {tool['release']} »")
        if tool["criteria"] not in ("Yes", "No"):
            errors.append(f"{where} : critère illisible")
        if tool["license"] in ("", "N/A"):
            errors.append(f"{where} : licence absente")
        if tool["tool"] not in CONFIG["tools"]:
            errors.append(f"{where} : absent de classification.json")
    listed = {tool["tool"] for tool in tools}
    errors += [f"classification.json : {name} n'est dans aucun catalogue" for name in CONFIG["tools"] if name not in listed]
    for path in CATALOGS:
        described = re.findall(r"^\d+\. \*\*(.+?)\*\*:", path.read_text(encoding="utf-8"), re.M)
        here = [tool["tool"] for tool in tools if tool["file"] == path.name]
        errors += [f"{path} : {name} décrit mais absent des tableaux" for name in described if name not in here]
        errors += [f"{path} : {name} en double" for name in set(here) if here.count(name) > 1]
    return errors


def main():
    tools = read_catalogs()
    errors = check(tools)
    for path in PAGES:
        text = path.read_text(encoding="utf-8")
        new = BLOCK.sub(lambda m: f"{m.group(1)}\n{globals()['block_' + m.group(2)](tools, m.group(3))}\n\n{m.group(4)}", text)
        if new != text:
            if "--check" in sys.argv:
                errors.append(f"{path} : page pas à jour, lancer build_pages.py")
            else:
                path.write_text(new, encoding="utf-8")
    for error in errors:
        print(f"::error::{error}")
    print(f"{len(tools)} outils contrôlés, {len(errors)} problème(s)")
    sys.exit(bool(errors))


if __name__ == "__main__":
    main()
