# ラジコンカーの高品質版（Blender）

1台目のローポリのラジコンカー（`hummer/src/make_toy.py`）を元に、Blender でどこまで仕上げられるかを試した、見る専用のモデルです。ローポリ版（印刷用の STL・ゲーム用の GLB）はそのまま残し、こちらは別に作ります。

![右前から見た高品質版](preview/hero.png)

| 後ろ | 横 |
|---|---|
| ![後ろ](preview/rear.png) | ![横](preview/side.png) |

## ローポリ版から変えたところ

- **寸法と配置はローポリ版と同じ**：車軸の位置・タイヤの大きさ・車体の箱・窓の位置は、`make_toy.py` の値をそのまま使う
- **角の丸み**：すべての部品にベベル（丸み）を付け、光の当たる縁が出るようにした
- **タイヤとホイール**：断面を回した丸いタイヤに、互い違いのブロックの溝。ホイールは6本スポーク・ビードロックの輪・12本のボルト
- **細部**：クロームの縁の丸いヘッドライト・ウインカー・テールランプ・ドアミラー・取っ手・ドアの線・樹脂のオーバーフェンダー・管のルーフラック・ライトバー・シュノーケル・ウインチ・牽引フック・滑り止めのステップ・デフとショック
- **質感**：緑の塗装はクリアコート付き、ゴムと樹脂は粗さにむらを入れた。実物の大きさ（約 8×12×7cm）で、被写界深度のある写真のように Cycles で描く

## 作り直し方

Blender 5.2 で、リポジトリの一番上から実行します。

```sh
blender -b --factory-startup --python-exit-code 1 --python hummer/blender/src/make_hq.py -- hummer/blender
blender -b hummer/blender/hq.blend --python-exit-code 1 --python hummer/blender/src/render.py -- hummer/blender hero   # rear・side・front・top も
```

`hq.blend` は Blender で開いて見るためのもので、上のコマンドで手元にできます（手元のパスが入るため、リポジトリには入れていません）。
