import argparse
import datetime
import json
import os
import shutil
import socket
import tempfile
import time
import uuid

import docker

from llm import create_client, get_response_from_llm, extract_json_between_markers, LOCAL_MODEL
from prompts.self_improvement_prompt import get_diagnose_prompt_nethack, get_problem_description_prompt
from prompts.diagnose_improvement_prompt import get_diagnose_improvement_prompt
from prompts.testrepo_prompt import get_test_description
from nethack import harness
from utils.common_utils import load_json_file
from utils.evo_utils import get_model_patch_paths, is_compiled_self_improve
from utils.docker_utils import (
    build_dgm_container,
    cleanup_container,
    copy_from_container,
    copy_to_container,
    log_container_output,
    remove_existing_container,
    setup_logger,
    safe_log,
)

# NetHack port of self_improve_step.py. The steps are upstream's: start a container, apply the
# parent's patch chain, commit, diagnose one failed task of the parent from its evaluation logs,
# run the coding agent on the resulting problem statement for at most 30 minutes, copy the patch
# out, evaluate it in stages, optionally diagnose the improvement, save metadata. What changes:
# the repository in the container is AutoAscend at /aa instead of the DGM itself at /dgm, the task
# is a NetHack game instead of a SWE-bench issue, the harness plays NetHack, and both LLM roles use
# the local model.

dataset = None
diagnose_model = LOCAL_MODEL
IMAGE_NAME = "dgm-nethack"
AA_IN_CONTAINER = "/aa/"


def diagnose_problem(entry, commit, root_dir, out_dir, patch_files=[], max_attempts=3, polyglot=False):
    client = create_client(diagnose_model)
    diagnose_sys_message, diagnose_prompt = get_diagnose_prompt_nethack(
        entry, commit, harness.AA_SRC, out_dir,
        patch_files=patch_files,
    )
    try:
        response, msg_history = get_response_from_llm(
            msg=diagnose_prompt,
            client=client[0],
            model=client[1],
            system_message=diagnose_sys_message,
            print_debug=False,
            msg_history=None,
        )
        safe_log(f"Message history: {msg_history}")
        response_json = extract_json_between_markers(response)
        assert response_json, "empty response json"
        problem_statement = get_problem_description_prompt(response_json, polyglot)
    except Exception as e:
        # Exception most probably due to not having json in the response
        safe_log(f"Error while diagnosing the problem: {e}")
        if max_attempts > 0:
            return diagnose_problem(
                entry, commit, root_dir, out_dir,
                patch_files=patch_files,
                max_attempts=max_attempts-1,
                polyglot=polyglot,
            )
        else:
            return None, None
    return problem_statement, response_json

def diagnose_improvement(
        entry, parent_commit, root_dir, model_patch_file, out_dir, run_id,
        patch_files=[], max_attempts=3,
    ):
    """
    Diagnose the improvement of the model patch.
    """
    client = create_client(diagnose_model)
    diagnose_sys_message, diagnose_prompt = get_diagnose_improvement_prompt(
        entry, parent_commit, harness.AA_SRC, model_patch_file, out_dir, run_id, dataset,
        patch_files=patch_files,
    )
    safe_log(f"Diagnosing the improvement: {diagnose_prompt}")
    try:
        response, msg_history = get_response_from_llm(
            msg=diagnose_prompt,
            client=client[0],
            model=client[1],
            system_message=diagnose_sys_message,
            print_debug=False,
            msg_history=None,
        )
        safe_log(f"Message history: {msg_history}")
        response_json = extract_json_between_markers(response)
        assert response_json, "empty response json"
        improvement_diagnosis = response_json
    except Exception as e:
        # Exception most probably due to not having json in the response
        safe_log(f"Error while diagnosing the improvement: {e}")
        if max_attempts > 0:
            return diagnose_improvement(
                entry, parent_commit, root_dir, model_patch_file, out_dir, run_id,
                patch_files=patch_files, max_attempts=max_attempts-1,
            )
        else:
            return None
    return improvement_diagnosis

def save_metadata(metadata, output_dir):
    metadata_file = os.path.join(output_dir, "metadata.json")
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=4)

def restrict_patch_to_agent(patch_str, prefix="autoascend/"):
    """
    NetHack port: keep only the diff blocks for files under autoascend/. The runner and anything
    else outside the agent package are not the agent's to change. Bytecode and binary diffs are
    dropped too.
    """
    blocks, cur = [], []
    for line in patch_str.splitlines(keepends=True):
        if line.startswith("diff --git") and cur:
            blocks.append(cur)
            cur = []
        cur.append(line)
    if cur:
        blocks.append(cur)
    kept = []
    for block in blocks:
        head = block[0]
        parts = head.split()
        if not head.startswith("diff --git") or len(parts) < 4:
            continue
        a_path, b_path = parts[2], parts[3]
        ok = all(p.startswith(("a/" + prefix, "b/" + prefix)) for p in (a_path, b_path))
        text = "".join(block)
        if ok and "__pycache__" not in head and not head.rstrip().endswith(".pyc") and "Binary files" not in text:
            kept.append(text)
    return "".join(kept)

def run_harness_nethack(entry, model_name_or_path, patch_files, num_evals, output_dir, metadata, run_id, test_more_threshold, test_task_list, test_task_list_more):
    """The counterpart of run_harness_swe: staged evaluation on NetHack games."""
    safe_log('Start harness')
    perf, err = harness.evaluate(
        patch_files, output_dir,
        test_more_threshold=test_more_threshold,
        seeds_small=test_task_list,
        seeds_more=test_task_list_more,
        log=safe_log,
    )
    if err:
        metadata['harness_error'] = err
    metadata['overall_performance'] = perf
    safe_log("End of evaluation")

def llm_host_entry():
    """Resolve the LLM host to IPv4 on the host so the container reaches it on the default bridge."""
    url = os.environ.get("DGM_LLM_BASE_URL", "http://vertex.local:8080/v1")
    host = url.split("//", 1)[1].split("/", 1)[0].split(":")[0]
    try:
        socket.inet_aton(host)
        return {}
    except OSError:
        return {host: socket.gethostbyname(host)}

def self_improve(
    parent_commit='initial',  # 'initial' if starting from frozen AutoAscend, else the run_id
    output_dir='output_selfimprove/',
    force_rebuild=False,
    num_evals=1,
    post_improve_diagnose=True,
    entry=None,
    test_task_list=None,  # small seed set
    # Additional evaluation parameters
    test_more_threshold=None,
    test_task_list_more=None,
    full_eval_threshold=None,
    # Run baseline
    run_baseline=None,
    polyglot=False
):

    # Variables for this self-improvement attempt
    metadata = {}
    root_dir = os.path.dirname(os.path.abspath(__file__))  # the DGM port, build context of the coder image
    run_id = datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    out_dir_base = output_dir  # out_dir_base is output_dgm/{dgm_run_id}/
    output_dir = os.path.join(os.path.abspath(output_dir), run_id)
    os.makedirs(output_dir, exist_ok=True)
    metadata['run_id'] = run_id
    metadata['parent_commit'] = parent_commit
    timing = {'start': time.time()}
    metadata['timing'] = timing

    # Set up logger
    logger = setup_logger(os.path.join(output_dir, "self_improve.log"))

    # Create and start the Docker container
    image_name = IMAGE_NAME
    container_name = f"dgm-container-{run_id}"
    client = docker.from_env()
    # Remove any existing container with the same name
    remove_existing_container(client, container_name)
    # Now create and start the container
    container = build_dgm_container(
        client, root_dir, image_name, container_name,
        force_rebuild=force_rebuild,
        extra_hosts=llm_host_entry(),
        nano_cpus=int(float(os.environ.get("DGM_CODER_CPUS", "2")) * 1e9),
    )
    container.start()

    # Copy frozen AutoAscend into the container (upstream: the DGM repo is baked into the image)
    tmp = os.path.join(harness.WORK, "coder_" + uuid.uuid4().hex[:12])
    os.makedirs(tmp)
    harness.copy_frozen_aa(os.path.join(tmp, "aa"))
    copy_to_container(container, os.path.join(tmp, "aa"), "/aa")
    shutil.rmtree(tmp, ignore_errors=True)
    exec_result = container.exec_run("git init -q /aa", workdir='/')
    log_container_output(exec_result)
    exec_result = container.exec_run("/bin/sh -c 'printf \"__pycache__/\\n*.pyc\\n\" >> /aa/.git/info/exclude'", workdir='/')
    log_container_output(exec_result)

    # Find all parent patches and apply them
    patch_files = get_model_patch_paths(root_dir, os.path.join(output_dir, '../'), parent_commit)
    for patch_file in patch_files:
        copy_to_container(container, patch_file, '/aa/parent_patch.txt')
        exec_result = container.exec_run("/bin/sh -c 'patch -p1 < /aa/parent_patch.txt'", workdir='/aa')
        log_container_output(exec_result)
        exec_result = container.exec_run("rm /aa/parent_patch.txt", workdir='/aa')
        log_container_output(exec_result)

    # Commit this version of the agent, so that irrelevant changes are not included in the patch
    exec_result = container.exec_run("git add --all", workdir='/aa/')
    log_container_output(exec_result)
    exec_result = container.exec_run("git -c user.name='user' -c user.email='you@example.com' commit -q -m 'a nonsense commit message'", workdir='/aa/')
    log_container_output(exec_result)
    # NetHack port: upstream parses the hash from the commit output, which fails on a root commit
    exec_result = container.exec_run("git rev-parse HEAD", workdir='/aa/')
    log_container_output(exec_result)
    commit_hash = exec_result.output.decode('utf-8').strip()

    # Get tasks to improve
    if entry:
        safe_log(f"Task to improve: {entry}")
        problem_statement, diagnosis = diagnose_problem(entry, parent_commit, root_dir, out_dir_base, patch_files=patch_files, polyglot=polyglot)
        safe_log(f"problem_statement: {problem_statement}")
    else:
        safe_log("No entry provided. Exiting.")
        cleanup_container(container)
        save_metadata(metadata, output_dir)
        return metadata
    timing['diagnosed'] = time.time()

    metadata['entry'] = entry
    metadata['diagnosis'] = diagnosis
    metadata['problem_statement'] = problem_statement
    # If problem statement is not found, exit
    if not problem_statement:
        safe_log("Failed to diagnose the problem statement. Exiting.")
        cleanup_container(container)
        save_metadata(metadata, output_dir)
        return metadata

    # Run self-improvement
    safe_log("Running self-improvement")
    chat_history_file_container = "/dgm/self_evo.md"
    test_description = get_test_description(nethack=True, git_dir=AA_IN_CONTAINER)
    env_vars = {
        "DGM_LLM_BASE_URL": os.getenv('DGM_LLM_BASE_URL', "http://vertex.local:8080/v1"),
        "DGM_LOCAL_MODEL": LOCAL_MODEL,
        "DGM_LLM_API_KEY": os.getenv('DGM_LLM_API_KEY', "local"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    cmd = [
        "timeout", "3600",  # NetHack port: 60 min (upstream 30); the local model is shared with the OpenEvolve run and calls take ~50 s
        "python", "/dgm/coding_agent.py",
        "--problem_statement", problem_statement,
        "--git_dir", AA_IN_CONTAINER,
        "--chat_history_file", chat_history_file_container,
        "--base_commit", commit_hash,
        "--outdir", "/dgm/",
        "--test_description", test_description,
        "--self_improve",
    ]
    exec_result = container.exec_run(cmd, environment=env_vars, workdir='/')
    timing['coded'] = time.time()
    metadata['coding_agent_exit_code'] = exec_result.exit_code
    try:
        log_container_output(exec_result)
    except Exception as e:
        # NetHack port: upstream lets this exception end the attempt without metadata; record it instead
        safe_log(f"Coding agent failed: {e}")

    # Copy output files back to host
    chat_history_file = os.path.join(output_dir, "self_evo.md")
    model_patch_file = os.path.join(output_dir, "model_patch.diff")
    raw_patch_file = os.path.join(output_dir, "model_patch_raw.diff")
    try:
        copy_from_container(container, chat_history_file_container, chat_history_file)
        copy_from_container(container, "/dgm/model_patch.diff", raw_patch_file)
    except Exception as e:
        safe_log(f"Failed to copy outputs from the container: {e}")

    # Stop and remove the container
    cleanup_container(container)

    # Try reading the patch file to validate it
    try:
        if not os.path.exists(raw_patch_file):
            raise Exception("Model patch file is empty or does not exist")
        with open(raw_patch_file, 'r') as f:
            patch_content = restrict_patch_to_agent(f.read())
        with open(model_patch_file, 'w') as f:
            f.write(patch_content)
        if not patch_content.strip():
            raise Exception("Model patch file is empty")
    except Exception as e:
        safe_log(f"Failed to read model patch file: {str(e)}")
        metadata['model_patch_exists'] = os.path.exists(model_patch_file)
        metadata['model_patch_notempty'] = False
        save_metadata(metadata, output_dir)
        return metadata

    patch_files.append(model_patch_file)

    # Evaluate the performance of the self-improvement
    model_patch_exists = os.path.exists(model_patch_file)
    metadata['model_patch_exists'] = model_patch_exists
    model_patch_notempty = os.path.getsize(model_patch_file) > 0
    metadata['model_patch_notempty'] = model_patch_notempty
    model_name_or_path = run_id
    if model_patch_exists and model_patch_notempty:
        try:
            run_harness_nethack(entry, model_name_or_path, patch_files, num_evals, output_dir, metadata, run_id, test_more_threshold, test_task_list, test_task_list_more)
        except Exception as e:
            safe_log(f"Error while evaluating the self-improvement: {e}")
    timing['evaluated'] = time.time()

    # Post-self-improvement diagnosis
    if post_improve_diagnose:
        safe_log("Diagnosing the self-improvement")
        metadata['is_compiled'] = is_compiled_self_improve(metadata)
        if metadata['is_compiled']:
            safe_log("The self-improvement succeed to be complied")
            improvement_diagnosis = diagnose_improvement(
                entry, parent_commit, root_dir,
                model_patch_file, out_dir_base, run_id,
                patch_files=patch_files,
            )
            metadata['improvement_diagnosis'] = improvement_diagnosis
            safe_log(f"Improvement diagnosis: {improvement_diagnosis}")
        else:
            safe_log("The self-improvement fail to be complied")
            metadata['improvement_diagnosis'] = "Fail to complied. Ignore this."

    # Save metadata of this self-improvement attempt
    timing['end'] = time.time()
    save_metadata(metadata, output_dir)
    return metadata

def main():
    parser = argparse.ArgumentParser(description="Self-improvement step for AutoAscend.")
    parser.add_argument('--parent_commit', default="initial", type=str, help='Current commit to find the eval results, "initial" if starting from frozen AutoAscend, else the run_id')
    parser.add_argument('--output_dir', default="./output_selfimprove", type=str, help='Directory to store the output')
    parser.add_argument('--force_rebuild', default=False, action='store_true', help='Force rebuild of the Docker image')
    parser.add_argument('--num_evals', default=1, type=int, help='Repeated number of evaluations after self-improvement')
    parser.add_argument('--no_post_improve_diagnose', default=False, action='store_true', help='Skip diagnosing the self-improvement after evaluation')
    parser.add_argument('--entry', default="1001", type=str, help='Game seed to improve on')
    parser.add_argument('--shallow_eval', default=False, action='store_true', help='Only play the small seed set')
    args = parser.parse_args()

    # Copy cached initial version into experiment dir
    os.makedirs(args.output_dir, exist_ok=True)
    if not os.path.exists(os.path.join(args.output_dir, "initial")):
        os.system(f"cp -r initial/ {args.output_dir}")

    metadata = self_improve(
        parent_commit=args.parent_commit,
        output_dir=args.output_dir,
        force_rebuild=args.force_rebuild,
        num_evals=args.num_evals,
        post_improve_diagnose=not args.no_post_improve_diagnose,
        entry=args.entry,
        test_task_list=harness.SEEDS_SMALL,
        test_more_threshold=None if args.shallow_eval else 0.75,
        test_task_list_more=None if args.shallow_eval else harness.SEEDS_MEDIUM,
    )

if __name__ == "__main__":
    main()
