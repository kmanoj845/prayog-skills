"""What a run may read: the harness paths and each skill's read scope."""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

from prayog import manifest as pm

__all__ = [
    'HARNESS', 'HARNESS_PATHS', 'harness_problem', 'SKILL_READS', 'NEVER_READ', 'other_item_paper',
    'read_scope', 'in_read_scope', 'forbidden_read', 'DESIGN_READS', 'consumer_reads', 'code_access_problems', 'design_reads', 'code_excluded', 'read_back',
    'search_code', 'citation_problems', 'has_product_code', 'wildcard_problem', 'wildcard_matches',
]


HARNESS = "prayog-skills"


# everything the setup manages in a programme repo besides the skills: the profile copy and the constitution
HARNESS_PATHS = (HARNESS, ".harness", ".cursor/rules")


def harness_problem(repo: Path) -> str:
    """'' when the repo's harness (HARNESS_PATHS) is what the setup landed on its integration branch, untouched;
    else why not. The harness is laid down by the setup and never edited in a programme repo: a
    defect in it is a blocker to fix through the setup or upstream, not to patch here."""
    import subprocess
    repo = pm.live_repo(repo)   # --ref: the rules that run are the live checkout's, not the old commit's
    sub = repo / HARNESS
    if not (sub / ".git").exists():
        return ""

    def git(where: Path, *a: str) -> str:
        r = subprocess.run(["git", "-C", str(where), *a], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    fix = "report the defect upstream; the harness is never edited in a programme repo"
    changed = git(sub, "status", "--porcelain")
    if changed:
        return (f"harness-modified: {HARNESS}/ has local changes ({len(changed.splitlines())} paths) — restore it "
                f"(git -C {HARNESS} checkout -- . && git -C {HARNESS} clean -fd) and {fix}")
    integ = pm.integration_ref(repo)
    others = [p for p in HARNESS_PATHS[1:] if (repo / p).exists()]
    edited = git(repo, "status", "--porcelain", "--", *others) if others else ""
    moved = git(repo, "diff", "--name-only", integ, "HEAD", "--", *others) if others else ""
    if edited or moved:
        paths = sorted({ln.split(maxsplit=1)[-1] for ln in edited.splitlines()} | set(moved.splitlines()))
        return (f"harness-modified: {', '.join(paths)} differ from what the setup landed on {integ} — restore them "
                f"(git checkout {integ} -- {' '.join(others)}); change the harness only through the setup "
                f"apply-harness, and {fix}")
    pinned = (git(repo, "ls-tree", integ, HARNESS).split() or ["", "", ""])[2]
    here = (git(repo, "ls-tree", "HEAD", HARNESS).split() or ["", "", ""])[2]
    if pinned and here and here != pinned:
        return (f"harness-modified: this branch pins {HARNESS} at {here[:7]}, not the pin on {integ} "
                f"({pinned[:7]}) — only the setup moves the pin: merge {integ} if it carries a newer "
                f"pin, else restore it (git checkout {integ} -- {HARNESS} && git submodule update), and {fix}")
    head = git(sub, "rev-parse", "HEAD")
    if here and head and head != here:
        return (f"harness-modified: {HARNESS}/ is checked out at {head[:7]}, not this branch's pin {here[:7]} — "
                f"git submodule update {HARNESS}, and {fix}")
    return ""


SKILL_READS = ["prayog-skills/skills/{skill}/*", "prayog-skills/skills/*/{skill}/*", "prayog-skills/references/*",
               "prayog-skills/delivery-contract.yaml", "prayog-skills/delivery-contract.lock.json",
               "prayog-skills/workflow.yaml"]


# never read in a programme repo, whatever the scope: the harness beyond a skill's own package and the shared
# references (SKILL_READS), and the agent runtimes (skill links, chat and agent transcripts)
NEVER_READ = ["prayog-skills/*", ".claude/*", ".cursor/*", ".agents/*", ".harness/skills/*"]


# the runtimes' skill links (.claude/skills/<name> → prayog-skills/skills/…/<name>): the same file as the harness copy
SKILL_LINK = re.compile(r"^(?:\.claude|\.cursor|\.agents|\.harness)/skills/([^/]+)/(.+)$")


def canonical_read(r: str, skill: str | None, root: Path | None = None) -> str:
    """A read through a runtime's link to the skill's own package is the harness path it links to: the scope
    judges the file, not the path the runtime opened it by (walk 216, R76)."""
    m = SKILL_LINK.match(os.path.normpath(r.removeprefix(f"{root.resolve()}/") if root else r)) \
        if skill and r else None
    return f"prayog-skills/skills/{skill}/{m.group(2)}" if m and m.group(1) == skill else r


def _template_rx(tpl: str) -> str:
    """A contract artifact path as a regex; `{id}` is the group `id`."""
    rx, named = "", False
    for i, p in enumerate(pm.PLACEHOLDER.split(tpl)):  # literal, placeholder, literal, …
        if i % 2 == 0:
            rx += re.escape(p)
        elif p == "id":
            rx += "(?P=id)" if named else "(?P<id>[^/]+)"
            named = True
        else:
            rx += "[^/]+"
    return rx


def other_item_paper(rel: str, own: str) -> bool:
    """`rel` is an item-scoped paper (a contract artifact path with {id}) of another item than `own`, in any
    letter case. A path one template reads as this item's (docs/solution/{own}-rival.md) is never another's,
    though a shorter template reads it as item `{own}-rival`'s."""
    ids = set()
    for spec in pm.contract()["artifacts"].values():
        tpl = str(spec.get("path") or "")
        if "{id}" not in tpl:
            continue
        m = re.match(_template_rx(tpl) + ("" if tpl.endswith("/") else "(/|$)"), rel, re.I)
        if m:
            ids.add(m.group("id").casefold())
    return bool(ids) and own.casefold() not in ids


# the forbidden kinds: a read outside the scope that is one of these fails the check; any other warns
REVIEW_PAPERS = ("readiness-report", "evaluation", "solution-evaluation")  # and every `*-review` artifact
RUNTIMES = {".claude", ".cursor", ".codex", ".agents", ".harness", ".gemini", ".continue", ".aider", ".specstory",
            ".windsurf", ".opencode", ".cline", ".roo"}
CHAT_DIRS = {"agent-transcripts", "transcripts", "chats", "chat", "sessions", "history", "conversations", "subagents",
             "chatsessions"}
PLAN_DIRS = {"plans", "todos", "tasks", "file-history"}  # under a runtime: its plan notes and saved copies
MEMORY_DIRS = {"memory", "memories", "agent-memory", "agent-memory-local", "memory-bank"}
# folders under `.claude` that hold definitions only: no memory, transcript or plan note is kept there
DEFINITION_DIRS = {"skills", "agents", "commands", "rules", "hooks", "output-styles"}


def _spelled(read: str) -> str:
    """One spelling of a declared path for judging its kind: decoded, `/`-separated (a forge's `owner/name:path`
    too), with `.`, `..` and doubled separators resolved."""
    s = unquote(read).strip().replace("\\", "/")
    s = s.removeprefix("file://").replace(":", "/").strip()
    return os.path.normpath(s) if s else ""


def _private(flat: str) -> bool:
    """A chat transcript (a sub-agent's too), another agent chat store, or an agent's memory or plan note. A
    runtime's saved copy of a command's output (`tool-results/`) is neither."""
    segs = [x.casefold() for x in flat.split("/") if x]
    if not segs:
        return False
    name = segs[-1]
    if "agent-transcripts" in segs or "memory-bank" in segs or name == "memory.md" \
            or name.startswith((".aider.chat", "chat-history")):
        return True
    outside = flat.startswith(("/", "~", "../"))
    if name.endswith(".jsonl") and ("transcripts" in segs or "subagents" in segs or flat.startswith(("/", "~"))):
        return True
    # a sub-agent's transcript beside a session's temporary files; an editor extension's chat store
    if outside and ((name.endswith(".output") and "tasks" in segs) or "chatsessions" in segs
                    or name in ("api_conversation_history.json", "ui_messages.json")):
        return True
    for i, seg in enumerate(segs):
        if seg not in RUNTIMES:
            continue
        rest = segs[i + 1:]
        if "tool-results" in rest:
            return False
        if seg == ".specstory" or (not rest and seg in (".claude", ".cursor", ".codex")) \
                or set(rest) & (CHAT_DIRS | MEMORY_DIRS) or name.endswith(".jsonl") or rest[:1] == ["projects"] \
                or (rest and os.path.splitext(name)[0] in MEMORY_DIRS) \
                or ("skills" not in rest and set(rest) & PLAN_DIRS) or (rest and set(rest[0]) & {"*", "?"}):
            return True
    return False


def _names_other(flat: str, own: str) -> bool:
    """Whether a path writes another item's id anywhere."""
    kinds = {f.split("-")[0] for f in pm.contract()["item_id"]["formats"].values() if not f.startswith("{")}
    named = re.findall(rf"(?<![A-Za-z0-9])(?:{'|'.join(sorted(kinds))})-[A-Za-z0-9]+-\d+(?:-\d{{3}})?(?!\d)", flat)
    return any(n.casefold() != own.casefold() for n in named)


def forbidden_read(read: str, own: str) -> bool:
    """Whether a read outside the scope is of a forbidden kind, however it is spelled: another item's papers,
    another task's record, a review file, a saved copy of an earlier run's output (`_compare/`), a chat
    transcript or an agent memory note."""
    flat = _spelled(read)
    if _private(flat):
        return True
    if "_compare" in flat.casefold().split("/"):  # a saved copy of an earlier run's output
        return True
    if _in_dependencies(_from_root(flat)):  # its `docs` and `contracts` hold no item's paper
        return _sweeps(read, own, None)
    typed = bool(WILD.search(flat) or BRACKETS.search(flat)) and _typed(flat.rsplit("/", 1)[-1])
    arts = pm.contract()["artifacts"]
    own_cf, others, mine = own.casefold(), False, False
    for name, spec in arts.items():
        tpl = str(spec.get("path") or "")
        if "{id}" not in tpl:
            continue
        folder = tpl[:tpl.rindex("/")] if "{task}" in tpl or "reviews/" in tpl else ""
        for t, rx in ((tpl, _template_rx(tpl)), (folder, _template_rx(folder) if folder else "")):
            m = re.search("(?:^|/)" + rx + "(?=/|$)", flat, re.I) if t else None
            if not m or (typed and WILD.search(m.group(0))):
                continue
            # every task record and review is out: the run's own one, where allowed, is in its scope
            if name == "task-record" or name.endswith("-review") or name in REVIEW_PAPERS:
                return True
            iid = m.groupdict().get("id", "").casefold()
            if iid == own_cf or ("{id}-{" in t and iid.startswith(own_cf + "-")):
                mine = True
            elif iid:
                others = True
    if others and not mine:
        return True
    segs = flat.casefold().split("/")
    if "docs" in segs and (segs[-1] == "review.md" or segs[-1].endswith("-review.md") or "reviews" in segs):
        return True
    # a path that names another item, wherever it sits (a saved copy of its papers)
    if _names_other(flat, own):
        return True
    return _sweeps(read, own, None)


# the trees that hold items' papers; paper files end in these
PAPER_TREES = {"docs", "contracts"}
PAPER_EXTS = {".md", ".yaml", ".yml"}
# a glob of one of these may take in a transcript or a saved agent run, wherever it starts
TRANSCRIPT_EXTS = {".jsonl", ".output"}
# folders whose `docs` or `contracts` hold no paper: installed dependencies anywhere, build output inside a repo
DEPENDENCIES = {"node_modules", "site-packages", ".venv", "venv", "__pycache__"}
BUILD_OUTPUT = {"dist", "build", "out", "target", "coverage", ".next", ".nuxt", ".svelte-kit", ".turbo", ".gradle",
                ".tox"}
WILD = re.compile(r"[*?]")
BRACKETS = re.compile(r"\[[^/]*\]|\{[^/]*(?:,|\.\.)[^/]*\}")   # wildcards, unless a file is named so
URL = re.compile(r"(?!file:)[A-Za-z][A-Za-z0-9+.-]+://")
FORGE = re.compile(r"[^/:$~]*(?:/[^/:]*)?:(.*)")                 # a forge's `owner/name:path`
VARIABLE = re.compile(r"\$(?:\{(\w+)\}|([A-Z_][A-Z0-9_]*|\())")   # ${x}, $HOME, $(…); never a `$id` file name


def _typed(name: str) -> bool:
    """Whether a glob's last part names only file types no paper or transcript has (`*.py`, `*.{ts,tsx}`)."""
    ext = os.path.splitext(name)[1]
    alternatives = ext[2:-1].split(",") if re.fullmatch(r"\.\{[^{}]*,[^{}]*\}", ext) else [ext[1:]]
    return all(re.fullmatch(r"[A-Za-z0-9_+-]+", x) and f".{x.casefold()}" not in PAPER_EXTS | TRANSCRIPT_EXTS
               for x in alternatives)


def _in_dependencies(segs: list[str]) -> bool:
    """Whether a path goes into dependencies or build output before it reaches any paper tree. `segs` start at a
    repo's root, or are those of a path outside it, where only the dependency folders' names count."""
    outside = bool(segs) and segs[0] in ("", "~", "..")
    names = DEPENDENCIES if outside else DEPENDENCIES | BUILD_OUTPUT
    for seg in (x.casefold() for x in segs):
        if seg in PAPER_TREES:
            return False
        if seg in names:
            return True
    return False


def _from_root(flat: str) -> list[str]:
    """The segments of a resolved path from its repo's root: a clone beside this one starts after its name."""
    segs = flat.split("/")
    return segs[2:] if segs[0] == ".." and len(segs) > 2 and segs[1] != ".." else segs


def _could_hold(prefix: list[str], own: str) -> bool:
    """Whether the folder `prefix` (from a paper tree down) can hold a task record, a review or another item's
    paper: judged against every contract path with {id}, never against sample names."""
    for name, spec in pm.contract()["artifacts"].items():
        tpl = str(spec.get("path") or "").split("/")
        if "{id}" not in "/".join(tpl) or len(tpl) <= len(prefix):
            continue
        if not all(re.fullmatch(_template_rx(t), p, re.I) for t, p in zip(tpl, prefix)):
            continue
        at = next(i for i, t in enumerate(tpl) if "{id}" in t)
        if at >= len(prefix) or name == "task-record" or name.endswith("-review") or name in REVIEW_PAPERS:
            return True
        seg, me = prefix[at].casefold(), own.casefold()
        if not (seg == me or ("{id}-{" in tpl[at] and seg.startswith(me + "-"))):
            return True
    return False


def _reaches(segs: list[str], own: str) -> bool:
    """Whether a folder or wildcard path inside a repo reaches into or above a paper tree far enough to take in a
    record, a review or another item's paper. In doubt, it does."""
    if not segs or segs == ["."]:
        return True
    if _in_dependencies(segs):
        return False
    wild = next((i for i, x in enumerate(segs) if WILD.search(x) or BRACKETS.search(x)), len(segs))
    if wild == 0:   # from the root: only a root file name of a kind no paper has
        ext = os.path.splitext(segs[0])[1].casefold()
        return not (len(segs) == 1 and "**" not in segs[0] and ext and ext not in PAPER_EXTS
                    and not (WILD.search(ext) or BRACKETS.search(ext)))
    tree = next((i for i, x in enumerate(segs) if x.casefold() in PAPER_TREES), None)
    if tree is None:
        return False
    return tree >= wild or _could_hold(segs[tree:wild], own)


def _sweeps(read: str, own: str, root: Path | None) -> bool:
    """Whether a read takes in more than the files it names, where that must not happen: a folder or wildcard that
    reaches into or above a paper tree, above the repo or outside it, or into a repo's `.claude` where memory,
    transcripts or plan notes can lie. A path to one file is judged here
    only for those, under `.claude`."""
    raw = unquote(read).strip().replace("\\", "/")
    url = URL.match(raw)
    if url:
        segs = [x for x in re.split(r"[?#]", raw[url.end():])[0].split("/") if x]
        tree = next((i for i, x in enumerate(segs) if x.casefold() in PAPER_TREES), None)
        return tree is not None and (not os.path.splitext(segs[-1])[1] or bool(WILD.search("/".join(segs)))) \
            and _reaches(segs[tree:], own)
    raw = raw.removeprefix("file://")
    while forge := FORGE.fullmatch(raw):   # `git@host:owner/name:path` too
        raw = forge.group(1) or "."
    var = VARIABLE.match(raw)
    if var:
        if (var.group(1) or var.group(2)) != "HOME":
            return True
        raw = "~" + raw[var.end():]
    if not raw:
        return False
    parts = raw.split("/")
    first = next((i for i, x in enumerate(parts) if WILD.search(x)), len(parts))
    if ".." in parts[first:]:   # `..` after a wildcard: where it ends up cannot be told
        return True
    flat = os.path.normpath(raw)
    if root:   # an absolute path into this repo or a clone beside it is judged as that
        top, full = root.resolve(), os.path.expanduser(flat)
        if os.path.isabs(full):
            if Path(full) == top or Path(full) in top.parents:
                return True
            if full.startswith(f"{top}/"):
                flat = full[len(f"{top}/"):]
            elif full.startswith(f"{top.parent}/") \
                    and (top.parent / full[len(f"{top.parent}/"):].split("/")[0] / ".git").exists():
                flat = "../" + full[len(f"{top.parent}/"):]
    parts = flat.split("/")
    outside = flat.startswith(("/", "~")) or parts[:2] == ["..", ".."]
    beside = not outside and parts[0] == ".."
    low = [x.casefold() for x in parts]
    claude = not outside and ".claude" in low
    if claude and _private(flat):   # refused even where a repo-wide scope takes a nested `.claude` in
        return True
    disk = Path(os.path.expanduser(flat)) if outside else root / flat if root else None
    try:
        is_file, is_dir = bool(disk) and disk.is_file(), bool(disk) and disk.is_dir()
    except OSError:
        is_file, is_dir = False, False
    wild = bool(WILD.search(flat)) or (bool(BRACKETS.search(flat)) and not is_file)
    folder = raw.endswith("/") or flat in (".", "..", "/") or is_dir \
        or (not is_file and not os.path.splitext(parts[-1])[1]) \
        or flat == "/home" or bool(re.fullmatch(r"(?:/home|/Users)/[^/]+|~[^/]*", flat))
    if not (wild or folder):
        return False
    if claude:
        rest = low[low.index(".claude") + 1:]
        return not (rest and (rest[0] in DEFINITION_DIRS or "tool-results" in rest))
    if outside:   # only a runtime's saved copies of command output may be swept out there
        segs = [x.casefold() for x in parts]
        return not ("tool-results" in segs and set(segs[:segs.index("tool-results")]) & RUNTIMES)
    if wild and not raw.endswith("/") and _typed(parts[-1]) and not _names_other(flat, own):
        return False
    if beside:
        if _in_dependencies(_from_root(flat)):
            return False
        if len(parts) < 3 or WILD.search(parts[1]):
            return True
        parts = parts[2:]
    return _reaches(parts, own)


def _repo_root(at: Path) -> Path | None:
    return next((p for p in Path(at).resolve().parents if (p / ".git").exists()), None)


def _link_target(root: Path, read: str) -> str | None:
    """Where a read through a symlink lands, relative to the repo; None when it goes through no link."""
    try:
        full = os.path.join(root, os.path.expanduser(read))
        real = os.path.realpath(full)
        plain = os.path.normpath(os.path.join(os.path.realpath(root), os.path.relpath(full, root)))
        return None if real == plain else os.path.relpath(real, os.path.realpath(root))
    except (OSError, ValueError):
        return None


def _matcher(patterns: list[str], own: str, skill: str | None, repo_wide: bool, siblings: bool,
             meta: str | None, design: str | None):
    """Whether a path is in the read scope, by name or by where it is (read_scope's arguments)."""
    places = {"{meta}": meta, "{design}": design}
    pats = [p.replace("{own}", own).replace("{meta}", meta or "").replace("{design}", design or "")
            for p in patterns if all(v or k not in p for k, v in places.items())]
    if skill:
        pats += [p.replace("{skill}", skill) for p in SKILL_READS]

    def in_repo(r: str) -> bool:
        return (not r.startswith(("/", "../", "~")) and ":" not in r and ".." not in Path(r).parts
                and not any(fnmatch.fnmatch(r, p) for p in NEVER_READ) and not other_item_paper(r, own))

    def beside(r: str) -> bool:
        parts = r.split("/", 2)
        return len(parts) == 3 and parts[0] == ".." and parts[1] not in ("", ".", "..", *RUNTIMES) and in_repo(parts[2])

    def matches(r: str) -> bool:
        return (any(fnmatch.fnmatch(r, p) for p in pats) or (repo_wide and in_repo(r)) or (siblings and beside(r)))

    matches.named = frozenset(pats)   # a folder or glob the scope names itself is what it says
    return matches


def _inside(read: str, root: Path | None) -> str:
    """An absolute path into the reader's repo, or into a clone beside it, as the relative path it is, so both
    spellings are judged alike. Anything else as it is."""
    s = read.strip().removeprefix("file://")
    if not root or not s.startswith(("/", "~")):
        return read
    parts = s.split("/")
    first = next((i for i, x in enumerate(parts) if WILD.search(x)), len(parts))
    if ".." in parts[first:]:
        return read
    top, full = str(root.resolve()), os.path.normpath(os.path.expanduser(s))
    end = "/" if s.endswith("/") else ""
    if full.startswith(f"{top}/"):
        return full[len(f"{top}/"):] + end
    beside = os.path.dirname(top).rstrip("/") + "/"
    if full.startswith(beside) and full != top and (Path(beside) / full[len(beside):].split("/")[0] / ".git").exists():
        return f"../{full[len(beside):]}{end}"
    return read


def _judge(r: str, matches, own: str, root: Path | None) -> str:
    """'' for a read in scope, 'forbidden' or 'outside'. A path is in scope only if it still is once resolved."""
    r = _inside(r, root)
    plain = os.path.normpath(r) if r else r
    named = r in matches.named or plain in matches.named   # exactly a pattern the scope writes
    target = _link_target(root, plain) if root and r else None
    if target and target not in matches.named and (
            _sweeps(target, own, root) or forbidden_read(target, own) and not matches(target)):
        return "forbidden"
    if not named and _sweeps(r, own, root):
        return "forbidden"
    flat = _spelled(r)
    disguised = not named and flat != r and not matches(flat) and forbidden_read(r, own)
    if matches(r) and matches(plain) and not disguised:
        return ""
    return "forbidden" if forbidden_read(r, own) else "outside"


def in_read_scope(read: str, patterns: list[str], own: str, skill: str | None = None, repo_wide: bool = False,
                  siblings: bool = False, meta: str | None = None, design: str | None = None) -> bool:
    """Whether one path is in the read scope (read_scope's arguments); says and warns nothing."""
    matches = _matcher(patterns, own, skill, repo_wide, siblings, meta, design)
    return not _judge(canonical_read(read, skill), matches, own, None)


READ_LOG = ".claude/read-log.jsonl"   # written by the runtime's hook, one JSON line a file tool call


def logged_reads(paper: Path) -> list[str]:
    """The files the runtime saw the paper's author open: the agent that last wrote the paper, and every file that
    agent read. The log sits in a folder above the repo; with none, or with a paper no sub-agent wrote by the file
    tools, this is empty and only the declared reads are judged. A file opened by a shell command is not in it."""
    paper = Path(paper).resolve()
    log = next((d / READ_LOG for d in paper.parents if (d / READ_LOG).is_file()), None)
    if not log:
        return []
    rows = []
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("agent") and row.get("path"):
            rows.append(row)
    wrote = [r["agent"] for r in rows if r.get("tool") in ("Write", "Edit") and Path(r["path"]).resolve() == paper]
    if not wrote:
        return []
    return list(dict.fromkeys(str(r["path"]) for r in rows
                              if r["agent"] == wrote[-1] and r.get("tool") in ("Read", "Grep")
                              and Path(r["path"]).resolve() != paper))


def read_scope(reads, patterns: list[str], own: str, skill: str | None = None, repo_wide: bool = False,
               siblings: bool = False, meta: str | None = None, design: str | None = None,
               at: Path | None = None) -> list[str]:
    """The refusals of the declared reads. `patterns` are the reads allowed by name (outside the repo: the PRD,
    the design papers, a provider's contract). With `repo_wide`, anything in this repo is readable too — its
    code at any depth, tests, docs, configs — except another item's papers and NEVER_READ. With `skill`, the
    skill's own package, the shared references and the contract are in scope: a skill tells the agent to read
    them and to declare every read. With `siblings` (the design lanes, which read the programme's code), a clone
    beside the repo (`../<repo>/…`) is read under the same rule as this repo. `{meta}` is the meta repo's folder
    beside this one (pm.meta_name: the sibling holding programme.json, whatever its name) and `{design}` the
    solution-design repo's (pm.design_name: the repo programme.json gives that role); without one, the reads
    naming it are out.

    A read outside the scope is refused (borrowed-answer) when it is of a forbidden kind (forbidden_read);
    any other raises a read-outside-scope warning, which the paper's reviewer answers. `at` is the paper: the
    warning names it, and a symlink in its repo is followed."""
    matches = _matcher(patterns, own, skill, repo_wide, siblings, meta, design)
    root = _repo_root(at) if at else None
    paper = skill or "the paper"
    if at:
        full = Path(at).resolve()
        paper = full.relative_to(root).as_posix() if root else full.name
    errs = []
    listed = list(reads) if isinstance(reads, list) else []
    for r in listed + (logged_reads(at) if at else []):
        r = canonical_read(r, skill, root) if isinstance(r, str) else r
        verdict = _judge(r, matches, own, root) if isinstance(r, str) else "forbidden"
        if verdict == "forbidden":
            errs.append(f"borrowed-answer: read {r!r} is outside the read scope")
        elif verdict:
            pm._WARNINGS.append(f"read-outside-scope: {paper} read {r!r}, outside the read scope — the reviewer "
                                f"answers in one line whether it influenced the work (yes is a blocking finding)")
    return errs


# what the spec lane grounds on beside the PRD — the signed solution and impact map in the solution-design repo,
# and the signed contracts (this repo's own and those it consumes, from a provider clone beside it)
DESIGN_READS = ["../{design}/docs/solution/{own}.md", "../{design}/docs/impact/{own}.md", "contracts/*",
                "../*/contracts/*"]


def consumer_reads(repo: Path, own: str) -> list[str]:
    """Read-scope patterns a consumer repo adds for the contracts it consumes (write-spec and review-spec
    § Read scope): the provider repo's spec, where the provider decided the CTR's interface, from a clone
    beside this repo or through the forge (`owner/name:path`). Empty unless the grounding names a consumer
    contract. The meta PRD's CTR row is in every spec-lane scope already."""
    gm = pm.manifest((repo / "docs" / "grounding" / own / "report.md").read_text(encoding="utf-8"))[0] \
        if (repo / "docs" / "grounding" / own / "report.md").is_file() else None
    if not any(isinstance(c, dict) and c.get("role") == "consumer" for c in (gm or {}).get("contracts") or []):
        return []
    return [f"../*/docs/spec/{own}/spec.md", f"*/*:docs/spec/{own}/spec.md"]


# files a design step's skill tells it to read that live in another skill's package
SUPPORT_READS = {"write-solution-red": ["prayog-skills/skills/community/strategy-red-team/*",
                                        "prayog-skills/skills/write-solution/references/solution-schema.md"]}


def design_reads(m: dict, own: str, skill: str, at: Path | None = None) -> list[str]:
    """A design paper declares what it read (`read`, #246 D16): anything in its repo or a clone beside it is in
    scope except another item's papers, the harness and the agent runtimes (read_scope)."""
    if not isinstance(m.get("read"), list):
        return ["bad-manifest: read lists every file read (the repo's own paths, a clone beside it as ../<repo>/…)"]
    return read_scope(m["read"], SUPPORT_READS.get(skill, []), own, skill, repo_wide=True, siblings=True, at=at)


def code_access_problems(m: dict) -> list[str]:
    """A design paper names the sources that read the code (references/code-access.md § Record the source)."""
    allowed = (pm.contract().get("code_access") or {}).get("sources") or []
    if [s for s in m.get("code_access") or [] if s in allowed]:
        return []
    return [f"no-code-access: name the code-access source used (code_access: [{' | '.join(allowed)}]); a paper "
            f"from the catalogue alone is a guess"]


def _git(repo: Path, *a: str) -> tuple[int, str]:
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
    return r.returncode, r.stdout


# folders that hold papers and setup, never product code
NOT_PRODUCT = ("docs/", "constitution/", ".github/", ".prayog/")


def has_product_code(repo: Path) -> bool:
    """Whether the repo's integration branch holds any file that could carry a use site. Papers, setup folders,
    harness paths and root dotfiles or markdown do not count. Unreadable counts as having code."""
    rc, out = _git(repo, "ls-tree", "-r", "--name-only", pm.integration_ref(repo))
    if rc:
        return True
    return any(not (code_excluded(p) or (p + "/").startswith(NOT_PRODUCT)   # a submodule is listed by its bare name
                    or ("/" not in p and (p.startswith(".") or p.endswith(".md"))))
               for p in out.splitlines())


def wildcard_problem(path: str, action: str) -> str:
    """Why this declared task file may not use `*` ('' when it may): only in the file name of a `create` entry — a
    name with something of its own, not a dot file's — in a folder below the root, spelled plainly, that holds
    neither papers nor setup. Every other character is read as itself."""
    folder, _, name = path.rpartition("/")
    segs = folder.casefold().split("/") if folder else []
    if action != "create":
        return "only a create entry takes *"
    if "*" in folder or "**" in name:
        return "* stands in the file name only, never for a folder"
    if not folder:
        return "the repository root takes no *"
    if not name.strip("*.") or name.startswith("."):
        return "the name says more than * and does not start with a dot"
    if (os.path.normpath(folder) != folder or folder.startswith(("/", "~")) or ".." in segs):
        return "the folder is spelled plainly, inside this repo"
    if any(s.startswith(".") or s == HARNESS for s in segs) or segs[0] + "/" in (*NOT_PRODUCT, "contracts/"):
        return "a folder of papers or setup takes no *"
    return ""


def wildcard_matches(pattern: str, path: str) -> bool:
    """`path` is a file in the pattern's own folder whose name the pattern's name matches (`*`: any run of
    characters, never a leading dot)."""
    folder, _, name = pattern.rpartition("/")
    got_folder, _, got = path.rpartition("/")
    if got_folder != folder or "*" in got or (got.startswith(".") and not name.startswith(".")):
        return False
    return re.fullmatch(".*".join(re.escape(x) for x in name.split("*")), got) is not None


def code_excluded(path: str) -> bool:
    """A harness path (contract code_access.exclude): never evidence, never searched."""
    return any(path == x.rstrip("/") or path.startswith(x.rstrip("/") + "/")
               for x in (pm.contract().get("code_access") or {}).get("exclude") or [])


def read_back(root: Path, ev: dict) -> str | None:
    """None when a code citation {at: "<repo>@<commit>", path, line, quote} reads back with git from the clone
    beside the paper (`root` holds the clones) on the repo's integration branch; "harness" for a harness path;
    otherwise why not (references/code-access.md § The evidence, not the tool)."""
    try:
        name, sha = str(ev["at"]).split("@", 1)
        path, line, quote = str(ev["path"]), int(ev["line"]), str(ev["quote"])
    except (KeyError, ValueError, TypeError):
        return f"evidence needs at '<repo>@<commit>', path, line and quote: {ev}"
    repo = root / name.split("/")[-1]
    if not (repo / ".git").exists():
        return f"{name} is not cloned beside the paper's repo"
    if code_excluded(path):
        return "harness"
    if _git(repo, "cat-file", "-e", f"{sha}^{{commit}}")[0]:
        return f"{name}@{sha[:12]}: no such commit"
    if _git(repo, "merge-base", "--is-ancestor", sha, pm.integration_ref(repo))[0]:
        return f"{name}@{sha[:12]} is not on {pm.integration_ref(repo)}"
    rc, text = _git(repo, "cat-file", "-p", f"{sha}:{path}")
    if rc:
        return f"{path} does not exist in {name}@{sha[:12]}"
    lines = text.splitlines()
    if not 0 < line <= len(lines) or quote not in lines[line - 1]:
        got = lines[line - 1].strip() if 0 < line <= len(lines) else "(no such line)"
        return f"{name}/{path}:{line} does not contain {quote!r} (it reads {got!r})"
    return None


def citation_problems(root: Path, evs: list, who: str) -> list[str]:
    """`harness-evidence` / `unverified-evidence` for each citation of `who` that does not read back."""
    errs = []
    for ev in evs:
        bad = read_back(root, ev if isinstance(ev, dict) else {})
        if bad == "harness":
            errs.append(f"harness-evidence: {who} cites {ev.get('path')}, a harness file (code_access.exclude) — "
                        f"cite the product code")
        elif bad:
            errs.append(f"unverified-evidence: {who}: {bad}")
    return errs


def search_code(repo: Path, text: str) -> str | None:
    """The first place the text occurs on the repo's integration branch (harness excluded), or None."""
    spec = ["--", "."] + [f":(exclude){x.rstrip('/')}"
                          for x in (pm.contract().get("code_access") or {}).get("exclude") or []]
    rc, out = _git(repo, "grep", "-n", "-F", text, pm.integration_ref(repo), *spec)
    if rc or not out.strip():
        return None
    first = out.splitlines()[0].split(":", 3)  # <ref>:path:line:text
    return f"{first[1]}:{first[2]}" if len(first) >= 3 else first[0]

