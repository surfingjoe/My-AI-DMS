from pathlib import Path
import hashlib
import json

base = Path(__file__).parent/'fixtures'
files = [base/f'{n}'/name for n,name in enumerate(
    ['Project Context.md','Project Context.md','Project Context v1.1.md',
     'Requirements.md','Reference.pdf','revision.json'])]


def pdf():
    stream = b'BT /F1 12 Tf 40 120 Td (Synthetic reference) Tj ET'
    parts = [b'<< /Type /Catalog /Pages 2 0 R >>',
             b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',
             b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
             b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
             b'<< /Length %d >>\nstream\n'%len(stream)+stream+b'\nendstream']
    data = b'%PDF-1.4\n%\xff\xff\xff\xff\n'
    xref = b'xref\n0 6\n0000000000 65535 f \n'
    for n,obj in enumerate(parts,1):
        xref += b'%010d 00000 n \n'%len(data)
        data += b'%d 0 obj\n'%n + obj + b'\nendobj\n'
    return data+xref+b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n'%len(data)


if __name__ == '__main__':
    manifest = []
    for f,data in zip(files,[b'# Test Project Context\nVersion 1.0\nInitial\n',
                            b'# Test Project Context\nVersion 1.0\nUpdated\n',
                            b'# Test Project Context\nVersion 1.1\nExpanded\n',
                            b'# Test Project Requirements\nVersion 1.0\n',pdf(),b'{"synthetic":true}']):
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(data)
        manifest.append(dict(filename=f.name,size=len(data),sha256=hashlib.sha256(data).hexdigest()))
    (base/'manifest.json').write_text(json.dumps(manifest,indent=2))
