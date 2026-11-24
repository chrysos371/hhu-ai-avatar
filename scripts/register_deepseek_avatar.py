"""Register the verified Nike DeepSeek VRM in an existing local appearance library."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from avatar.avatar_library import AvatarLibrary
from avatar.brain.memory import MemoryStore

MODEL_SHA256 = '9fa455e48ee2271dc7c2b62f2f2edcd47709406ca89067b6f544979589958f42'
MODEL_NAME = 'DeepSeek · 蓝鲸女仆'
PROVENANCE = {
    'author': 'Nike（ニケ） · 原作：上善无形 · 女仆设计：ZipZipPipe',
    'source_url': 'https://github.com/tegnike/deepseek-chan-vrm/tree/3aceb037df7a8b8126efea89d3a75664d1af868d',
    'license_url': 'https://creativecommons.org/licenses/by-nc-sa/4.0/',
    'license_note': 'CC BY-NC-SA 4.0：需署名、限非商业；转载或改编后以相同许可分享。模型保留作者原版网格、贴图与元数据。',
}


def register(database, model, *, select=False):
    database, model = Path(database).resolve(), Path(model).resolve()
    if not database.is_file():
        raise ValueError('Select an existing project database')
    raw = model.read_bytes()
    if sha256(raw).hexdigest() != MODEL_SHA256:
        raise ValueError('Model does not match the pinned upstream asset')
    memory = MemoryStore(str(database), embedder=None)
    try:
        library = AvatarLibrary(memory, database.parent/'avatar-library')
        before = library.listing()['active_id']
        revision = memory.context_revision
        imported = library.import_file('DeepSeek-chan.vrm', raw, MODEL_NAME, provenance=PROVENANCE)
        if select:
            library.select(imported['asset']['id'])
        assert memory.context_revision == revision, 'Appearance must not mutate conversation memory'
        assert library.read(imported['asset']['id'])[0] == raw
        return {'asset': imported['asset'], 'duplicate': imported['duplicate'],
                'previous_active_id': before, 'active_id': library.listing()['active_id'],
                'context_revision_unchanged': True}
    finally:
        memory.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--model', required=True)
    parser.add_argument('--select', action='store_true')
    args = parser.parse_args()
    print(json.dumps(register(args.db, args.model, select=args.select), ensure_ascii=False))
