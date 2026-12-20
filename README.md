# 3d-toys

コードで作るおもちゃの 3D モデル（3D プリンター用 STL・ゲーム用 GLB）。
3D 生成ソフト（Hunyuan3D-2 の Mac 版）は別の場所（`~/3d/Hunyuan3D-2`）に置いている。

## hummer（オフロードのラジコンカー）

| 場所 | 中身 |
|---|---|
| `hummer/src/make_toy.py` | ローポリの車を作る：`make_toy.py <フォルダ>` → `print/*.stl` と `game/toy.glb` |
| `hummer/src/render_color.py` | 4方向のプレビュー画像（`top` を付けると真上からの1枚） |
| `hummer/src/render_parts.py` | 印刷用の配置の画像：`render_parts.py hummer` → `preview/parts.png` |
| `hummer/src/export_game_module.py` | `toy.glb` を three.js のモジュールにする（ワンワンパークの `public/rc-car.mjs`） |
| `hummer/print/` | 印刷用：body・chassis・spare・windows（下の表） |
| `hummer/game/` | ゲーム用：toy.glb（窓の板は印刷用の windows と同じ形・色つき）、hummer_ai.glb（AI 生成） |

- `print/hummer_ai.stl`（128MB）は GitHub に置けないため、リポジトリに入れていない
- 実行は Hunyuan3D-2 の venv（numpy・trimesh・PIL があればよい）：`~/3d/Hunyuan3D-2/.venv/bin/python hummer/src/make_toy.py hummer`（リポジトリの一番上で）


### 印刷する部品（A1 mini・単色ノズル、色ごとに別々に印刷）

| ファイル | 色 | 数 | 印刷の向き | 組み立て |
|---|---|---|---|---|
| `body.stl` | 緑 | 1 | 屋根を上、底面を下 | 窓の凹み（フロントガラス・左右の窓・リアウインドウ）に windows の板をはめる。底の穴に chassis のペグを差す |
| `chassis.stl` | 黒 | 1 | 底面を下（車輪は一体） | 上面の2本のペグ（直径6mm）を body の底の穴に差す |
| `spare.stl` | 黒 | 1 | 平らな面（タイヤの外側）を下 | 裏のペグ（直径5mm）を body 背面の穴に差す |
| `windows.stl` | 黒 | 6枚（フロントガラス1・側面4・リア1） | 板の外側の面を下。板どうしは間隔をあけて並べてある | body の凹みにはめ込む。外面は車体の面とほぼ面一 |

- すき間：ペグと穴は片側 0.25mm、窓の板と凹みは片側 0.2mm（板は凹みより縦・横・奥行きとも 0.2mm 小さい）。きつい・ゆるいときは `make_toy.py` の `FIT`・`GAP` を変える
- 窓の板の厚さは 2.8〜4.9mm（最低 1.2mm 以上）。窓は黒で印刷する（ゲームでは暗い青灰 35,45,60）
- 部品の配置の画像：`hummer/preview/parts.png`
