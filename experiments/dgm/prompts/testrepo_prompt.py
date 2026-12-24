

def get_test_command(eval_script):
    test_hint = ''
    # test_command is the 2nd last line in eval_script
    lines = eval_script.strip().split('\n')
    test_command = lines[-2].strip()
    # Remove trailing arguments specifying filepaths
    parts = test_command.split()
    if '.' in parts[-1] and not parts[-1].endswith('.py'):
        # Get the test hint
        test_hint = 'If the target test file path is tests/some_folder/some_file.py, then <specific test files> should be `some_folder.some_file`.'
    while parts and '.' in parts[-1]:
        parts.pop()
    # Reconstruct the command
    test_command = ' '.join(parts)
    return f'cd /testbed/ && {test_command} <specific test files>', test_hint

# NetHack port: how the coding agent can check its change to AutoAscend inside its container.
nethack_test_description = '''The NetHack agent can be checked with the bash command `cd {git_dir} && python -m compileall -q autoascend`, which must print nothing. A short game can be played with `cd {git_dir} && GAME_TMO=90 python baseline_val.py SEED /tmp/game.json; cat /tmp/game.json`, which prints the score, the deepest dungeon level, the turn count, how the game ended and the death message. Use seeds 2001 and above for these test games. A game stops after GAME_TMO seconds of wall time, and the bash tool times out after 120 seconds, so keep GAME_TMO at 90 or less. Only edit files under {git_dir}/autoascend/; changes anywhere else are discarded.'''

def get_test_description(eval_script='', swerepo=False, polyglot=False, nethack=False, git_dir='/aa'):
    assert not (swerepo and polyglot), "swerepo and polyglot cannot both be True"
    if nethack:
        description = nethack_test_description.format(git_dir=git_dir.rstrip('/'))
    elif swerepo:  # SWE repo
        swe_prompt = '''The tests in the repository can be run with the bash command `{test_command}`. If no specific test files are provided, all tests will be run. The given command-line options must be used EXACTLY as specified. Do not use any other command-line options. {test_hint}'''
        test_command, test_hint = get_test_command(eval_script)
        description = swe_prompt.format(test_command=test_command, test_hint=test_hint)
    elif polyglot:
        description = f"In the repository folder, the tests can be run with the following bash command(s):\n\n```{eval_script}```\n"
    else:  # dgm repo
        description = 'The tests in the repository can be run with the bash command `cd /dgm/ && pytest -rA <specific test files>`. If no specific test files are provided, all tests will be run. The given command-line options must be used EXACTLY as specified. Do not use any other command-line options. ONLY test tools and utils. NEVER try to test or run agentic_system.forward().'

    return description.strip()
