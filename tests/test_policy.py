from sys_agent.core.policy import is_command_safe


def test_blocks_destructive_commands():
    ok, _ = is_command_safe("rm -rf /")
    assert not ok


def test_allows_targeted_remediation():
    ok, _ = is_command_safe("kill -15 4321")
    assert ok


def test_blocks_root_delete_flag_variants():
    for command in (
        "rm -r -f /",
        "sudo rm -f -r /",
        "rm --recursive --force /",
        "rm -rf /.",
        "rm -rf /.[!.]*",
        "bash -c 'rm -rf /'",
    ):
        ok, _ = is_command_safe(command)
        assert not ok


def test_allows_recursive_delete_of_targeted_cache():
    ok, _ = is_command_safe("rm -rf /tmp/cache")
    assert ok
