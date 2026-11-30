const roots = {
  app: "src/brz2obsidian/application/",
  core: "src/brz2obsidian/core/",
  pub: "src/brz2obsidian/publication/",
  dest: "src/brz2obsidian/obsidian/",
  base: "src/brz2obsidian/",
  ui: "src/brz2obsidian_ui/",
  adr: "docs/adr/",
  test: "tests/application/",
};

const layerContent = [
  {
    title: "Entities and domain rules",
    principle: "Stable migration rules work on inward-owned facts. Source profiles, archive structures and the UI stay outside.",
    items: [
      ["rules", "Selection, planning, identity, reconciliation and review decisions."],
      ["contracts", "SourceSnapshot, MigrationPlan, content values, shared facts and conversion ports."],
    ],
    note: ["destination-rules", "Where Obsidian details enter planning"],
  },
  {
    title: "Use cases",
    principle: "Application rules coordinate goals such as inspection, conversion, review and Apply. At a seam, the use case can call an adapter through an inward-owned interface.",
    items: [
      ["workflow", "Reusable Workflow and reviewed conversion orchestration."],
      ["ops", "Public Operations facade, session state and request/result models. This group mixes roles."],
      ["review", "Vault update, recovery, undo, collection import and owned review. Includes native observation and interpretation code."],
    ],
    note: ["review-cycle", "Where editable review and history share implementations"],
  },
  {
    title: "Interface adapters",
    principle: "Translate external representations into facts the inner rules can use. Translate decisions back into artifacts, UI state or persisted history.",
    items: [
      ["source", "TheBrain BRZ reader and Local API acquisition. Both supply normalized source facts."],
      ["render", "Obsidian Markdown, Bases, native properties, link parsing and interpretation."],
      ["publication", "Filesystem publication, Git history and retained review codec."],
      ["check", "Vault reads and structural checks against Obsidian conventions."],
      ["hosts", "CLI arguments and output, Qt controls, presentation and platform actions."],
    ],
    note: ["cli-ownership", "Where the CLI takes on review orchestration"],
  },
  {
    title: "Frameworks and drivers",
    principle: "Connect concrete mechanisms to the software. Here the mechanisms include PySide6, the BRZ ZIP and TheBrain HTTP interfaces, Obsidian formats, Git and the operating system.",
    items: [
      ["ipc", "Worker process, framed protocol, stream handling and host execution."],
      ["wiring", "Binds concrete source, renderer and publisher to Workflow."],
      ["package", "Backend python -m entrypoint. The Qt entrypoint is grouped with its host."],
    ],
    note: ["settings-wiring", "Where value validation invokes composition"],
  },
];

const flows = {
  convert: [
    { label: "In-process Workflow", steps: [
      ["CLI or caller", "Select source and destination", "CLI chooses a BRZ or Local API Workflow. Other callers can supply their own source binding and adapter implementations.", roots.base+"cli.py",263],
      ["Composition", "Bind the concrete adapters", "The composition module constructs Workflow with a source binding, ObsidianRenderer and FilesystemPublisher.", roots.app+"wiring.py",11],
      ["Source port", "Open and normalize a source", "The source session supplies snapshot facts and scoped payload access. The BRZ and Local API readers interpret their native input outside the core.", roots.app+"workflow.py",108],
      ["Core planning", "Analyze and build a MigrationPlan", "The core evaluates admitted source facts against reviewed policy and plans items, relationships and artifacts.", roots.app+"workflow.py",117],
      ["Renderer port", "Produce Obsidian artifacts", "Workflow invokes the injected renderer with a migration plan and run metadata. The Obsidian adapter produces note, Base and support artifacts.", roots.app+"workflow.py",169],
      ["Publisher port", "Publish and verify", "Workflow passes the rendered artifacts and session to the injected publisher. The filesystem adapter owns the concrete write and receipt.", roots.app+"workflow.py",172],
    ]},
    { label: "Qt host", steps: [
      ["Qt window", "Wire the host and callbacks", "The window connects controls to HostRunner and injects the supervisor, workbench projection and platform diagnostic actions.", roots.ui+"window.py",300],
      ["Host runner", "Queue the operation", "The runner reduces the host session and schedules effects. It passes execution through a supervisor.", roots.app+"runner.py",344],
      ["Supervisor", "Start the worker process", "Supervisor launches python -m brz2obsidian.worker and validates the structured response.", roots.app+"transport.py",86],
      ["Worker", "Dispatch the conversion command", "The one-shot worker maps requests to public operations and emits a bounded result.", roots.base+"worker.py",18],
      ["Workflow", "Plan, render and publish", "Operations reaches the same injected conversion workflow. Its rendering and publication calls cross through the declared ports.", roots.app+"workflow.py",168],
    ]},
  ],
  apply: [
    { label: "Worker path", steps: [
      ["Worker entry", "Dispatch the update session", "The worker routes long-lived update commands to the update worker.", roots.base+"worker.py",41],
      ["Command adapter", "Route a bounded Apply command", "UpdateWorker dispatches into UpdateContext and shapes the response for the host.", roots.app+"update_worker.py",239],
      ["Use case", "Verify the current review binding", "UpdateContext checks the current preparation and review identity before calling Apply. The canonical preparation stays application-owned.", roots.app+"update_context.py",686],
      ["Update lifecycle", "Reobserve current inputs", "The lifecycle qualifies current facts and checks reviewed authority before requesting publication.", roots.app+"update_lifecycle.py",2240],
      ["Operations", "Call concrete vault publication", "The facade imports and invokes the concrete apply adapter. This path has a different seam from the injected conversion publisher.", roots.app+"operations.py",407],
      ["Git and vault", "Revalidate inside the lease", "Publication acquires the lease, observes live state again and performs the reviewed write. This protects against a change between review and publication.", roots.pub+"vault_apply.py",3779],
    ]},
  ],
};

const findings = [
  {
    id:"review-cycle", kind:"violation", rank:"High · Dependency rule",
    title:"Review and Git history depend on each other’s internals",
    observation:"ReviewSession imports publication backing types and the history serializer. Vault history calls the private ReviewSession retained-review factory with Git objects. Apply checks a private review export and its session identity.",
    impact:"A change to stored fields or backing lifecycle can ripple through review assembly, checkpoint loading and Apply. Function-local imports defer the coupling until those paths run.",
    change:"Separate retained encoding and lookup from the review owner. Then isolate concrete backing access behind the operations the owner actually needs. Preserve exact stored bytes, scoped access, fresh authority under the lease, and budget accounting.",
    refs:[
      ["Concrete backing imports",roots.app+"review_session.py",55,57],
      ["Private stored field projection",roots.app+"review_session.py",556,579],
      ["History constructs the review owner",roots.pub+"vault_history.py",1177,1198],
      ["Publication checks export ownership",roots.pub+"vault_apply.py",3450,3462],
      ["ADR 0008 · fresh authority",roots.adr+"0008-revalidate-live-review-authority.md",3,24],
      ["ADR 0009 · work and storage lifetimes",roots.adr+"0009-charge-review-work-and-storage-by-lifetime.md",3,22],
    ],
  },
  {
    id:"private-git", kind:"violation", rank:"High · Dependency rule",
    title:"Collection import reaches through the history adapter",
    observation:"Collection import constructs private _Git, calls private _read with a storage target and checks the retained locator itself. Owned preparation also manages concrete observation and backing details.",
    impact:"The caller needs to understand Git history traversal and locator verification to perform one business operation. Changes to storage targeting can reach collection import directly.",
    change:"Expose one retained-review lookup that owns target selection, locator validation and lifetime. Follow the nearby checkpoint payload operation, and test the missing, stale and mismatched cases through the caller.",
    refs:[
      ["Private Git read and locator check",roots.app+"collection_import.py",84,103],
      ["Existing checkpoint read seam",roots.app+"collection_import.py",65,75],
      ["Owned preparation’s backing access",roots.app+"owned_preparation.py",184,210],
      ["Git-specific retained preparation",roots.app+"owned_preparation.py",339,364],
    ],
  },
  {
    id:"destination-rules", kind:"violation", rank:"Medium · Rule ownership",
    title:"Obsidian implementation details shape core planning",
    observation:"Core declares .obsidian support files and .base paths, and emits a warning based on the eight-hop native Bases formula. Workflow also carries concrete Obsidian metadata and a supported renderer-generation gate. ADR 0001 promises source neutrality, and Obsidian is the chosen destination.",
    impact:"A change to an Obsidian path or Bases capability requires changes to inner planning. An import check cannot see this dependency because the details appear as literals and rules.",
    change:"Keep generic reservation and icon graph traversal inward. Have the destination supply reviewed artifact declarations and own the native feasibility warning. Preserve generation admission and historical replay at their existing authority points.",
    refs:[
      ["Support artifact catalog",roots.core+"support.py",7,29],
      ["Planner uses native path reservations",roots.core+"planning.py",78,83],
      ["Core native depth warning",roots.core+"appearance.py",64,80],
      ["Obsidian Bases implementation",roots.dest+"bases.py",45,66],
      ["Workflow default metadata",roots.app+"workflow.py",47,57],
      ["Renderer generation gate",roots.app+"workflow.py",126,143],
      ["ADR 0006 · separate format upgrade",roots.adr+"0006-review-output-format-upgrades-separately.md",7,13],
    ],
  },
  {
    id:"update-mechanisms", kind:"violation", rank:"Medium · Dependency rule",
    title:"Update orchestration knows the native vault and staging mechanisms",
    observation:"Update lifecycle imports native vault reads and Obsidian text inspection. It allocates temporary storage and selects how to materialize the incoming result while also implementing review and update decisions.",
    impact:"Native I/O, Obsidian interpretation and orchestration must often be set up together to exercise the larger update path. The pure reconciliation functions can already be exercised in isolation.",
    change:"Group native reads and staging behind the application’s existing observation and preparation seams. Keep Obsidian input interpretation by the destination adapter and return normalized facts to reconciliation.",
    refs:[
      ["Native and Obsidian imports",roots.app+"update_lifecycle.py",31,50],
      ["Physical payload read",roots.app+"update_lifecycle.py",183,202],
      ["Incoming render and staging",roots.app+"update_lifecycle.py",509,556],
      ["Fact assembly",roots.app+"update_facts.py",604,625],
      ["ADR 0007 · Git-backed scope",roots.adr+"0007-scope-initial-git-backed-vault-updates.md",7,23],
    ],
  },
  {
    id:"settings-wiring", kind:"violation", rank:"Medium · Dependency rule",
    title:"Validating Local API settings loads concrete wiring",
    observation:"ApiAcquisitionConfig validates through application.wiring. An isolated constructor check observed wiring, the concrete Local API package, Obsidian and filesystem publication load together. The import policy explicitly allows this route.",
    impact:"A configuration value pulls in unrelated migration adapters when used by the host or worker. Adapter wiring changes can affect simple validation.",
    change:"Extract the shared pure setting rules into a lightweight value or validator used by the host and concrete source config. Preserve limits, normalization and wire compatibility.",
    refs:[
      ["Config validator",roots.app+"contracts.py",85,100],
      ["Concrete eager imports",roots.app+"wiring.py",3,8],
      ["Native config mapping",roots.app+"wiring.py",36,44],
      ["Guardrail exception",roots.test+"test_alternate_source.py",751,763],
    ],
  },
  {
    id:"cli-ownership", kind:"risk", rank:"Medium · Use-case ownership",
    title:"The CLI owns part of the saved-review workflow",
    observation:"CLI review chooses a route based on the concrete Operations type, uses private UpdateContext result and owner methods, and coordinates review identity, readiness and Apply. The application rechecks authority before writing.",
    impact:"An alternate host must reproduce decisions and lifecycle handling that users expect to behave consistently across entrypoints.",
    change:"Put the existing saved-review command sequence behind a public application operation with explicit outcomes and lifetime. Keep argument parsing, display and exit codes in the CLI.",
    refs:[
      ["CLI binds directly to the update context",roots.base+"cli_review.py",263,302],
      ["Saved review identity and Apply",roots.base+"cli_review.py",491,550],
      ["Private owner lifecycle",roots.base+"cli_review.py",561,595],
      ["Application authority check",roots.app+"update_context.py",686,723],
    ],
  },
  {
    id:"worker-envelope", kind:"risk", rank:"Lower · Data crossing",
    title:"Host session state carries worker wire types",
    observation:"RunOperation carries WorkerRequest, and update-session state carries framed WorkerProgress. These modules currently serve a worker-oriented host, so the immediate cost is limited.",
    impact:"A second execution mechanism or protocol version can require changes to host session state as well as transport.",
    change:"If alternate execution becomes useful, let the runner translate application commands and observations into wire frames. Preserve progress ordering, cancellation, request correlation and uncertain completion.",
    refs:[
      ["Worker request schema",roots.app+"contracts.py",427,447],
      ["RunOperation envelope",roots.app+"contracts.py",678,695],
      ["Update session progress projection",roots.app+"update_session.py",94,121],
      ["ADR 0011 · diagnostics and authority",roots.adr+"0011-isolate-diagnostics-from-operation-authority.md",3,24],
    ],
  },
  {
    id:"pydantic", kind:"tradeoff", rank:"Accepted · Framework coupling",
    title:"Pydantic is part of the shared model",
    observation:"ADR 0001 deliberately places Pydantic in the core model. Contract validation and some retained model handling rely on Pydantic behavior. Git-backed history is also an explicit product decision, and its commit identifiers appear in application-side contracts.",
    impact:"Changing the validation framework would reach inner models. Changing the history implementation has a different cost from changing how application code accesses it.",
    change:"Keep the existing model decision unless there is a concrete framework migration need. Improve ownership of Git operations while keeping the Git history guarantees.",
    refs:[
      ["ADR 0001 · inward Pydantic contracts",roots.adr+"0001-source-neutral-core.md",5,9],
      ["Pydantic contract imports",roots.base+"contracts.py",11,25],
      ["ADR 0003 · converter-managed history",roots.adr+"0003-converter-managed-update-history.md",7,15],
      ["Checkpoint commit locator",roots.app+"checkpoint_contracts.py",230,235],
    ],
  },
  {
    id:"inversion", kind:"aligned", rank:"Preserve · Dependency inversion",
    title:"The conversion seam supports source substitution",
    observation:"Workflow consumes inward-owned SourceModule, Renderer and Publisher interfaces. BRZ and Local API are selected at composition. A synthetic Folio source exercises real Obsidian rendering and publication with TheBrain, CLI and wiring imports blocked.",
    impact:"Source profile changes can be tested at the source seam while the migration planner consumes a stable snapshot.",
    change:"Use this shape as a reference for the editable-vault interfaces. Limit new interfaces to meaningful operations with a production and a test use.",
    refs:[
      ["Protocols owned by shared contracts",roots.base+"contracts.py",592,628],
      ["Injected Workflow constructor",roots.app+"workflow.py",36,45],
      ["Production composition",roots.app+"wiring.py",11,32],
      ["Folio substitution integration test",roots.test+"test_alternate_source.py",388,418],
    ],
  },
  {
    id:"guardrails", kind:"aligned", rank:"Preserve · Testability",
    title:"Import guards and the headless path provide real protection",
    observation:"CI checks production file roles and import allowances, including recognized literal dynamic routes. Backend GUI dependencies are guarded. A headless test performs inspect, verified conversion and CLI execution with GUI imports blocked.",
    impact:"These checks protect source isolation and the dependency direction they encode. Allowed edges, embedded mechanisms and private lifecycle knowledge still need architectural review.",
    change:"Use focused behavior checks when moving a seam. Review any proposed guardrail change under the repository’s existing approval rule.",
    refs:[
      ["Repository rules selection",".github/repository-rules.json",6,17],
      ["Production import policy",roots.test+"test_alternate_source.py",693,728],
      ["File-specific review/history permissions",roots.test+"test_alternate_source.py",864,911],
      ["Import rule implementation",roots.test+"test_alternate_source.py",1167,1224],
      ["Headless and GUI import isolation",roots.test+"test_ui_architecture.py",7,54],
    ],
  },
];
