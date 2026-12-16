# V3.6 参数与验证

在单个 skill 目录运行。完整包的公共脚本位于 renderer，示例目录位于 examples。内置命令会优先使用带依赖的 Codex Python，也可设 OKOU_PYTHON。自备 Python 3.10+ 环境可在独立虚拟环境中安装 scripts/requirements.txt。需要解码时优先用 zxing-cpp，Mac 本机也可用 Swift 和 Vision。运行脚本不会访问链接或自动安装包。本机版解码时也可读取独立的 ~/.cache/okou-poster-v3/qr-3.2.2 依赖目录，移机时用 requirements.txt 安装到目标环境即可。

```sh
sh scripts/render-v3.sh references/commercial.json /tmp/okou-try
sh scripts/render-v3.sh /path/to/brief.json /tmp/okou-plan --formats story,screen --plan
sh scripts/render-v3.sh /path/to/brief.json /tmp/okou-proof --formats print --styles bauhaus
```

输出目录须为空或不存在。默认绘制 brief 中的 render 数组，缺省为 print。可用 --formats、--styles 传逗号分隔的列表。--plan 只产出计划区域，不需要成品图。先看 [本风格的可运行示例](commercial.json)。示例中的名称、时间、地点均为虚构演示内容，应用到新主题时替换素材与配置。

<a id="type36"></a>
## V3.6 短标题与印刷效果

默认 social 画幅为 1440 × 1920。用 edition.py 生成的短英文简报内含 auto_type。标题最多 5 词、32 个 ASCII 字符，副标题可省略，最多 9 词、58 个 ASCII 字符，词间一个空格。其他画幅、混排和长文案沿用原排版路径。每个风格可独立使用，六风格请保持六个目录并列。

**V3.6 生成无字底图与自动选色**

对短英文 social 使用下列命令。把可见的主体与动作写入 --subject。通用主体描述不带配色、印刷工艺或海报文案。相同主题需要六种风格时可加 --styles all，六个 Skill 目录并列。若用户授权装饰艺术和粗野主义展示大写可加 --display-caps。

~~~sh
python3 scripts/edition.py ./study "In Flight" "Aviation Exhibition" --subject "one polished vintage passenger plane climbing above clouds"
python3 scripts/poster.py ./study/brief.json ./study/plan --plan
~~~

逐款取 plan.json 的 results[].plate.prompt 作为完整生图提示。每款只取自己的字符串。这里已有独立的色板、材质、预期墨色、留白范围和底色明暗。不要给整批附加统一的工艺、滤镜或色彩。每个风格键独立记录提示词和生成文件，不得将副标题、十六进制色值或尺寸当成图内文字。首轮实测仅用每款首次有效结果，禁止另外生图测试接口。原图按 brief.json 中的相对路径存放后执行正式渲染。

~~~sh
python3 scripts/poster.py ./study/brief.json ./study/rendered
~~~

脚本读取裁切后各行的实际亮度，比较本风格允许的主、副标题墨色和备选位置。优先保留原字号与风格，在对比不足时比较浅色反白、深色字或本风格的深墨版本。正文与装饰图不加补丁，底图保持不变。auto_type 的 ink_changed 和 position_changed 分别记录换墨和排版变动。背景复核沿用旧版阈值，导出成功不表示视觉合格。合同色、品牌字形和手工字框需要固定时使用显式 blocks 并移除 auto_type。旧 3.5 简报保留原有选位逻辑，需要新版选色时用新版 edition.py 重建简报。

**首轮自动验证**

1. 先运行下方 edition.py 和 --plan。--subject 会自动写入每款 layout.auto_type.quiet_zones 的 rect_pct。省略该参数时按本风格单独组织提示词。数组为相对成品宽高的左、上、右、下百分比。保留自然低细节区域，禁止画出分区边界。阴影、边框和孤立轮廓也要让开文字。
2. 每款放入一张原始 RGB 或 RGBA 画面，路径沿用简报。运行 poster.py 或 render-v3.sh。脚本按真实字形选断行，测量主副标题间距和边界，对实际置入图的字行及周边采样，再对靠前的候选逐行复查。整个选择先于绘制。默认不重绘底图、不遮盖画面、不改变字号以外的字形比例。每款只产生一份成稿。
3. 看 layout.json 内 auto_type 的 choice、candidates、changed、blocks、plate_sha256、unresolved 及 background_review。changed 表示最终字框或墨色与计划不同。找不到无预警方案时保留预警和风险最低的可用方案。硬性越界、保护区冲突或缺字仍会报告失败。即使没有预警也要目测轮廓、留白和反差。
4. 用户要求不手调或看首轮时，保留初始 brief.json、首张底图、原样渲染结果和全部失败记录。禁止为改善观感重抽、改简报、改变裁切或手动移动文字。只允许恢复缺文件、网络或依赖故障，沿用已有生成编号。用户要求修订时另存一版。修改 blocks 后自动选择会让位于显式字框，删除 auto_type 也可固定排版。若要锁定脚本所选字框，复制结果 auto_type.blocks 回原布局后删除 auto_type。



先读当前 SKILL.md 里的构图与字形约定，再决定底图留白。短英文标题配一段副标题时，从任一风格目录生成可改的简报。命令只新建 brief.json，遇到同名文件即停止。把无字图按风格英文键放到简报旁 originals/ 目录。示例文案仅用于演示。

~~~sh
python3 scripts/edition.py ./proof "Open Studio" "A day of design"
sh scripts/render-v3.sh ./proof/brief.json ./proof/plan --plan
sh scripts/render-v3.sh ./proof/brief.json ./proof/render
~~~

六个风格目录并列时给 edition.py 加 --styles all。需要粗野主义和装饰艺术英文标题以大写展示时加 --display-caps。这样写入样式级 headline_case=upper，原文保留在 copy_blocks。客户指定大小写时省略开关。默认 social 为 1440 × 1920，另支持 --format square、print、portrait。无二维码时简报不写 link、qr 或 cta，无推广文案时不预留位置。长文案、横构图、额外信息或品牌标志可按下一节的手工框配置。

- 每款自带真实字库与授权文件。直接用生成的 blocks，省略 font 属性与外部 fonts 映射以使用配套字体。英文主副标题的内置字体随 SVG 嵌入，供支持 @font-face 的查看器使用。PDF 内嵌子集。使用不支持 SVG 字体的编辑器时加载 assets/fonts 下的 TTF。客户字体及 CJK 保留原有配置。
- 手动断行后可加 line_scale，如 [1.25,1]。比例数须与 lines 等长。脚本用每行实际字形重算字号、基线和占地。重新断行时重设或删掉 line_scale。留白不足时先换行、调宽、调位置，避免让主标题缩成小标签。
- 短标题模板默认 min_type_margin=30，单位为短边的千分之一。观察最终画幅，把可能碰字的真实轮廓、射线、孤立飞翼等用 layout.type_keepout 标注成 [[x,y,w,h],…]。留足额外呼吸空间。正式渲染逐行检查与保护区的交集。相交时核实标注并调整字框。二维码沿用独立 protected_boxes。--plan 返回计划框和二维码预检，正式渲染才会测量字形。未标注细节仍须看图检查。
- 正式排版会把每一行映射回实际裁切后的 RGB 或 RGBA 底图。查看 layout.json 的 background_review。行框里至少 2% 采样点与文字亮度对比低于 1.85，或副标题下背景亮度第 96 与第 4 百分位的差达到 0.45 时，提示复看。阈值用于查找潜在碰线和跨色区，并非可读性认证。检查整行外接框可能包含字间空隙，细线也可能漏检。叠加额外几何图形、有意套印或未运行采样时请直接检查成稿。发现穿字或字形消失时移动文字，重新渲染再核对。
- 孔版印刷 layout.ink_grain 可在 0–1.6 调整，默认 1，0 关闭。它按版面尺寸生成可复现的纸色针孔与蓝、粉墨粒，SVG 的 ink-grain 组可单独隐藏。小字、标志和二维码保持清晰。先在底图中完成大网点、双色叠印与纸纤维，再比较缩略图和 100% 局部。其他风格的纸张和颜料质地在生图时指定。

## 简报

以下是最少字段的文字版示范，正式稿按风格增加底图或几何图形。

```json
{
  "render": ["print"],
  "copy_blocks": {"headline": "Night Waves", "cta": "Hear the music"},
  "styles": {
    "bauhaus": {
      "subject": "A record touching the edge of a tilted plane",
      "prompt": "Original cobalt record balancing on a tilted red plane",
      "layouts": {
        "print": {
          "paper": "#f7edcf",
          "shapes": [
            {"circle": [655, 679, 285], "fill": "#1245b4"},
            {"circle": [655, 679, 82], "fill": "#f7edcf"},
            {"path": "M55 1095 L935 935", "stroke": "#df3716", "width": 44}
          ],
          "blocks": {
            "headline": {"box": [56, 58, 870, 300], "size": 160},
            "cta": {"box": [276, 1300, 630, 95], "size": 46}
          },
          "qr": {"box": [55, 1250, 185, 185]}
        }
      }
    }
  }
}
```

- `copy_blocks` 只放需要排版的全文。常用 headline、subheadline、body_copy、date、location、brand_name、cta。其他字段如价格、说明也可用。自定义 blocks 时每段原文对应一个键。文本为字符串，数字和日期也用引号。只有标题时去掉不需要的字段。来源与提示词留在文案外。
- 顶层 `link` 可设为 `{"url":"https://example.org/program","qr":true,"targets":["cta"]}`。示例域名只用于离线测试。未确认链接时删除整个 link。仅需可点击文字就设 qr 为 false，纯扫码可设 targets 为空数组。二维码相对独立，预留 qr.box 不会开启二维码。qr.ink、qr.paper 使用六位十六进制颜色，quiet 默认为 5。
- 顶层 `logo` 填相对路径如 `assets/logo.png`，每款手工版面增加 `"logo":{"box":[740,65,180,80]}`。文件路径按 brief 所在目录解析，接受本地 RGB PNG、JPEG 和透明 PNG。若用原始 SVG 标志，在保留原件的同时提供高分辨率透明 PNG 供排版，需保持矢量时使用能原样置入的设计工具。
- `formats` 用于覆写或新增规格。例如 `{"a4":{"bleed_mm":3,"safe_mm":5,"dpi":300},"banner":{"pixels":[2400,800]},"card":{"trim_mm":[105,148],"dpi":300}}`。把需要的键加入 render 数组。像素画幅可用 dpi 控制物理大小。trim_mm 与 pixels 二选一。出血增加输出像素，不改变成品框。
- `styles` 的键取当前目录名去掉 -poster。配置 file 为主图文件名，artwork 可按画幅替换，如 `{"screen":"assets/horizontal.png"}`。layouts 按画幅指定对象，`*` 可用于相同比例的通用布局。layout.file 优先级最高。背景默认匹配画幅，大幅错位会报错。确认裁切后显式使用 `"fit":"cover"`，保留全图时用 `"fit":"contain"` 配合 image_box。没有 blocks 时按内容和画幅生成分区草案，须查看 plan 和实际成图再定稿。纯文字作品显式使用 type_only。几何图形支持 rect、circle、绝对 M L C Z 路径，用空格分隔坐标，曲线每一段都写命令。
- 全部坐标以成品短边为 1000，左上为原点，向右向下为正。2∶3 画布是 1000 × 1500。框均为 [左,上,宽,高]。负坐标可以绘制背景出血。blocks 的字段支持 box、size（字号上限）、tracking（字距 em）、gap（相邻字形边界间距 em）、align（left/center/right）、valign（start/middle/end）、color、font、lines。lines 只改换行，不能改字或标点。可在 style 上用 lines、wrap[画幅] 和 breaks[字段]。文案改动后清除过期断行再自动重排。字体按字宽与字形上下边界缩放。位置、字体、色值、断行都会记录到 layout.json。
- 内置字体别名见 scripts/typeset.py 的 FONT，常用 regular、medium、bold、geometric、heavy、condensed、deco、soft、italic、han、han-bold、han-serif。缺字体或品牌指定字体可用顶层 `"fonts":{"medium":{"file":"fonts/Brand.ttf","weight":600}}`。使用有授权并覆盖目标语言的静态 TTF。没有可用字形会报错。未嵌入的 SVG 字体可能被查看器替换。

<a id="composition"></a>
## 先检查画幅与尺度

读实际的底图尺寸。提示词写了 3∶4 也可能得到 2∶3 的图片。先按整个成品框排主图和标题，确认画面能容纳所需的辅助信息，再判断是否需要单独的图框。

例如，将 2∶3 插画置入 3∶4 页面，按整页宽度等比铺开会在上下合计裁掉原图高度的约 11%。可先预览整页 `fit=cover`，检查鸟翼、边框等关键细节。需要完整保留边框时，先试整页 `fit=contain`，再利用自然余白。将图框先缩窄再用 `contain` 可能在两个方向同时出现多余纸边。保留真实比例，勿拉伸。

若二维码位于底图以外，脚本会显示图片在成品框内的实际铺放面积占比。查看 `qr_preflight.placement` 中的 `visible_image_pct` 和 `qr_outside_image`。该面积包括图片本身的留白。它用于比较同一构图的不同排法，不给作品打分。遇到此提示时，在同一底图上对照保留主图尺度的方案，观察空白是否承担对齐、节奏或阅读功能。

<a id="qr-preflight"></a>
## 二维码预检

在当前画幅的 layout 中可加入 `"protected_boxes": [[560, 460, 140, 190], [800, 1000, 90, 240]]`，按最终可见画面标记关键轮廓。示例坐标仅说明格式。坐标按成品短边 1000 换算，每项为左、上、宽、高。换画幅、重裁或换底图后重新标注。检查范围为含静区的完整正方形，矩形 qr.box 取居中内接正方形。与保护区重叠会停止输出。

生成底图后重跑 `--plan`，查看 `qr_preflight` 和 `warnings`。目录中缺少实际素材时会标记 `pending`，不能据此认为已检查真实画面。图像路径相对 brief。正式渲染会再次检查。

- 脚本按最终裁切和矢量层在内存中读取放码前的局部图像。若强色差像素和明显边缘都较多，`QR covers detailed artwork` 会要求移动扫码组。检查静区内也可能被遮住的细线。自带的额外码底矩形不能用来遮掩冲突。
- `checked` 表示执行了局部检查。detail_pct 和 edge_pct 反映采样位置的颜色变化，不能识别鸟翼、品牌标志等语义。淡彩、低反差轮廓可能漏检，粗颗粒也可能触发。结合保护框和放码前后的局部对照判断。
- 省略 `qr.paper` 时，优先采用符合反差要求的局部浅色中位值，再尝试版面纸色，最后用白色。显式指定的六位色值优先。白底与周围色彩不连贯时会提示复看。检查 `qr_preflight.paper`。深色背景优先找同画面中的浅色留白。
- 正式排字后检查二维码与行动文案的实际边缘间距。若最近一行距码超过码宽的 60%，会提示复核对齐与距离。该值只用于筛查。无扫码需求时本节检查关闭。

## 验证范围

先运行 `--plan` 检查分区。若出现 `Interrupted artwork`，按提示定位 `shapes[i].rect`，在相同的主图尺度下移除遮挡并重新安排信息区。检查使用裁切后的可见图框。若实心矩形包含已启用的二维码、行动文案或链接文字的框中心，横跨图框至少 65%，厚度为另一方向的 3.5%–35%，两侧都有图且较薄一侧只剩 12% 以内，预检会拦截。侧栏按相同规则旋转检查。`contain` 需在渲染时根据实际图片比例判断。简报仍使用 `"version": 3`。

这是对常见矩形遮挡的几何检查。绘入图像的色块、不规则路径、纯矢量构图、紧贴边缘的遮挡、文字下的实际纹理均需目检。不要通过微调阈值附近的位置规避检查。

程序在单张 PDF 与 SVG 上核对文字、超界、字框重叠、链接及印刷框，在 PDF 渲染出的最终 PNG 上核对像素和按需解码。多页时合并 collection.pdf 并再查链接。layout.json 里的 warnings 需要视觉复核，failures 非空或退出状态非零时停止交付相关稿件。保留修订前样本。脚本不会替代审美判断、底图 OCR、全页反差判断、网络访问或印厂打样。

V2 兼容模式仅用于旧方形示例及其适配，可继续用 `node scripts/render.cjs references/input.json /tmp/okou-legacy square,portrait,wide,print`。需要 Node.js、@napi-rs/canvas 和 sharp。V2 不读取商业版 layouts 或 link。新版的短边归一坐标和旧版 zones 分开使用。
