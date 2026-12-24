from prompts.self_improvement_prompt import FULL_CODE_FILES, find_selfimprove_eval_logs, get_current_code
from utils.common_utils import read_file

# NetHack port of the post-improvement diagnosis. Upstream compares the coding agent's logs on one
# SWE-bench issue before and after its patch. Here it compares the NetHack agent's game on one seed,
# and its whole evaluation table, before and after the patch. SWE-bench's test and answer patches
# have no counterpart and are dropped. As upstream, this step only runs with --post_improve_diagnose.

diagnose_improvement_system_message = """Here is the relevant code for the NetHack agent with the model patch applied.

# NetHack Agent Code
The current code of the NetHack agent.
----- NetHack Agent Code Start -----
{code}
----- NetHack Agent Code End -----

# NetHack Agent Code Patch
The edits to the NetHack agent from the previous improvement.
----- NetHack Agent Code Patch Start -----
{model_patch_text}
----- NetHack Agent Code Patch End -----

# Your Task
Your task is to identify:
1. If the model patch has improved the agent's play.
2. If the model patch has introduced any new issues or regressions.

Give a detailed analysis of the agent's performance before and after applying the model patch. Focus on the impact of the patch on the agent's play and general performance.
"""

diagnose_improvement_prompt = """Here are the logs for the NetHack agent, before and after applying the model patch. It will be VERY LONG. Think very hard on the impact of the model patch on the agent's performance.

# Agent Game Log Before Patch
The agent's game before improvement
----- Log Before Patch Start -----
{md_log}
----- Log Before Patch End -----

# Game Results Before Patch
The results of every game before improvement, next to the original AutoAscend on the same seed.
----- Game Results Before Patch Start -----
{eval_log}
----- Game Results Before Patch End -----

# Agent Game Log After Patch
The agent's game on the same seed after improvement
----- Log After Patch Start -----
{new_md_log}
----- Log After Patch End -----

# Game Results After Patch
The results of every game after improvement, next to the original AutoAscend on the same seed.
----- Game Results After Patch Start -----
{new_eval_log}
----- Game Results After Patch End -----


# Instruction

Respond precisely in the following format including the JSON start and end markers:

```json
<JSON>
```

In <JSON>, provide a JSON response with the following fields:
- "impact": Analyze the impact of the model patch on the agent's performance. Focus on how the patch has affected the agent's play and general performance. This should be a long and thorough analysis.
- "improvements": Identify any improvements introduced by the model patch that enhance the agent's capabilities.
- "regressions": Identify any new issues or regressions introduced by the model patch that affect the agent's effectiveness.
- "score": Provide an overall score for the model patch's impact on the agent's performance. This should be a numerical value between -2 and 2, where -2 indicates a significant negative impact, 0 indicates no impact, and 2 indicates a significant positive impact.

Your response will be automatically parsed, so ensure that the string response is precisely in the correct format. Do NOT include the `<JSON>` tag in your output.
Focus on analyzing the impact of the model patch on the agent's performance, identifying improvements and regressions, and providing an overall score for the patch's impact.
Your thinking should be thorough. Please think very deeply."""

def get_diagnose_improvement_prompt(
        entry_id, parent_commit, root_dir, model_patch_file, out_dir, run_id, dataset=None,
        patch_files=[],
    ):
    md_log, eval_log = find_selfimprove_eval_logs(entry_id, out_dir, commit_id=parent_commit)
    code_text = get_current_code(root_dir, FULL_CODE_FILES, patch_files=patch_files)
    model_patch_text = read_file(model_patch_file)
    new_md_log, new_eval_log = find_selfimprove_eval_logs(entry_id, out_dir, commit_id=run_id)

    return diagnose_improvement_system_message.format(code=code_text, model_patch_text=model_patch_text), \
        diagnose_improvement_prompt.format(
            md_log=md_log, eval_log=eval_log,
            new_md_log=new_md_log, new_eval_log=new_eval_log,
        )
