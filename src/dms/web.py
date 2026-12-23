"""Single-user loopback evaluation server. Run with python -m dms.web."""
import argparse
import hmac
import json
import os
from .library import DeletedDocument
import re
import secrets
import sqlite3
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qsl, quote, urlsplit

from . import DocumentLibrary, Error
from . import web_views as v
from . import api
from .storage import component, location as validate_location
from .library import DestinationConflict
from .categories import CategoryError


class FormError(Error):
    """Only constant, browser-safe validation messages belong here."""


def check(condition, message):
    if not condition:
        raise FormError(message)


def explanation(error):
    # Never echo raw library or OS exceptions, which may include private paths.
    text = str(error)
    for marker, message in (
        ('Integrity failure', 'Integrity failure. The preserved file differs from its recorded fingerprint. Run Integrity before using it.'),
        ('Missing or extra original', 'Missing or unexpected original file. Run Integrity to inspect the affected document.'),
        ('Ambiguous revision', 'Ambiguous revision history. Preserve all files and inspect the library before submitting again.'),
        ('Registry mismatch', 'The registry and library disagree. Inspect the library and review CLI reconciliation.'),
        ('Unknown document', 'This registration could not be found. Select the document from Home.'),
        ('Unknown revision', 'Select an accepted revision from the document history.'),
        ('Invalid associations', 'Enter each association once, one per line.'),
        ('Reserved document name', 'The name document.json is reserved. Choose another document name.'),
        ('Unsafe component', 'Use a single filename or document name and a relative location without empty, dot or parent segments.'),
        ('Cannot enter document', 'Choose an organizational location outside existing documents.'),
        ('Symlink forbidden', 'A symbolic link prevents safe access. Run Integrity to locate it.'),
        ('Location mismatch', 'The registered location differs from the folder. Review the location before retrying.'),
    ):
        if marker in text:
            return message
    return 'The document or its metadata could not be verified. Run Integrity and review the affected registration.'


def issue_text(issue, home):
    relative = issue.removeprefix(str(home)+'/').split(': ',1)[0]
    label = relative if not relative.startswith('/') else 'Knowledge Library'
    return label + ' — ' + explanation(issue)



DOC = re.compile(r'/documents/([0-9a-f-]{36})(?:/(.*))?')
TRASH = re.compile(r'/trash/([0-9a-f-]{36})(/restore)?')
STATIC = Path(__file__).with_name('static')
ASSETS = {
    '/dms.css': 'text/css',
    '/register.js': 'text/javascript',
    '/registry.js': 'text/javascript',
    '/registry.css': 'text/css',
    '/tabulator/tabulator.min.css': 'text/css',
    '/tabulator/tabulator.min.js': 'text/javascript',
    '/tabulator/LICENSE': 'text/plain; charset=utf-8',
}


def fields(pairs):
    result = {}
    for k, value in pairs:
        check(k not in result and '\0' not in value, 'Duplicate or invalid field')
        result[k] = value
    return result


def multipart(content_type, body, folder):
    """Parse ordinary browser form data. Never use a client path as a destination."""
    check('\r' not in content_type and '\n' not in content_type, 'Invalid content type')
    msg = BytesParser(policy=default).parsebytes(
        b'Content-Type: '+content_type.encode('ascii')+b'\r\n\r\n'+body)
    check(msg.is_multipart() and not msg.defects, 'Malformed upload')
    pairs, source = [], None
    for part in msg.iter_parts():
        check(not part.is_multipart() and not part.defects and
              part.get_content_disposition() == 'form-data' and
              len(part.get_all('Content-Disposition', [])) == 1 and
              'Content-Transfer-Encoding' not in part, 'Invalid form part')
        name = part.get_param('name', header='content-disposition')
        check(name, 'Missing field name')
        data = part.get_payload(decode=True)
        if name == 'file':
            filename = component(part.get_filename())
            check(source is None and not re.search(r'[\\:\x00-\x1f\x7f]', filename)
                  and b'\\' not in next(val for k,val in part.raw_items()
                                         if k.lower() == 'content-disposition').encode('utf8','surrogateescape'),
                  'Invalid or duplicate upload filename')
            source = folder/filename
            source.write_bytes(data)
        else:
            check(part.get_filename() is None, 'Unexpected file')
            pairs.append((name, data.decode()))
    check(source is not None, 'Choose a file')
    return fields(pairs), source


def params(text):
    return fields(parse_qsl(text, keep_blank_values=True, strict_parsing=True,
                            errors='strict', max_num_fields=32))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # BaseHTTPRequestHandler logs raw targets, including accidental secrets.
        pass

    def log_request(self, code='-', size='-'):
        super().log_message('HTTP status %s', code)

    def is_api(self):
        path = self.path.partition('?')[0]
        return path == '/api' or path.startswith('/api/')

    def send_error(self, code, message=None, explain=None):
        # BaseHTTPRequestHandler dispatches unsupported verbs here.
        if code == 501 and self.is_api():
            return api.serve(self)
        return super().send_error(code, message, explain)

    def setup(self):
        super().setup()
        self.connection.settimeout(60)

    def send_body(self, body, mime='text/html; charset=utf-8', status=200, **headers):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Content-Security-Policy',
                         "default-src 'none'; style-src 'self'; script-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        for k, value in headers.items():
            self.send_header(k.replace('_','-'), value)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def problem(self, status, message):
        self.send_body(v.page(self.operation, '<p>'+v.e(message)+'</p>'), status=status)

    def handle_request(self):
        if self.is_api():
            return api.serve(self)
        auth = self.headers.get_all('Authorization', [])
        if auth and (len(auth) != 1 or not auth[0].lower().startswith('basic ')):
            return self.send_body(b'Application credentials cannot access the UI.', 'text/plain', 403)
        path = self.path.split('?',1)[0]
        self.operation = {'/':'Cannot load the registry', '/register':'Cannot register document',
                          '/trash':'Cannot inspect Trash', 'restore':'Cannot restore document',
                          '/verify':'Cannot verify the library', 'edit':'Cannot update registration',
                          'revise':'Cannot submit revision', 'relocate':'Cannot relocate document',
                          '/categories':'Cannot manage categories', 'delete':'Cannot delete document', 'download':'Cannot download revision'}.get(
                              path if path.count('/') <= 1 else path.rsplit('/',1)[-1],
                              'Cannot open document')
        self.lib = self.server.library
        self.token = self.server.token
        if self.headers.get_all('Host') != [self.server.expected_host]:
            return self.problem(403, 'Use the configured hostname and port.')
        try:
            url = urlsplit(self.path)
            check(not url.scheme and not url.netloc, 'Invalid target')
            if self.command == 'POST':
                if self.headers.get_all('Origin') != [self.server.origin]:
                    return self.problem(403, 'Invalid request origin')
                check(not url.query, 'Unexpected query')
                return self.submit(url.path)
            return self.show(url.path, params(url.query))
        except DeletedDocument:
            return self.send_body(v.page('Document deleted',
                '<p>This document was deleted or a deletion is pending. Its revisions are unavailable. '
                'Review the status in <a href="/trash">Trash</a>.</p>'), status=410)
        except DestinationConflict as exc:
            if TRASH.fullmatch(path):
                return self.problem(409, 'The destination is occupied. Nothing was overwritten. '
                                    'Return to Trash and choose a free location or resolve the conflict.')
            if exc.registered:
                message = (f'“{exc.name}” is already registered in “{exc.location}”. '
                           'Choose a different name or location. To add a revision, '
                           'open the existing document from Home and choose Submit revision.')
            else:
                message = f'A folder named “{exc.name}” already exists in “{exc.location}”. Choose another name or location.'
            self.problem(400, message)
        except (FormError, CategoryError) as exc:
            self.problem(400, str(exc))
        except Error as exc:
            if path == '/trash' or TRASH.fullmatch(path):
                return self.problem(409, 'Trash could not be verified. Reopen Trash and check Integrity '
                                    'and the recovery instructions before retrying.')
            self.problem(400, explanation(exc))
        except (ValueError, KeyError, OverflowError):
            if path == '/trash' or TRASH.fullmatch(path):
                return self.problem(409, 'Invalid Trash entry or request. Check Integrity and review Trash again.')
            self.problem(400, 'Check the form fields, document reference and revision number. Reopen the form from Home.')
        except (BrokenPipeError, ConnectionResetError):
            return
        except sqlite3.Error:
            self.problem(503, 'The registry could not be read or updated. Run Integrity and check the registry with the CLI before retrying.')
        except PermissionError:
            self.problem(503, 'Access denied. Check the evaluation account’s permissions for this library.')
        except OSError:
            if TRASH.fullmatch(path):
                return self.problem(503, 'Storage operation interrupted. Reopen Trash and check the document '
                                    'status before retrying. Check available space and permissions.')
            self.problem(503, 'Storage or transfer failed. Check available space and document history before retrying.')
        except Exception:
            self.problem(500, 'An unexpected error interrupted this operation. Check document history before retrying.')

    do_GET = do_POST = handle_request

    def restore_proof(self, item):
        return self.signature('restore:', json.dumps(item, sort_keys=True))

    def show(self, path, query):
        if path == '/trash':
            return self.send_body(v.trash(self.lib.trash_inventory()))
        trash = TRASH.fullmatch(path)
        if trash and not trash[2]:
            report = self.lib.trash_inventory()
            item = report['entries'].get(trash[1])
            if item is None:
                return self.problem(404, 'This document is no longer in Trash.')
            return self.send_body(v.trash_detail(item, self.token, self.restore_proof(item), report['blocked']))
        if path == '/categories':
            return self.send_body(v.manage_categories(self.lib.list_categories(), self.token))
        if path in ASSETS:
            return self.send_body((STATIC/path[1:]).read_bytes(), ASSETS[path])
        if path == '/':
            notice = query.get('notice','')
            if not secrets.compare_digest(self.signature('registry',notice).encode(),query.get('signature','').encode()):
                notice = ''
            return self.send_body(v.inventory(self.lib.list_documents(), query, notice, self.lib.list_categories()))
        if path == '/register':
            content = '<script defer src="/register.js"></script>'+v.upload+v.metadata({}, self.lib.list_categories())+v.destination(self.lib.list_locations())+v.note
            return self.send_body(v.page('Register document', v.form(path,self.token,content,'Register document',True)))
        if path == '/verify':
            return self.send_body(v.page('Knowledge Library integrity', v.form(
                path,self.token,'<p>Check original files and metadata independently of SQLite.</p>','Verify library')))
        match = DOC.fullmatch(path)
        if not match:
            return self.problem(404, 'Unknown page')
        key, action = match.groups()
        d, history = self.lib.document_history(key)
        if action == 'delete':
            return self.send_body(v.deletion(d,self.token,self.delete_proof(d)))
        if not action:
            notice = query.get('notice','')
            signature = query.get('signature','')
            if not secrets.compare_digest(self.signature(key, notice).encode(),signature.encode()):
                notice = ''
            return self.send_body(v.detail(d,history,notice,self.lib.list_categories()))
        if action in ('revise','edit','relocate'):
            summary = (f"<p><a href='/documents/{key}'>{v.e(d['document_name'])}</a> · "
                       f"{v.e(d['organizational_location'])} · Current revision {d['current_revision']}<br>"
                       f"{v.e(d['purpose'])}<br>UUID {key}</p>")
            if action == 'revise':
                title, controls = 'Submit revision', v.upload+v.note
            elif action == 'edit':
                title, controls = 'Edit registration', v.metadata(d, self.lib.list_categories())
            else:
                title, controls = 'Relocate document', v.destination(self.lib.list_locations())
            return self.send_body(v.page(title,summary+v.form(path,self.token,controls,title,action=='revise')))
        rev = re.fullmatch(r'revisions/([1-9][0-9]*)(/download)?', action)
        if action != 'current' and not rev:
            return self.problem(404,'Unknown operation')
        n = int(rev[1]) if rev else d['current_revision']
        data = self.lib.retrieve(key,n)
        name = history[n-1]['original_filename']
        suffix = Path(name).suffix.lower()
        if not (rev and rev[2]):
            if suffix in ('.md','.txt','.markdown'):
                return self.send_body(v.page(d['document_name'], f'<p>Revision {n} · Original filename: {v.e(name)}</p><a href="/documents/{key}">Revision history</a>'
                                              f'<pre>{v.e(data.decode("utf8","replace"))}</pre>'))
            if suffix == '.pdf' and data.startswith(b'%PDF-'):
                return self.send_body(data,'application/pdf',Content_Disposition='inline')
        self.send_body(data,'application/octet-stream',
                       Content_Disposition="attachment; filename*=UTF-8''"+quote(name,safe=''))

    def delete_proof(self, d):
        return self.signature('delete:', json.dumps(d,sort_keys=True))

    def signature(self, key, notice):
        return hmac.digest(self.server.signing_key, (key+notice).encode(), 'sha256').hex()

    def location(self, f):
        old, new = f.get('existing',''), f.get('new','')
        check(bool(old) != bool(new), 'Select one location or enter a new one')
        locations = self.lib.list_locations()
        check(not old or old in locations, 'Choose an existing location from the list.')
        check(not new or new not in locations, 'This location exists. Select it from the list and clear the new location field.')
        return old or new

    def submit(self, path):
        match = DOC.fullmatch(path)
        key, action = match.groups() if match else (None, path)
        trash = TRASH.fullmatch(path)
        if not (trash and trash[2]) and path not in ('/register','/verify','/categories') and not (
                match and action in ('revise','edit','relocate','delete')):
            return self.problem(404,'Unknown operation')
        upload = path == '/register' or action == 'revise'
        lengths = self.headers.get_all('Content-Length',[])
        check(len(lengths)==1 and re.fullmatch('[0-9]+',lengths[0]) and
              'Transfer-Encoding' not in self.headers, 'A single content length is required')
        check(len(self.headers.get_all('Content-Type',[]))==1, 'Expected a form')
        expected = 'multipart/form-data' if upload else 'application/x-www-form-urlencoded'
        check(self.headers.get_content_type()==expected,'Unexpected form encoding')
        remaining = int(lengths[0])
        body = bytearray()
        while remaining:
            block = self.rfile.read(min(65536,remaining))
            check(block,'Incomplete request')
            remaining -= len(block)
            body.extend(block)
        with TemporaryDirectory(prefix='dms-upload-') as tmp:
            if upload:
                f, source = multipart(self.headers['Content-Type'],bytes(body),Path(tmp))
            else:
                f = params(body.decode())
            if not secrets.compare_digest(f.pop('token','').encode(),self.token.encode()):
                return self.problem(403,'Invalid form token. Reload the form.')
            if trash:
                key = trash[1]
                check(f.get('confirm') == 'restore', 'Confirm restoration before continuing.')
                report = self.lib.trash_inventory()
                item = report['entries'].get(key)
                if report['blocked'] or not item or item['state'] not in ('deleted', 'restore_pending'):
                    return self.problem(409, 'Restoration unavailable. Review the status in Trash and run Integrity.')
                check(secrets.compare_digest(f.get('proof','').encode(), self.restore_proof(item).encode()),
                      'Trash entry changed or confirmation invalid. Review it again in Trash.')
                location = f.get('location') or None
                check(not location or item['state'] == 'deleted', 'Resume at the recorded destination.')
                if location:
                    try:
                        validate_location(location)
                    except Error:
                        return self.problem(400, 'Use a relative location without empty, dot or parent segments.')
                self.lib.restore_document(key, confirm=True, location=location, expected=item)
                notice = 'Document and all revisions restored.'
                return self.send_body(b'', status=303, Location=f'/documents/{key}?notice={quote(notice)}'
                                      f'&signature={self.signature(key, notice)}')
            if path == '/categories':
                operation = f['operation']
                if operation == 'create':
                    self.lib.create_category(f['name'])
                elif operation == 'rename':
                    self.lib.rename_category(f['category_id'], f['name'])
                elif operation in ('activate', 'deactivate'):
                    self.lib.set_category_active(f['category_id'], operation == 'activate')
                elif operation == 'remove':
                    self.lib.remove_category(f['category_id'], confirm=f.get('confirm') == 'remove')
                else:
                    raise FormError('Unknown category operation.')
                return self.send_body(b'', status=303, Location='/categories')
            if action == 'delete':
                d = self.lib.get_document(key)
                check(f.get('confirm') == 'delete' and secrets.compare_digest(
                    f.get('proof','').encode(), self.delete_proof(d).encode()),
                    'Deletion not confirmed or registration changed. Review the document again.')
                self.lib.delete_document(key, confirm=True, expected=d)
                message = f"Moved {d['document_name']} and all its revisions to recoverable Trash."
                signature = self.signature('registry',message)
                return self.send_body(b'',status=303,Location=f'/?notice={quote(message)}&signature={signature}')
            if path == '/verify':
                result = self.lib.verify()
                issues = result['issues']
                message = f"{result['verified']} verified · {len(issues)} issues"
                return self.send_body(v.page('Integrity results', '<p>'+message+'</p><pre>'+
                                             v.e('\n'.join(issue_text(i,self.lib.home) for i in issues))+'</pre>'))
            if path == '/register' or action == 'edit':
                check(f.get('name','').strip() and f.get('purpose','').strip(), 'Name and purpose are required')
                meta = dict(name=f['name'],purpose=f['purpose'],
                            associations=[s.strip() for s in f['associations'].splitlines() if s.strip()])
                if 'category_id' in f:
                    meta['category_id'] = f['category_id'] or None
            if path == '/register':
                d = self.lib.register(source,location=self.location(f),note=f.get('note') or None,**meta)
                key = d['document_id']
                result = "Accepted revision 1"
            elif action == 'revise':
                d = self.lib.submit_revision(key,source,f.get('note') or None)
                result = f"Accepted revision {d['current_revision']}"
            elif action == 'edit':
                updated = self.lib.update_metadata(key,**meta)
                result = 'Registration updated — '+updated['document_name']
            else:
                self.lib.relocate(key,self.location(f))
                result = 'Document relocated'
        self.send_body(b'',status=303,Location=f'/documents/{key}?notice={quote(result)}&signature={self.signature(key,result)}')


def public_origin():
    value = os.environ.get('DMS_PUBLIC_ORIGIN')
    if value is None:
        return None
    # Match the raw setting so URL parsing cannot discard controls or delimiters.
    match = re.fullmatch(r'https://([a-z0-9.-]{1,253})(?::([1-9][0-9]{0,4}))?', value)
    if match:
        hostname, port = match.groups()
        labels = hostname.split('.')
        label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
        if (all(re.fullmatch(label, part) for part in labels)
                and not re.fullmatch(r'[0-9]+|0x[0-9a-f]*', labels[-1])
                and (port is None or int(port) <= 65535)):
            return 'https://' + hostname if port == '443' else value
    raise ValueError('Invalid DMS_PUBLIC_ORIGIN. Expected https://hostname[:port] '
                     'with a lowercase DNS name and optional port 1-65535.')


def server(root, port):
    origin = public_origin()
    http = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    http.origin = origin or f'http://127.0.0.1:{http.server_port}'
    http.expected_host = http.origin.split('://', 1)[1]
    http.library = DocumentLibrary(root)
    http.token = secrets.token_urlsafe()
    http.signing_key = secrets.token_bytes(32)
    return http


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--port',type=int,default=8765)
    args = parser.parse_args()
    with server(args.root,args.port) as http:
        print(http.origin + '/',flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
