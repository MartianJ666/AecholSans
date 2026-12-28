# Aechol Sans 

<img width="2560" height="1440" alt="aechol_poster_d_fluted_glass_sans_newlogo_white" src="https://github.com/user-attachments/assets/c656c043-eeb9-43de-b779-042162dbef6e" />


**Aechol Sans（洄声黑体）** 与 **Aechol Display（洄声展示体）** 是由 [焜星 Quastars](https://quastars.com) 打造的开源中英文字体家族，基于 Python 矢量引擎与 Skia PathOps 布尔合并构建，以 **SIL Open Font License 1.1** 协议开源，**个人与商业均可免费使用**。

A modern, tech-precision yet book-calm bilingual (CJK + Latin) open-source typeface family designed by **Quastars Studio**, released under the **SIL Open Font License 1.1** (free for personal & commercial use).

---

## 设计特征 / Highlights

- **双子家族协同（Dual-Voice System）**：
  - **`Aechol Sans`（洄声黑体  Regular 400 / Medium 500）**：面向日用软件、UI 界面与长文阅读。开阔中宫、`1.04:1` 现代屏显比例、交叉处高斯光学减墨，14px–16px 小字号清晰通透。
  - **`Aechol Display`（洄声展示体  Regular 400 / Medium 500）**：面向品牌大标、封面与宣言。在现代科技骨架上保留 `0.72` 横竖节奏与克制的微张力端头，兼顾沉稳书卷气与现代锋芒。
- **全原创几何人文西文**：内置 `1.20:1` 柔和笔画对比的拉丁字母、数字与 43 个标点符号，仅在 `i / j / l` 保留克制微凹细节，并附带完整 OpenType `GPOS` 字距微调表。
- **全覆盖简体汉字**：完整收录《通用规范汉字表（2013）》全部 **8,105 个简体汉字**（含一级 3,500 字、二级 3,000 字、三级 1,605 字及扩展区字形），零缺字。
- **全平台清晰渲染**：全部 **8,225 个字形** 均经过 Google Skia PathOps 2D 布尔合并，彻底消除重叠路径，在 Windows（GDI / DirectWrite）、macOS、Linux 与主流浏览器中均无白缝镂空。

---

## 字体清单 / Font Files

| 家族 | 字重 | 桌面安装 (`.otf`) | 网页部署 (`.woff2`) | 字形总数 |
|---|---|---|---|---:|
| **Aechol Sans（洄声黑体）** | Regular (400) | `fonts/otf/AecholSans-Regular.otf` | `fonts/woff2/AecholSans-Regular.woff2` | 8,225 |
| **Aechol Sans（洄声黑体）** | Medium (500) | `fonts/otf/AecholSans-Medium.otf` | `fonts/woff2/AecholSans-Medium.woff2` | 8,225 |
| **Aechol Display（洄声展示体）** | Regular (400) | `fonts/otf/AecholDisplay-Regular.otf` | `fonts/woff2/AecholDisplay-Regular.woff2` | 8,225 |
| **Aechol Display（洄声展示体）** | Medium (500) | `fonts/otf/AecholDisplay-Medium.otf` | `fonts/woff2/AecholDisplay-Medium.woff2` | 8,225 |

---

## 快速使用 / Quick Start

### 桌面端安装（Windows / macOS / Linux）
前往 [Releases](https://github.com/MartianJ666/AecholSans/releases) 下载最新版 `AecholSans-v1.1.0.zip`，解压后双击 `fonts/otf/` 下的 4 个 `.otf` 文件即可安装。

### 网页端使用（CSS `@font-face`）
```css
@font-face {
  font-family: "Aechol Sans";
  src: url("/fonts/AecholSans-Regular.woff2") format("woff2");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: "Aechol Sans";
  src: url("/fonts/AecholSans-Medium.woff2") format("woff2");
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: "Aechol Display";
  src: url("/fonts/AecholDisplay-Regular.woff2") format("woff2");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: "Aechol Display";
  src: url("/fonts/AecholDisplay-Medium.woff2") format("woff2");
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}

body {
  font-family: "Aechol Sans", -apple-system, BlinkMacSystemFont, sans-serif;
}

h1, h2 {
  font-family: "Aechol Display", "Aechol Sans", sans-serif;
}
```

---

## 致谢与协议 / Acknowledgments & License

- 本字体遵循 **[SIL Open Font License 1.1](OFL.txt)** 开源（保留字名 `Aechol`），个人与商业项目均可免费使用。
- 汉字笔画骨架数据致谢 [GlyphWiki](https://glyphwiki.org)（遵循 GlyphWiki License）；构建工具链基于 `fontTools` 与 `skia-pathops`。详见 [NOTICE](NOTICE)。
