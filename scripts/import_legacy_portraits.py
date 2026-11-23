"""Explicit local-only migration of existing, hash-verified character portraits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from avatar.avatar_library import AvatarLibrary
from avatar.brain.memory import MemoryStore


def migrate(source, database):
    source = Path(source).resolve()
    index = json.loads((source/'art-index.json').read_text())
    catalog = source.parent.parent/'src/avatar/characters/catalog.json'
    names = {row['id']: row['name'] for row in json.loads(catalog.read_text())} if catalog.is_file() else {}
    pending = []
    for key, info in index.items():
        if not isinstance(info, dict): continue
        path = source/'art'/info['file']
        if path.is_symlink() or not path.resolve().is_relative_to((source/'art').resolve()):
            raise ValueError('Invalid legacy portrait path')
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != info['sha256']:
            raise ValueError('Legacy portrait hash mismatch: '+key)
        pending.append((key, info, path.name, raw))
    memory = MemoryStore(str(Path(database).resolve()), embedder=None)
    result = []
    try:
        library = AvatarLibrary(memory, Path(database).resolve().parent/'avatar-library')
        for key, info, filename, raw in pending:
            license = info.get('license', {})
            imported = library.import_file(filename, raw, names.get(key, key), provenance={
                'author': ' / '.join(info.get('creators', [])), 'source_url': info.get('source_url', ''),
                'license_url': license.get('evidence_url', ''),
                'license_note': (license.get('identifier') or '沿用原作者分享声明；未核实统一标准许可证。') + ' ' + license.get('note', ''),
            })
            result.append({'legacy_id': key, 'asset_id': imported['asset']['id'], 'duplicate': imported['duplicate']})
        if result:
            (library.root/'legacy-provenance.json').write_text(json.dumps(index, ensure_ascii=False, indent=2)+'\n')
            notice = source/'ART-NOTICE.md'
            if notice.is_file(): (library.root/'LEGACY-ART-NOTICE.md').write_bytes(notice.read_bytes())
        return result
    finally:
        memory.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, help='Existing data/characters directory')
    parser.add_argument('--db', required=True, help='New management database')
    options = parser.parse_args()
    print(json.dumps(migrate(options.source, options.db), ensure_ascii=False))
