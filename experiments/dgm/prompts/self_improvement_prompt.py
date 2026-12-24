import os
import ast
import random

from utils.common_utils import load_json_file, read_file

# NetHack port. Upstream this file builds the diagnosis prompt from the coding agent's own code and
# its SWE-bench logs. Here the code being improved is AutoAscend (a NetHack agent), so the summary,
# the code shown and the logs change; the prompt wording, the JSON fields and the problem
# statement format stay as upstream wherever they still apply. Upstream text that only concerns the
# coding agent (empty patches, stochasticity of the coding agent, its context length, polyglot) is
# dropped because the coding agent is no longer the thing being improved.

# Replaces upstream `coding_agent_summary`.
coding_agent_summary = """# NetHack Agent Summary

- **Agent**: AutoAscend, the rule-based agent that won the NeurIPS 2021 NetHack Challenge. It plays a lawful female dwarven Valkyrie (`Val-Dwa-Fem-Law`) through the NetHack Learning Environment (NLE 0.7.3).
- **Package**: `autoascend/`
  - `agent.py`: class `Agent`. `main()` is the entry point; it repeatedly runs `global_logic.global_strategy()`. It also holds the low-level actions (`step`, `fight2`, `pray`, `engrave`, `emergency_strategy`, `eat_from_inventory`, `cure_disease`, ...).
  - `global_logic.py`: class `GlobalLogic`, the strategy layer. `current_strategy()` walks a list of milestones (`Milestone`: stay on level 1 until experience level 8, find Sokoban, find the Gnomish Mines, find Minetown, solve Sokoban, find Mines' End, then descend) and `global_strategy()` stacks preempting strategies (fighting, eating, praying, emergencies) on top of it.
  - `strategy.py`: class `Strategy`, the generator-based combinators (`preempt`, `until`, `condition`, `every`, `repeat`, `before`) the strategy layer is written in.
  - `combat/`: hand-written combat scoring (`fight_heur.py`: melee, ranged, wand and Elbereth action priorities; `movement_priority.py`; `monster_utils.py`; `rl_scoring.py`).
  - `exploration_logic.py`: exploration, travel between levels and stairs.
  - `item/`: inventory parsing, item identification and item priorities.
  - `character.py`, `level.py`, `glyph/`, `monster_tracker/`, `objects/`: perception and the map model.
  - `soko_solver/`: Sokoban puzzle solver.
- **Evaluation**: each version of the agent plays full games on fixed seeds. The score of a game is NetHack's in-game score. The agent's score is its median game score divided by the median of the original, unmodified AutoAscend on the same seeds. The target is a median at least twice the original's, with deeper dungeon levels reached. Beating the game (ascension) is the goal.

- **Additional Details**:
  - Any file under `autoascend/` may be changed. Files outside `autoascend/` are discarded.
  - An exception that escapes the strategy layer is caught by `Agent.main()` and the strategy restarts; five steps in a row without an action end the game with `Cyclic Panic`. An uncaught `AssertionError` inside an action ends the game early.
  - Verify the implementation details of helper functions prior to usage to ensure proper integration and expected behavior.
  - Do not install additional packages or dependencies.
\n\n"""

diagnose_system_message = """Here is the implementation of the NetHack agent. The files in the first part are shown in full; for the other files only the classes and functions are listed. Changes made by earlier improvements are given as patches at the end.

# NetHack Agent Implementation
----- NetHack Agent Implementation Start -----
{code}
----- NetHack Agent Implementation End -----

Your task is to identify ONE detailed plan that would improve the agent's ability to win NetHack. The improvement should not be specific to any particular game seed.
"""

nethack_game_prompt = "Here is the log for the NetHack agent playing one game in which it fell short of the target."

diagnose_prompt = """
# Agent Game Log
The record of the game and its last screens, oldest first. The last screen usually shows the death or the end of the game.
----- Agent Game Log Start -----
{md_log}
----- Agent Game Log End -----

# Goal
----- Goal Start -----
{github_issue}
----- Goal End -----

# Game Results
The results of every game this version of the agent played in its evaluation, next to the original AutoAscend on the same seed.
----- Game Results Start -----
{eval_log}
----- Game Results End -----

Respond precisely in the following format including the JSON start and end markers:

```json
<JSON>
```

In <JSON>, provide a JSON response with the following fields:
- "log_summarization": Analyze the above logs and summarize how the agent played the game and why it ended. Note what killed it or stopped it, on which dungeon level, and any patterns across the other games.
- "potential_improvements": Identify potential improvements to the NetHack agent that could enhance its play. Focus on the agent's general abilities (e.g., strategy, combat, survival, descending, item use) rather than seed-specific fixes. All necessary dependencies and environment setup have already been handled, so do not focus on these aspects.
- "improvement_proposal": Choose ONE high-impact improvement from the identified potential improvements and describe it in detail. This should be a focused and comprehensive plan to enhance the agent's overall play.
- "implementation_suggestion": Referring to the NetHack agent's summary and implementation, think critically about what feature could be added or improved to best implement the proposed improvement. If the proposed feature can be implemented by modifying the existing code, describe the modifications needed, instead of suggesting new code.
- "problem_description": Phrase the improvement proposal and implementation suggestion as a GitHub issue description. It should clearly describe the feature so that a software engineer viewing the issue and the repository can implement it.

Your response will be automatically parsed, so ensure that the string response is precisely in the correct format. Do NOT include the `<JSON>` tag in your output."""

# The counterpart of the SWE-bench problem statement shown to the diagnosis model.
nethack_goal = """Win NetHack (ascend) with a lawful dwarven Valkyrie. For this version of the agent the measurable target is a median game score at least twice the original AutoAscend's on the same seeds, together with deeper dungeon levels. Small gains matter only as steps toward a large jump. Most deaths of the original AutoAscend are in combat; others are starvation, crashes of the agent's own code, and games that never leave dungeon level 1."""

problem_description_prompt = """# To Implement\n\n{implementation_suggestion}\n\n{problem_description}"""


def get_problem_description_prompt(response_json, is_polyglot=False):
    return coding_agent_summary + problem_description_prompt.format(implementation_suggestion=response_json["implementation_suggestion"], problem_description=response_json["problem_description"])


def format_game_log(game, n_screens=3):
    """The record of one game and its last screens."""
    keys = ("seed", "score", "turns", "xl", "max_dlvl", "branches", "end", "death", "t")
    lines = [f"{k}: {game.get(k)}" for k in keys]
    if game.get("log_tail"):
        lines.append("error tail: " + game["log_tail"][-2000:])
    screens = game.get("last_screens") or []
    for i, scr in enumerate(screens[-n_screens:]):
        lines.append(f"--- screen {i + 1} of the last {min(n_screens, len(screens))} ---")
        lines.append(scr)
    return "\n".join(lines)


def find_selfimprove_eval_logs(entry, out_dir, commit_id='initial', filter=True):
    """The evaluation logs of version `commit_id` for game seed `entry`.

    Returns the game log of that seed and the results table of all games of that version, the
    counterparts of upstream's agent log and test results for one SWE-bench issue.
    """
    vdir = os.path.join(out_dir, commit_id)
    game_file = os.path.join(vdir, "games", f"{entry}.json")
    md_log = format_game_log(load_json_file(game_file)) if os.path.exists(game_file) else "No game log available."
    table_file = os.path.join(vdir, "eval_games.txt")
    eval_log = read_file(table_file) if os.path.exists(table_file) else "No game results available."
    return md_log, eval_log


def get_diagnose_prompt_nethack(entry_id, commit, root_dir, out_dir, patch_files=[]):
    md_log, eval_log = find_selfimprove_eval_logs(entry_id, out_dir, commit_id=commit)
    diagnose_prompt_out = nethack_game_prompt + diagnose_prompt.format(
        md_log=md_log, eval_log=eval_log, github_issue=nethack_goal)
    code_text = get_current_code(root_dir, FULL_CODE_FILES, patch_files=patch_files, outline_dir='autoascend')
    diagnose_system_message_out = coding_agent_summary + diagnose_system_message.format(code=code_text)
    return diagnose_system_message_out, diagnose_prompt_out


# AutoAscend is about 12,400 lines (570k characters), more than the local model's context, so the
# strategy layer and the combat code are shown in full and every other file as an outline.
FULL_CODE_FILES = ['autoascend/global_logic.py', 'autoascend/strategy.py', 'autoascend/combat/']


def outline_file(path):
    """Class and function signatures of a Python file, with line numbers."""
    try:
        tree = ast.parse(read_file(path))
    except Exception as e:
        return f"  (could not parse: {e})"
    out = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(f"  {node.lineno}: def {node.name}({ast.unparse(node.args)})")
        elif isinstance(node, ast.ClassDef):
            out.append(f"  {node.lineno}: class {node.name}")
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.append(f"    {sub.lineno}: def {sub.name}({ast.unparse(sub.args)})")
    return "\n".join(out)


def get_current_code(current_dir, code_files, patch_files=None, exclude_files=None, is_polyglot=False, outline_dir=None):
    """
    Retrieves the contents of specified Python files/directories, optionally
    applying patches. Also allows excluding specific files from the result.

    NetHack port: with `outline_dir`, every other .py file under it is listed as an outline.

    :param current_dir: Root directory to resolve paths against.
    :param code_files: List of files or directories to include.
    :param patch_files: List of patch files to include at the end of the output.
    :param exclude_files: List of files (relative paths to current_dir) to exclude.
    :return: A string containing all requested code (and patches).
    """
    if patch_files is None:
        patch_files = []
    if exclude_files is None:
        exclude_files = []

    # Convert exclude_files to a set for faster lookup
    exclude_set = set(exclude_files)

    code_text = []
    shown = set()

    for file_path in code_files:
        full_path = os.path.join(current_dir, file_path)

        # Check if this exact file_path is excluded
        if file_path in exclude_set:
            continue

        if os.path.isfile(full_path):
            # If it's a file, check if it's excluded based on its relative path
            rel_path = os.path.relpath(full_path, current_dir)
            if rel_path not in exclude_set:
                code_text.append(f"# {rel_path}")
                code_text.append(read_file(full_path))
                shown.add(rel_path)

        elif os.path.isdir(full_path):
            # If it's a directory, walk through it
            for root, _, files in sorted(os.walk(full_path)):
                for f in sorted(files):
                    if f.endswith('.py'):
                        file_full_path = os.path.join(root, f)
                        rel_path = os.path.relpath(file_full_path, current_dir)
                        # Check if this specific file is excluded
                        if rel_path not in exclude_set:
                            code_text.append(f"# {rel_path}")
                            code_text.append(read_file(file_full_path))
                            shown.add(rel_path)

    if outline_dir:
        code_text.append("\n# Outline of the other files (line: signature)")
        for root, dirs, files in sorted(os.walk(os.path.join(current_dir, outline_dir))):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            for f in sorted(files):
                file_full_path = os.path.join(root, f)
                rel_path = os.path.relpath(file_full_path, current_dir)
                if not f.endswith('.py') or rel_path in shown or rel_path in exclude_set or not os.path.exists(file_full_path):
                    continue
                n_lines = sum(1 for _ in open(file_full_path, errors='replace'))
                code_text.append(f"## {rel_path} ({n_lines} lines)")
                code_text.append(outline_file(file_full_path))

    # Add patch files
    for i, patch_file in enumerate(patch_files):
        rel_path = os.path.relpath(patch_file, current_dir)
        if rel_path not in exclude_set:
            code_text.append(f"# Patch {i+1}: {rel_path}")
            code_text.append(read_file(patch_file))

    return "\n".join(code_text)
