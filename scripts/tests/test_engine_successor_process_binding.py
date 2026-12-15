import ast
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / 'doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py'


def load_process_binding():
    tree = ast.parse(INSTALLER.read_text(encoding='utf-8'))
    required = {'digest', 'pin', 'process_binding_failure', 'systemd_quote', 'interpreter_pin_failure',
                'successor_dropin_name'}
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in required]
    if {node.name for node in functions} != required:
        raise AssertionError('installer process binding contract is incomplete')

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    namespace = {'hashlib': hashlib, 'json': json, 'pathlib': __import__('pathlib'), 'digest': digest}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(INSTALLER), 'exec'), namespace)
    return (namespace['process_binding_failure'], namespace['pin'], namespace['systemd_quote'],
            namespace['interpreter_pin_failure'], namespace['successor_dropin_name'])


class EngineSuccessorProcessBindingTests(unittest.TestCase):
    def setUp(self):
        self.check, self.make_pin, self.quote, self.interpreter_check, self.dropin_name = load_process_binding()

    def test_systemd_quote_preserves_json_and_escapes_systemd_metacharacters(self):
        self.assertEqual(self.quote('a"b\\c%'), '"a\\"b\\\\c%%"')
        with self.assertRaisesRegex(ValueError, 'SYSTEMD_ARGUMENT_MULTILINE'):
            self.quote('unsafe\nargument')

    def test_active_interpreter_must_match_configured_python_pin(self):
        self.assertIsNone(self.interpreter_check(['/usr/bin/python3.12', '-B'], {'path': '/usr/bin/python3.12'}))
        self.assertEqual(self.interpreter_check(['/usr/bin/python3', '-B'], {'path': '/usr/bin/python3.12'}),
                         'ACTIVE_INTERPRETER_PIN_MISMATCH')
        self.assertEqual(self.interpreter_check(['/usr/bin/python3.12', '-B'], {}),
                         'ACTIVE_INTERPRETER_PIN_INVALID')

    def test_engine_dropin_loads_after_existing_policy_dropin(self):
        short = 'a1b2c3d'
        engine = self.dropin_name(short)
        policy = 'z' * 34 + 'source-policy-successor-' + short + '.conf'
        self.assertGreater(engine, policy)
        self.assertTrue(engine.endswith(short + '.conf'))

    def make_case(self, root):
        config_raw = b'{"schemaVersion":"control/v1"}'
        config_path = root / 'control-source.json'
        config_path.write_bytes(config_raw)
        config_pin = self.make_pin(config_path, config_raw)
        pin_json = json.dumps(config_pin, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
        expected = ['/usr/bin/python3.12', '-B', '/srv/engine/control_entry.py', 'serve', '--config-pin', pin_json]
        return config_raw, config_pin, expected

    def test_exact_systemd_process_argv_and_pinned_file_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            config_raw, config_pin, expected = self.make_case(Path(directory))
            self.assertIsNone(self.check(expected, expected, config_pin, config_raw))

    def test_process_argv_must_match_every_position_and_length(self):
        with tempfile.TemporaryDirectory() as directory:
            config_raw, config_pin, expected = self.make_case(Path(directory))
            cases = (
                (expected[:5], 'NEW_PROCESS_ARGV_LENGTH'),
                (['/usr/bin/python3', *expected[1:]], 'NEW_PROCESS_INTERPRETER'),
                ([expected[0], 'python', *expected[2:]], 'NEW_PROCESS_PYTHON_FLAG'),
                ([expected[0], expected[1], '/srv/other/control_entry.py', *expected[3:]], 'NEW_PROCESS_ENTRY'),
                ([*expected[:3], 'check', *expected[4:]], 'NEW_PROCESS_MODE'),
                ([*expected[:4], '--other-pin', expected[5]], 'NEW_PROCESS_CONFIG_FLAG'),
                ([*expected[:5], '{invalid'], 'NEW_PROCESS_CONFIG_JSON'),
                ([*expected[:5], json.dumps({'path': '/srv/other.json'})], 'NEW_PROCESS_CONFIG_PIN_OBJECT'),
                ([*expected, 'extra'], 'NEW_PROCESS_ARGV_LENGTH'),
            )
            for actual, expected_error in cases:
                with self.subTest(actual=actual):
                    self.assertEqual(self.check(actual, expected, config_pin, config_raw), expected_error)

    def test_config_pin_must_match_actual_file_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_raw, config_pin, expected = self.make_case(root)
            (root / 'control-source.json').write_bytes(b'{"schemaVersion":"changed"}')
            self.assertEqual(self.check(expected, expected, config_pin, config_raw), 'NEW_PROCESS_CONFIG_FILE_CONTENT')

    def test_config_pin_path_must_exist_and_pin_must_be_correct(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_raw, config_pin, expected = self.make_case(root)
            missing_pin = dict(config_pin, path=str(root / 'missing.json'))
            missing_argv = [*expected[:5], json.dumps(missing_pin, sort_keys=True, separators=(',', ':'))]
            self.assertEqual(self.check(missing_argv, missing_argv, missing_pin, config_raw), 'NEW_PROCESS_CONFIG_FILE_MISSING')

            invalid_pin = dict(config_pin, sha256='0' * 64)
            invalid_argv = [*expected[:5], json.dumps(invalid_pin, sort_keys=True, separators=(',', ':'))]
            self.assertEqual(self.check(invalid_argv, invalid_argv, invalid_pin, config_raw), 'NEW_PROCESS_CONFIG_FILE_PIN')


if __name__ == '__main__':
    unittest.main()
