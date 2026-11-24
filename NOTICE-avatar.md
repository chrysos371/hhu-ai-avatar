# Avatar workflow attribution

This project uses the authoring and review workflow from **Lida / 3DCharaMakeSkills-Lida**, pinned to commit `e26da096da42bdaf69c5d408578087f06085c618`:

https://github.com/Lida-V/3DCharaMakeSkills-Lida

The offline hand-check adapter `scripts/lida_hand_sparse_adapter.py` retains its upstream attribution and SPDX notice. The upstream scripts remain separate, unmodified authoring tools; their GPL-3.0-or-later license is included in `scripts/licenses/Lida-GPL-3.0-or-later.txt`. This notice does not change the licenses of other project files. No bundled Lida reference character assets are redistributed.

The local study character derives from **hinzka / PerfectSyncSample**, from 52blendshapes-for-VRoid-face, with **VRoid base by pixiv**. Retain its original model metadata and author permissions; it is not a CC0 model. The reference illustration attributed to ZipZipPipe is local authoring reference only; no new publication permission is asserted.

Runtime dependency `@pixiv/three-vrm-animation` is from pixiv/three-vrm (MIT); Three.js is MIT. The included sample animation tracks and tiny VRMA regression fixture are authored by this project, not downloaded character motions.

## Optional external DeepSeek preview model

The local optional preview uses **DeepSeek-chan** by **Nike / ニケ**, from https://github.com/tegnike/deepseek-chan-vrm at commit `3aceb037df7a8b8126efea89d3a75664d1af868d`. Original character **溟月 / Mingyue** by **上善无形**; maid design by **ZipZipPipe**. The model and Blender source are licensed **CC BY-NC-SA 4.0** (attribution, noncommercial, share-alike). Original statements: https://www.bilibili.com/opus/1231977657712771073 and https://t.bilibili.com/1231980045693616162 .

The unchanged model, original README, LICENSE and metadata remain in the local runtime asset directory, outside the code repository. The preview page retains the same credits and licence links. This does not relicense the asset as project code or activate it as the default avatar. Actual local runtime screenshots in the preview report depict this third-party model under those terms.
