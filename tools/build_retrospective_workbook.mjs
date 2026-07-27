import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const analysisDir = path.resolve("results", "retrospective_analysis");
const payload = JSON.parse(
  await fs.readFile(path.join(analysisDir, "ANALYSIS_PAYLOAD.json"), "utf8"),
);
const deliveryDir = path.resolve("outputs", "retrospective_20260727");
await fs.mkdir(deliveryDir, { recursive: true });

const workbook = Workbook.create();
const navy = "#17365D";
const blue = "#D9EAF7";
const lightBlue = "#EEF5FB";
const green = "#E2F0D9";
const amber = "#FFF2CC";
const red = "#FCE4D6";
const gray = "#E7E6E6";
const white = "#FFFFFF";

function writeTable(sheet, startCell, headers, rows, tableName) {
  const startMatch = /^([A-Z]+)(\d+)$/.exec(startCell);
  if (!startMatch) throw new Error(`Invalid start cell: ${startCell}`);
  const startRow = Number(startMatch[2]);
  const startCol = columnNumber(startMatch[1]);
  const endCol = columnLabel(startCol + headers.length - 1);
  const endRow = startRow + rows.length;
  const range = sheet.getRange(`${startCell}:${endCol}${endRow}`);
  range.values = [headers, ...rows];
  const header = sheet.getRange(`${startMatch[1]}${startRow}:${endCol}${startRow}`);
  header.format = {
    fill: navy,
    font: { bold: true, color: white },
    wrapText: true,
    verticalAlignment: "center",
  };
  header.format.rowHeight = 32;
  const table = sheet.tables.add(
    `${startCell}:${endCol}${endRow}`,
    true,
    tableName,
  );
  table.showFilterButton = true;
  return { startRow, endRow, startCol, endCol };
}

function columnNumber(label) {
  let value = 0;
  for (const ch of label) value = value * 26 + ch.charCodeAt(0) - 64;
  return value;
}

function columnLabel(number) {
  let value = number;
  let label = "";
  while (value > 0) {
    const remainder = (value - 1) % 26;
    label = String.fromCharCode(65 + remainder) + label;
    value = Math.floor((value - 1) / 26);
  }
  return label;
}

function pct(value) {
  return value === "" || value === null || value === undefined
    ? null
    : Number(value) / 100;
}

function addTitle(sheet, title, subtitle, endColumn = "Q") {
  sheet.showGridLines = false;
  sheet.getRange(`A1:${endColumn}1`).merge();
  sheet.getRange("A1").values = [[title]];
  sheet.getRange("A1").format = {
    fill: navy,
    font: { bold: true, color: white, size: 16 },
    verticalAlignment: "center",
  };
  sheet.getRange("A1").format.rowHeight = 30;
  sheet.getRange(`A2:${endColumn}2`).merge();
  sheet.getRange("A2").values = [[subtitle]];
  sheet.getRange("A2").format = {
    fill: lightBlue,
    font: { italic: true, color: "#404040" },
    wrapText: true,
  };
  sheet.getRange("A2").format.rowHeight = 34;
}

const overview = workbook.worksheets.add("Overview");
addTitle(
  overview,
  "Journal1 Retrospective Product-Disjoint Analysis",
  "Fixed-policy re-analysis. The test subset is product-disjoint but not genuinely untouched because all 349 images influenced historical rule development.",
  "H",
);
overview.getRange("A4:B8").values = [
  ["Analysis label", payload.metadata.analysis_label],
  ["Seed", payload.metadata.seed],
  ["Total images", payload.metadata.n_images],
  ["Development images", payload.metadata.n_development],
  ["Retrospective-test images", payload.metadata.n_retrospective_test],
];
overview.getRange("A4:A8").format = { fill: blue, font: { bold: true } };
overview.getRange("A4:B8").format.borders = {
  preset: "outside",
  style: "thin",
  color: "#A6A6A6",
};
overview.getRange("A10:H10").values = [[
  "BSP test precision",
  "",
  "SSP test precision",
  "",
  "SSP CI95 lower",
  "",
  "SSP test coverage",
  "",
]];
overview.getRange("A10:H10").format = {
  fill: navy,
  font: { bold: true, color: white },
};
overview.getRange("A11:H11").values = [[null, "", null, "", null, "", null, ""]];
overview.getRange("A11:H11").format = {
  fill: green,
  font: { bold: true, size: 14 },
  numberFormat: "0.00%",
};
overview.getRange("A14:D14").values = [[
  "FAST test accuracy",
  "",
  "DEEP test accuracy",
  "",
]];
overview.getRange("A14:D14").format = {
  fill: navy,
  font: { bold: true, color: white },
};
overview.getRange("A15:D15").values = [[null, "", null, ""]];
overview.getRange("A15:D15").format = {
  fill: blue,
  font: { bold: true, size: 14 },
  numberFormat: "0.00%",
};
overview.getRange("A18:H20").merge();
overview.getRange("A18").values = [[payload.metadata.warning]];
overview.getRange("A18").format = {
  fill: amber,
  font: { bold: true, color: "#7F6000" },
  wrapText: true,
  verticalAlignment: "center",
};
overview.getRange("A4:A20").format.columnWidth = 24;
overview.getRange("B4:B20").format.columnWidth = 30;
overview.getRange("C4:H20").format.columnWidth = 19;
overview.freezePanes.freezeRows(2);

const policySheet = workbook.worksheets.add("Policy Results");
addTitle(
  policySheet,
  "BSP / SSP Split Results",
  "Percentages are formula-driven from the count columns. Confidence intervals are exact two-sided 95% Clopper-Pearson intervals.",
  "Q",
);
const policyHeaders = [
  "Policy",
  "Split",
  "Total",
  "Eligible",
  "Spoken",
  "Coverage",
  "Request new view",
  "Correct",
  "Wrong",
  "Wrong / eligible",
  "Precision",
  "CI95 low",
  "CI95 high",
  "FAST chosen",
  "DEEP chosen",
  "Median latency (s)",
  "Median spoken latency (s)",
];
const policyRows = payload.policy_summary.map((row) => [
  row.policy,
  row.split,
  Number(row.n_total),
  Number(row.eligible_n),
  Number(row.spoken_n),
  null,
  Number(row.request_new_view_n),
  Number(row.spoken_correct_n),
  Number(row.wrong_spoken_n),
  null,
  null,
  pct(row.precision_ci95_low_pct),
  pct(row.precision_ci95_high_pct),
  Number(row.fast_chosen_n),
  Number(row.deep_chosen_n),
  Number(row.median_total_latency_s),
  row.median_total_latency_s_spoken === ""
    ? null
    : Number(row.median_total_latency_s_spoken),
]);
const policyRange = writeTable(
  policySheet,
  "A4",
  policyHeaders,
  policyRows,
  "PolicyResultsTable",
);
for (let row = 5; row <= policyRange.endRow; row += 1) {
  policySheet.getRange(`F${row}`).formulas = [[`=IFERROR(E${row}/D${row},0)`]];
  policySheet.getRange(`J${row}`).formulas = [[`=IFERROR(I${row}/D${row},0)`]];
  policySheet.getRange(`K${row}`).formulas = [[`=IFERROR(H${row}/E${row},0)`]];
}
policySheet.getRange(`F5:F${policyRange.endRow}`).format.numberFormat = "0.00%";
policySheet.getRange(`J5:M${policyRange.endRow}`).format.numberFormat = "0.00%";
policySheet.getRange(`P5:Q${policyRange.endRow}`).format.numberFormat = "0.000";
policySheet.getRange(`A5:B${policyRange.endRow}`).format.columnWidth = 27;
policySheet.getRange(`C5:O${policyRange.endRow}`).format.columnWidth = 14;
policySheet.getRange(`P5:Q${policyRange.endRow}`).format.columnWidth = 20;
policySheet.getRange(`A7:Q8`).format.fill = green;
policySheet.freezePanes.freezeRows(4);

const routeSheet = workbook.worksheets.add("Route Results");
addTitle(
  routeSheet,
  "FAST / DEEP Split Results",
  "Brand-or-product accuracy on eligible images; exact 95% binomial confidence intervals.",
  "I",
);
const routeHeaders = [
  "Route",
  "Split",
  "Total",
  "Eligible",
  "Accuracy",
  "Correct",
  "CI95 low",
  "CI95 high",
  "Median latency (s)",
];
const routeRows = payload.route_summary.map((row) => [
  row.route,
  row.split,
  Number(row.n_total),
  Number(row.eligible_n),
  null,
  Number(row.correct_n),
  pct(row.accuracy_ci95_low_pct),
  pct(row.accuracy_ci95_high_pct),
  Number(row.median_total_latency_s),
]);
const routeRange = writeTable(
  routeSheet,
  "A4",
  routeHeaders,
  routeRows,
  "RouteResultsTable",
);
for (let row = 5; row <= routeRange.endRow; row += 1) {
  routeSheet.getRange(`E${row}`).formulas = [[`=IFERROR(F${row}/D${row},0)`]];
}
routeSheet.getRange(`E5:E${routeRange.endRow}`).format.numberFormat = "0.00%";
routeSheet.getRange(`G5:H${routeRange.endRow}`).format.numberFormat = "0.00%";
routeSheet.getRange(`I5:I${routeRange.endRow}`).format.numberFormat = "0.000";
routeSheet.getRange(`A5:B${routeRange.endRow}`).format.columnWidth = 24;
routeSheet.getRange(`C5:I${routeRange.endRow}`).format.columnWidth = 18;
routeSheet.getRange(`A9:I10`).format.fill = green;
routeSheet.freezePanes.freezeRows(4);

const kbSheet = workbook.worksheets.add("KB Leakage");
addTitle(
  kbSheet,
  "Exact-KB Seen vs Unseen Results — Retrospective Test Only",
  "Seen means an exact GT product/BPOM ID match, or an exact normalized brand-product-variant label match. Empty exact-label strata are retained explicitly.",
  "L",
);
const kbHeaders = [
  "System",
  "Type",
  "KB status",
  "Eligible",
  "Evaluated / spoken",
  "Correct",
  "Metric",
  "Metric value",
  "CI95 low",
  "CI95 high",
  "Coverage",
  "Interpretation",
];
const kbRows = payload.kb_summary.map((row) => [
  row.system,
  row.system_type,
  row.kb_status,
  Number(row.eligible_n),
  Number(row.evaluated_or_spoken_n),
  Number(row.correct_n),
  row.metric_name,
  pct(row.metric_pct),
  pct(row.metric_ci95_low_pct),
  pct(row.metric_ci95_high_pct),
  pct(row.coverage_pct),
  row.evaluated_or_spoken_n === 0
    ? "No observations in this stratum"
    : row.system_type === "selective_policy"
      ? "Precision conditional on speaking"
      : "Accuracy across eligible images",
]);
const kbRange = writeTable(
  kbSheet,
  "A4",
  kbHeaders,
  kbRows,
  "KBLeakageTable",
);
kbSheet.getRange(`H5:K${kbRange.endRow}`).format.numberFormat = "0.00%";
kbSheet.getRange(`A5:C${kbRange.endRow}`).format.columnWidth = 27;
kbSheet.getRange(`D5:K${kbRange.endRow}`).format.columnWidth = 18;
kbSheet.getRange(`G5:G${kbRange.endRow}`).format.columnWidth = 28;
kbSheet.getRange(`L5:L${kbRange.endRow}`).format.columnWidth = 32;
kbSheet.getRange(`A5:L${kbRange.endRow}`).format.wrapText = true;
kbSheet.freezePanes.freezeRows(4);

const balanceSheet = workbook.worksheets.add("Split Balance");
addTitle(
  balanceSheet,
  "Split Balance",
  "View and annotation-quality distributions for all, development, and retrospective-test subsets.",
  "E",
);
const balanceHeaders = ["Dimension", "Category", "Split", "Count", "Within split"];
const balanceRows = payload.split_balance.map((row) => [
  row.dimension,
  row.category,
  row.split,
  Number(row.count),
  pct(row.pct_within_split),
]);
const balanceRange = writeTable(
  balanceSheet,
  "A4",
  balanceHeaders,
  balanceRows,
  "SplitBalanceTable",
);
balanceSheet.getRange(`E5:E${balanceRange.endRow}`).format.numberFormat = "0.00%";
balanceSheet.getRange(`A5:C${balanceRange.endRow}`).format.columnWidth = 24;
balanceSheet.getRange(`D5:E${balanceRange.endRow}`).format.columnWidth = 16;
balanceSheet.freezePanes.freezeRows(4);

const manifestSheet = workbook.worksheets.add("Split Manifest");
addTitle(
  manifestSheet,
  "Product-Disjoint Split Manifest",
  "One row per image. product_group_key is the normalized grouping key used to prevent identity overlap.",
  "N",
);
const manifestHeaders = [
  "Image",
  "Split",
  "Product group key",
  "Product ID",
  "GT brand",
  "GT product",
  "GT variant",
  "GT BPOM",
  "View",
  "Quality",
  "KB status",
  "Seen exact ID",
  "Seen exact label",
  "Seen any",
];
const manifestRows = payload.manifest.map((row) => [
  row.image_name,
  row.split,
  row.product_group_key,
  row.product_id,
  row.gt_brand,
  row.gt_product_name,
  row.gt_variant,
  row.gt_bpom,
  row.gt_view,
  row.gt_quality,
  row.kb_status,
  Boolean(row.kb_seen_exact_id),
  Boolean(row.kb_seen_exact_label),
  Boolean(row.kb_seen_any),
]);
const manifestRange = writeTable(
  manifestSheet,
  "A4",
  manifestHeaders,
  manifestRows,
  "SplitManifestTable",
);
manifestSheet.getRange(`A5:B${manifestRange.endRow}`).format.columnWidth = 22;
manifestSheet.getRange(`C5:C${manifestRange.endRow}`).format.columnWidth = 46;
manifestSheet.getRange(`D5:N${manifestRange.endRow}`).format.columnWidth = 22;
manifestSheet.getRange(`A5:N${manifestRange.endRow}`).format.wrapText = false;
manifestSheet.freezePanes.freezeRows(4);
manifestSheet.freezePanes.freezeColumns(2);

const methodsSheet = workbook.worksheets.add("Methods");
addTitle(
  methodsSheet,
  "Methods, Definitions, and Input Hashes",
  "Audit trail for the retrospective analysis.",
  "C",
);
const methodRows = [
  ["Analysis label", payload.metadata.analysis_label],
  ["Seed", payload.metadata.seed],
  ["Target test fraction", payload.metadata.test_fraction_target],
  ["Images", payload.metadata.n_images],
  ["Product groups", payload.metadata.n_product_groups],
  ["Development images", payload.metadata.n_development],
  ["Retrospective-test images", payload.metadata.n_retrospective_test],
  ["KB rows", payload.metadata.kb_rows],
  ["Confidence interval", payload.metadata.confidence_interval],
  ["BSP mapping", payload.metadata.policy_mapping.BSP],
  ["SSP mapping", payload.metadata.policy_mapping.SSP],
  ["Warning", payload.metadata.warning],
  [
    "seen_exact_id",
    payload.metadata.kb_seen_definition.seen_exact_id,
  ],
  [
    "seen_exact_label",
    payload.metadata.kb_seen_definition.seen_exact_label,
  ],
  [
    "unseen_exact_sku",
    payload.metadata.kb_seen_definition.unseen_exact_sku,
  ],
];
methodsSheet.getRange(`A4:B${3 + methodRows.length}`).values = methodRows;
methodsSheet.getRange(`A4:A${3 + methodRows.length}`).format = {
  fill: blue,
  font: { bold: true },
};
methodsSheet.getRange(`A4:B${3 + methodRows.length}`).format.borders = {
  preset: "outside",
  style: "thin",
  color: "#A6A6A6",
};
let hashStart = 5 + methodRows.length;
methodsSheet.getRange(`A${hashStart}:C${hashStart}`).values = [[
  "Input",
  "Path",
  "SHA-256",
]];
methodsSheet.getRange(`A${hashStart}:C${hashStart}`).format = {
  fill: navy,
  font: { bold: true, color: white },
};
const hashRows = Object.entries(payload.metadata.input_files).map(([name, item]) => [
  name,
  item.path,
  item.sha256,
]);
methodsSheet.getRange(
  `A${hashStart + 1}:C${hashStart + hashRows.length}`,
).values = hashRows;
methodsSheet.getRange(`A4:A${hashStart + hashRows.length}`).format.columnWidth = 24;
methodsSheet.getRange(`B4:B${hashStart + hashRows.length}`).format.columnWidth = 64;
methodsSheet.getRange(`C4:C${hashStart + hashRows.length}`).format.columnWidth = 72;
methodsSheet.getRange(`A4:C${hashStart + hashRows.length}`).format.wrapText = true;
methodsSheet.freezePanes.freezeRows(2);

// Add cross-sheet formulas only after every referenced sheet exists.
overview.getRange("A11:H11").formulas = [[
  "='Policy Results'!K9",
  '=""',
  "='Policy Results'!K10",
  '=""',
  "='Policy Results'!L10",
  '=""',
  "='Policy Results'!F10",
  '=""',
]];
overview.getRange("A15:D15").formulas = [[
  "='Route Results'!E9",
  '=""',
  "='Route Results'!E10",
  '=""',
]];

const outputPath = path.join(
  analysisDir,
  "JOURNAL1_RETROSPECTIVE_ANALYSIS.xlsx",
);
const deliveryPath = path.join(
  deliveryDir,
  "JOURNAL1_RETROSPECTIVE_ANALYSIS.xlsx",
);

const checks = [];
checks.push(
  (
    await workbook.inspect({
      kind: "table",
      range: "Overview!A1:H20",
      include: "values,formulas",
      tableMaxRows: 20,
      tableMaxCols: 8,
      maxChars: 6000,
    })
  ).ndjson,
);
checks.push(
  (
    await workbook.inspect({
      kind: "table",
      range: "Policy Results!A4:Q10",
      include: "values,formulas",
      tableMaxRows: 10,
      tableMaxCols: 17,
      maxChars: 6000,
    })
  ).ndjson,
);
checks.push(
  (
    await workbook.inspect({
      kind: "match",
      searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
      options: { useRegex: true, maxResults: 100 },
      summary: "final formula error scan",
    })
  ).ndjson,
);
await fs.writeFile(
  path.join(deliveryDir, "inspection.ndjson"),
  checks.join("\n"),
  "utf8",
);

const previews = [
  ["Overview", "A1:H20", "overview.png"],
  ["Policy Results", "A1:Q10", "policy_results.png"],
  ["Route Results", "A1:I10", "route_results.png"],
  ["KB Leakage", "A1:L16", "kb_leakage.png"],
  ["Split Balance", "A1:E25", "split_balance.png"],
  ["Split Manifest", "A1:N24", "split_manifest.png"],
  ["Methods", `A1:C${hashStart + hashRows.length}`, "methods.png"],
];
for (const [sheetName, range, fileName] of previews) {
  const preview = await workbook.render({
    sheetName,
    range,
    scale: 1.2,
    format: "png",
  });
  await fs.writeFile(
    path.join(deliveryDir, fileName),
    new Uint8Array(await preview.arrayBuffer()),
  );
}

const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputPath);
await xlsx.save(deliveryPath);
console.log(`Workbook saved: ${outputPath}`);
console.log(`Delivery copy: ${deliveryPath}`);
