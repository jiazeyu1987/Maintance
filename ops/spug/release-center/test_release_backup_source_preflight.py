import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import release_backup_source as source


class BackupSourcePreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        # These paths belong to the Linux host being inspected, not this test
        # runner's Windows filesystem.
        self.posixRoot='/srv/intruoyi-backup'
        self.env=self.root/'.env';self.env.write_text('IMAGE_TAG=old\n')
        self.entry=self.root/'control_entry.py'
        self.binding=dict(sourceRef='prod',serviceName='backup.service',engineRoot=self.posixRoot,
            generationRoot=self.posixRoot+'/generations',environmentFile=self.posixRoot+'/.env',composeFile=self.posixRoot+'/compose.yml',
            pythonPath='/usr/bin/python3',controlEntryPath=self.posixRoot+'/control_entry.py',dropInDirectory=self.posixRoot+'/backup.service.d',
            containers={'mysql':'mysql','minio':'minio','redis':'redis','backend':'backend','frontend':'frontend'})
        self.capture={'path':str(self.root/'capture.json'),'bytes':1,'sha256':'a'*64}
        self.lock='/var/lock/source.lock'
        self.control={'path':'config','sourceConfigurations':{'prod':{'path':'owner'}},
            'sourceProgramPolicies':{'prod':{'captureConfigurationPins':{'prod':self.capture},
                'baselineTargetPin':{'path':'target'}}},
            'sourceEpochPolicies':{'prod':{'sourceLockPath':self.lock}}}
        self.target={'path':'target','services':[dict(role=role,id='id-'+role,imageId='image-'+role) for role in self.binding['containers']],
            'replacement':{'services':{role:{'mounts':[]} for role in self.binding['containers']}}}
        self.pins={'config':self.control,'owner':{'path':'owner','sources':{'prod':{'configurationPath':self.capture['path']}}},
            'capture':{'path':self.capture['path'],'sourceLockPath':self.lock},'target':self.target}
        self.profile={'environment':'prod','backupSourceBinding':self.binding,
            'backend':'backend','frontend':'frontend'}
        self.run=Mock(return_value='')
        self.inspect=Mock(side_effect=lambda name:{'Id':'id-'+name,'Image':'image-'+name,
            'Mounts':[],'State':{'Running':True,'Paused':False}})

    def tearDown(self):self.temp.cleanup()

    def invoke(self):
        def read(pin):
            if pin is None:return self.pins['config']
            for value in self.pins.values():
                if isinstance(value,dict) and value.get('path')==pin.get('path'):
                    return value
            raise AssertionError('unexpected pin')
        with patch.object(source,'controller',return_value=(123,{'path':'config'})), \
             patch.object(source,'checked_pin',side_effect=read), \
             patch.object(Path,'is_file',return_value=True),patch.object(Path,'is_symlink',return_value=False):
            return source.preflight(self.profile,run=self.run,inspect=self.inspect)

    def test_current_registered_source_passes_without_writes(self):
        result=self.invoke()
        self.assertEqual(result['status'],'READY')
        self.assertEqual(len(result['services']),5)
        self.run.assert_not_called()

    def test_rebuilt_registered_data_container_fails_before_stop(self):
        self.inspect.side_effect=lambda name:{'Id':'changed' if name=='minio' else 'id-'+name,
            'Image':'image-'+name,'Mounts':[],'State':{'Running':True,'Paused':False}}
        with self.assertRaisesRegex(ValueError,'IDENTITY_CHANGED:minio'):
            self.invoke()
        self.run.assert_not_called()

    def test_changed_registered_mount_fails_before_stop(self):
        self.target['replacement']['services']['minio']['mounts']=[{'Destination':'/data'}]
        with self.assertRaisesRegex(ValueError,'DATA_MOUNTS_CHANGED:minio'):
            self.invoke()
        self.run.assert_not_called()

    def test_incomplete_registered_service_inventory_fails_closed(self):
        self.target['services'].pop()
        with self.assertRaisesRegex(ValueError,'SERVICE_INVENTORY_INCOMPLETE'):
            self.invoke()
        self.inspect.assert_not_called()


if __name__=='__main__':unittest.main()
