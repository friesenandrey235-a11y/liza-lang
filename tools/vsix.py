"""Build the offline Liza extension from the working tree, using only Python."""
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
EDITOR = ROOT / "editors/liza-language"
meta = json.loads((EDITOR / "package.json").read_text())
version = meta["version"]
target = ROOT / "dist" / f"liza-language-{version}.vsix"
target.parent.mkdir(exist_ok=True)
manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata>
<Identity Language="ru-RU" Id="{meta['name']}" Version="{version}" Publisher="{meta['publisher']}"/>
<DisplayName>Liza · Developing Lab</DisplayName>
<Description>Liza language tools and runtime for Python 3.10+</Description>
<Categories>Programming Languages</Categories>
<Properties>
<Property Id="Microsoft.VisualStudio.Code.Engine" Value="{meta['engines']['vscode']}"/>
<Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="workspace"/>
</Properties>
</Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
<Dependencies/>
<Assets>
<Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
</Assets>
</PackageManifest>"""
files = {"extension.vsixmanifest": manifest.encode(),
         "extension/LICENSE.txt": (ROOT / "LICENSE").read_bytes()}
for base, prefix, suffixes in [(EDITOR, "extension/", {".js",".json",".py"}),
                               (ROOT / "liza", "extension/runtime/liza/", {".py",".liza",".http"})]:
    for path in base.rglob("*"):
        if path.is_file() and path.suffix in suffixes and "node_modules" not in path.parts:
            files[prefix + path.relative_to(base).as_posix()] = path.read_bytes()
types = {Path(n).suffix[1:] for n in files}
xml = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
for ext in sorted(types):
    mime = {"vsixmanifest":"text/xml","json":"application/json","js":"application/javascript"}.get(ext,"text/plain")
    xml += f'<Default Extension="{ext}" ContentType="{mime}"/>'
files["[Content_Types].xml"] = (xml + "</Types>").encode()
with ZipFile(target, "w") as archive:
    for name, data in sorted(files.items()):
        archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
print(target)
