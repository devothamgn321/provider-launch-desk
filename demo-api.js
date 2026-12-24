/* Browser-only port of the deterministic demo evaluator from launch_gate.py.
   No networking, secrets, live inference, shared storage, or deployment side effects. */
(function (root) {
  "use strict";
  const data = root.DEMO_DATA;
  const policy = data.sample.result.policy;
  const checklistKeys = Object.keys(data.sample.payload.checklist);
  const clone = value => JSON.parse(JSON.stringify(value));
  const storageKey = "provider-launch-desk-demo-v1";
  const timestamp = () => new Date().toISOString();
  const uid = () => {
    const b = new Uint8Array(8);
    root.crypto.getRandomValues(b);
    return Array.from(b, n => n.toString(16).padStart(2, "0")).join("");
  };
  let records = [];
  let counters = {};
  let latencies = [];
  const persist = () => {
    try { root.sessionStorage.setItem(storageKey, JSON.stringify(records)); } catch (_) {}
  };
  const validate = (x, field, max, required = true) => {
    if (typeof x !== "string" || x.length > max || (required && !x.trim())) {
      throw Error("Provide a valid " + field + " (up to " + max + " characters).");
    }
    return x.trim();
  };
  function normalize(p) {
    if (!p || p.mode !== "demo") throw Error("Only simulation is available in this public demo.");
    const version = validate(p.version, "launch version", 24);
    if (!/^v?\d+(?:\.\d+){1,2}(?:-[A-Za-z0-9.-]+)?$/.test(version)) throw Error("Use a version like 0.1.0.");
    const checklist = Object.fromEntries(checklistKeys.map(k => [k, validate(p[k] || "", k.replaceAll("_"," "), 1000, false)]));
    return { mode:"demo", model:validate(p.model,"model ID",100), baseline:validate(p.baseline,"baseline provider",100), candidate:validate(p.candidate,"candidate provider",100), version, checklist };
  }
  const exactKeys = ["category","priority","needs_human"];
  const valid = v => !!v && typeof v === "object" && Object.keys(v).length === 3
    && ["billing","integration","access","other"].includes(v.category)
    && ["normal","urgent"].includes(v.priority) && typeof v.needs_human === "boolean";
  const nearestRank = values => values.length ? [...values].sort((a,b)=>a-b)[Math.ceil(values.length*.95)-1] : null;
  function evalCase(c, tag, i) {
    const value = {...c.expected};
    if (tag === "candidate" && c.id === "T03") value.needs_human = false;
    if (tag === "candidate" && c.id === "T09") value.extra = "not allowed";
    const latency_ms = tag === "baseline" ? 700 + 40*i : c.id === "T12" ? 3100 : 980 + 58*i;
    const schema_valid = valid(value);
    const exact = schema_valid && exactKeys.every(k => value[k] === c.expected[k]);
    const reason = exact ? "pass" : schema_valid ? "wrong_fields:" + exactKeys.filter(k=>value[k]!==c.expected[k]).join(",") : "schema_invalid";
    return {case:c.id,trial:1,critical:c.critical,schema_valid,exact,reason,status:"response",latency_ms,cost_usd:tag==="baseline"?.00012:.00016,value,provider:"simulated",served_model:null,expected:c.expected};
  }
  function summarize(rows) {
    const n = rows.length, costs=rows.filter(x=>x.cost_usd!==null);
    const failures = {};
    for (const r of rows) if (!r.exact) failures[r.reason]=(failures[r.reason]||0)+1;
    return {attempts:rows.filter(x=>x.status!=="skipped").length,scheduled:n,distinct_cases:new Set(rows.filter(x=>x.status!=="skipped").map(x=>x.case)).size,
      response_rate:rows.filter(x=>x.status==="response").length/n,schema_rate:rows.filter(x=>x.schema_valid).length/n,exact_rate:rows.filter(x=>x.exact).length/n,
      critical_failures:rows.filter(x=>x.critical&&!x.exact).length,p95_ms:nearestRank(rows.filter(x=>x.status==="response").map(x=>x.latency_ms)),
      mean_cost_usd:costs.length===n?Number((costs.reduce((a,x)=>a+x.cost_usd,0)/n).toPrecision(12)):null,cost_observations:costs.length,failures};
  }
  function evaluate(payload) {
    const rows={baseline:[],candidate:[]};
    data.cases.forEach((c,i)=>{
      (i%2===0?["baseline","candidate"]:["candidate","baseline"]).forEach(tag=>rows[tag].push(evalCase(c,tag,i)));
    });
    const summary = {baseline:summarize(rows.baseline),candidate:summarize(rows.candidate)};
    const b=summary.baseline,c=summary.candidate,p=policy;
    const checks = {
      "Coverage":b.distinct_cases>=p.min_cases&&c.distinct_cases>=p.min_cases,
      "Baseline usable":b.response_rate>=p.min_success&&b.exact_rate>=p.min_exact&&b.critical_failures===0,
      "Response rate":c.response_rate>=p.min_success,
      "Exact quality":c.exact_rate>=p.min_exact&&b.exact_rate-c.exact_rate<=p.max_exact_drop+1e-9,
      "Critical cases":c.critical_failures===0,
      "p95 latency":b.p95_ms!==null&&c.p95_ms!==null&&c.p95_ms<=p.max_p95_ms&&c.p95_ms-b.p95_ms<=p.max_p95_delta_ms,
      "Cost evidence":b.mean_cost_usd!==null&&c.mean_cost_usd!==null&&c.mean_cost_usd<=p.max_mean_cost_usd
    };
    const eval_result=Object.values(checks).every(Boolean)?"PASS FOR MANUAL REVIEW":"HOLD";
    const missing_launch_evidence=checklistKeys.filter(k=>!payload.checklist[k]);
    const decision=eval_result==="HOLD"?"HOLD":missing_launch_evidence.length?"EVIDENCE INCOMPLETE":"READY FOR HUMAN REVIEW";
    return {suite:clone(data.sample.result.suite),mode:"demo",decision,eval_result,checks,missing_launch_evidence,summary,rows,policy:clone(policy)};
  }
  function create(payload) {
    return {id:uid(),created:timestamp(),state:"completed",payload:clone(payload),result:evaluate(payload),error:null,review:null,source_revision:data.revision,demo_runtime:"browser-only deterministic simulation"};
  }
  function reset() {
    counters={};latencies=[];
    records=[create(data.sample.payload)];
    persist();
  }
  try {
    const raw=root.sessionStorage.getItem(storageKey);
    if(raw) records=JSON.parse(raw);
    if(!Array.isArray(records)||!records.length||!records.every(x=>x&&x.result&&x.payload)) reset();
  } catch (_) { reset(); }
  function list() { return clone(records); }
  function request(path, body) {
    const start=performance.now();
    let status=200;
    return Promise.resolve().then(()=>{
      if(path==="/api/runs"&&body===undefined){
        return {live_enabled:false,runs:records.map(r=>({id:r.id,created:r.created,state:r.state,review:r.review?.decision??null,mode:r.payload.mode,model:r.payload.model,version:r.payload.version,decision:r.result.decision}))};
      }
      if(path==="/api/runs"&&body!==undefined){
        const r=create(normalize(body)); records.unshift(r);records=records.slice(0,20);persist();status=202;return {id:r.id};
      }
      if(path==="/api/catalog"&&body!==undefined){
        return clone(data.catalog);
      }
      if(path==="/api/metrics"&&body===undefined) {
        return {responses:{...counters},recent_request_p95_ms:nearestRank(latencies)};
      }
      const match=/^\/api\/runs\/([0-9a-f]{16})(\/review)?$/.exec(path);
      if(match){
        const r=records.find(x=>x.id===match[1]);
        if(!r) { status=404;throw Error("Run not found."); }
        if(!match[2]&&body===undefined)return clone(r);
        if(match[2]&&body){
          if(r.review){status=409;throw Error("Only completed, unreviewed runs can be signed off.");}
          if(body.decision!=="HOLD"){status=409;throw Error("Canary requires complete, passing live evidence. Public demo is simulation only.");}
          r.review={run_id:r.id,recorded:timestamp(),reviewer:validate(body.reviewer,"reviewer alias",64),decision:"HOLD",reason:validate(body.reason,"review rationale",1000)};
          persist();status=201;return clone(r);
        }
      }
      status=404;throw Error("Route not found.");
    }).catch(e=>{if(status===200) status=400;throw e;}).finally(()=>{counters[status]=(counters[status]||0)+1;latencies.push(performance.now()-start);latencies=latencies.slice(-200);});
  }
  root.DemoAPI={request,list,reset,evaluate};
})(globalThis);
