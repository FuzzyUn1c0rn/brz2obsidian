const moduleRevision = "10efd19f86c2a6fe4c4664d17912e3532a41063e";
const moduleGit = "https://github.com/FuzzyUn1c0rn/brz2obsidian/";

const productModules = [
  {
    id:"fresh-conversion", area:"fresh", title:"Fresh conversion",
    summary:"Inspect a source or create a verified vault", status:"clear",
    interface:"Inspect the selected source or convert it into a verified new vault.",
    ownership:"Workflow coordinates planning, rendering, publication and source-session cleanup. The publisher owns staging and the verification receipt.",
    refs:[["Injected Workflow",roots.app+"workflow.py",36],["Filesystem publication",roots.pub+"filesystem.py",421]],
  },
  {
    id:"source-intake", area:"fresh", title:"Source intake",
    summary:"Open normalized facts and scoped payloads", status:"clear",
    interface:"Open a source collection and read its normalized facts and payloads within a session.",
    ownership:"BRZ and Local API adapters own source interpretation and consistency checks. A synthetic Folio adapter exercises the same seam.",
    refs:[["Source session and module",roots.base+"contracts.py",592],["Source substitution test",roots.test+"test_alternate_source.py",388]],
  },
  {
    id:"migration-planning", area:"fresh", title:"Migration planning",
    summary:"Create a plan · Obsidian details leak in", status:"detail",
    interface:"Plan a migration from source facts, reviewed policy and destination artifact requirements.",
    ownership:"Planning owns deterministic selection, naming and reservation. The destination should supply its own paths and native limits.",
    refs:[["Planner",roots.core+"planning.py",26],["Native paths currently owned by core",roots.core+"support.py",7]],
  },
  {
    id:"obsidian-adaptation", area:"fresh", title:"Obsidian adaptation",
    summary:"Render and interpret · scattered native rules", status:"detail",
    interface:"Render artifacts and turn edited Obsidian content into facts reconciliation can use.",
    ownership:"The adapter should own Obsidian syntax, paths and rendering limits. Fresh render already has a clear entry point. Update fact assembly also knows native details.",
    refs:[["Rendering interface",roots.dest+"rendering.py",828],["Native imports in fact assembly",roots.app+"update_facts.py",36]],
  },
  {
    id:"editable-review", area:"editable", title:"Editable-vault review",
    summary:"Prepare, inspect, change and resume · priority seam", status:"priority",
    interface:"Operate on the current review, inspect its choices, and Save or Resume through an owned session.",
    ownership:"Review owns lifecycle, staleness and the current selection. Its callers should be able to use typed outcomes without knowing private resource or storage details.",
    refs:[["Review commands",roots.app+"update_context.py",27],["Owned preparation opens retained backing",roots.app+"owned_preparation.py",184]],
  },
  {
    id:"admission", area:"editable", title:"Vault admission",
    summary:"Observe live vault facts and policy", status:"clear",
    interface:"Observe the current vault and admitted policy within a bounded scope.",
    ownership:"Admission owns read-only observation. Apply uses a fresh observation to verify authority under the lease.",
    refs:[["Observation interface",roots.pub+"vault_admission.py",2806],["Read-only admission design","docs/vault-admission.md",201]],
  },
  {
    id:"reconciliation", area:"editable", title:"Reconciliation",
    summary:"Resolve choices into reviewed effects", status:"clear",
    interface:"Compare prior import, current vault and incoming facts. Turn user choices into reviewed effects.",
    ownership:"Reconciliation owns meaning, applicability and staleness rules. Review controls when those rules run and which observations are current.",
    refs:[["Reconciliation entry point",roots.core+"reconciliation.py",656],["Choice resolution",roots.core+"resolution.py",1311]],
  },
  {
    id:"checkpoint-history", area:"editable", title:"Checkpoint history",
    summary:"Find and retain checkpoints · priority seam", status:"priority",
    interface:"Find and open the retained review or payload for an observed collection and checkpoint.",
    ownership:"History should hide Git traversal, locator validation, stored representation and scoped backing access.",
    refs:[["Documented checkpoint interface","docs/vault-checkpoints.md",3],["Private retained review construction",roots.pub+"vault_history.py",1177]],
  },
  {
    id:"reviewed-publication", area:"editable", title:"Reviewed publication",
    summary:"Apply, report status and recover · coupled handoff", status:"priority",
    interface:"Apply the authorized effects and report durable status. Recover or Undo through reviewed operations when needed.",
    ownership:"Publication owns the write lease, revalidation, sequencing and durable operation state. It currently inspects private review state as part of admitting the selected effects.",
    refs:[["Apply under the lease",roots.pub+"vault_apply.py",3779],["Selected effects admission",roots.pub+"vault_apply.py",3450]],
  },
];

const moduleProblems = [
  {
    from:"Editable-vault review", arrow:"↔", to:"Checkpoint history",
    nodes:["editable-review","checkpoint-history"], priority:"Priority · reciprocal implementation coupling",
    current:"Review uses private backing types and the history serializer. History calls the private retained-review factory with a Git reader and stored manifest.",
    correction:"History owns lookup and stored representation. The review owner works with scoped retained content and remains responsible for review semantics and lifecycle.",
    refs:[["Review calls the private serializer",roots.app+"review_session.py",556],["History constructs the review owner",roots.pub+"vault_history.py",1177]],
  },
  {
    from:"Collection import", arrow:"→", to:"Checkpoint history",
    nodes:["editable-review","checkpoint-history"], priority:"First repair · private Git access",
    current:"Collection import chooses a commit, opens private _Git, calls _read and compares the current locator itself.",
    correction:"Ask history for the retained review for the observed collection and checkpoint. History should hide commit selection, lookup and locator validation.",
    refs:[["Private Git lookup",roots.app+"collection_import.py",84],["Adjacent checkpoint payload interface",roots.app+"collection_import.py",65]],
  },
  {
    from:"Reviewed publication", arrow:"→", to:"Editable-vault review",
    nodes:["reviewed-publication","editable-review"], priority:"Priority · private authority handoff",
    current:"Apply admits an exact private _OwnedReviewExport type and checks the review session’s private selected-effects identity.",
    correction:"Define an owned handoff that preserves canonical identity and lifetime. Publication still revalidates against live vault state under the write lease.",
    refs:[["Private export and identity check",roots.pub+"vault_apply.py",3450],["Live revalidation",roots.pub+"vault_apply.py",3779]],
  },
  {
    from:"CLI adapter", arrow:"→", to:"Editable-vault review",
    nodes:["editable-review"], priority:"Caller knows review lifecycle",
    current:"The CLI reads UpdateContext._last_result and calls _retire_owner while coordinating saved-review Apply.",
    correction:"Expose the saved-review operation with an explicit outcome. The review module should own sequencing and resource lifetime.",
    refs:[["CLI saved-review handoff",roots.base+"cli_review.py",589],["Application’s current Apply checks",roots.app+"update_context.py",686]],
  },
  {
    from:"Migration planning", arrow:"→", to:"Obsidian details",
    nodes:["migration-planning","obsidian-adaptation"], priority:"Destination details in planning",
    current:"Core planning reserves Obsidian-specific paths and emits an eight-hop warning tied to native Bases.",
    correction:"Obsidian adaptation supplies artifact requirements and owns native feasibility rules. Planning keeps collision handling and graph decisions.",
    refs:[["Obsidian paths in core",roots.core+"support.py",7],["Native depth warning in core",roots.core+"appearance.py",64],["Bases implementation",roots.dest+"bases.py",45]],
  },
];

function moduleSourceLink(label, path, line) {
  const link = element("a", label);
  link.href = moduleGit + "blob/" + moduleRevision + "/" + path + "#L" + line;
  return link;
}

function selectModuleView(button, related, heading, status, sections, refs, reveal) {
  pressed(".module-node, .problem-edge", button);
  document.querySelectorAll(".module-node").forEach(node => {
    node.classList.toggle("is-related", related.includes(node.dataset.module));
  });
  const detail = byId("module-detail");
  const contents = [element("p", status, "priority seam-status"), element("h3", heading)];
  for (const [label, description] of sections) {
    contents.push(element("h4", label), element("p", description));
  }
  const evidence = element("ul");
  for (const ref of refs) {
    const item = element("li");
    item.append(moduleSourceLink(...ref));
    evidence.append(item);
  }
  detail.replaceChildren(...contents, evidence);
  if (reveal && window.matchMedia("(max-width: 740px)").matches) {
    detail.scrollIntoView({block:"nearest"});
  }
}

for (const module of productModules) {
  const button = element("button", undefined, "module-node");
  button.type = "button";
  button.dataset.module = module.id;
  button.dataset.status = module.status;
  button.setAttribute("aria-pressed", "false");
  button.append(element("strong", module.title), element("small", module.summary));
  button.addEventListener("click", () => selectModuleView(
    button, [module.id], module.title, "Module responsibility",
    [["Proposed interface", module.interface], ["What it should own", module.ownership]], module.refs, true,
  ));
  byId("module-" + module.area).append(button);
}

function selectModuleProblem(button, problem, reveal) {
  selectModuleView(
    button, problem.nodes, [problem.from, problem.arrow, problem.to].join(" "), problem.priority,
    [["Today", problem.current], ["Proposed seam", problem.correction]], problem.refs, reveal,
  );
}

for (const problem of moduleProblems) {
  const button = element("button", undefined, "problem-edge");
  button.type = "button";
  button.setAttribute("aria-pressed", "false");
  button.append(element("span", problem.from), element("span", problem.arrow), element("span", problem.to));
  button.addEventListener("click", () => selectModuleProblem(button, problem, true));
  byId("module-problems").append(button);
}
selectModuleProblem(byId("module-problems").firstElementChild, moduleProblems[0], false);
byId("module-revision").href = moduleGit + "commit/" + moduleRevision;
byId("module-revision").textContent = "main at " + moduleRevision.slice(0, 8);
