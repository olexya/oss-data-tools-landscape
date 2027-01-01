"""Rafraîchit les tableaux des catalogues 01 à 05 avec les données GitHub.

Toutes les lignes de tableau dont la colonne Link pointe vers GitHub sont traitées,
quelle que soit leur section. Aucune dépendance externe.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

CATALOGS = [
    "01.ingestion_and_transport.md",
    "02.storage.md",
    "03.query_and_processing.md",
    "04.analysis_and_output.md",
    "05.platform_management.md",
]

# Règle affichée sous les tableaux : >40 contributeurs, >500 étoiles, commit de moins d'un an, ni archivé ni abandonné.
MIN_CONTRIBUTORS = 40
MIN_STARS = 500
RECENT_ACTIVITY = timedelta(days=365)
# Informations vérifiées à la main : licences composées, projets déclarés abandonnés par leurs auteurs.
VERIFIED = json.loads(Path("classification.json").read_text(encoding="utf-8"))["tools"]
STATUS_NOTE = re.compile(r"(?: Archived by its authors\.| No longer actively maintained\.| In maintenance mode, according to its authors\.)?(?: Last updated: [\d/]+\.)?$")

API = "https://api.github.com"
BATCH_SIZE = 15
WORKERS = 4
ATTEMPTS = 4
# Au-delà de cette part de dépôts injoignables, c'est une panne : on n'écrit rien.
MAX_FAILURE_RATE = 0.10

REPO_LINK = re.compile(r"https?://github\.com/([\w.-]+)/([\w.-]+)")
REPO_FIELDS = """{
  nameWithOwner isArchived stargazerCount forkCount createdAt
  licenseInfo { spdxId }
  releases(first: 1, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { publishedAt } }
  refs(refPrefix: "refs/tags/", first: 1, orderBy: {field: TAG_COMMIT_DATE, direction: DESC}) {
    nodes { target { ... on Commit { committedDate } ... on Tag { target { ... on Commit { committedDate } } } } }
  }
  defaultBranchRef { target { ... on Commit { committedDate } } }
}"""


def request(url, token, payload=None):
    """Appelle l'API GitHub, avec quelques reprises. Renvoie (corps JSON, en-têtes)."""
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "tools-inventory",
    }
    for attempt in range(1, ATTEMPTS + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.load(response), response.headers
        except urllib.error.HTTPError as error:
            retryable = error.code in (403, 429) or error.code >= 500
            if not retryable or attempt == ATTEMPTS:
                raise
            delay = min(int(error.headers.get("Retry-After") or 5 * 2 ** attempt), 60)
        except (urllib.error.URLError, TimeoutError):
            if attempt == ATTEMPTS:
                raise
            delay = 2 ** attempt
        time.sleep(delay)


def fetch_repositories(repos, token):
    """Lit les dépôts par lots. Un dépôt introuvable vaut None."""
    def fetch(batch):
        query = " ".join(
            f"r{i}: repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) {REPO_FIELDS}"
            for i, (owner, name) in enumerate(batch)
        )
        body, _ = request(f"{API}/graphql", token, {"query": f"{{ {query} }}"})
        if not body.get("data"):
            raise RuntimeError(f"Réponse GitHub inattendue : {body.get('errors')}")
        return {repo: body["data"].get(f"r{i}") for i, repo in enumerate(batch)}

    batches = [repos[i:i + BATCH_SIZE] for i in range(0, len(repos), BATCH_SIZE)]
    result = {}
    for batch in batches:
        result.update(fetch(batch))
    return result


def count_contributors(full_name, token):
    """Nombre de contributeurs, lu dans le numéro de la dernière page. None si échec."""
    try:
        body, headers = request(f"{API}/repos/{full_name}/contributors?per_page=1", token)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None
    last = re.search(r'[?&]page=(\d+)[^>]*>; rel="last"', headers.get("Link") or "")
    return int(last.group(1)) if last else len(body)


def parse_date(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def show_date(value):
    return value.strftime("%d/%m/%Y") if value else "N/A"


def is_recent(last_commit):
    return last_commit is not None and datetime.now(timezone.utc) - last_commit <= RECENT_ACTIVITY


def status(tool):
    return VERIFIED.get(tool, {}).get("status")


def meets_criteria(tool, info, contributors, last_commit):
    ok = (info["stargazerCount"] > MIN_STARS and contributors > MIN_CONTRIBUTORS
          and is_recent(last_commit) and not info["isArchived"] and status(tool) != "unmaintained")
    return "Yes" if ok else "No"


def last_commit_date(info):
    return parse_date(((info["defaultBranchRef"] or {}).get("target") or {}).get("committedDate"))


def last_release_date(info):
    """Dernière version publiée ; à défaut, dernière étiquette de version."""
    releases = info["releases"]["nodes"]
    if releases and releases[0]["publishedAt"]:
        return parse_date(releases[0]["publishedAt"])
    tags = (info["refs"] or {}).get("nodes") or []
    target = tags[0]["target"] if tags else {}
    return parse_date(target.get("committedDate") or (target.get("target") or {}).get("committedDate"))


def update_note(tool, description, info):
    """Tient à jour la mention finale d'une description : archivé, non maintenu, ou inactif depuis un an."""
    last_commit = last_commit_date(info)
    note = ""
    if info["isArchived"]:
        note = " Archived by its authors."
    elif status(tool) == "unmaintained":
        note = " No longer actively maintained."
    elif status(tool) == "maintenance":
        note = " In maintenance mode, according to its authors."
    if last_commit and (info["isArchived"] or status(tool) == "unmaintained" or not is_recent(last_commit)):
        note += f" Last updated: {show_date(last_commit)}."
    return STATUS_NOTE.sub("", description, count=1) + note


def split_row(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def iter_rows(lines):
    """Parcourt les lignes de tableau liées à GitHub : (index, ligne en dict, dépôt)."""
    headers = None
    for index, line in enumerate(lines):
        if not line.startswith("|"):
            headers = None
            continue
        cells = split_row(line)
        if headers is None:
            headers = cells
            continue
        if "Link" not in headers or len(cells) != len(headers):
            continue
        row = dict(zip(headers, cells))
        match = REPO_LINK.match(row["Link"])
        if match:
            yield index, row, (match.group(1), match.group(2).removesuffix(".git"))


def update_row(row, info, contributors):
    last_commit = last_commit_date(info)
    release = last_release_date(info)
    row["Creation Date"] = show_date(parse_date(info["createdAt"]))
    row["Stars"] = str(info["stargazerCount"])
    row["Forks"] = str(info["forkCount"])
    row["Last Release"] = show_date(release) if release else "No release"
    row["Latest Commit"] = show_date(last_commit)
    row["Link"] = f"https://github.com/{info['nameWithOwner']}"
    license_id = (info["licenseInfo"] or {}).get("spdxId")
    verified = VERIFIED.get(row["Tool"], {})
    if "license" in verified:
        row["License"] = verified["license"]
        if license_id != verified["github_license"]:
            print(f"::warning::Licence à revérifier : {row['Tool']} ({verified['github_license']} -> {license_id})")
    elif license_id and license_id != "NOASSERTION":
        row["License"] = license_id
    # Comptage en échec : garder le nombre et le critère connus.
    if contributors:
        row["Contributors"] = str(contributors)
        for column in row:
            if column.startswith("Meets Criteria"):
                row[column] = meets_criteria(row["Tool"], info, contributors, last_commit)


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN absent des variables d'environnement")

    files = {path: Path(path).read_text(encoding="utf-8").split("\n") for path in CATALOGS}
    rows = [(path, *item) for path, lines in files.items() for item in iter_rows(lines)]
    repos = sorted({repo for *_, repo in rows})

    infos = fetch_repositories(repos, token)
    found = [repo for repo in repos if infos[repo]]
    with ThreadPoolExecutor(WORKERS) as pool:
        counts = dict(zip(found, pool.map(
            lambda repo: count_contributors(infos[repo]["nameWithOwner"], token), found)))

    missing = [repo for repo in repos if not infos[repo]]
    uncounted = [repo for repo in found if not counts[repo]]
    for owner, name in missing:
        print(f"::warning::Dépôt introuvable, ligne inchangée : {owner}/{name}")
    for owner, name in uncounted:
        print(f"::warning::Contributeurs illisibles, valeur conservée : {owner}/{name}")
    if len(missing) + len(uncounted) > MAX_FAILURE_RATE * len(repos):
        sys.exit(f"Trop d'échecs ({len(missing)} + {len(uncounted)} sur {len(repos)}) : rien n'est écrit")

    for path, index, row, repo in rows:
        info = infos[repo]
        if not info:
            continue
        if "/".join(repo).lower() != info["nameWithOwner"].lower():
            print(f"::notice::Dépôt déplacé : {'/'.join(repo)} -> {info['nameWithOwner']}")
        update_row(row, info, counts[repo])
        files[path][index] = "| " + " | ".join(row.values()) + " |"
        label = f"**{row['Tool']}**: "
        for number, line in enumerate(files[path]):
            if re.match(r"\d+\. ", line) and label in line:
                start, description = line.split(label, 1)
                files[path][number] = start + label + update_note(row["Tool"], description, info)

    for path, lines in files.items():
        Path(path).write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(rows)} lignes traitées, {len(repos)} dépôts, {len(missing)} introuvables")


if __name__ == "__main__":
    main()
