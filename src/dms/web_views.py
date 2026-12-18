"""HTML presentation only. All metadata and user input are escaped."""
from html import escape as e


def page(title, body):
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · My-AI</title><link rel="stylesheet" href="/dms.css">
<header><nav><strong>My-AI <small>Evaluation</small></strong>
<a href="/">Home</a><a href="/register">Register document</a>
<a href="/verify">Integrity</a></nav></header>
<main><h1>{e(title)}</h1>{body}</main></html>"""


def select(name, label, options, value='', placeholder='All'):
    items = ''.join(f'<option {"selected" if v == value else ""}>{e(v)}</option>'
                    for v in sorted(options))
    return f'<label>{label}<select name="{name}"><option value="">{placeholder}</option>{items}</select></label>'


def inventory(docs, query, notice=""):
    search = query.get('q', '')
    loc = query.get('location', '')
    assoc = query.get('association', '')
    locations = {d['organizational_location'] for d in docs}
    associations = {a for d in docs for a in d['organizational_associations']}
    filters = f"""<form class="row"><label>Name or purpose<input type="search" name="q" value="{e(search)}"></label>
    {select('location','Location',locations,loc)}
    {select('association','Association',associations,assoc)}
    <button>Filter</button><a href="/">Clear</a></form>"""
    rows = []
    for d in sorted(docs, key=lambda d: d['document_name'].casefold()):
        if (loc and loc != d['organizational_location'] or
                assoc and assoc not in d['organizational_associations'] or
                search.casefold() not in (d['document_name']+' '+d['purpose']).casefold()):
            continue
        rows.append(f"""<tr><td><a href="/documents/{d['document_id']}">{e(d['document_name'])}</a>
        <div>{e(d['purpose'])}</div></td><td>{e(d['organizational_location'])}</td>
        <td>{d['current_revision']}</td><td>{e(d['registered_at'][:10])}</td></tr>""")
    return page('Document registry', f'<p role="status">{e(notice)}</p>'+filters+f"""<p>{len(rows)} of {len(docs)} documents</p>
    <section><table><tr><th>Document &amp; purpose</th><th>Location</th><th>Current revision</th>
    <th>Registered</th></tr>{''.join(rows)}</table></section>
    <p><a class="button" href="/register">Register document</a></p>""")


def form(path, token, fields, action, upload=False):
    enc = 'enctype="multipart/form-data"' if upload else ''
    return f"""<form method="post" action="{path}" {enc}>
    <input type="hidden" name="token" value="{token}">{fields}<button>{action}</button></form>"""


def metadata(d):
    associations = '\n'.join(d.get('organizational_associations', []))
    return f"""<label>Document name<input required name="name" value="{e(d.get('document_name',''))}"></label>
    <label>Purpose<textarea required name="purpose">{e(d.get('purpose',''))}</textarea></label>
    <label>Associations · optional, one per line<textarea name="associations">{e(associations)}</textarea></label>"""


def destination(locations):
    return select('existing','Choose an existing location',locations,placeholder='Select a location') + """
    <label>Or create a new location<input name="new" placeholder="Projects/Example"></label>"""


upload = '<label>Original file<input required type="file" name="file"></label>'
note = '<label>Revision note · optional<textarea name="note"></textarea></label>'


def detail(d, history, notice):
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
    Recovery requires the local CLI.</p>
    <form class="row" method="post" action="{path}/delete">
    <input type="hidden" name="token" value="{token}">
    <input type="hidden" name="proof" value="{proof}">
    <a href="{path}">Cancel</a>
    <button class="danger" name="confirm" value="delete">Delete</button></form>""")
