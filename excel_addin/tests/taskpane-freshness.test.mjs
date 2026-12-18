import assert from "node:assert/strict";
import test from "node:test";
import { SETTINGS_KEYS } from "../taskpane-core.mjs";

function taskpaneHost() {
  const elements = new Map();
  const getElementById = (id) => {
    if (!elements.has(id)) {
      elements.set(id, {
        value: "",
        addEventListener(event, callback) { this[event] = callback; },
        setAttribute() {},
      });
    }
    return elements.get(id);
  };
  const outputs = new Map();
  const input = { values: [["=1+1"]], load() {} };
  let changed;
  const worksheets = {
    getItem(name) {
      const body = name === "Beam_Workbench" ? input : {};
      if (name !== "Beam_Workbench") outputs.set(name, body);
      const table = {
        isNullObject: false,
        load() {},
        resize() {},
        getHeaderRowRange: () => ({
          values: [["Row ID"]], rowIndex: 3, columnIndex: 0, columnCount: 1, load() {},
        }),
        getDataBodyRange: () => body,
      };
      return {
        isNullObject: false,
        load() {},
        tables: { getItem: () => table, getItemOrNullObject: () => table },
        onChanged: { add(handler) { changed = handler; } },
        getRangeByIndexes() {},
      };
    },
    getItemOrNullObject(name) { return this.getItem(name); },
  };
  const settings = new Map([[SETTINGS_KEYS.workbookId, "E1-TEST"]]);
  let ready;
  const office = {
    HostType: { Excel: "Excel" },
    AsyncResultStatus: { Failed: "failed" },
    onReady(callback) { ready = callback; },
    context: {
      contentLanguage: "en-IN",
      document: {
        settings: Object.assign(settings, {
          saveAsync(callback) { callback({ status: "succeeded" }); },
        }),
      },
    },
  };
  const excel = {
    run: (callback) => callback({
      workbook: { worksheets, application: { calculationMode: "Automatic", load() {} } },
      async sync() {},
    }),
  };
  return {
    settings,
    outputs,
    element: getElementById,
    change(value) { input.values = [[value]]; changed(); },
    start() { ready({ host: "Excel" }); },
    globals: {
      Office: office,
      Excel: excel,
      document: { getElementById },
      window: { location: { origin: "https://localhost:3000" } },
    },
  };
}

test("a worksheet edit during run or freshness cannot publish obsolete evidence", { timeout: 3000 }, async (t) => {
  const host = taskpaneHost();
  const mappingHash = "a".repeat(64);
  const preview = {
    mapped_fields: [{ canonical_field: "row_id", source_header: "=1+1", source_column_index: 0 }],
    issues: [],
    is_blocked: false,
    mapping_hash: mappingHash,
  };
  const result = {
    counts: { source_rows: 1, accepted_rows: 1, blocked_rows: 0, excluded_rows: 0 },
    row_ledger: [{ source_row_number: 5, row_id: "=1+1", beam_id: "-B1", issues: [] }],
    mapping: preview,
    bundle_hash: "b".repeat(64),
    source_table_hash: "c".repeat(64),
    library_content_identity: "d".repeat(64),
  };
  let startRequest;
  let requestStarted = new Promise(resolve => { startRequest = resolve; });
  let finishRequest;
  const fetch = async (url) => {
    switch (new URL(url).pathname.split("/").at(-1)) {
      case "definition":
        return Response.json({ success: true, data: {
          library_version: "0.32.1", library_content_identity: "x", workbook_artifact_sha256: "x",
        } });
      case "status":
        return Response.json({ success: true, data: { bridge_status: "UNAVAILABLE", issues: [] } });
      case "mapping-preview":
        return Response.json({ success: true, data: preview });
      case "run":
      case "freshness":
        return new Promise(resolve => {
          finishRequest = (data) => resolve(Response.json({ success: true, data }));
          startRequest();
        });
      default:
        throw new Error(`Unexpected request ${url}`);
    }
  };
  for (const [name, value] of Object.entries({ ...host.globals, fetch })) {
    const previous = globalThis[name];
    globalThis[name] = value;
    t.after(() => { globalThis[name] = previous; });
  }
  await import("../taskpane.mjs");
  host.start();
  while (host.element("status-title").textContent !== "PREVIEW REQUIRED") {
    await new Promise(resolve => setImmediate(resolve));
  }
  const review = host.element("review");
  const confirmMapping = async () => {
    await host.element("preview").click();
    review.checked = true;
    review.change();
    assert.equal(host.element("run").disabled, false);
    assert.equal(host.element("export").disabled, true);
  };
  await confirmMapping();
  assert.deepEqual(host.outputs.get("Mapping_Preview").valuesAsJson[0][1], {
    type: "String", basicValue: "=1+1",
  });
  const pendingRun = host.element("run").click();
  await requestStarted;
  host.change("changed");
  assert.equal(host.element("preview").disabled, true);
  finishRequest(result);
  await pendingRun;
  assert.equal(host.outputs.has("Row_Ledger"), false);
  assert.equal(host.settings.has(SETTINGS_KEYS.previousEvidence), false);
  assert.equal(host.element("status-title").textContent, "STALE");
  assert.equal(host.element("export").disabled, true);

  await confirmMapping();
  requestStarted = new Promise(resolve => { startRequest = resolve; });
  const cleanRun = host.element("run").click();
  await requestStarted;
  finishRequest(result);
  await cleanRun;
  assert.equal(host.element("status-title").textContent, "RESULT CURRENT");
  assert.equal(host.element("export").disabled, false);
  const ledger = host.outputs.get("Row_Ledger").valuesAsJson[0];
  assert.deepEqual(ledger[1], { type: "String", basicValue: "=1+1" });
  assert.deepEqual(ledger[2], { type: "String", basicValue: "-B1" });

  requestStarted = new Promise(resolve => { startRequest = resolve; });
  const pendingFreshness = host.element("freshness").click();
  await requestStarted;
  host.change("changed again");
  finishRequest({ freshness_status: "CURRENT", current_mapping_hash: mappingHash });
  await pendingFreshness;
  assert.equal(host.element("status-title").textContent, "STALE");
  assert.equal(host.element("export").disabled, true);
  await new Promise(resolve => setTimeout(resolve, 320));
  assert.equal(host.settings.get(SETTINGS_KEYS.stale), true);
});
