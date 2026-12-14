"""Only combine the rebuilt UI with pinned originals. No signing or device access."""
import zipfile as z, hashlib, io, plistlib, copy, json
from pathlib import Path as P
BASE='Payload/LiveContainer.app/'
BINARY=BASE+'Frameworks/LiveContainerSwiftUI.framework/LiveContainerSwiftUI'
SHA='b0f53e8934df325970e9b6ff52932a43b585c424'
ART={
 '14640972615':('LiveContainer+SideStore.ipa','4d139faad3aeec08c79939ec14d99828213471ea51a765ff694aa57389d19194'),
 '14639883387':('LiveContainer.ipa','2c2a1358026e9673c9fecaea2755c3e82f7d11459bf6b680319f178bd59cc603')}
def h(data):return hashlib.sha256(data).hexdigest()
def check(ok,reason):
 if not ok:raise SystemExit(reason)
def original(folder,k):
 name,expected=ART[k];data=(folder/(k+'.zip')).read_bytes();check(h(data)==expected,'Unexpected upstream artifact')
 with z.ZipFile(io.BytesIO(data)) as arc:
  check(arc.namelist()==[name],'Unexpected files');raw=arc.read(name)
 with z.ZipFile(io.BytesIO(raw)) as ipa:
  check(ipa.testzip() is None and len(ipa.namelist())==len(set(ipa.namelist())),'Damaged input')
  info=plistlib.loads(ipa.read(BASE+'Info.plist'))
  check(info['CFBundleIdentifier']=='com.kdt.livecontainer' and info['LCVersionInfo']=='Release (main/b0f53e8)' and info['CFBundleShortVersionString']==info['CFBundleVersion']=='3.8.14' and str(info['DTXcode'])=='2720','Version mismatch')
  combo='+' in name
  check((BASE+'Frameworks/SideStoreApp.framework/Info.plist' in ipa.namelist())==combo,'Embedded store mismatch')
  for ext in ['LiveProcess','ShareExtension','LaunchAppExtension']+(['LiveWidgetExtension'] if combo else []):
   check(BASE+'PlugIns/'+ext+'.appex/Info.plist' in ipa.namelist(),'Missing extension')
  check(BINARY in ipa.namelist(),'Missing UI')
 return raw

def verify(raw,output,ui):
 with z.ZipFile(io.BytesIO(raw)) as a,z.ZipFile(output) as b:
  check(b.namelist()==a.namelist() and b.testzip() is None,'Layout changed')
  check([n for n in a.namelist() if a.read(n)!=b.read(n)]==[BINARY],'Only the UI binary may change')
  check(b.read(BINARY)==ui,'UI readback failed')

def assemble(folder,out):
 ui=(out/'LiveContainerSwiftUI').read_bytes();check(b'LC.ForegroundDisplay.local.v2' in ui and ui[:4]==bytes.fromhex('cffaedfe') and ui[4:8]==bytes.fromhex('0c000001'),'Missing patch or wrong architecture')
 rec={'source':SHA,'ui':h(ui),'status':'unsigned; fresh authorized signing required','outputs':{}}
 for k,(name,digest) in ART.items():
  f=folder/(k+'.zip')
  if not f.exists() or not f.stat().st_size:
   print('No access to upstream artifact; retain UI for local assembly',k);continue
  raw=original(folder,k);target=out/(name[:-4]+'-3.8.14-Foreground-UNSIGNED.ipa');temp=target.with_suffix('.incomplete')
  with z.ZipFile(io.BytesIO(raw)) as a,z.ZipFile(temp,'x') as b:
   for info in a.infolist():b.writestr(copy.copy(info),ui if info.filename==BINARY else a.read(info))
  verify(raw,temp,ui);temp.rename(target);rec['outputs'][target.name]=dict(official=h(raw),candidate=h(target.read_bytes()))
 (out/'receipt.json').write_text(json.dumps(rec,indent=2)+'\n')
if __name__=='__main__':assemble(P('.'),P('out'))
