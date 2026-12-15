import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / 'doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py'


def load_source_worker_guard():
    tree = ast.parse(INSTALLER.read_text(encoding='utf-8'))
    root_assignment = next(
        node for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == 'ROOT' for target in node.targets)
    )
    guard = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == 'is_source_worker_process'
    )
    assertion = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == 'assert_no_source_workers'
    )

    def need(ok, code):
        if not ok:
            raise ValueError(code)

    namespace = {'pathlib': __import__('pathlib'), 'need': need}
    exec(compile(ast.Module(body=[root_assignment, guard, assertion], type_ignores=[]), str(INSTALLER), 'exec'), namespace)
    return namespace['ROOT'], namespace['assert_no_source_workers']


class EngineSuccessorWorkerGuardTests(unittest.TestCase):
    def test_source_control_process_is_allowed(self):
        root, assert_no_source_workers = load_source_worker_guard()
        command = f'/usr/bin/python3 -B {root}/control_entry.py serve --config-pin'.encode()
        assert_no_source_workers([(100, command, root)], 100, 200)
        installer_command = f'/usr/bin/python3 -B -c {root}/install_engine_rows_successor_remote.py'.encode()
        assert_no_source_workers([(200, installer_command, root)], 100, 200)

    def test_any_other_process_under_source_root_is_blocked_as_worker(self):
        root, assert_no_source_workers = load_source_worker_guard()
        source_command = f'/usr/bin/python3 -B {root}/formal/minimal_capture_worker.py'.encode()
        cases = (
            (101, source_command, Path('/')),
            (102, b'/usr/bin/python3 -B worker.py', root.resolve()),
            (201, f'/usr/bin/python3 -B -c {root}/install_engine_rows_successor_remote.py'.encode(), root),
        )
        for pid, command, cwd in cases:
            with self.subTest(pid=pid, command=command, cwd=cwd):
                with self.assertRaisesRegex(ValueError, 'ACTIVE_SOURCE_WORKER'):
                    assert_no_source_workers([(pid, command, cwd)], 100, 200)

    def test_process_outside_source_root_is_not_blocked(self):
        _, assert_no_source_workers = load_source_worker_guard()
        assert_no_source_workers([(103, b'/usr/bin/python3 /tmp/unrelated.py', Path('/tmp'))], 100, 200)


if __name__ == '__main__':
    unittest.main()
