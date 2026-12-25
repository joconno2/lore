from pathlib import Path
import subprocess

# NetHack port: upstream's starting editor showed whole files clipped at 10,000 characters and could only
# overwrite whole files. In DGM the coding agent improves its own editor (the paper reports better editing
# tools among the improvements it found); here the coding agent is fixed, so it starts with line-range
# viewing and exact string replacement. AutoAscend files run to 70,000 characters.

def tool_info():
    return {
        "name": "editor",
        "description": """Custom editing tool for viewing, creating, and editing files\n
* State is persistent across command calls and discussions with the user.\n
* If `path` is a file, `view` displays the file with line numbers; pass `view_range` [start, end] (1-based, end -1 = to the end) to see part of a long file. If `path` is a directory, `view` lists non-hidden files and directories up to 2 levels deep.\n
* Output longer than 10,000 characters is clipped and marked with `<response clipped>`; use `view_range` to read long files in parts.\n
* The `create` command cannot be used if the specified `path` already exists as a file.\n
* The `str_replace` command replaces `old_str` with `new_str`; `old_str` must match exactly one place in the file, including whitespace.\n
* The `insert` command inserts `new_str` after line `insert_line` (0 = top of file).\n
* The `edit` command overwrites the entire file with the provided `file_text`; prefer `str_replace` for changes to existing files.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "enum": ["view", "create", "str_replace", "insert", "edit"],
                    "description": "The command to run: `view`, `create`, `str_replace`, `insert`, or `edit`."
                },
                "path": {
                    "description": "Absolute path to file or directory, e.g. `/repo/file.py` or `/repo`.",
                    "type": "string"
                },
                "view_range": {
                    "description": "Optional for `view` on a file: [start_line, end_line], 1-based; end_line -1 means to the end.",
                    "type": "array",
                    "items": {"type": "integer"}
                },
                "old_str": {
                    "description": "Required for `str_replace`: the exact text to replace (must occur exactly once).",
                    "type": "string"
                },
                "new_str": {
                    "description": "Required for `str_replace` and `insert`: the new text.",
                    "type": "string"
                },
                "insert_line": {
                    "description": "Required for `insert`: the line after which to insert (0 = top).",
                    "type": "integer"
                },
                "file_text": {
                    "description": "Required for `create` or `edit`: the content for the entire file.",
                    "type": "string"
                }
            },
            "required": ["command", "path"]
        }
    }


def maybe_truncate(content: str, max_length: int = 10000) -> str:
    if len(content) > max_length:
        return content[:max_length] + "\n<response clipped>"
    return content


def validate_path(path: str, command: str) -> Path:
    path_obj = Path(path)
    if not path_obj.is_absolute():
        raise ValueError(f"The path {path} is not an absolute path (must start with '/').")
    if command == "view":
        if not path_obj.exists():
            raise ValueError(f"The path {path} does not exist.")
    elif command == "create":
        if path_obj.exists():
            raise ValueError(f"Cannot create new file; {path} already exists.")
    elif command in ("edit", "str_replace", "insert"):
        if not path_obj.exists():
            raise ValueError(f"The file {path} does not exist.")
        if path_obj.is_dir():
            raise ValueError(f"{path} is a directory and cannot be edited as a file.")
    else:
        raise ValueError(f"Unknown or unsupported command: {command}")
    return path_obj


def format_output(content: str, path: str, init_line: int = 1) -> str:
    content = maybe_truncate(content).expandtabs()
    numbered = [f"{i + init_line:6}\t{line}" for i, line in enumerate(content.split("\n"))]
    return f"Here's the result of running `cat -n` on {path}:\n" + "\n".join(numbered) + "\n"


def read_file(path: Path) -> str:
    try:
        return path.read_text()
    except Exception as e:
        raise ValueError(f"Failed to read file: {e}")


def write_file(path: Path, content: str):
    try:
        path.write_text(content)
    except Exception as e:
        raise ValueError(f"Failed to write file: {e}")


def view_path(path_obj: Path, view_range=None) -> str:
    if path_obj.is_dir():
        result = subprocess.run(['find', str(path_obj), '-maxdepth', '2', '-not', '-path', '*/\\.*'],
                                capture_output=True, text=True)
        if result.stderr:
            return f"Error listing directory: {result.stderr}"
        return (f"Here's the files and directories up to 2 levels deep in {path_obj}, excluding hidden items:\n"
                + result.stdout)
    content = read_file(path_obj)
    if view_range:
        lines = content.split("\n")
        if len(view_range) != 2:
            raise ValueError("view_range must be [start_line, end_line].")
        start, end = int(view_range[0]), int(view_range[1])
        if end == -1:
            end = len(lines)
        if not (1 <= start <= len(lines)) or end < start:
            raise ValueError(f"Invalid view_range {view_range}; the file has {len(lines)} lines.")
        return format_output("\n".join(lines[start - 1:end]), str(path_obj), init_line=start)
    return format_output(content, str(path_obj))


def tool_function(command: str, path: str, file_text: str = None, view_range=None,
                  old_str: str = None, new_str: str = None, insert_line: int = None) -> str:
    try:
        path_obj = validate_path(path, command)
        if command == "view":
            return view_path(path_obj, view_range)
        if command == "create":
            if file_text is None:
                raise ValueError("Missing required `file_text` for 'create' command.")
            write_file(path_obj, file_text)
            return f"File created successfully at: {path}"
        if command == "edit":
            if file_text is None:
                raise ValueError("Missing required `file_text` for 'edit' command.")
            write_file(path_obj, file_text)
            return f"File at {path} has been overwritten with new content."
        if command == "str_replace":
            if old_str is None or new_str is None:
                raise ValueError("`str_replace` needs both `old_str` and `new_str`.")
            content = read_file(path_obj)
            n = content.count(old_str)
            if n == 0:
                raise ValueError("`old_str` was not found in the file; view the exact lines and copy them.")
            if n > 1:
                raise ValueError(f"`old_str` occurs {n} times; include more surrounding lines so it is unique.")
            write_file(path_obj, content.replace(old_str, new_str, 1))
            start = content[:content.index(old_str)].count("\n") + 1
            new_lines = read_file(path_obj).split("\n")
            lo, hi = max(1, start - 3), min(len(new_lines), start + new_str.count("\n") + 3)
            return "Replaced. " + format_output("\n".join(new_lines[lo - 1:hi]), path, init_line=lo)
        if command == "insert":
            if new_str is None or insert_line is None:
                raise ValueError("`insert` needs `new_str` and `insert_line`.")
            lines = read_file(path_obj).split("\n")
            if not 0 <= int(insert_line) <= len(lines):
                raise ValueError(f"insert_line must be between 0 and {len(lines)}.")
            lines[int(insert_line):int(insert_line)] = new_str.split("\n")
            write_file(path_obj, "\n".join(lines))
            return f"Inserted {new_str.count(chr(10)) + 1} line(s) after line {insert_line} of {path}."
        raise ValueError(f"Unknown command: {command}")
    except Exception as e:
        return f"Error: {str(e)}"


if __name__ == "__main__":
    print(tool_function("view", str(Path(__file__).resolve()), view_range=[1, 10]))
