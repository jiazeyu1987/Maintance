"""Explicit integration check using an existing image and a disposable offline JVM.

No business services or database are started. Run with --image, --jar, --evidence.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import uuid

from build_artifact_guard import run_offline_probe, verify_backend_image
from offline_probe_diagnostics import ProbeEvidence


class Executor:
    def run(self, command, timeout=120):
        result = subprocess.run(command, capture_output=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError('Integration command failed: '+command[0])
        return result.stdout


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('image','jar','evidence'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    root=Path(args.evidence).resolve()
    root.mkdir(parents=True,exist_ok=True)
    executor=Executor()
    image=executor.run(['docker','image','inspect','--format','{{.Id}}',args.image]).decode().strip()
    identity='probe-diagnostics-'+uuid.uuid4().hex
    normal=verify_backend_image(executor,{'id':identity,'releaseTag':'diagnostic-only'},
        {'id':image},Path(args.jar),root/'normal')
    normal_proof=json.loads(Path(normal['diagnosticEvidence']).read_text(encoding='utf-8'))
    assert normal_proof['containerExitCode']==3
    assert normal_proof['cleanup']['status']=='passed'
    assert normal_proof['collection']['stateAtCompletion']['state']['Running'] is False
    # This JVM intentionally remains alive beyond the real 45-second wait budget.
    with tempfile.TemporaryDirectory(prefix='java-timeout-',dir=root) as directory:
        source=Path(directory)/'TimeoutProbe.java'
        source.write_text('public class TimeoutProbe { public static void main(String[] a) throws Exception {'
            'System.out.println("PROBE_PHASE waiting-for-diagnostic");'
            'System.err.println("password=diagnostic-sentinel-do-not-retain");'
            'Thread.sleep(180000); }}',encoding='utf-8')
        executor.run(['javac','--release','17',str(source)])
        probe=executor.run(['docker','create','--network','none','--read-only','--cap-drop','ALL',
            '--security-opt','no-new-privileges','--mount','type=bind,src='+directory+',dst=/diagnostic,readonly',
            '--entrypoint','java',image,'-cp','/diagnostic','TimeoutProbe']).decode().strip()
        evidence=ProbeEvidence(root/'real-timeout-diagnostics.json',probe,
                               {'imageId':image,'operationId':identity,'releaseTag':'diagnostic-only'})
        trace={}
        try:
            try:
                run_offline_probe(probe,trace,evidence)
            except ValueError as error:
                assert 'wait timed out' in str(error), str(error)
                evidence.failure(error,trace)
            else:
                raise AssertionError('Expected actual wait timeout')
            proof=json.loads(evidence.path.read_text(encoding='utf-8'))
            assert proof['collection']['stateBefore']['state']['Running'] is True
            assert proof['collection']['threadSignal']['status']=='passed'
            assert proof['collection']['programOutput']['threadDumpObserved'] is True
            output=proof['collection']['programOutput']['stdout']+proof['collection']['programOutput']['stderr']
            assert 'TimeoutProbe.main' in output and 'TIMED_WAITING' in output
            assert 'diagnostic-sentinel-do-not-retain' not in json.dumps(proof)
            assert proof['collection']['stateAfter']['state']['Running'] is True
        finally:
            executor.run(['docker','rm','--force',probe],timeout=30)
            evidence.data['cleanup']={'status':'passed'}
            evidence.event('cleanup','passed')
        gone=subprocess.run(['docker','inspect',probe],capture_output=True,timeout=10)
        assert gone.returncode!=0
    summary=dict(status='passed',imageId=image,normalExit=3,actualWaitTimeout=45,
        threadDumpObserved=True,mainThread='TIMED_WAITING in TimeoutProbe.main',
        sensitiveSentinelRetained=False,ownedContainerRemoved=True,
        normalEvidence=normal['diagnosticEvidence'],timeoutEvidence=str(evidence.path))
    (root/'result.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__': main()
