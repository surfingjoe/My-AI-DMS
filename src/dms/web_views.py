"""HTML presentation only. All metadata and user input are escaped."""
from html import escape as e


def page(title, body, *, registry=False):
    assets = """<link rel="stylesheet" href="/tabulator/tabulator.min.css">
<link rel="stylesheet" href="/registry.css">
<script defer src="/tabulator/tabulator.min.js"></script>
<script defer src="/registry.js"></script>""" if registry else ''
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · My-AI</title><link rel="stylesheet" href="/dms.css">{assets}
<header><nav><strong>My-AI <small>Evaluation</small></strong>
<a href="/">Home</a><a href="/register">Register document</a>
<a href="/trash">Trash</a><a href="/categories">Manage Categories</a><a href="/verify">Integrity</a></nav></header>
<main><h1>{e(title)}</h1>{body}</main></html>"""


def select(name, label, options, value='', placeholder='All'):
    items = ''.join(f'<option {"selected" if v == value else ""}>{e(v)}</option>'
                    for v in sorted(options))
    return f'<label>{label}<select name="{name}"><option value="">{placeholder}</option>{items}</select></label>'


def registry_table(columns, rows, total, empty):
    count = f'{len(rows)} of {total} documents'
    if not rows:
        return f'<p role="status">{count}</p><section class="empty"><h2>{empty}</h2></section>'
    headings = ''.join(f'<th scope="col" data-field="{field}">{title}</th>' for field, title in columns)
    return f"""<div class="registry-tools">
    <div><span class="count">{count}</span><span id="position" aria-live="polite"></span></div>
    <div id="pager" hidden></div></div>
    <div id="grid"></div>
    <section id="fallback"><table><thead><tr>{headings}</tr></thead>
    <tbody>{''.join(rows)}</tbody></table></section>"""


def inventory(docs, query, notice, catalog):
    category = query.get('category_id', '')
    search = query.get('q', '')
    loc = query.get('location', '')
    assoc = query.get('association', '')
    locations = {d['organizational_location'] for d in docs}
    associations = {a for d in docs for a in d['organizational_associations']}
    filters = f"""<form class="row filters"><label>Name or purpose<input placeholder="Search documents" type="search" name="q" value="{e(search)}"></label>
    {select('location','Location',locations,loc)}
    {select('association','Association',associations,assoc)}
    {category_select(catalog, category, filtering=True)}
    <div class="actions"><button>Filter</button><a href="/">Clear</a></div></form>"""
    rows = []
    for d in sorted(docs, key=lambda d: d['document_name'].casefold()):
        if (category and category != d.get('category_id', 'unclassified') or
                loc and loc != d['organizational_location'] or
                assoc and assoc not in d['organizational_associations'] or
                search.casefold() not in (d['document_name']+' '+d['purpose']).casefold()):
            continue
        rows.append(f"""<tr><td><a href="/documents/{d['document_id']}">{e(d['document_name'])}</a>
        <div>{e(d['purpose'])}</div></td><td>{e(category_label(d, catalog))}</td><td>{e(d['organizational_location'])}</td>
        <td>{e(' · '.join(d['organizational_associations'])) or '—'}</td>
        <td>{d['current_revision']}</td><td>{e(d['registered_at'][:10])}</td></tr>""")
    columns = [('name', 'Document'), ('category', 'Category'), ('location', 'Location'),
               ('associations', 'Associations'), ('revision', 'Revision'), ('registered', 'Registered')]
    empty = 'No matching documents' if docs else 'No documents registered'
    status = f'<p role="status">{e(notice)}</p>' if notice else ''
    return page('Document registry', status + filters + registry_table(columns, rows, len(docs), empty)
                + '<p><a class="button" href="/register">Register document</a></p>', registry=True)


def form(path, token, fields, action, upload=False):
    enc = 'enctype="multipart/form-data"' if upload else ''
    return f"""<form method="post" action="{path}" {enc}>
    <input type="hidden" name="token" value="{token}">{fields}<button>{action}</button></form>"""


def metadata(d, catalog):
    associations = '\n'.join(d.get('organizational_associations', []))
    return f"""<label>Document name<input required name="name" value="{e(d.get('document_name',''))}"></label>
    <label>Purpose<textarea required name="purpose">{e(d.get('purpose',''))}</textarea></label>
    {category_select(catalog, d.get('category_id', ''))}
    <label>Associations · optional, one per line<textarea name="associations">{e(associations)}</textarea></label>"""


def destination(locations):
    return select('existing','Choose an existing location',locations,placeholder='Select a location') + """
    <label>Or create a new location<input name="new" placeholder="Projects/Example"></label>"""


upload = '<label>Original file<input required type="file" name="file"></label>'
note = '<label>Revision note · optional<textarea name="note"></textarea></label>'


def detail(d, history, notice, catalog):
    path = '/documents/'+d['document_id']
    n = d['current_revision']
    rows = ''
    for r in reversed(history):
        i = r['revision_sequence']
        url = f'{path}/revisions/{i}'
        rows += f"""<tr><td>{i} {'<b>Current</b>' if i == n else ''}</td>
        <td>{e(r['submitted_at'])}</td><td>{e(r['original_filename'])}
        <div><strong class="note">Revision note</strong> {e(r['revision_note'] or 'None supplied')}</div><details><summary>File details</summary>
        {r['file_size']} bytes · {e(r['revision_id'])}<br>SHA-256 {e(r['sha256'])}</details></td>
        <td><a href="{url}">View</a> · <a href="{url}/download">Download</a></td></tr>"""
    return page(d['document_name'], f"""<p role="status">{e(notice)}</p>
    <p>{e(d['purpose'])}</p><dl><dt>Registered name</dt><dd>{e(d['document_name'])}</dd><dt>Location</dt><dd>{e(d['organizational_location'])}</dd>
    <dt>Category</dt><dd>{e(category_label(d, catalog))}</dd>
    <dt>Associations</dt><dd>{e(' · '.join(d['organizational_associations'])) or 'None'}</dd>
    <dt>Registered</dt><dd>{e(d['registered_at'])}</dd>
    <dt>Permanent link</dt><dd><a href="{path}">urn:uuid:{d['document_id']}</a></dd></dl>
    <p class="row"><a class="button" href="{path}/current">View current · {n}</a>
    <a href="{path}/revisions/{n}/download">Download current</a>
    <a href="{path}/revise">Submit revision</a><a href="{path}/edit">Edit registration</a>
    <a href="{path}/relocate">Relocate</a><a class="danger" href="{path}/delete">Delete Document</a></p><h2>Revision history</h2>
    <section><table><tr><th>Revision</th><th>Submitted</th><th>Original filename &amp; revision note</th><th>Access</th></tr>
    {rows}</table></section><p>Unsupported preview formats download automatically.</p>""")

def deletion(d, token, proof):
    path = '/documents/'+d['document_id']
    return page('Delete Document', f"""<dl>
    <dt>Document</dt><dd>{e(d['document_name'])}</dd>
    <dt>Location</dt><dd>{e(d['organizational_location'])}</dd>
    <dt>Revisions</dt><dd>{len(d['accepted_revision_ids'])}</dd>
    <dt>UUID</dt><dd>{d['document_id']}</dd></dl>
    <p>The entire registration and all revisions will move to recoverable Trash.
    The document will disappear from search and its links will stop serving files.
    Review and restore it from Trash.</p>
    <form class="row" method="post" action="{path}/delete">
    <input type="hidden" name="token" value="{token}">
    <input type="hidden" name="proof" value="{proof}">
    <a href="{path}">Cancel</a>
    <button class="danger" name="confirm" value="delete">Delete</button></form>""")


def category_label(doc, catalog):
    if 'category_id' not in doc:
        return 'Unclassified'
    item = catalog[doc['category_id']]
    return item['name'] + ('' if item['active'] else ' (inactive)')


def category_select(catalog, selected='', *, filtering=False):
    options = ['<option value="">All categories</option>'] if filtering else []
    empty = 'unclassified' if filtering else ''
    options.append(f'<option value="{empty}" {"selected" if selected == empty else ""}>Unclassified</option>')
    for key, item in sorted(catalog.items(), key=lambda pair: pair[1]['name'].casefold()):
        if filtering or item['active'] or key == selected:
            label = category_label({'category_id': key}, catalog)
            options.append(f'<option value="{key}" {"selected" if key == selected else ""}>{e(label)}</option>')
    return '<label>Category<select name="category_id">'+''.join(options)+'</select></label>'


def manage_categories(catalog, token):
    def controls(fields, action, label, key=''):
        hidden = f'<input type="hidden" name="operation" value="{action}">'
        if key:
            hidden += f'<input type="hidden" name="category_id" value="{key}">'
        return form('/categories', token, hidden+fields, label)

    body = ['<p>Renaming updates the label on all linked documents. Deactivating keeps existing assignments.</p>',
            controls('<label>New category<input name="name" required maxlength="100"></label>', 'create', 'Create category')]
    for key, item in sorted(catalog.items(), key=lambda pair: pair[1]['name'].casefold()):
        name = e(item['name'])
        state = 'Active' if item['active'] else 'Inactive'
        action = 'deactivate' if item['active'] else 'activate'
        body.append(f'<section class="category"><h2>{name} · {state}</h2>')
        body.append(controls(f'<label>Category name<input name="name" value="{name}" required maxlength="100"></label>',
                             'rename', 'Rename', key))
        body.append(controls('', action, action.capitalize(), key))
        body.append(controls('<label><input type="checkbox" name="confirm" value="remove" required> '
                             'Confirm removal of this unused category</label>', 'remove', 'Remove', key))
        body.append('</section>')
    return page('Manage Categories', ''.join(body))


TRASH_STATES = {
    'deleted': 'Recoverable',
    'deletion_pending': 'Deletion pending',
    'restore_pending': 'Restoration pending',
    'integrity_error': 'Integrity problem',
}
TRASH_WARNING = ('<p role="alert">Restoration is blocked. Run Integrity and review the registry '
                 'with the local recovery procedure before retrying.</p>')


def trash_category(item):
    category = item['category']
    if category is None:
        return 'Unclassified'
    return category['name'] + ('' if category['active'] else ' (inactive)')


def trash(report):
    rows = []
    for key, item in report['entries'].items():
        doc = item.get('document')
        name = e(doc['document_name']) if doc else 'Unverified document'
        category = e(trash_category(item)) if doc else '—'
        count = len(item['revisions']) if doc else '—'
        state = TRASH_STATES[item['state']]
        location = e(item['original_location']) if doc else '—'
        rows.append(f"""<tr><td><a href="/trash/{key}">{name}</a><div>{key}</div></td>
        <td>{category}</td><td>{location}</td><td>{count}</td>
        <td>{e(item.get('deleted_at', '—'))}</td><td>{state}</td></tr>""")
    warning = TRASH_WARNING if report['blocked'] else ''
    columns = [('name', 'Document'), ('category', 'Category'), ('location', 'Original location'),
               ('revision', 'Revisions'), ('deleted', 'Deleted'), ('state', 'Status')]
    intro = '<p>Open a document to inspect its history and review restoration.</p>' if rows else ''
    return page('Trash', warning + intro + registry_table(columns, rows, len(rows), 'Trash is empty.'),
                registry=True)


def trash_detail(item, token, proof, blocked):
    key = item['document_id']
    state = item['state']
    status = TRASH_STATES[state]
    if state == 'integrity_error':
        return page(status, f'<p>Cannot verify Trash entry {key}.</p>'+TRASH_WARNING)
    d = item['document']
    associations = ''.join(f'<li>{e(a)}</li>' for a in d['organizational_associations'])
    rows = []
    for r in reversed(item['revisions']):
        n = r['revision_sequence']
        current = ' · Current' if n == d['current_revision'] else ''
        note = r['revision_note']
        text = 'None supplied' if note is None else e(note) or '(empty)'
        rows.append(f"""<tr><td>{n}{current}</td><td>{e(r['submitted_at'])}</td>
        <td>{e(r['original_filename'])}<div>Revision note · {text}</div>
        <div>UUID · {e(r['revision_id'])}</div><div>{r['file_size']} bytes</div>
        <div>SHA-256 · {e(r['sha256'])}</div></td></tr>""")
    body = f"""<p><a href="/trash">Back to Trash</a> · {status}</p>
    <dl><dt>UUID</dt><dd>{key}</dd><dt>Purpose</dt><dd>{e(d['purpose'])}</dd>
    <dt>Category</dt><dd>{e(trash_category(item))}</dd>
    <dt>Associations</dt><dd>{'<ul>'+associations+'</ul>' if associations else 'None'}</dd>
    <dt>Original location</dt><dd>{e(item['original_location'])}</dd>
    <dt>Registered</dt><dd>{e(d['registered_at'])}</dd>
    <dt>Deletion recorded</dt><dd>{e(item['deleted_at'])}</dd></dl>
    <h2>Revision history</h2><section><table><tr><th>Revision</th><th>Submitted</th>
    <th>Original file and integrity</th></tr>{''.join(rows)}</table></section>"""
    if blocked:
        body += TRASH_WARNING
    elif state == 'deletion_pending':
        body += '<p>Deletion is incomplete. Use the local verification and reconciliation procedure before restoring.</p>'
    else:
        resume = state == 'restore_pending'
        label = 'Resume restoration' if resume else 'Restore document'
        fields = f'<input type="hidden" name="proof" value="{proof}">'
        fields += f'<p>Restore all revisions under the original UUID to {e(item["destination"])}.</p>'
        if not resume:
            fields += ('<label>Alternate location (optional)<input name="location" placeholder="Projects/Recovered">'
                       '</label><p>Leave blank to use the original location. Existing documents cannot be overwritten.</p>')
        fields += ('<label><input type="checkbox" name="confirm" value="restore" required> '
                   'I confirm restoration of this document and all revisions.</label>')
        body += '<h2>'+label+'</h2>'+form(f'/trash/{key}/restore', token, fields, label)
    return page(d['document_name'], body)
