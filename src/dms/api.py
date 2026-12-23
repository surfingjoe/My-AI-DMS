"""Read-only v1 transport. Build the complete response before sending headers."""
import json
import re
import sqlite3
from urllib.parse import quote

from . import tokens
from .library import InventoryIncomplete
from .storage import Error, identity


BASE = '/api/v1/documents'
ROUTE = re.compile(BASE + r'/([^/]+)(?:/revisions/([^/]+)/content)?')
STATES = {
    'missing': (404, 'document_not_found', 'No registered document for this UUID.'),
    'revision_missing': (404, 'revision_not_found', 'Unknown revision sequence.'),
    'deletion_pending': (409, 'document_deletion_pending', 'Deletion is pending.'),
    'restore_pending': (409, 'document_restore_pending', 'Restoration is pending.'),
    'deleted': (410, 'document_deleted', 'The document is recoverably deleted.'),
}
DOCUMENT = ('document_id', 'document_name', 'purpose', 'organizational_location',
            'organizational_associations', 'registered_at', 'current_revision')
REVISION = ('document_id', 'revision_id', 'revision_sequence', 'original_filename',
            'submitted_at', 'revision_note', 'file_size', 'sha256')


def response(value, status=200, **headers):
    body = json.dumps(dict(api_version='v1', **value), ensure_ascii=False, allow_nan=False).encode()
    return body, 'application/json; charset=utf-8', status, headers


def failure(status, code, message):
    headers = {}
    if status == 401:
        headers['WWW_Authenticate'] = 'Bearer realm="DMS"'
    if status == 405:
        headers['Allow'] = 'GET'
    return response(dict(error=dict(code=code, message=message)), status, **headers)


def summary(doc, current, category):
    result = {k: doc[k] for k in DOCUMENT}
    result.update(category_id=doc.get('category_id'), category=category['name'] if category else None,
                  current_revision_id=current['revision_id'], file_size=current['file_size'],
                  sha256=current['sha256'])
    return result


def dispatch(request):
    headers = request.headers
    if headers.get_all('Host') != [request.server.expected_host]:
        return failure(403, 'invalid_host', 'Unexpected request host.')
    if not request.server.origin.startswith('https://'):
        return failure(503, 'service_unavailable', 'HTTPS origin is not configured.')
    auth = headers.get_all('Authorization', [])
    if not auth:
        return failure(401, 'authentication_required', 'A bearer credential is required.')
    match = re.fullmatch(r'Bearer +([A-Za-z0-9_-]+)', auth[0], re.I | re.ASCII)
    principal = None
    if len(auth) == 1 and match:
        try:
            principal = tokens.authenticate(request.server.library.root, match[1])
        except (Error, OSError, sqlite3.Error, ValueError, TypeError):
            return failure(503, 'service_unavailable', 'Authorization service unavailable.')
    if not principal:
        return failure(401, 'invalid_token', 'Invalid or inactive credential.')
    if request.command != 'GET':
        return failure(405, 'method_not_allowed', 'Only GET is supported.')
    path = request.path
    if ('?' in path or '#' in path or 'Transfer-Encoding' in headers
            or headers.get_all('Content-Length', []) not in ([], ['0'])):
        return failure(400, 'invalid_request', 'Query parameters and request bodies are unsupported.')
    route = ROUTE.fullmatch(path)
    if path == BASE:
        permission = 'documents:list'
    elif route:
        permission = 'revisions:read' if route[2] else 'documents:read'
    else:
        return failure(404, 'endpoint_not_found', 'Unknown endpoint.')
    if permission not in principal[1]:
        return failure(403, 'insufficient_permission', 'Permission denied.')

    library = request.server.library
    if path == BASE:
        pairs, catalog = library.strict_inventory(with_categories=True)
        docs = [summary(d, r, catalog.get(d.get('category_id'))) for d, r in pairs]
        return response(dict(complete=True, document_count=len(docs), documents=docs))

    key, number = route.groups()
    try:
        if identity(key) != key:
            raise ValueError
    except (ValueError, Error):
        return failure(400, 'invalid_document_id', 'Use a canonical lowercase UUID.')
    if number is not None:
        if not re.fullmatch('[1-9][0-9]{0,18}', number) or int(number) > 2**63 - 1:
            return failure(400, 'invalid_revision_sequence', 'Use a positive signed 64-bit decimal sequence.')
        sequence = int(number)
    else:
        sequence = None
    state, result = library.read_active(key, sequence)
    if state != 'active':
        return failure(*STATES[state])
    doc, history, category, data = result
    if sequence is not None:
        revision = history[sequence-1]
        filename = quote(revision['original_filename'], safe='')
        return data, 'application/octet-stream', 200, {
            'Content_Disposition': "attachment; filename*=UTF-8''"+filename,
            'X_DMS_Revision_ID': revision['revision_id'],
            'X_DMS_SHA256': revision['sha256'],
        }
    detail = summary(doc, history[doc['current_revision']-1], category)
    detail['revisions'] = [{k: r[k] for k in REVISION} for r in history]
    return response(detail)


def serve(request):
    try:
        reply = dispatch(request)
    except InventoryIncomplete:
        reply = failure(503, 'inventory_incomplete', 'Cannot establish complete inventory.')
    except (Error, ValueError, TypeError, AttributeError, KeyError, RecursionError):
        reply = failure(500, 'integrity_failure', 'Document integrity could not be established.')
    except (OSError, sqlite3.Error):
        reply = failure(503, 'service_unavailable', 'Storage service unavailable.')
    except Exception:
        reply = failure(500, 'internal_error', 'Unable to complete request.')
    body, mime, status, headers = reply
    try:
        request.send_body(body, mime, status, **headers)
    except (BrokenPipeError, ConnectionResetError):
        request.close_connection = True
