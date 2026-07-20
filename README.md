# Auto Quote AI

一个可开源的自动报价系统 MVP：用户上传产品名称、规格、数量、历史单价等数据后，系统会自动识别字段、推断报价公式、生成预测报价，并把需要人工复核的行标出来。

这个项目适合做三类事情：

- 把人工报价经验沉淀成可验证的公式。
- 让客户上传自己的产品数据后先跑一版报价验证。
- 把报价人员从重复查表、套公式、返工核价里解放出来，把精力转向获客和成交。

## 功能

- 支持上传 CSV / Excel。
- 自动识别产品列、数量列、历史单价列和数值影响因子。
- 从历史报价样本中拟合报价公式。
- 输出公式置信度、验证误差和逐行复核建议。
- 自带 Web 页面，可以直接给客户演示。
- 不包含任何私有报价表，方便放到 GitHub 开源。

## 快速开始

```bash
cd open-source-auto-quote
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn auto_quote_ai.app:app --reload
```

打开浏览器访问：

```text
http://127.0.0.1:8000
```

页面里可以先点“使用示例数据”，也可以上传自己的 CSV / Excel。

## 数据格式建议

至少准备这些列：

```text
产品名称, 规格, 数量, 历史单价
```

为了让公式更准，建议增加：

```text
长度, 宽度, 面积, 重量, 材料成本, 加工费, 工艺, 材质, 地区, 客户等级
```

系统会自动从 `800x400`、`800×400` 这类规格里提取长宽和面积。

## 当前边界

这是一个通用开源 MVP，不会直接暴露你的私有行业报价表。当前版本使用统计拟合做公式推断；后续可以接入大模型，把字段理解、异常解释、公式命名和行业模板生成做得更智能。

正式商用前建议：

- 用 50 条以上历史报价验证。
- 保留“需复核”机制，不要让系统静默报出低置信度价格。
- 把复核后的真实价格持续回传，形成每个行业自己的报价模板。

## GitHub 开源建议

```bash
git init
git add .
git commit -m "Initial open-source auto quote AI MVP"
```

然后在 GitHub 创建空仓库，把远程地址加进来：

```bash
git remote add origin git@github.com:YOUR_NAME/auto-quote-ai.git
git branch -M main
git push -u origin main
```

## License

MIT

