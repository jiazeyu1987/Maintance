function remoteFailureSummary(stderr){
 const text=String(stderr);
 const engineCode=/ENGINE_SUCCESSOR_[A-Z0-9_]+/.exec(text);
 if(engineCode)return {stderrCode:engineCode[0]};
 const lines=text.split(/\r?\n/).filter(Boolean);
 const last=lines.at(-1)||'';
 const exception=/^(?:[A-Za-z_][A-Za-z0-9_]*\.)*([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?::|$)/.exec(last);
 if(exception)return {stderrCode:'REMOTE_PYTHON_EXCEPTION',remoteExceptionType:exception[1]};
 const sshText=lines.filter(line=>/^\s*ssh(?:\[\d+\])?:/i.test(line)).join('\n');
 const transport=[
  ['SSH_AUTH_FAILED',/Permission denied|Authentication failed/i],
  ['SSH_HOST_KEY_FAILED',/Host key verification failed|REMOTE HOST IDENTIFICATION HAS CHANGED/i],
  ['SSH_TIMEOUT',/Connection timed out|Operation timed out/i],
  ['SSH_RESET',/Connection reset|Broken pipe/i],
  ['SSH_UNREACHABLE',/No route to host|Could not resolve hostname|Connection refused/i]
 ];
 const found=transport.find(([,pattern])=>pattern.test(sshText));
 return {stderrCode:found?found[0]:'REMOTE_EXECUTION_FAILED'};
}

module.exports={remoteFailureSummary};
