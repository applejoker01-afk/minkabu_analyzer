"""
Obsidian Vault（G:\\マイドライブ\\obsidian\\株取引\\株取引）から
アナリスト情報源・統合分析ノートの最新内容を読み込み、AI分析プロンプト用の
digest（要約コンテキスト）を生成する。

Vaultは継続的に更新される前提のため、固定内容をハードコードせず、
毎回ファイルシステムを再走査して最新のノートを拾う。
"""

import os
import re
from datetime import datetime
from typing import Any, Dict, List

import yaml

DEFAULT_VAULT_PATH = r"G:\マイドライブ\obsidian\株取引\株取引"

SYNTHESIS_DIR = "_統合分析"
FRAMEWORK_NOTE = "日経平均下落の7条件.md"

SECTION_HEADERS = ["根拠", "反証・リスク要因", "未検証の前提", "相違点・対立する見方"]


def get_vault_path() -> str:
    return os.environ.get("OBSIDIAN_VAULT_PATH", DEFAULT_VAULT_PATH)


def _is_analyst_dir(name: str) -> bool:
    """
    Vault直下のフォルダのうち、情報源(アナリスト)フォルダとみなせるものを判定する。
    CLAUDE.mdの規約により「1情報源(YouTubeチャンネル/レポート/個人)につき1フォルダ」の
    命名なので、`_`や`.`で始まるメタ・インフラ用フォルダ(_統合分析, _テンプレート,
    _ツール, .obsidian, .claude等)以外はすべて情報源フォルダとして扱う。
    以前は"Sho'ｓ投資情報局"のみハードコードしていたが、田畑大学など新しい情報源
    フォルダを追加しても自動的に拾えるよう一般化した。
    """
    return not (name.startswith("_") or name.startswith("."))


def _list_analyst_dirs(vault: str) -> List[str]:
    if not os.path.isdir(vault):
        return []
    dirs = []
    for name in os.listdir(vault):
        path = os.path.join(vault, name)
        if os.path.isdir(path) and _is_analyst_dir(name):
            dirs.append(path)
    return sorted(dirs)


def _parse_frontmatter(text: str) -> Dict[str, Any]:
    """先頭の --- ... --- YAML frontmatter を解析する。無ければ空dict。"""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}
    try:
        data = yaml.safe_load(m.group(1))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _extract_section(text: str, header: str) -> str:
    """`# header` または `## header` から次の見出しまでの本文を抜き出す。"""
    pattern = rf"^#{{1,3}}\s*{re.escape(header)}\s*\n(.*?)(?=^#{{1,3}}\s|\Z)"
    m = re.search(pattern, text, re.DOTALL | re.MULTILINE)
    if not m:
        return ""
    return m.group(1).strip()


def _list_notes(dir_path: str, limit: int) -> List[str]:
    if not os.path.isdir(dir_path):
        return []
    entries = []
    for fname in os.listdir(dir_path):
        if not fname.endswith(".md"):
            continue
        fpath = os.path.join(dir_path, fname)
        if os.path.isfile(fpath):
            entries.append((os.path.getmtime(fpath), fpath))
    entries.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in entries[:limit]]


def _read_note(fpath: str) -> Dict[str, Any]:
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception as e:
        return {"path": fpath, "error": str(e)}

    fm = _parse_frontmatter(text)
    sections = {h: _extract_section(text, h) for h in SECTION_HEADERS}
    sections = {k: v for k, v in sections.items() if v}

    return {
        "path": fpath,
        "title": os.path.splitext(os.path.basename(fpath))[0],
        "mtime": datetime.fromtimestamp(os.path.getmtime(fpath)),
        "frontmatter": fm,
        "sections": sections,
    }


def get_framework_note() -> str:
    """Sho式7条件など、Vault内の固定フレームワーク定義を読む。"""
    vault = get_vault_path()
    fpath = os.path.join(vault, FRAMEWORK_NOTE)
    if not os.path.exists(fpath):
        return ""
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def collect_latest_notes(
    max_notes_per_source: int = 2,
    max_analyst_notes_total: int = 6,
    max_synthesis_notes: int = 2,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Vault直下の各情報源フォルダ(Sho'ｓ投資情報局・田畑大学など、_/.で始まらない
    フォルダすべて)から最新ノートを集める。フォルダ単位でmax_notes_per_source件、
    全体でmax_analyst_notes_total件を上限に、更新日時の新しい順にまとめる。
    """
    vault = get_vault_path()
    if not os.path.isdir(vault):
        return {"analyst": [], "synthesis": []}

    synthesis_dir = os.path.join(vault, SYNTHESIS_DIR)
    synthesis_notes = [_read_note(p) for p in _list_notes(synthesis_dir, max_synthesis_notes)]

    analyst_notes: List[Dict[str, Any]] = []
    for analyst_dir in _list_analyst_dirs(vault):
        source_name = os.path.basename(analyst_dir)
        for p in _list_notes(analyst_dir, max_notes_per_source):
            note = _read_note(p)
            note["source_folder"] = source_name
            analyst_notes.append(note)

    analyst_notes.sort(key=lambda n: n.get("mtime", datetime.min), reverse=True)
    analyst_notes = analyst_notes[:max_analyst_notes_total]

    return {"analyst": analyst_notes, "synthesis": synthesis_notes}


def build_vault_digest(
    max_notes_per_source: int = 2,
    max_analyst_notes_total: int = 6,
    max_synthesis_notes: int = 2,
    max_chars_per_section: int = 400,
) -> str:
    """
    AIプロンプトに直接埋め込める、Vault内の最新知見のダイジェストを構築する。
    情報源の主張はそのまま鵜呑みにせず「参考情報・検証材料」として明示する。
    """
    notes = collect_latest_notes(max_notes_per_source, max_analyst_notes_total, max_synthesis_notes)
    if not notes["analyst"] and not notes["synthesis"]:
        return ""

    lines: List[str] = []
    lines.append("以下はObsidian Vaultに蓄積された最新の情報源・統合分析の要約です。")
    lines.append("これらは単一情報源の主張や未検証の見立てを含むため、鵜呑みにせず「検証材料・反証チェックリスト」として扱ってください。\n")

    framework = get_framework_note()
    if framework:
        lines.append("## 参考フレームワーク（日経平均下落の7条件）")
        lines.append(framework)
        lines.append("")

    if notes["synthesis"]:
        lines.append("## 統合分析ノート（複数情報源の突き合わせ・ナナの評価）")
        for note in notes["synthesis"]:
            fm = note.get("frontmatter", {})
            lines.append(f"### {note['title']} (status: {fm.get('status', 'unknown')}, {note['mtime']:%Y-%m-%d})")
            for header, body in note.get("sections", {}).items():
                snippet = body[:max_chars_per_section]
                lines.append(f"- **{header}**: {snippet}")
            lines.append("")

    if notes["analyst"]:
        lines.append("## 個別情報源ノート（未統合・要検証）")
        for note in notes["analyst"]:
            fm = note.get("frontmatter", {})
            thesis = fm.get("thesis", "")
            source_folder = note.get("source_folder", "")
            lines.append(f"### [{source_folder}] {note['title']} ({note['mtime']:%Y-%m-%d})")
            if thesis:
                lines.append(f"- 主張: {thesis}")
            lines.append(f"- 検証状況: {fm.get('status', 'unverified')}")
            lines.append("")

    return "\n".join(lines).strip()
