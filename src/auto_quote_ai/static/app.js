const fileInput = document.querySelector("#file");
const demoButton = document.querySelector("#demo");
const copyButton = document.querySelector("#copy");
const statusBox = document.querySelector("#status");
const formulaBox = document.querySelector("#formula");

fileInput.addEventListener("change", async () => {
  if (!fileInput.files.length) return;
  await analyzeFile(fileInput.files[0]);
});

demoButton.addEventListener("click", async () => {
  const response = await fetch("/static/demo.csv");
  const blob = await response.blob();
  const file = new File([blob], "demo.csv", { type: "text/csv" });
  await analyzeFile(file);
});

copyButton.addEventListener("click", async () => {
  await navigator.clipboard.writeText(formulaBox.textContent);
  statusBox.textContent = "公式已复制";
});

async function analyzeFile(file) {
  statusBox.textContent = "正在分析报价数据...";
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch("/api/analyze", {
    method: "POST",
    body: formData,
  });
  const payload = await response.json();
  if (!response.ok) {
    statusBox.textContent = payload.detail || "分析失败";
    return;
  }
  render(payload);
  statusBox.textContent = `已完成 ${file.name} 的公式分析`;
}

function render(data) {
  const reviewCount = data.quote_lines.filter((line) => line.needs_review).length;
  document.querySelector("#rows").textContent = data.row_count;
  document.querySelector("#confidence").textContent = `${Math.round(data.formula.confidence * 100)}%`;
  document.querySelector("#mape").textContent =
    data.formula.validation_mape === null ? "-" : `${Math.round(data.formula.validation_mape * 1000) / 10}%`;
  document.querySelector("#review").textContent = reviewCount;

  formulaBox.textContent = data.formula.expression;

  const mapping = document.querySelector("#mapping");
  mapping.innerHTML = "";
  addMapping(mapping, "产品列", data.mapping.product_name);
  addMapping(mapping, "价格列", data.mapping.target_price);
  addMapping(mapping, "数量列", data.mapping.quantity);
  addMapping(mapping, "数值因子", data.mapping.numeric_features.join(", "));

  const suggestions = document.querySelector("#suggestions");
  suggestions.innerHTML = "";
  data.suggestions.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    suggestions.append(li);
  });

  const lines = document.querySelector("#lines");
  lines.innerHTML = "";
  data.quote_lines.slice(0, 100).forEach((line) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${line.row}</td>
      <td>${escapeHtml(line.product_name || "-")}</td>
      <td>${money(line.predicted_unit_price)}</td>
      <td>${line.quantity ?? "-"}</td>
      <td>${money(line.predicted_amount)}</td>
      <td>${line.error_rate === null ? "-" : `${Math.round(line.error_rate * 1000) / 10}%`}</td>
      <td><span class="tag ${line.needs_review ? "warn" : ""}">${line.needs_review ? "复核" : "通过"}</span></td>
    `;
    lines.append(tr);
  });
}

function addMapping(parent, label, value) {
  const dt = document.createElement("dt");
  const dd = document.createElement("dd");
  dt.textContent = label;
  dd.textContent = value || "-";
  parent.append(dt, dd);
}

function money(value) {
  return value === null || value === undefined ? "-" : `¥${Number(value).toFixed(2)}`;
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

