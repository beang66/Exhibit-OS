from pathlib import Path
import zipfile,json
base=Path(r'C:\myproject\Exhibit-OS-Spatial-Studio\docs\design\product-ui-v1\pilot-ces2027-hyundai-20261202')
out=Path(r'C:\Users\JB\AppData\Local\Temp\hyundai-ces2027-review-package.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(base.iterdir()):
        if p.is_file() and p.name not in ('browser-tab.json','hyundai-ces2027-persisted-model.json'):
            z.write(p,'hyundai-ces2027-review/'+p.name)
print(json.dumps({'path':str(out),'bytes':out.stat().st_size,'files':len(zipfile.ZipFile(out).namelist())}))
