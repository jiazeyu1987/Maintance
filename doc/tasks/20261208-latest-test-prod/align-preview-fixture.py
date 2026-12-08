from pathlib import Path
p=Path('C:/SpugHandoff/release/app-latest-1208/IntRuoyiBackend/yudao-module-dcc/src/test/java/cn/iocoder/yudao/module/dcc/service/file/DccControlledFilePreviewProtectionTest.java')
s=p.read_text(encoding='utf-8')
s=s.replace('import cn.iocoder.yudao.module.dcc.service.token.DccViewerTokenPayload;', 'import cn.iocoder.yudao.module.dcc.service.token.DccViewerTokenPayload;\nimport cn.iocoder.yudao.module.dcc.service.token.DccPreviewSourceIdentity;')
s=s.replace('void readPreviewFile_missingViewerTokenOrContextFields_failsClosedBeforeStorageRead() throws Exception {', 'void readPreviewFile_missingViewerTokenOrContextFields_failsClosedBeforeStorageRead() throws Exception {\n        stubReadableFile();')
s=s.replace('verifyNoInteractions(controlledFileMapper, accessEventMapper, watermarkTraceMapper, viewerTokenService,', 'verifyNoInteractions(accessEventMapper, watermarkTraceMapper, viewerTokenService,')
s=s.replace('viewerTokenService.verify(eq(VIEWER_TOKEN), any(DccViewerTokenExpectedContext.class))', 'viewerTokenService.verifySourceBound(eq(VIEWER_TOKEN), any(DccViewerTokenExpectedContext.class), any(DccPreviewSourceIdentity.class))')
s=s.replace('verify(viewerTokenService).verify(eq(VIEWER_TOKEN), contextCaptor.capture());', 'verify(viewerTokenService).verifySourceBound(eq(VIEWER_TOKEN), contextCaptor.capture(),\n                eq(new DccPreviewSourceIdentity(PUBLISHED_FILE_ID, 1L, "dcc/published/spec.pdf", "spec.pdf", "application/pdf", 3L)));')
s=s.replace('inOrder.verify(viewerTokenService).verify(eq(VIEWER_TOKEN), any(DccViewerTokenExpectedContext.class));', 'inOrder.verify(viewerTokenService).verifySourceBound(eq(VIEWER_TOKEN), any(DccViewerTokenExpectedContext.class), any(DccPreviewSourceIdentity.class));')
s=s.replace('assertEquals("CONTROLLED_PREVIEW", expectedContext.purpose());', 'assertEquals(bodyReadPurpose(), expectedContext.purpose());')
s=s.replace('.type("application/pdf")', '.type("application/pdf")\n                .size(3L)')
s=s.replace('.id(ACCESS_EVENT_ID)\n', '.id(ACCESS_EVENT_ID)\n                .tenantId(TENANT_ID)\n')
s=s.replace('.purpose("CONTROLLED_PREVIEW")', '.purpose(bodyReadPurpose())')
s=s.replace('private void assertTokenError(ErrorCode errorCode) {', 'private void assertTokenError(ErrorCode errorCode) {\n        stubBinaryFile();')
s=s.replace('    private Object findProperty', '''    private String bodyReadPurpose() {
        return new DccControlledFileBodyReadContext(DccControlledFileBodyReadContext.Intent.DAILY,
                FILE_ID.toString(), VERSION_NO, null, null, null).purpose();
    }

    private Object findProperty''')
p.write_text(s,encoding='utf-8')
assert p.read_text(encoding='utf-8')==s
