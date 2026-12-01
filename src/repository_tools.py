"""Repository-scoped, bounded POSIX read-only tools. No path-based open after validation."""

from contextlib import contextmanager
import fnmatch
import os
from pathlib import Path, PurePosixPath
import stat

from src.security import redact
from src.tool_dispatcher import ToolExecutionError


class ToolInputError(ValueError):
    """Only fixed, safe validation messages may leave this boundary."""


BLOCKED = {
    ".git", ".hg", ".svn", ".ssh", ".aws", ".azure", ".gnupg", ".codex",
    ".agents", "node_modules", "__pycache__", ".pytest_cache", ".venv", "venv",
    "dist", "build", ".npmrc", ".pypirc", ".netrc", "id_rsa", "id_ed25519",
    "credentials", "credentials.json", "secrets", "secrets.json", "secrets.yaml",
}
PATTERNS = (".env*", ".venv*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore")


def blocked(name):
    name = name.lower()
    return name in BLOCKED or any(fnmatch.fnmatchcase(name, pattern) for pattern in PATTERNS)


def schema(name, description, properties, required):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": required, "additionalProperties": False},
    }}


PATH = {"type": "string", "description": "仓库内相对路径；禁止 ..、绝对路径和符号链接"}
TOOL_SCHEMAS = [
    schema("list_files", "递归列出可访问文件，排除凭据与构建目录，结果受预算限制。",
           {"path": PATH, "limit": {"type": "integer", "minimum": 1, "maximum": 200}}, []),
    schema("inspect_file", "查看仓库内普通文件元数据，不修改文件。", {"path": PATH}, ["path"]),
    schema("read_file", "读取 UTF-8 文本并脱敏，返回带行号内容；不读取二进制或大文件。",
           {"path": PATH, "start_line": {"type": "integer", "minimum": 1, "maximum": 10000},
            "max_lines": {"type": "integer", "minimum": 1, "maximum": 200}}, ["path"]),
    schema("search_text", "按字面文本搜索（不是正则）；最多检查 1000 个目录条目和 2MB 文本。",
           {"query": {"type": "string"}, "path": PATH,
            "max_results": {"type": "integer", "minimum": 1, "maximum": 50}}, ["query"]),
]


class RepositoryTools:
    max_file_bytes = 128 * 1024
    max_scan_entries = 1000
    max_search_bytes = 2 * 1024 * 1024
    max_depth = 12

    def __init__(self, root, *, secrets=()):
        if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
            raise ValueError("当前只支持具有 O_NOFOLLOW 的 POSIX 系统")
        self.root = Path(root).expanduser().resolve(strict=True)
        self.secrets = secrets
        if not self.root.is_dir():
            raise ValueError("仓库根目录必须是目录")

    def _parts(self, value):
        if (not isinstance(value, str) or not value or len(value) > 1024
                or any(ord(c) < 32 for c in value) or "\\" in value):
            raise ToolInputError("路径格式不合法")
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            raise ToolInputError("文件路径超出授权目录")
        if any(blocked(part) for part in path.parts):
            raise ToolInputError("不允许访问敏感文件或排除目录")
        return path.parts

    @contextmanager
    def _open(self, parts, directory=False):
        # Every component is opened relative to the previous fd, refusing symlinks.
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for index, part in enumerate(parts):
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                if index < len(parts) - 1 or directory:
                    flags |= os.O_DIRECTORY
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            mode = os.fstat(fd).st_mode
            if directory and not stat.S_ISDIR(mode):
                raise ToolInputError("该路径不是目录")
            if not directory and not stat.S_ISREG(mode):
                raise ToolInputError("只允许读取普通文件")
            yield fd
        finally:
            os.close(fd)

    def _text(self, parts):
        with self._open(parts) as fd:
            if os.fstat(fd).st_size > self.max_file_bytes:
                raise ToolInputError("文件超过大小限制")
            data = bytearray()
            while len(data) <= self.max_file_bytes:
                chunk = os.read(fd, min(8192, self.max_file_bytes + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data) > self.max_file_bytes:
                raise ToolInputError("文件超过大小限制")
        if b"\x00" in data:
            raise ToolInputError("不支持二进制文件")
        try:
            return redact(data.decode("utf-8"), self.secrets)
        except UnicodeDecodeError:
            raise ToolInputError("文件不是 UTF-8 文本") from None

    def _walk(self, parts, state, depth=0):
        if depth > self.max_depth:
            state["truncated"] = True
            return
        with self._open(parts, directory=True) as fd:
            with os.scandir(fd) as entries:
                for entry in entries:
                    state["visited"] += 1
                    if state["visited"] > self.max_scan_entries:
                        state["truncated"] = True
                        return
                    if blocked(entry.name) or any(ord(c) < 32 for c in entry.name):
                        continue
                    child = (*parts, entry.name)
                    if entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        yield from self._walk(child, state, depth + 1)
                    elif entry.is_file(follow_symlinks=False):
                        yield child
                    if state["truncated"] and state["visited"] > self.max_scan_entries:
                        return

    @staticmethod
    def _number(args, key, default, maximum):
        value = args.get(key, default)
        if type(value) is not int or not 1 <= value <= maximum:
            raise ToolInputError("数值参数超出允许范围")
        return value

    def dispatch(self, name, arguments):
        allowed = {
            "inspect_file": ({"path"}, {"path"}),
            "read_file": ({"path", "start_line", "max_lines"}, {"path"}),
            "list_files": ({"path", "limit"}, set()),
            "search_text": ({"path", "query", "max_results"}, {"query"}),
        }
        if not isinstance(name, str) or name not in allowed:
            raise ToolInputError("调用工具名称不符合")
        if not isinstance(arguments, dict):
            raise ToolInputError("参数不是字典")
        keys, required = allowed[name]
        if set(arguments) - keys or not required <= set(arguments):
            raise ToolInputError("缺少必需参数或包含不允许的参数")
        parts = self._parts(arguments.get("path", "."))
        try:
            return self._dispatch(name, arguments, parts)
        except ToolInputError:
            raise
        except Exception:
            raise ToolExecutionError("工具执行失败") from None

    def _dispatch(self, name, args, parts):
        path = "/".join(parts) or "."
        if name == "inspect_file":
            try:
                with self._open(parts) as fd:
                    size = os.fstat(fd).st_size
            except FileNotFoundError:
                return {"name": PurePosixPath(path).name, "suffix": PurePosixPath(path).suffix,
                        "size": None, "exists": False}
            return {"name": PurePosixPath(path).name, "suffix": PurePosixPath(path).suffix,
                    "size": size, "exists": True}
        if name == "read_file":
            start = self._number(args, "start_line", 1, 10000)
            limit = self._number(args, "max_lines", 200, 200)
            lines = self._text(parts).splitlines()
            selected = lines[start - 1:start - 1 + limit]
            content = "\n".join(f"{i}: {line}" for i, line in enumerate(selected, start))
            return {"path": path, "content": content[:16000],
                    "truncated": start - 1 + limit < len(lines) or len(content) > 16000}
        state = {"visited": 0, "truncated": False}
        if name == "list_files":
            limit = self._number(args, "limit", 200, 200)
            files = []
            for child in self._walk(parts, state):
                if len(files) == limit:
                    state["truncated"] = True
                    break
                files.append("/".join(child))
            return {"files": sorted(files), "truncated": state["truncated"]}
        query = args["query"]
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ToolInputError("搜索文本须为 1 到 200 字符的非空字符串")
        limit = self._number(args, "max_results", 50, 50)
        matches, scanned, skipped = [], 0, 0
        for child in self._walk(parts, state):
            try:
                text = self._text(child)
            except (ToolInputError, OSError):
                skipped += 1
                continue
            scanned += len(text.encode("utf-8"))
            if scanned > self.max_search_bytes:
                state["truncated"] = True
                break
            for number, line in enumerate(text.splitlines(), 1):
                if query in line:
                    matches.append({"path": "/".join(child), "line": number, "text": line[:500]})
                    if len(matches) >= limit:
                        state["truncated"] = True
                        break
            if len(matches) >= limit:
                break
        return {"matches": matches, "truncated": state["truncated"], "skipped_files": skipped}
