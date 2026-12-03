"""Make the extracted ScriptText compilable (everything except defaultproperties, see gen_defaults.py):
 - puts back the `include lines that ScriptText replaced by blank lines (same line numbers);
 - copies the stock UDK macro files those lines and the packages' Globals.uci need, checked by SHA-256;
 - writes MMH7Game\\Globals.uci, whose original is not shipped.
Usage: python -I finish_src.py <Src root> <UDK Development\\Src>"""
import hashlib, os, shutil, sys

GS, HTTP = r'`include(Engine\Classes\GameStats.uci);', r'`include(Engine\Classes\HttpStatusCodes.uci)'
INCLUDES = [  # (file, line, text) as in the original sources
    ('Engine/Classes/GameplayEvents.uc', 10, GS + '\t'),
    ('Engine/Classes/GameplayEventsWriter.uc', 9, GS),
    ('Engine/Classes/GameplayEventsWriterBase.uc', 10, GS),
    ('Engine/Classes/HttpResponseInterface.uc', 12, '`include(HttpStatusCodes.uci)'),
    ('GameFramework/Classes/GameStatsAggregator.uc', 9, GS),
    ('IpDrv/Classes/McpClashMobManager.uc', 8, HTTP),
    ('IpDrv/Classes/McpGroupsManager.uc', 9, HTTP),
    ('IpDrv/Classes/McpGroupsManagerV3.uc', 9, HTTP),
    ('IpDrv/Classes/McpMessageManager.uc', 12, HTTP),
    ('IpDrv/Classes/McpMessageManagerV3.uc', 9, HTTP),
    ('IpDrv/Classes/McpServerTimeManager.uc', 8, HTTP),
    ('IpDrv/Classes/McpServerTimeManagerV3.uc', 8, HTTP),
    ('IpDrv/Classes/McpUserCloudFileDownload.uc', 14, HTTP + ';'),
    ('IpDrv/Classes/McpUserInventoryManager.uc', 8, HTTP),
    ('IpDrv/Classes/OnlineImageDownloaderWeb.uc', 8, HTTP),
    ('IpDrv/Classes/OnlineTitleFileDownloadWeb.uc', 11, HTTP + '; '),
    ('WinDrv/Classes/FacebookWindows.uc', 12, HTTP),
]
# Texture.uc also included PixelFormatEnum.uci, but its ScriptText already has that file's content inline.

UDK_FILES = {  # stock UDK (UDK-2015-02) files, unchanged in Heroes VII
    'Core/Globals.uci': '90d88a607e367971923f11a3c8a94170e4abbca64c6f25bb65daf359ac147025',
    'GameFramework/Globals.uci': '12941bdf02ce7520f0f9f38a34d255cac2320866b012bb1fd1f689213ea54f7c',
    'OnlineSubsystemSteamworks/Globals.uci': 'a0c05660a398411958832035bf2e9fdf610d61cc618dc87f85c401740535efd9',
    'Engine/Classes/GameStats.uci': '775cd1b2a2775603e33b83d663b2941bc8e631d95d3abbd968f81cf1b0aa538f',
    'Engine/Classes/HttpStatusCodes.uci': '3051f7eec38f40f4f13696bc08bfd5570f8353c14d4b090ba60905e50bd6ea60',
}

# The shipped bytecode has no trace of the H7 debug-log macros, so they expand to nothing; `Localize compiles to the
# same call the shipped bytecode makes.
H7_GLOBALS = ['/** MMH7Game macros, reconstructed (the original Globals.uci is not shipped). */',
              "`define Localize(section,key,pkg) class'H7Loca'.static.LocalizeSave(`key, `section)"] + \
    ['`define %s(msg,cond,tag)' % m for m in ('LOG_AI LOG_ADVEN LOG_GUI LOG_MINIMAP LOG_MP LOG_TOWN datawarn log_cam '
                                               'log_dui log_eui log_gui log_loadsave log_lui log_pui log_story log_uss').split()] + \
    ['`define gamelog(msg,cat,tag)']

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    src, udk = sys.argv[1:]
    for rel, line, text in INCLUDES:
        p = os.path.join(src, rel); t = open(p, 'rb').read().decode('latin-1'); nl = '\r\n' if '\r\n' in t else '\n'
        L = t.split(nl)
        if L[line - 1].strip(): sys.exit('%s line %d is not blank: unexpected source version' % (rel, line))
        L[line - 1] = text; open(p, 'wb').write(nl.join(L).encode('latin-1'))
    for rel, sha in UDK_FILES.items():
        a = os.path.join(udk, rel)
        if not os.path.exists(a): sys.exit('missing %s - pass the Development\\Src folder of a UDK-2015-02 install' % a)
        if hashlib.sha256(open(a, 'rb').read()).hexdigest() != sha: sys.exit('%s differs from UDK-2015-02' % a)
        shutil.copyfile(a, os.path.join(src, rel))
    open(os.path.join(src, 'MMH7Game', 'Globals.uci'), 'wb').write(('\r\n'.join(H7_GLOBALS) + '\r\n').encode('latin-1'))
    print('%d `include lines restored, %d UDK files copied, MMH7Game\\Globals.uci written' % (len(INCLUDES), len(UDK_FILES)))
