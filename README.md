# 3d-toys

Python のコードで組み立てる、おもちゃの 3D モデルです。同じコードから、**3D プリンター用の STL** と **ブラウザのゲーム用の GLB** を出力します。
最初の作品は、オフロードのラジコンカーです。ゲーム「[wanwan-park](https://github.com/dai10512/wanwan-park)」の中で走り、同じ形を家庭用の 3D プリンターでも印刷できます。

![4方向から見たラジコンカー](hummer/preview/toy.png)

2台目は、Blender で作った [丸いレトロカー](retro/README.md) です。曲面の車体に、溝の入ったタイヤ・ライト・バンパーを別部品ではめ込みます。以下の説明は、1台目のラジコンカーのものです。

![Blender で作った丸いレトロカー](retro/preview/front.png)

## 特徴

- **1つのコードから、印刷用とゲーム用を出力**：寸法やすき間はパラメーターで持ち、STL（z が上）と GLB（y が上）を座標を変えて書き出す
- **単色ノズルでも2色に仕上がる部品分け**：車体（緑）と、車台・スペアタイヤ・窓（黒）を別の部品にし、色ごとに印刷して組み立てる
- **はめ込みのすき間を調整できる**：ペグと穴は片側 0.25mm（`FIT`）、窓の板と凹みは片側 0.2mm（`GAP`）。プリンターの精度に合わせて変えられる
- **印刷しやすい形**：窓の板は厚さ 2.8〜4.9mm にして強さを確保。部品は、平らな面が下になる向きに自動で回して並べる
- **画像で確認してから印刷**：自作の簡易レンダラーで、4方向の図と印刷の配置の図を出力する

## 印刷する部品（Bambu Lab A1 mini で印刷できる大きさ）

![印刷用の部品の配置（真上から）](hummer/preview/parts.png)

| ファイル | 色 | 大きさ（mm） | 印刷の向き | 組み立て |
|---|---|---|---|---|
| `body.stl` | 緑 | 60×105×46 | 屋根を上 | 底の穴に車台のペグを差す。窓の凹みに窓の板をはめる |
| `chassis.stl` | 黒 | 79.5×117×33.8 | 底面を下（車輪は一体） | 上面の2本のペグ（直径6mm）を車体の底の穴に差す |
| `spare.stl` | 黒 | 21.3×10.5×21.3 | 平らな面を下 | 裏のペグ（直径5mm）を車体の背面の穴に差す |
| `windows.stl` | 黒 | 6枚 | 板の外側の面を下 | 車体の凹みにはめ込む。外面は車体とほぼ面一 |

## 作り方

![おもちゃのラジコンカーができるまで](hummer/preview/data-structure.png)

1. **形を決める**：おもちゃのラジコンを数方向から撮り、画像から 3D モデルを作る AI（[Hunyuan3D-2mv](https://github.com/Tencent-Hunyuan/Hunyuan3D-2)）で立体にして、全体の比率や形を確かめた。AI のモデルは細かい反面データが重く、実在の車に近いため、このリポジトリには入れていない
2. **コードで作り直す**：`make_toy.py` で、箱と円柱を組み合わせたローポリの形に作り直した。寸法・すき間・部品の分け方は、すべてコードのパラメーター
3. **印刷する**：STL を色ごとに印刷し、ペグと穴で組み立てる
4. **ゲームで走らせる**：GLB を three.js のコード（`rc-car.mjs`）に書き出し、wanwan-park のおさんぽ画面で使う

元の図は `hummer/preview/data-structure.drawio`（draw.io）。2ページ目は部品の組み立て図（`parts-assembly.png`）。

## 使い方

numpy・trimesh・Pillow が入った Python 3 で、リポジトリの一番上から実行します。

```sh
pip install numpy trimesh pillow
python hummer/src/make_toy.py hummer        # print/*.stl と game/toy.glb を作る
python hummer/src/render_color.py hummer    # preview/toy.png（4方向の図）
python hummer/src/render_parts.py hummer    # preview/parts.png（印刷の配置）
python hummer/src/export_game_module.py     # toy.glb を three.js のモジュール（rc-car.mjs）にする
```

| 場所 | 中身 |
|---|---|
| `hummer/src/` | モデルを作るコードと、プレビュー画像を作るコード |
| `hummer/print/` | 印刷用の STL |
| `hummer/game/` | ゲーム用の GLB |
| `hummer/preview/` | プレビュー画像 |

## 技術

Python・trimesh・NumPy・Pillow・glTF（GLB）・three.js（読み込み側）

## 補足

- 実在の車の図面やロゴは使っていません。形はおもちゃを参考に、ローポリにデフォルメしています
- コードは [MIT License](LICENSE) です
