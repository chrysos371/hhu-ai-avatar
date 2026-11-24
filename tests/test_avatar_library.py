from io import BytesIO
import json
from pathlib import Path
import struct
import threading
import urllib.error
import urllib.request

from PIL import Image
import pytest

from avatar.avatar_library import AvatarLibrary, BUILTIN, inspect_vrm
from avatar.brain.memory import MemoryStore
from avatar.brain.operations import OperationError
from avatar.web import create_server


def picture(format='PNG', size=(24, 40)):
    stream = BytesIO()
    Image.new('RGB', size, '#6385af').save(stream, format=format)
    return stream.getvalue()


def model(extra=None):
    document = {'asset': {'version': '2.0'}, 'nodes': [{'name': 'Head'}],
        'buffers': [{'byteLength': 4}], 'bufferViews': [{'buffer': 0, 'byteLength': 4}],
        'extensions': {'VRMC_vrm': {'specVersion': '1.0', 'meta': {'authors':['Fixture author']},
            'humanoid': {'humanBones': {'head': {'node':0}}},
            'expressions': {'preset': {'aa': {}}}}}}
    if extra: document.update(extra)
    content = json.dumps(document).encode(); content += b' ' * (-len(content) % 4)
    return struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(content) + 8 + 4) + struct.pack('<II', len(content), 0x4e4f534a) + content + struct.pack('<II', 4, 0x004e4942) + b'\0' * 4


@pytest.fixture
def library(tmp_path):
    memory = MemoryStore(str(tmp_path/'state.db'))
    library = AvatarLibrary(memory, tmp_path/'assets')
    yield library
    memory.close()


@pytest.mark.parametrize('format,suffix,mime', [('PNG','.png','image/png'),('JPEG','.jpg','image/jpeg'),('WEBP','.webp','image/webp')])
def test_image_import_deduplicates_and_preserves_original_bytes(library,format,suffix,mime):
    raw=picture(format)
    first=library.import_file('海'+suffix,raw,'我的立绘')['asset']
    assert first['kind']=='image' and not first['mouth_support']
    assert library.read(first['id'])==(raw,mime)
    assert library.import_file('另一个名字'+suffix,raw)['duplicate'] is True
    assert len(library.listing()['items'])==2
    assert library.select(first['id'])['active_id']==first['id']
    reopened=AvatarLibrary(library.memory,library.root)
    assert reopened.listing()['active_id']==first['id']
    assert reopened.delete(first['id'])['active_id']==BUILTIN['id']
    assert len(reopened.listing()['items'])==1 and not list(library.root.iterdir())


@pytest.mark.parametrize('name,raw', [('bad.png',b'<script>alert(1)</script>'),('../escape.png',picture()),('bad.svg',b'<svg/>'),('wrong.jpg',picture()),('fake.vrm',b'not-vrm')])
def test_rejected_import_does_not_persist_files_or_change_selection(library,name,raw):
    with pytest.raises(OperationError):library.import_file(name,raw)
    assert library.listing()['active_id']==BUILTIN['id']
    assert len(library.listing()['items'])==1 and not library.root.exists()


def test_large_or_animated_images_are_rejected(library):
    with pytest.raises(OperationError): library.import_file('wide.png',picture(size=(8193,1)))
    out=BytesIO();Image.new('RGB',(4,4),'red').save(out,format='WEBP',save_all=True,append_images=[Image.new('RGB',(4,4),'blue')],duration=100,loop=0)
    with pytest.raises(OperationError):library.import_file('animated.webp',out.getvalue())
    assert len(library.listing()['items'])==1


def test_vrm_metadata_and_embedded_only_boundary(library):
    raw=model();asset=library.import_file('模型.vrm',raw)['asset']
    assert asset['author']=='Fixture author' and asset['mouth_support'] and not asset['has_thumbnail']
    assert library.read(asset['id'])==(raw,'application/octet-stream')
    for raw in [model({'buffers':[{'uri':'https://evil.test/data.bin','byteLength':4}]}),
                model({'images':[{'uri':'file:///private/key.png'}]}),
                model({'extensionsRequired':['KHR_draco_mesh_compression']}),
                model({'extensions':{}}),model()[:-1]]:
        with pytest.raises(OperationError):inspect_vrm(raw)


def test_trusted_vrm_credits_survive_reimport_without_changing_model_or_selection(library):
    raw = model()
    original = library.import_file('original.vrm', raw)['asset']
    credits = {'author': 'Model artist / Original designer',
               'source_url': 'https://example.test/model',
               'license_url': 'https://creativecommons.org/licenses/by-nc-sa/4.0/',
               'license_note': 'Attribution, noncommercial, share-alike'}
    result = library.import_file('credited.vrm', raw, provenance=credits)
    assert result['duplicate'] and result['asset']['id'] == original['id']
    assert all(result['asset'][key] == value for key, value in credits.items())
    assert library.read(original['id'])[0] == raw
    reopened = AvatarLibrary(library.memory, library.root)
    assert reopened.listing()['active_id'] == BUILTIN['id']
    assert reopened.listing()['items'][1]['source_url'] == credits['source_url']


def test_trusted_vrm_credits_cannot_override_asset_identity_or_use_local_urls(library):
    for credits in [{'id': 'replacement'}, {'source_url': 'file:///private/model'}, ['author']]:
        with pytest.raises(OperationError):
            library.import_file('model.vrm', model(), provenance=credits)
    assert library.listing()['items'] == [BUILTIN]
    assert not library.root.exists()


def test_uploaded_file_symlinks_and_builtin_deletion_are_rejected(library,tmp_path):
    asset=library.import_file('portrait.png',picture())['asset']
    path=library.root/(asset['id']+'.png');path.unlink()
    secret=tmp_path/'secret';secret.write_bytes(b'private');path.symlink_to(secret)
    with pytest.raises(OperationError):library.read(asset['id'])
    with pytest.raises(OperationError):library.delete(BUILTIN['id'])
    assert secret.read_bytes()==b'private'


@pytest.fixture
def service(tmp_path):
    server=create_server(str(tmp_path/'http.db'),port=0,legacy_writes=False)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    def request(path,body=None,token=True,mime='application/json'):
        headers={'Content-Type':mime}
        if token:headers['X-Avatar-Token']=server.token
        data=json.dumps(body).encode() if body is not None and mime=='application/json' else body
        req=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/v1'+path,data=data,headers=headers)
        try:response=urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as error:response=error
        with response:return response.status,response.headers,response.read()
    yield request
    server.shutdown();server.server_close();thread.join()


def test_http_import_preview_selection_and_delete_require_authentication(service):
    assert service('/avatars',token=False)[0]==403
    assert service('/avatars/import?filename=a.png',picture(),False,'application/octet-stream')[0]==403
    status,_,body=service('/avatars/import?filename=a.png&name=MyAvatar',picture(),True,'application/octet-stream')
    assert status==201
    asset=json.loads(body)['data']['asset'];key=asset['id']
    assert service('/avatars/'+key+'/file',token=False)[0]==403
    assert service('/avatars/'+key+'/file')[2]==picture()
    assert service('/avatars/'+key+'/thumbnail')[1]['Content-Type']=='image/png'
    assert json.loads(service('/avatars')[2])['data']['active_id']==BUILTIN['id']
    assert service('/avatars/'+key+'/select',{},False)[0]==403
    assert json.loads(service('/avatars/'+key+'/select',{})[2])['data']['active_id']==key
    assert json.loads(service('/avatars/'+key+'/delete',{})[2])['data']['active_id']==BUILTIN['id']
    assert service('/avatars/'+key+'/file')[0]==404
    assert service('/avatars/'+BUILTIN['id']+'/delete',{})[0]==403


def test_appearance_changes_do_not_modify_persona_memory_or_context_revision(library):
    from avatar.brain.admin_store import AdminStore, initial_persona
    store=AdminStore(library.memory);store.migrate(initial_persona())
    library.memory.remember_user('名字','小林')
    before=(library.memory.context_revision,store.current_persona(),library.memory.get_user_profile())
    asset=library.import_file('photo.png',picture())['asset']
    library.select(asset['id']);library.delete(asset['id'])
    after=(library.memory.context_revision,store.current_persona(),library.memory.get_user_profile())
    assert after==before


def test_reimport_repairs_missing_file_without_duplicating_record(library):
    raw=picture();asset=library.import_file('a.png',raw)['asset']
    (library.root/(asset['id']+'.png')).unlink()
    assert library.import_file('b.png',raw)['duplicate']
    assert library.read(asset['id'])[0]==raw
    assert len(library.listing()['items'])==2


def test_legacy_import_checks_original_hash_and_keeps_attribution(tmp_path):
    from scripts.import_legacy_portraits import migrate
    from hashlib import sha256
    source=tmp_path/'old/data/characters';(source/'art').mkdir(parents=True)
    raw=picture();(source/'art/test.png').write_bytes(raw)
    record={'test':{'file':'test.png','sha256':sha256(raw).hexdigest(),'creators':['Original artist'],
                   'source_url':'https://example.test/art','license':{'identifier':None,'note':'original sharing statement'}}}
    (source/'art-index.json').write_text(json.dumps(record))
    database=tmp_path/'new.db'
    result=migrate(source,database)
    memory=MemoryStore(str(database))
    try:
        library=AvatarLibrary(memory,tmp_path/'avatar-library')
        asset=library.listing()['items'][1]
        assert asset['author']=='Original artist' and asset['source_url']=='https://example.test/art'
        assert asset['kind']=='image' and not asset['mouth_support']
        assert migrate(source,database)[0]['duplicate'] and len(result)==1
    finally:memory.close()
    record['test']['sha256']='0'*64;(source/'art-index.json').write_text(json.dumps(record))
    with pytest.raises(ValueError,match='hash mismatch'):migrate(source,tmp_path/'never-created.db')
    assert not (tmp_path/'never-created.db').exists()


def test_vrm_zero_uses_legacy_bones_and_expression_names(library):
    raw=model({'extensions':{'VRM':{'specVersion':'0.0','meta':{'author':'Legacy artist','texture':-1},
        'humanoid':{'humanBones':[{'bone':'head','node':0}]},
        'blendShapeMaster':{'blendShapeGroups':[{'presetName':'a'}]}}}})
    asset=library.import_file('legacy.vrm',raw)['asset']
    assert asset['kind']=='vrm' and asset['mouth_support'] and asset['author']=='Legacy artist'
    assert not asset['has_thumbnail']
