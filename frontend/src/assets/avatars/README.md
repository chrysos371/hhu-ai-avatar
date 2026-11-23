# AvatarSample_B

Model by **VRoid Project**, copyright **pixiv Inc.**; unmodified VRM 1.0 from pixiv/ChatVRM.
Source revision, SHA-256 and the complete embedded licence metadata are recorded in provenance.json.

This model is **not MIT and not CC0**. The application/library licence does not replace its terms.
It retains its embedded VRM Public License 1.0 and additional VRoid sample-model conditions:

- https://vrm.dev/licenses/1.0/
- https://vroid.pixiv.help/hc/en-us/articles/4402394424089-VRoidPreset-A-Z
- Original embedded additional terms URL: https://vroid.pixiv.help/hc/ja/articles/4402394424089-AvatarSample-A-B-C

The metadata permits redistribution, modification/redistribution and corporate commercial use.
The additional conditions prohibit relabelling the model as CC0, paid redistribution of the model itself,
use in character-creation services and misleading endorsements. Consult the original terms for the complete conditions.
The character design is third-party sample artwork, not an original HHU character.

The file is bundled locally by Vite: rendering does not contact pixiv or another avatar host at runtime.
First loading transfers approximately 21 MB. The application uses Three.js + @pixiv/three-vrm 3.4.2 (MIT),
with audio-frame-driven VRM vowel expressions, mild emotion weights and idle blinking/head motion.
The existing SVG remains a loading/error/WebGL fallback. This change does not claim independently calibrated Chinese phoneme accuracy.

## Local validation (2026-11-23)

- TypeScript/Vite build and ESLint passed; all 200 frontend tests and 9 static-server tests passed.
- Chromium displayed the actual textured VRM at 1440px desktop and 390px mobile widths, with no horizontal overflow.
- A controlled real-renderer probe replayed aa → ou → the same aa frame → closed mouth. These are synthetic input frames, not real speech/phoneme accuracy acceptance.
- Navigating to QQ disposed and detached the original canvas. An intentionally aborted model request activated the SVG fallback; its expected failed-request console entry is kept separately from script errors.
- Screenshots and browser measurements are in `/data/Users/zyyh/runtime/avatar-preview-2.0/vrm-*`; they are local preview evidence, not a rerun of the prior full release gates.
