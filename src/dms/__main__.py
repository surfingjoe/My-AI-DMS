import argparse
import json
import sys
from . import DocumentLibrary, tokens

p = argparse.ArgumentParser()
p.add_argument('--root', required=True)
subs = p.add_subparsers(dest='command', required=True)
for name, args in {
    'init':'', 'register':'source name location purpose --associations --note --category-id',
    'categories':'', 'classify':'key category_id', 'unclassify':'key',
    'list':'--location --association --purpose', 'show':'key', 'reference':'key',
    'history':'key', 'revise':'key source --note', 'retrieve':'key output --sequence',
    'rename':'key name', 'update':'key purpose', 'associate':'key associations',
    'relocate':'key location', 'verify':'', 'reconcile':'--repair',
    'rebuild':'--allow-incomplete', 'delete':'key --confirm', 'restore':'key --confirm --location'
}.items():
    cmd = subs.add_parser(name)
    for arg in args.split():
        options = {}
        if arg in ('--repair','--allow-incomplete','--confirm'):
            options['action'] = 'store_true'
        if arg.endswith('associations'):
            options.update(nargs='*', default=[])
        if arg == '--sequence':
            options['type'] = int
        cmd.add_argument(arg, **options)
tokens.add_commands(subs)
args = vars(p.parse_args())
lib = DocumentLibrary(args.pop('root'))
command = args.pop('command')
if command == 'unclassify':
    args['category_id'] = None
method = {'categories':'list_categories', 'classify':'update_metadata', 'unclassify':'update_metadata',
          'delete':'delete_document','restore':'restore_document','list':'list_documents', 'show':'get_document', 'reference':'get_reference',
          'history':'list_revisions', 'revise':'submit_revision', 'rename':'update_metadata',
          'update':'update_metadata', 'associate':'update_metadata', 'rebuild':'rebuild_registry'}
try:
    if command == 'token':
        if args['action'] in ('issue', 'replace') and not sys.stdout.isatty():
            sys.exit('Issue or replace only on a private terminal. No change made.')
        print(json.dumps(tokens.manage(lib.root, **args), indent=2))
        sys.exit(0)
    if command == 'delete' and not args['confirm']:
        d, history = lib.document_history(args['key'])
        print(json.dumps(dict(name=d['document_name'], location=d['organizational_location'],
                              revisions=len(history), document_id=d['document_id'])))
        sys.exit('No change. Review the selection and repeat with --confirm to move it to Trash.')
    result = getattr(lib, method.get(command, command))(**args)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if isinstance(result, dict) and (result.get('issues') or
            (result.get('differences') and not result.get('repaired'))):
        sys.exit(1)
except Exception as exc:
    print(f'{command} failed: {exc}. Inspect state before retrying.', file=sys.stderr)
    sys.exit(1)
