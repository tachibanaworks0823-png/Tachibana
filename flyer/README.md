# クリスマス限定特別オードブル フライヤー

キャバクラ店内張り出し用の A4 フライヤーです。

## 採用デザイン

**03 ゴールドラグジュアリー**（下部枠・注記なし）

## 出力

- `クリスマス限定特別オードブル_フライヤー.pdf` … 印刷用 A4
- `クリスマス限定特別オードブル_フライヤー_preview.png` … プレビュー

## 再生成

```bash
python3 - <<'PY'
import importlib.util
from pathlib import Path
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

spec = importlib.util.spec_from_file_location("v", "flyer/create_10_variants.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
img = mod.v03_gold_black_luxury()
print_img = img.resize((2480, 3508), Image.Resampling.LANCZOS)
print_img.save("flyer/クリスマス限定特別オードブル_フライヤー_preview.png", "PNG")
c = canvas.Canvas("flyer/クリスマス限定特別オードブル_フライヤー.pdf", pagesize=A4)
c.drawImage(ImageReader(print_img), 0, 0, width=A4[0], height=A4[1])
c.showPage()
c.save()
print("ok")
PY
```

## メニュー構成

| コース | 価格 | 内容 |
| --- | --- | --- |
| ¥2,000 | 2,000円 | カプレーゼ / 生ハムとたまごのピッツァ風 / 生ハムとクリームチーズ |
| ¥3,000 | 3,000円 | 海老のカクテル / ローストビーフ / いちご盛り |
