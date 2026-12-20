# 3d-toys

コードで作るおもちゃの 3D モデル（3D プリンター用 STL・ゲーム用 GLB）。
3D 生成ソフト（Hunyuan3D-2 の Mac 版）は別の場所（`~/3d/Hunyuan3D-2`）に置いている。

## hummer（オフロードのラジコンカー）

| 場所 | 中身 |
|---|---|
| `hummer/src/make_toy.py` | ローポリの車を作る：`make_toy.py <フォルダ>` → `print/*.stl` と `game/toy.glb` |
| `hummer/src/render_color.py` | 4方向のプレビュー画像 |
| `hummer/src/export_game_module.py` | `toy.glb` を three.js のモジュールにする（ワンワンパークの `public/rc-car.mjs`） |
| `hummer/print/` | 印刷用：body・chassis・spare（窓は色なし） |
| `hummer/game/` | ゲーム用：toy.glb（窓とスペアタイヤに色つき）、hummer_ai.glb（AI 生成） |

- `print/hummer_ai.stl`（128MB）は GitHub に置けないため、リポジトリに入れていない
- 実行は Hunyuan3D-2 の venv（numpy・trimesh・PIL があればよい）：`~/3d/Hunyuan3D-2/.venv/bin/python hummer/src/make_toy.py hummer`（リポジトリの一番上で）
