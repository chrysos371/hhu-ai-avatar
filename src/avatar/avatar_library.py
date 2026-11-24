"""Local appearance assets. They never change personas, memories or model tools."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import threading
import time
import uuid

from .brain.operations import OperationError

MAX_UPLOAD = 64 * 1024 * 1024
MAX_IMAGE = 10 * 1024 * 1024
MAX_PIXELS = 16_000_000
UPLOAD_SLOT = threading.BoundedSemaphore(1)
ASSET_LOCK = threading.RLock()
BUILTIN = {'id': 'builtin-vroid-b', 'name': '紫夜 · VRoid B', 'kind': 'vrm',
           'builtin': True, 'author': 'VRoid Project / pixiv', 'size': 21047556,
           'has_thumbnail': True, 'mouth_support': True,
           'license_url': 'https://vroid.pixiv.help/hc/en-us/articles/4402394424089-VRoidPreset-A-Z'}


def invalid(message):
    return OperationError(422, 'invalid_avatar_file', message)


def image_info(raw):
    from PIL import Image, UnidentifiedImageError
    try:
        with Image.open(BytesIO(raw), formats=('PNG', 'JPEG', 'WEBP')) as image:
            width, height = image.size
            if not 0 < width <= 8192 or not 0 < height <= 8192 or width * height > MAX_PIXELS:
                raise invalid('图片最多8192像素宽高、1600万像素，请缩小后导入。')
            if getattr(image, 'n_frames', 1) != 1:
                raise invalid('请导入静态PNG、JPG或WebP图片。')
            kind = image.format
            image.load()  # Decode before persisting, rather than trusting a suffix/header.
            return {'PNG': ('.png', 'image/png'), 'JPEG': ('.jpg', 'image/jpeg'),
                    'WEBP': ('.webp', 'image/webp')}[kind], (width, height)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise invalid('图片损坏或格式不支持，请选择PNG、JPG或WebP。') from None


def inspect_vrm(raw):
    if len(raw) < 28 or struct.unpack_from('<4sII', raw) != (b'glTF', 2, len(raw)):
        raise invalid('文件不是有效的VRM二进制模型。')
    offset, chunks = 12, []
    while offset < len(raw):
        if offset + 8 > len(raw): raise invalid('模型文件不完整。')
        size, kind = struct.unpack_from('<II', raw, offset)
        offset += 8
        if size % 4 or size > len(raw) - offset: raise invalid('模型数据块损坏。')
        chunks.append((kind, offset, size)); offset += size
    if len(chunks) != 2 or [c[0] for c in chunks] != [0x4E4F534A, 0x004E4942]:
        raise invalid('请选择包含完整贴图和数据的单文件VRM。')
    _, start, size = chunks[0]
    if size > 4 * 1024 * 1024: raise invalid('模型描述过大，请精简后导出。')
    try:
        def nonfinite(_): raise ValueError('nonfinite')
        document = json.loads(raw[start:start + size], parse_constant=nonfinite)
        if document.get('asset', {}).get('version') != '2.0': raise ValueError()
        extension = document.get('extensions', {})
        one = extension.get('VRMC_vrm'); zero = extension.get('VRM')
        if not isinstance(one or zero, dict): raise ValueError()
        vrm = one or zero
        nodes = document.get('nodes', [])
        if not isinstance(nodes, list) or not 1 <= len(nodes) <= 20000: raise ValueError()
        bones = vrm.get('humanoid', {}).get('humanBones', {})
        head = bones.get('head') if one else next((b for b in bones if b.get('bone') == 'head'), None)
        if not isinstance(head, dict) or type(head.get('node')) is not int or not 0 <= head['node'] < len(nodes):
            raise invalid('模型缺少有效的人形头部骨骼，请导出标准VRM。')
        buffers = document.get('buffers', [])
        if len(buffers) != 1 or buffers[0].get('uri') is not None: raise ValueError()
        binary = memoryview(raw)[chunks[1][1]:chunks[1][1] + chunks[1][2]]
        length = buffers[0]['byteLength']
        if type(length) is not int or not 0 < length <= len(binary) or len(binary) - length > 3: raise ValueError()
        views = document.get('bufferViews', [])
        for view in views:
            begin, count = view.get('byteOffset', 0), view.get('byteLength')
            if view.get('buffer', 0) != 0 or type(begin) is not int or type(count) is not int or begin < 0 or count < 0 or begin + count > length:
                raise ValueError()
        images = document.get('images', [])
        # Do not let imported assets fetch remote textures/buffers or local paths.
        for image in images:
            if image.get('uri') is not None or type(image.get('bufferView')) is not int or not 0 <= image['bufferView'] < len(views):
                raise invalid('模型包含外部贴图，请将所有贴图嵌入VRM后导入。')
        if set(document.get('extensionsRequired', [])) - {
            'VRMC_vrm', 'VRMC_materials_mtoon', 'VRMC_springBone', 'VRMC_node_constraint',
            'VRM', 'KHR_materials_unlit', 'KHR_texture_transform', 'KHR_mesh_quantization'}:
            raise invalid('模型需要额外解码器，请导出未压缩的标准VRM。')
        meta = vrm.get('meta', {})
        author = ', '.join(str(v) for v in meta.get('authors', [])) if one else str(meta.get('author', ''))
        license_url = str(meta.get('otherLicenseUrl') or meta.get('licenseUrl') or meta.get('otherLicenseUrl', ''))
        if not license_url.startswith('https://'): license_url = ''
        thumb = meta.get('thumbnailImage') if one else meta.get('texture')
        if not one and type(thumb) is int and thumb >= 0:
            thumb = document.get('textures', [])[thumb].get('source')
        thumbnail = None
        if type(thumb) is int and 0 <= thumb < len(images):
            view = views[images[thumb]['bufferView']]
            begin = view.get('byteOffset', 0)
            data = bytes(binary[begin:begin + view['byteLength']])
            if len(data) <= MAX_IMAGE:
                try:
                    info, _ = image_info(data); thumbnail = (data, info[0], info[1])
                except OperationError:
                    pass  # An optional broken thumbnail must not replace the model.
        presets = vrm.get('expressions', {}).get('preset', {}) if one else {
            b.get('presetName') for b in vrm.get('blendShapeMaster', {}).get('blendShapeGroups', [])}
        return {'author': author[:200], 'license_url': license_url[:1000],
                'mouth_support': bool(set(presets) & {'aa', 'ih', 'ou', 'ee', 'oh', 'a', 'i', 'u', 'e', 'o'})}, thumbnail
    except OperationError:
        raise
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, StopIteration, RecursionError):
        raise invalid('模型结构不完整，请重新导出VRM 0.x或1.0文件。') from None


class AvatarLibrary:
    def __init__(self, memory, root):
        self.memory, self.conn, self.root = memory, memory._conn, Path(root)
        if self.root.is_symlink(): raise OperationError(409, 'avatar_storage_invalid', '形象存储目录不可用。')
        with memory.transaction():
            self.conn.execute('CREATE TABLE IF NOT EXISTS avatar_assets (id TEXT PRIMARY KEY, name TEXT NOT NULL, metadata TEXT NOT NULL, created_at REAL NOT NULL)')
            self.conn.execute('CREATE TABLE IF NOT EXISTS avatar_appearance (id INTEGER PRIMARY KEY CHECK(id=1), asset_id TEXT NOT NULL)')

    def listing(self):
        assets = [dict(BUILTIN)] + [json.loads(row[0]) for row in self.conn.execute('SELECT metadata FROM avatar_assets ORDER BY created_at DESC, id')]
        row = self.conn.execute('SELECT asset_id FROM avatar_appearance WHERE id=1').fetchone()
        active = row[0] if row and any(a['id'] == row[0] for a in assets) else BUILTIN['id']
        return {'items': assets, 'active_id': active}

    def _row(self, key):
        if not re.fullmatch('[a-f0-9]{64}', key): raise OperationError(404, 'avatar_not_found', '形象不存在。')
        row = self.conn.execute('SELECT metadata FROM avatar_assets WHERE id=?', (key,)).fetchone()
        if not row: raise OperationError(404, 'avatar_not_found', '形象不存在。')
        return json.loads(row[0])

    def _path(self, key, suffix):
        if not re.fullmatch('[a-f0-9]{64}', key) or suffix not in ('.vrm', '.png', '.jpg', '.webp', '.thumb.png', '.thumb.jpg', '.thumb.webp'):
            raise OperationError(404, 'avatar_not_found')
        path = self.root / (key + suffix)
        if path.is_symlink() or not path.resolve().is_relative_to(self.root.resolve()):
            raise OperationError(409, 'avatar_storage_invalid', '形象文件不可用。')
        return path

    def _write(self, path, raw):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        temp = self.root / (uuid.uuid4().hex + '.upload')
        try:
            with temp.open('xb') as out:
                temp.chmod(0o600); out.write(raw)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

    def import_file(self, filename, raw, name='', *, provenance=None):
        if not isinstance(filename, str) or '/' in filename or '\\' in filename or not 1 <= len(filename) <= 180:
            raise invalid('文件名无效。')
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_UPLOAD: raise invalid('VRM最多64 MiB，图片最多10 MiB。')
        suffix = Path(filename).suffix.lower()
        label = (name or Path(filename).stem).strip()
        if not 1 <= len(label) <= 80 or any(ord(c) < 32 for c in label): raise invalid('形象名称需要1～80个可见字符。')
        thumbnail = None
        if suffix == '.vrm':
            kind, mime = 'vrm', 'application/octet-stream'
            metadata, thumbnail = inspect_vrm(raw)
        elif suffix in ('.png', '.jpg', '.jpeg', '.webp'):
            if len(raw) > MAX_IMAGE: raise invalid('图片最多10 MiB。')
            (actual_suffix, mime), dimensions = image_info(raw)
            if actual_suffix != ('.jpg' if suffix == '.jpeg' else suffix): raise invalid('图片内容与扩展名不符。')
            suffix, kind = actual_suffix, 'image'
            metadata = {'author': '', 'mouth_support': False, 'width': dimensions[0], 'height': dimensions[1], 'license_url': ''}
        else:
            raise invalid('请选择.vrm、.png、.jpg或.webp文件。')
        if provenance:
            # Local import tools may retain full credits for both images and VRMs.
            # The HTTP upload endpoint deliberately does not accept this parameter.
            if not isinstance(provenance, dict) or set(provenance) - {'author', 'source_url', 'license_url', 'license_note'}:
                raise invalid('素材来源信息无效。')
            for field, value in provenance.items():
                if not isinstance(value, str) or len(value) > (200 if field == 'author' else 1000):
                    raise invalid('素材来源信息无效。')
                if field.endswith('_url') and value and not value.startswith('https://'):
                    raise invalid('素材来源链接无效。')
            metadata.update(provenance)
        key = sha256(raw).hexdigest()
        with ASSET_LOCK, self.memory.transaction():
            existing = self.conn.execute('SELECT metadata FROM avatar_assets WHERE id=?', (key,)).fetchone()
            if existing:
                asset = json.loads(existing[0])
                path = self._path(key, asset['suffix'])
                if not path.is_file(): self._write(path, raw)
                if thumbnail and asset.get('thumbnail_suffix'):
                    path = self._path(key, asset['thumbnail_suffix'])
                    if not path.is_file(): self._write(path, thumbnail[0])
                if provenance:
                    asset.update(provenance)
                    self.conn.execute('UPDATE avatar_assets SET metadata=? WHERE id=?', (json.dumps(asset, ensure_ascii=False), key))
                return {'asset': asset, 'duplicate': True}
            count, total = self.conn.execute("SELECT count(*), COALESCE(sum(json_extract(metadata,'$.size')),0) FROM avatar_assets").fetchone()
            if count >= 100 or total + len(raw) > 512 * 1024 * 1024:
                raise OperationError(409, 'avatar_library_full', '形象库最多100项、合计512 MiB，请先删除不用的形象。')
            asset = dict(metadata, id=key, name=label, kind=kind, suffix=suffix, mime=mime,
                         builtin=False, size=len(raw), has_thumbnail=thumbnail is not None or kind == 'image')
            paths = []
            try:
                path = self._path(key, suffix); self._write(path, raw); paths.append(path)
                if thumbnail:
                    thumb, ext, thumb_mime = thumbnail
                    path = self._path(key, '.thumb' + ext); self._write(path, thumb); paths.append(path)
                    asset.update(thumbnail_suffix='.thumb' + ext, thumbnail_mime=thumb_mime)
                self.conn.execute('INSERT INTO avatar_assets VALUES(?,?,?,?)',
                                  (key, label, json.dumps(asset, ensure_ascii=False), time.time()))
            except BaseException:
                for path in paths: path.unlink(missing_ok=True)
                raise
        return {'asset': asset, 'duplicate': False}

    def read(self, key, thumbnail=False):
        with ASSET_LOCK:
            asset = self._row(key)
            if thumbnail and asset['kind'] == 'vrm':
                if not asset.get('thumbnail_suffix'): raise OperationError(404, 'avatar_thumbnail_missing')
                suffix, mime = asset['thumbnail_suffix'], asset['thumbnail_mime']
            else:
                suffix, mime = asset['suffix'], asset['mime']
            path = self._path(key, suffix)
            if not path.is_file(): raise OperationError(404, 'avatar_file_missing', '文件已不存在，请重新导入。')
            return path.read_bytes(), mime

    def select(self, key):
        with ASSET_LOCK, self.memory.transaction():
            if key != BUILTIN['id']:
                asset = self._row(key)
                if not self._path(key, asset['suffix']).is_file(): raise OperationError(404, 'avatar_file_missing')
            self.conn.execute('INSERT OR REPLACE INTO avatar_appearance VALUES(1,?)', (key,))
        return self.listing()

    def delete(self, key):
        if key == BUILTIN['id']: raise OperationError(403, 'builtin_avatar', '内置形象保留作为默认形象。')
        with ASSET_LOCK:
            with self.memory.transaction():
                asset = self._row(key)
                paths = [self._path(key, suffix) for suffix in (asset['suffix'], asset.get('thumbnail_suffix')) if suffix]
                self.conn.execute('UPDATE avatar_appearance SET asset_id=? WHERE asset_id=?', (BUILTIN['id'], key))
                self.conn.execute('DELETE FROM avatar_assets WHERE id=?', (key,))
            # Hold the asset lock across post-commit retirement so a simultaneous
            # re-import cannot have its newly written bytes removed here.
            for path in paths:
                try: path.unlink(missing_ok=True)
                except OSError: pass
        return self.listing()


def library_for(server, memory):
    return AvatarLibrary(memory, getattr(server, 'avatar_root', Path(server.db_path).resolve().parent / 'avatar-library'))
