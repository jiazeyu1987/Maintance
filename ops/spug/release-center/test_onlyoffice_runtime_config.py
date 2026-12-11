import unittest
from intruoyi_runtime_agent import validate_onlyoffice_file_url

PROPERTY = 'yudao.dcc.preview.onlyoffice.public-file-base-url'


class OnlyOfficeRuntimeConfigTest(unittest.TestCase):
    def test_server_origin_and_unrelated_settings_preserved(self):
        config = {'Env': ['ARGS=--'+PROPERTY+'=http://backend:48081 --other=value',
                          'DCC_ONLYOFFICE_PUBLIC_FILE_BASE_URL=http://backend:48081']}
        before = repr(config)
        validate_onlyoffice_file_url(config)
        self.assertEqual(repr(config), before)

    def test_development_origin_rejected_in_every_launch_source(self):
        for key in ('ARGS','INTRUOYI_EXTRA_ARGS','JAVA_OPTS','JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS'):
            for host in ('host.docker.internal','HOST.DOCKER.INTERNAL.','localhost','127.0.0.1','[::1]'):
                with self.subTest(key=key,host=host), self.assertRaisesRegex(Exception,'OnlyOffice'):
                    validate_onlyoffice_file_url({'Env':[key+'=--'+PROPERTY+'=http://'+host+':48081']})
        with self.assertRaisesRegex(Exception,'OnlyOffice'):
            validate_onlyoffice_file_url({'Cmd':['--'+PROPERTY+'=http://host.docker.internal:48081']})

    def test_conflicting_or_blank_sources_rejected(self):
        for value in ('', 'http://other-backend:48081', 'http://user:secret@backend:48081'):
            with self.subTest(value=value), self.assertRaisesRegex(Exception,'OnlyOffice'):
                validate_onlyoffice_file_url({'Env':['ARGS=--'+PROPERTY+'=http://backend:48081',
                    'DCC_ONLYOFFICE_PUBLIC_FILE_BASE_URL='+value]})

    def test_unconfigured_component_unchanged(self):
        validate_onlyoffice_file_url({'Env':['OTHER=value']})


if __name__ == '__main__': unittest.main()
