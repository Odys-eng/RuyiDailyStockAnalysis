# 如意金股品牌资产

项目品牌为“如意金股 / RuyiDailyStockAnalysis”，作者为张大鹏。

## 设计说明

图形以如意云头为起点，通过连续曲线连接向右上方的金融走势；曲线上的节点代表 AI 量化模型对数据、信号和决策的处理。图标采用粗轮廓和有限色彩，确保在 16px 下仍能识别云头与上升箭头。

| 色彩 | 色值 | 用途 |
| --- | --- | --- |
| 如意朱 | `#E5484D` | 中文品牌识别、如意云头 |
| 金股金 | `#F5B942` | 金融走势、收益信号 |
| 量化墨 | `#101828` | 图标底色、浅色主题文字 |
| 云白 | `#FFFFFF` | AI 节点、深色主题文字 |

## 文件

- `icon.svg`：主图标矢量源，透明画布、方形视图。
- `logo-light.svg`：浅色背景横版 Logo。
- `logo-dark.svg`：深色背景横版 Logo。
- `icon-{size}.png`：16、32、48、64、128、180、256、512px PNG。
- `favicon.ico`：包含 16、32、48、64、128、256px 的多尺寸 ICO。

`apps/dsa-web/public/brand/` 保存 Web 副本；`apps/dsa-web/public/favicon.svg` 与 `favicon.ico` 是浏览器入口。

## 重新生成

在项目根目录运行：

```powershell
.\.venv\Scripts\python.exe docs\assets\dsa_vi\generate_brand_assets.py
```

脚本只生成 PNG/ICO 并同步 Web 副本，不修改旧版 PSD、AI 或历史资产。
