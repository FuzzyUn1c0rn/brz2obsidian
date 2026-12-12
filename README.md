# brz2obsidian

Convert a TheBrain `.brz` export into an Obsidian vault on your computer.
The converter creates Markdown notes, copies attachments, and turns supported
relationships, tags and thought types into Obsidian links, tags and categories.
No community plugins are required.

The library, CLI and local Windows app also support a bounded local API source
with qualified graph, classification, authored Markdown and owned resources,
including explicit and inherited icons.
See [local API import](#local-api-import) for Brain UUID selection, external
credentials, search options and the current content-stage limits. Acquisition
spans requests and is not an atomic snapshot. Editing or syncing during
acquisition can produce a mixture of source states. Conversion verifies the
captured copy's integrity; this does not prove that the live Brain stayed
unchanged or that every captured object existed at the same moment. Inspection
releases its capture, so conversion acquires again and pays that cost again.

The `convert` command creates a **new vault**. Existing vaults use the separate
[review workflow](#review-an-existing-vault) with explicit saved choices and
current validation. Neither workflow keeps TheBrain and Obsidian synchronized.
Your source archive is read without being modified.

## Optional local Windows app

The local app currently supports read-only source inspection, preliminary
destination validation, reviewed clean/warning conversion, independent vault checking
and explicit safe diagnostic copy/save, recovery and optional published-vault actions.
Final native acceptance is being delivered through
the [Windows UI implementation](https://github.com/FuzzyUn1c0rn/brz2obsidian/issues/93).
The existing command-line converter remains available below.

From the checkout root, install the optional GUI dependencies and build its
checkout-bound launcher:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-gui.txt
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e '.[dev,gui]'
.\.venv\Scripts\python.exe tools\build_ui.py
```

Double-click **build/ui/Start brz2obsidian.cmd**. In **Convert**, select
**BRZ archive**, use **Browse…** to choose an export, then select **Inspect archive**.
Inspection reads the source without changing it. The counts show what the converter
plans to create. Expand **Pending checks** to see what remains to be verified.
When the app groups source warnings, expand **Review affected files** to read the
individual findings. **Diagnostic details** remains available after the worker exits.

Standalone **Inspect** offers **Convert this archive**
after a usable clean/warning inspection. This carries the source and reviewed
findings into **Convert**, with destination validation still required. Switching
tabs does not inspect or acknowledge warnings.
During inspection, conversion or vault checking the window stays responsive; Close waits for
completion.

Expand **Diagnostic details** for selectable, bounded report pages. **Copy details**
copies the complete current safe report; **Save diagnostic report** explicitly saves
it as local UTF-8 text. Canceling or failing an export keeps the operation result.
Reports remain in memory only for the current result and expire when it is replaced
or the app closes. The app creates no diagnostic history or automatic report files.

Use **Check vault** to choose an existing vault folder and check its current
structure and conventions without changing files. Clean, issues and failed
checks have distinct outcomes; checker issues are not conversion warnings or
failures. The check does not repair files or prove preservation of source content.

In **Convert**, choose an existing output parent folder and edit the suggested
archive-stem vault name. The backend shows the complete destination and adjacent
errors. Validation is read-only and accepts only an absent or empty target;
it does not reserve the folder or guarantee writes. Generated paths, collisions,
manifest feasibility and the final 240 UTF-16-unit path limit remain pending
until conversion. Editing coalesces checks and discards obsolete results while
retaining the inspection findings. After a clean inspection and valid destination,
select **Convert** explicitly. For source warnings, review the findings and use
**Convert with warnings** explicitly; no checkbox or extra dialog is required.
This authorization applies only to that current attempt. A changed source or
review requires fresh inspection and authorization. Conversion rechecks the source review and all final
publication safeguards. A verified result shows actual counts and its published
path in place of the destination form. Refusal, failure and uncertain worker
termination have distinct messages; never treat a visible folder as success.
A verified warning publication is **Vault created with warnings**.
The CLI below still creates missing output parents.

After verified publication, explicitly choose **Open folder**, **Open migration
report**, **Open in Obsidian** or **Check vault** in the result area. These actions
also remain available when publication succeeded before a later error. Checking
automatically selects that published folder and remains read-only; no open or
check starts automatically. An open failure keeps the result and shows a copyable
path. **Open in Obsidian** requests Obsidian's vault manager. There, choose
**Open folder as vault** and select the exact published vault folder shown in
the app. The request does not confirm that the vault opened; you complete folder
selection in Obsidian. **Open migration report** remains a separate action.

Launching the app again restores or draws attention to its existing window;
it does not start another operation. If Windows prevents foreground activation,
the taskbar/caption flashes and the existing window shows a brief message.
Independent command-line commands remain available while the app is open.

Click the moon at the right of the shared header to switch to Dark, or the sun
to switch back to Light. The app starts in Light on the first launch and
remembers your last choice when you close it. Windows supplies the appearance of
file and folder pickers.

The app remembers the last output parent folder in
`%LOCALAPPDATA%\brz2obsidian\preferences.json`. A new launch has no selected
archive, reviewed inspection, result/check history, diagnostic log or saved window
geometry. If the output-folder preference cannot be read, the app shows a
message and you can choose the folder again. A failed preference save preserves
the current operation result and does not prevent further work.

This launcher uses this checkout's `.venv` and is not a standalone distribution.
Moving the checkout or environment requires rebuilding. A missing environment
shows setup guidance; launching never installs or downloads packages. Headless
installation does not require `requirements-gui.txt`. The tested GUI runtime is
64-bit CPython 3.14.8, PySide6/Qt 6.12.0 on Windows. In an isolated worktree, the
helper accepts `--python C:\absolute\project\.venv\Scripts\python.exe` while
continuing to resolve code from that worktree.

## Before you start

This guide uses **Windows PowerShell**. You will need:

- **Python 3.14 or later**, available as `python`. The tested runtime is
  CPython 3.14.8 on Windows; other platforms and later runtimes have not been
  accepted.
- **Git**, available as `git`, to download this project.
- **Obsidian**, installed so you can open the converted vault.
- A **TheBrain BRZ export**. The converter supports reviewed features of
  TheBrain 15's BRZ exchange format 5. An archive with unsupported features may
  be refused; [inspect the archive](#4-inspect-the-archive) for diagnostics before
  conversion.

Export your Brain as a `.brz` archive in TheBrain and keep the original as a
backup. Make sure the Brain has a Home thought before exporting. Use the `.brz`
file directly; you do not need to unzip it.

Reviewed Markdown inserts use native Obsidian presentation: static linked ToCs,
editable responsive tables and all 13 native callout types. Authored emoji icons
remain visible in callout titles. Formatting-loss warnings identify table layout
changes, icon fallbacks and unsupported declarations; review the Migration report
and linked notes after conversion. ToCs need manual updates after heading edits.
No extra callout plugin, CSS snippet or custom icon assets are required.

**Forgotten thoughts are excluded automatically**, along with their owned
content and connections. Links and embeds pointing to excluded thoughts are
removed from imported note text. There is no option to include forgotten
thoughts. A forgotten Home prevents conversion.

## Step by step: convert your archive

An archive can declare a nonzero Type 15 TXT attachment without containing its
payload. Current BRZ imports retain a validated declaration as an explicit
warning, including when no companion document survives. The missing TXT bytes
were not recovered: no empty file, replacement or live download is created.
Other available notes and files are preserved separately. Review the filename
and declared length in the migration record and Migration report. Existing
PDF-associated and zero-length exceptions retain their separate requirements;
other unavailable required content still refuses import. Local API imports
preserve successfully retrieved TXT bytes and retain their existing HTTP404/PDF
rule.

Run the following commands in the same PowerShell window, in order.

### 1. Download the converter

Check that Python and Git are available:

```powershell
python --version
git --version
```

Confirm that Python reports version 3.14 or later, then download the project:

```powershell
git clone https://github.com/FuzzyUn1c0rn/brz2obsidian.git
cd brz2obsidian
```

If you already have a checkout, open PowerShell in its `brz2obsidian` folder
and skip the clone command. Run all remaining commands from that folder.

### 2. Install the converter

Create a local Python environment and install the pinned dependencies and
converter:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --no-build-isolation -e .
.\.venv\Scripts\python.exe -m pip check
```

Wait for each command to finish successfully before continuing. The final
command should report `No broken requirements found.`

You only need this setup once per checkout. The commands below use this
local environment directly, so you do not need to activate it or change
PowerShell's execution policy.

### 3. Choose your archive and output folder

Replace these example paths with your own:

```powershell
$source = 'C:\exports\My Brain.brz'
$vault = 'C:\vaults\My Brain'
```

`$source` must point to an existing `.brz` file. `$vault` is the folder the
converter will create. It may also be an existing **empty** folder. Do not
choose an existing vault with notes in it.

Keep the output path short to leave room for imported filenames. The converter
limits complete output paths to 240 UTF-16 units (most ordinary characters
count as one). Quotes allow paths containing spaces.

### 4. Inspect the archive

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian inspect $source
```

Inspection is an optional, read-only preview. It reports planned note and
attachment counts and any warnings or reasons conversion cannot proceed.
It does not create a vault or confirm that your chosen output folder is usable.
The `Pending:` line is expected: copying, verification and publication happen
during conversion.

- **`inspect: clean`** — proceed to conversion.
- **`inspect: warnings`** — read the warnings, then proceed if the described
  missing content or adaptations are acceptable to you.
- **`inspect: refused` or `inspect: failed`** — follow the printed guidance
  before continuing.

### 5. Convert to a new vault

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian convert $source $vault
```

The converter prepares the import again, copies files into a staging folder,
verifies them, and publishes the completed vault. On success, look for:

```text
convert: clean
...
Verified vault published: C:\vaults\My Brain
```

A result of **`convert: warnings`** with **`Verified vault published:`** also
means the vault was created successfully. Open `MIGRATION REPORT.md` in the
vault to understand the warnings before relying on the imported content.

Do not run conversion again into the same populated folder. For a fresh attempt,
choose another destination, such as `C:\vaults\My Brain retry`.

### 6. Open the vault in Obsidian

1. Open Obsidian's vault switcher and choose **Open folder as vault**.
2. Select the output folder, such as `C:\vaults\My Brain`.
3. Open the root note named `Home — <title>.md`, or use the Home bookmark.
4. Read `MIGRATION REPORT.md` and `Vault guide.md`.

The generated vault uses Obsidian's bundled features, including Bases,
Templates, Backlinks and Graph. Category dashboards show their members in
native tables and galleries. The renderer targets Obsidian 1.13.7; current
native output review used Obsidian 1.14.4.

### 7. Check the vault (optional)

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian check-vault $vault
```

A result of `check-vault: clean` means the checked structural conventions have
no reported issues. This read-only command checks properties, category links,
required images and Bases, and imported identities. It does not repair files
or prove that missing source content was recovered. You can run it again after
editing memberships, renaming categories or changing templates.

See [checker diagnostics](#checker-diagnostics) for common findings.

## More command examples

### Convert without PowerShell variables

After installation, you can supply the paths directly:

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian convert 'C:\exports\Work.brz' 'C:\vaults\Work'
```

The installed console command works the same way:

```powershell
.\.venv\Scripts\brz2obsidian.exe inspect 'C:\exports\Work.brz'
```

### Try a small sample first

The repository includes a synthetic archive with no private data. From the
project folder, convert it and check the result:

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian inspect '.\tests\fixtures\minimal.brz'
.\.venv\Scripts\python.exe -m brz2obsidian convert '.\tests\fixtures\minimal.brz' '.\tmp\readme-demo\vault'
.\.venv\Scripts\python.exe -m brz2obsidian check-vault '.\tmp\readme-demo\vault'
```

Open `tmp\readme-demo\vault` as a vault in Obsidian to explore the result.
Use a different output folder if you have already run this example.

### Get JSON output for scripts

Add `--json` to any command. For example, to save an inspection result:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe -m brz2obsidian inspect 'C:\exports\Work.brz' --json | Out-File -Encoding utf8 '.\inspection.json'
```

Migration results use schema `brz2obsidian.result`, version 7. The checker has
its own schema, `brz2obsidian.vault-check`, version 1. Inspection has no
publication receipt; a conversion receipt records the verified published vault.
Errors retain their existing codes and may include a diagnostic reason and safe
item name. An absent name leaves the old JSON shape unchanged; a populated
optional `subject` requires older strict readers to accept this extension.
`Issue.rule_id` can carry a diagnostic reason identifier. Human explanations can
change; scripts should use structured codes and fields. Unexpected conversion
errors can leave publication status unknown, so check the destination before
retrying. An unexpected checker error exits 1 and may provide only a safe
explanation on stderr, without a JSON result.

## Local API import

Enable the local API in the running TheBrain desktop app and use the current
address shown in its settings. The default is `http://127.0.0.1:11522/api`.
Provide its key through the `THE_BRAIN_LOCAL_API_KEY` environment variable before
launching the converter. Keep the key out of command arguments and saved reports.
Requests are read-only and restricted to a local HTTP(S) origin; the converter
does not scan ports or open a Brain for you.

In the Windows app, choose **Local API** under **Source**, enter the address, select
**Refresh Brains**, then choose the Brain by name and full ID. Duplicate names
remain separate choices. The app reads the key from its launch environment and
has no key field. **Advanced API limits** exposes the options below.

For the CLI, replace this example with the Brain's exact lowercase, hyphenated,
nonzero UUID:

```powershell
$brain = '11111111-1111-4111-8111-111111111111'
.\.venv\Scripts\python.exe -m brz2obsidian inspect $brain --source-kind local-api --api-url http://127.0.0.1:11522/api
.\.venv\Scripts\python.exe -m brz2obsidian convert $brain 'C:\vaults\My Brain' --source-kind local-api --api-url http://127.0.0.1:11522/api
```

Omitting `--source-kind` selects BRZ input. `--json` and the normal exit codes
apply to both sources. Use `inspect --help` or `convert --help` for option bounds.

| Option | Default | Purpose |
| --- | --- | --- |
| `--api-search-initial-results` | 5000 | Initial raw wildcard hit limit, before deduplication |
| `--api-search-timeout` | 300 | Total wildcard search budget in seconds |
| `--api-search-max-response-bytes` | 128000000 | Maximum decompressed bytes per wildcard reply |
| `--api-search-max-results` | disabled | Optional positive result ceiling; saturation refuses import |
| `--api-max-total-capture-bytes` | 1000000000 | Finite total API capture bound in bytes (1 GB decimal) |

The total capture setting accepts 1–9,223,372,036,854,775,807 bytes, including
values above 32 bits. It bounds aggregate decompressed API response bodies and
the stored capture's payload total under the existing acquisition checks. For
example, append `--api-max-total-capture-bytes 6000000000` to either API command
for a finite 6 GB decimal limit, or enter `6000000000` in **Maximum total capture
bytes** in Windows. Changing API settings retires the previous inspection; inspect
again before converting. API options are refused for BRZ input.

Choose a finite limit with headroom above the expected scoped data. TheBrain's
aggregate internal-file metadata and BRZ archive size do not exactly predict
current API capture bytes. Raising the total does not raise the separate
per-response or per-payload limits (ordinary defaults 16,000,000 and 256,000,000
bytes; wildcard-response limit shown above). The independent acceptance audit
recorder has its own budget, configured separately by that test tool. Capture
success also does not guarantee enough memory or disk space for later Git-backed
vault review/history operations; qualify that capacity separately before a large
review. No unlimited mode or automatic retry is enabled.

The supported scope includes public, non-forgotten ordinary thoughts, types and
tags, a valid ordinary Home, supported relationships, authored raw Markdown,
qualified images, files and explicit/inherited icons. Private, custom,
conflicting or unsupported included content refuses import. Rendered notes are
never a substitute for raw authored Markdown, and external destinations remain
references. Formatting adaptations can produce warnings. One reviewed case of a
missing TXT attachment can warn when a separately preserved PDF from the same
owner qualifies; this does not claim that the PDF replaces the missing text.
Other unavailable required content refuses import. No partial vault is published.

Current API imports preserve ordinary internal file attachments byte-for-byte
with file links, regardless of extension, including extension-free and empty
files. Stored Markdown, HTML and MHTML remain attachment files; their contents
are not interpreted as authored notes or followed for embedded resources. Media
files receive file links. Existing PDF, PNG and ZIP validation still applies;
ordinary missing files remain required content. Older captured API profiles keep
their original admission rules when replayed.

Inspection fully acquires content and releases its capture. Conversion acquires
again; allow for that cost. In the app, changed settings or source invalidate the
review, and warning publication requires **Convert with warnings**. Direct CLI
conversion can publish with warnings and exit 2. Multi-request acquisition is
not an atomic snapshot: avoid editing or syncing while it runs. Captured-copy
integrity and reconciled counters do not prove universal discovery completeness
or that the live Brain remained unchanged.

### Review an existing vault

In Windows, select **Update vault**, choose the incoming BRZ and existing vault,
then select **Prepare update review**. Preparation builds a preview: it preserves
vault-only edits, accepts safe incoming changes and merges compatible edits
automatically. It does not write those changes to the vault. The summary shows
unresolved conflicts and other exceptions that still need attention; compatible
files do not require individual approval. **All changes** remains available for
optional comparisons, including history reversals.

Resolve remaining conflicts individually or select **Keep current for all
unresolved conflicts**, checking the displayed affected count. This keeps the
vault versions only for conflicts still awaiting a decision. Earlier decisions
remain intact, and automatically merged changes still proceed. Exceptions that
cannot safely keep the current version remain visible and prevent application.
Accept or discard edited text and reference drafts explicitly. **Apply update**
requires the whole review to be resolved and current inputs to pass revalidation.
Inputs stay locked to the reviewed target while that review is open.

For a ready first setup, **Apply update** creates the required history checkpoint
as part of the operation before applying the reviewed changes. Saving manually
first is optional. Original imported versions and current vault files remain
separate in that history.

For file choices that require reference decisions, open **Review references**,
choose an offered option for every occurrence, then select **Stage reference
choices** before choosing the file version. Missing staging alone does not
require **Refresh review**.

Use **Save review** to retain decisions even while conflicts remain unresolved,
or **Save review and close** to leave a partly resolved review. **Reopen saved
review** loads decisions without granting apply readiness; **Resume saved review**
rechecks current inputs and retains still-valid decisions.
**Refresh review** reviews changes made between operations and retains unaffected
decisions. **Review operation** also offers onboarding, separate format transitions
and attachment-file cleanup. **Inspect history and recovery** opens current setup,
recovery, latest Undo and matching-history repair actions. Closing an active
operation offers background/wait/safe-stop choices; a stop request is not a
completed rollback.

Tracked BRZ vaults using profile 11/output 8, profile 10/output 7 or recorded
profile 9/output 6 can upgrade to profile 11/output 9. In **Review operation**,
select **Review an output-format transition** and use the scoped BRZ that
matches the source snapshot the vault currently retains. This may be the
archive from a later applied source update. The review shows newly generated
notes and changes to the active listings. It preserves retained obsolete
listings and shows them in the summary. Prepare a changed BRZ as a separate
source update after the transition.

If the review flags a vault file at a proposed note path, review which thought
the file belongs to and which text to keep. A matching filename or a blank file
still needs identity review. When an imported note has moved, edit generated
navigation to the approved location and preserve authored links to their own
destinations. When identical links under duplicate headings make the authored
link ambiguous, give its section a distinct heading and keep the authored
link unchanged.

On Windows, Git can reach its path limit while creating an operation ref lock
under a deeply nested vault. If Apply reports `intent_ref_unavailable`, the
review was retained and no vault files were published. Check Git write access
and path length, then use **Resume saved review**. It rechecks Current and
retains decisions whose inputs still match. If the review reports affected
choices, resolve them before trying Apply again. Use **Inspect history and
recovery** when the outcome is unknown or recovery is required.

If supported history is missing, review onboarding with trustworthy original
input when available. Original imported versions and current vault edits remain
separate. Missing originals stay unknown until exact historical output can be
established. Local notes, aliases, category memberships, appearance providers,
templates and configuration retain their preservation checks.

If a source item loses its last reason to generate a note, the update keeps any
existing vault note. When that item qualifies again, review matches an existing
note by its recorded identity and preserves a recorded local deletion by default.

Attachments participate in automatic merging when their content and reference
evidence establishes a safe result. For remaining conflicts, the offered file
versions depend on the validated storage and reference choices; unavailable
options explain what prevents their use. Some ordinary source-update cases still
need the separate onboarding or output-format review. Keep-both and reference
choices remain available only where the review establishes that they are safe.

Saved reviews retain the interpretation and exact originals of their recorded
generations. For example, you can resume an output-8 source update or an in-progress
transition from output 7 to 8. Refreshing a review
rechecks the full selected category/provider chains and their used resources,
including providers beyond the native eight-link display limit; changes can
retire dependent approvals while preserving unrelated decisions. After applying
changes, close and reopen affected category dashboards and the Categories
overview in Obsidian as described below.

Review preparation currently accepts **BRZ sources**. Start with status, then
prepare and persist the incoming review:

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian review status $vault
.\.venv\Scripts\python.exe -m brz2obsidian review prepare $vault --source 'C:\exports\Work-updated.brz' --json
```

To prepare and save a format transition, use `--kind format-transition` with
the scoped BRZ that matches the vault’s current retained source snapshot.

```powershell
.\.venv\Scripts\python.exe -m brz2obsidian review prepare $vault --kind format-transition --source 'C:\exports\Work-retained-baseline.brz' --json
```

Resolve the review in the Windows editor or a shared lifecycle client, then
choose **Save review**. The CLI has no interactive editor and does not approve pending
choices or consent. Inspect the saved review to obtain its current identities:

```powershell
$review = .\.venv\Scripts\python.exe -m brz2obsidian review inspect $vault --byte-limit 0 --json | ConvertFrom-Json
if ($LASTEXITCODE -eq 0 -and $review.ready) {
    .\.venv\Scripts\python.exe -m brz2obsidian review apply $vault --proposal-id $review.proposal_id --generation $review.generation --checkpoint $review.checkpoint.commit --json
}
```

Apply requires all three identity arguments and revalidates the saved choices
against the current vault and source. Unresolved, changed or stale reviews
require further review before application. Inspection pages are bounded;
`--byte-limit 0` requests metadata only. Counts describe review changes, and
omission fields identify details absent from the output, including attachment
alternative outputs.

After `intent_ref_unavailable`, run `review inspect` again to revalidate the retained
review. Use the newly reported identities to retry only if it reports
`ready: true`. Use the Windows editor for any remaining choices.

`stale` counts prior accepted choice slots invalidated by that operation that
still need review. Each affected bulk member and required consent counts
separately. It is an operation-local result; ordinary read replies report zero.
The workbench retains the last operation summary while its pages are read.

Review JSON uses the separate schema `brz2obsidian.cli-review-result`, version 1.
It distinguishes proposal identity from Native operation identity, saved history
from authored-file publication, and source gaps from omitted diagnostics.
`retained_source_provenance` reports whether exact baseline payload bytes were
reused; it does not report whether Save retained the incoming source.

| Review exit | Meaning |
| --- | --- |
| 0 | Requested preparation, inspection, available status or application completed; preparation and inspection may still report `ready: false` |
| 2 | Action required: invalid arguments, unresolved/stale/refused review, recovery, or cancellation before publication |
| 1 | Operational failure or unknown outcome; inspect current history before continuing |

Use `review --help` and `review prepare --help` for the option reference and
separate onboarding, format-transition and attachment-cleanup routes.
Configuration effects remain visible, and consent requirements outside automatic
merging remain explicit. Keep the vault idle during
operations: concurrent editing or syncing by Obsidian, TheBrain or other programs
is unsupported. Supported Git and current storage policy are checked. Missing
history cannot prove earlier versions. Retained history grows disk use, and attachment
cleanup does not prune it. History pruning and later stage-two category/tag
remapping are unavailable.

## What you will find in the vault

| File or folder | What it contains |
| --- | --- |
| `Home — <title>.md` | Your starting note, based on the Brain's Home thought |
| `Notes/` | Imported thought notes with supported Parents, Children and Related navigation |
| `Categories.md` and `Categories/` | Thought types as linked categories with member dashboards |
| `Attachments/` | Copied files and images, grouped by their source owner, plus safe original note backups |
| `Templates/` | Templates for new notes and the Bases used by category dashboards |
| `Vault guide.md` | Instructions for browsing, editing and extending the vault |
| `MIGRATION REPORT.md` | Conversion warnings, adaptations and source-gap explanations |
| `migration-record.json` | Detailed migration evidence and file inventory |

Included Markdown is retained with supported local links adapted to their new
paths. Safe original note bodies are also kept as `.md.original` backups;
originals containing excluded references are omitted explicitly. Present
attachment bytes are preserved. External URLs and directory links remain
references; the converter does not download their contents.

Fresh conversions record output format 9. Both endpoints of every included
parent/child or jump relationship have a note, even when the source thought
note is empty. Use **Parents**, **Children**, and **Related** to browse from
either endpoint. Isolated empty thoughts without another reason for a note keep
their reserved paths and appear in **Uncreated targets** when applicable.

Current BRZ11 and local API5 imports preserve unknown, attribute-free delimiters
such as `<Example>`, `</Example>` and `<Example/>` as visible text. Each token is
independent: unmatched or mismatched names stay visible, while surrounding
emphasis, links, images and code retain their normal Markdown behavior. Names
use ASCII letters followed by ASCII letters, digits or hyphens. After the name,
spaces/tabs and at most one CR, LF or CRLF line ending are permitted; no spaces
are allowed before the name or after a self-closing slash. Recognized HTML
elements and attributes, declarations and processing instructions remain outside
this literal class. Existing code, comments, escapes, supported line breaks and
reviewed tables retain their own handling. Retained API4 captures preserve this
literal-token support. Retained API1/2/3 captures keep their
earlier grammar when rendered into newer output formats. Source adaptations record exact
token spelling and coordinates; unsafe originals containing excluded content
are still omitted.

Current local API5 imports also accept the reviewed finite ICO/DIB and 32-bit BMP
owned-icon families. The complete original container is preserved under its
original `Icon.png` name, including every ICO frame. This does not add those
formats to ordinary note images or change retained profiles1–4 eligibility.

Current BRZ and local API imports support inline TheBrain links of the form
`brain://api.thebrain.com/<Brain token>/<thought token>`, with an optional
descriptive path component. The two canonical identity tokens determine the
target. Same-Brain links use the corresponding vault target; foreign-Brain links
retain their exact original Markdown and are never fetched or imported. Existing
excluded-content safeguards still apply, including refusal when a retained
foreign link contains an excluded local identity. Unsupported authorities,
queries, fragments, ambiguous encodings and richer local-link syntax refuse
with a diagnostic. Descriptive suffixes supply no title lookup or foreign
target-liveness guarantee.

Reviewed YouTube video attachments in BRZ exports retain their exact original
resource link alongside a single-video player. Supported watch URLs use `v`,
`v` with seconds-based `t`, `v` with `list`, or `v` with `list` and `index`.
Playlist context stays in the original link; `list` and `index` must each be
nonempty and unique and do not select playlist playback in the embedded player.
The source video ID must agree with its reviewed player metadata. Playlist-only
URLs remain ordinary links. Local API imports also retain ordinary links because
the API does not expose that player metadata. Playback depends on YouTube and
the network; the converter does not download videos.

Following a link to a still-uncreated target in Obsidian can create its note.
When present, `Tag memberships.md` lists assignments on uncreated targets and
source tags without assignments.

For certain reviewed missing-note cases, available source images are displayed
with a notice. **Missing prose, captions and layout are not recovered.** Missing
category text or icons are also explained in the migration report. Other missing
required content or unsupported features can prevent conversion.

Current BRZ and local API imports also retain readable notes when a valid inline
local image reference has no available owned image. Its position shows ordinary
text such as **Image unavailable: diagram**, while available images and surrounding
Markdown remain intact. The Migration report retains the exact reference and
absence evidence; safe original note backups keep their original bytes. No image
pixels, replacement attachment or actual byte length/hash are invented. This
includes the reviewed referenced BRZ image declaration with state3 and no archive
member, and the current API image with agreeing metadata and a classified content
HTTP404. Malformed references, conflicting ownership or payloads, access denial
and transport failures retain their refusal/failure behavior. No external recovery
or signed-image request is made.

Retained API profiles1–3 keep their earlier interpretation and refusal rules.
Captures containing these new image-notice adaptations require a converter version
that understands them. Review the notices and warnings before accepting an import
or applying a source update.

For daily use, start with the generated `Vault guide.md`, whose template links
use the vault's actual sanitized or disambiguated names.

## Maintain the converted vault

Search existing names and aliases before creating a note. To create one, switch
to Editing view, run **Templates: Insert template**, and choose `New note` or
the full template named for its category. Templates initialize properties;
choosing a category does not apply a template. Use full templates for new notes,
since inserting one into an existing note can overwrite dates and providers.
Maintain `updated` yourself after insertion.

| Property | How to maintain it |
| --- | --- |
| `categories` | A list of links to category notes; empty is valid |
| `appearance_category` | One optional category link also present in `categories`; blank opts out of inherited icons |
| `icon` | One optional link to a local image; a valid override takes precedence over the category icon |
| `created`, `updated` | Optional ISO dates; keep template variables quoted, such as `"{{date:YYYY-MM-DD}}"` |
| `tags`, `aliases` | Native string lists; source tags remain distinct from categories |
| `source_collection_id`, `source_item_id` | Preserve the paired imported identities through edits and renames; omit both on new notes |

Edit membership directly in Properties or frontmatter. Removing the provider's
category requires updating `appearance_category`; reordering memberships does not
select another provider. Invalid providers are reported even if an explicit
icon works. Body-icon references are separate migration-time snapshots: edit
them separately if changing category or provider metadata. Replacing a shared
image's bytes can affect every reference to it.

A category note can itself be a direct member of another category. Each category
has one note and its dashboard lists direct members only, including category
notes. B's member template initializes B alone; it does not add B's parent A.
Source-tag tokens remain independent. `Tag memberships.md` records explicit
nested tag facts, including links to tag targets without created notes; a
parent tag is not inferred on the child tag's members.

Members, Gallery and the Categories overview first check a note's valid owned
`icon`, then follow up to eight selected `appearance_category` links. The nearest
valid owned image wins. If no image is found and a valid unrepeated chain
continues, the visible status is **Icon lookup exceeds 8 links.** Set a nearer
category's `icon` or change a selected provider to resolve it. Blank opts out;
invalid or repeated providers have distinct statuses. Lookup never switches to
another membership or copies a borrowed image into an owned `icon` property.
Ordinary body images are full-chain migration-time snapshots and can still show
an icon when a live dashboard reaches the eight-link limit.

After changing category icons, memberships or appearance providers, **close and
reopen the affected category dashboard notes and Categories overview**. Open
views may retain stale or inconsistent icons and statuses until reopened.
Reopening recalculates the native views. The converter's Update vault
**Refresh review** action refreshes its saved review separately.

Open Members/Gallery through category dashboards so their contextual queries
have a category. Hierarchy, prose links and source tags do not create membership.
Use Obsidian's native rename with automatic internal-link updates enabled;
prefer qualified links when names collide. For example, `[[Categories/B]]` and
`[[Categories/B.md]]` identify the same category, while bare `[[B]]` is ambiguous
to the checker when `Templates/B.md` also exists. Migration records describe the
original conversion and do not track later edits. Keep pristine output and safe
`.md.original` backups if you need exact pre-edit bytes: Obsidian can normalize
frontmatter and line endings when saving.

To add a category:

1. Create `Categories/Experiments.md` using `Category starter` in Editing view.
   Keep its native `categories` tag and contextual dashboard embeds.
2. Add `"[[Categories/Experiments]]"` to a member's `categories` list and, if
   wanted, its `appearance_category` property.
3. Copy `Templates/Member template starter.md` to `Templates/Experiments.md`.
   Set those membership/provider links, keep quoted date variables, and omit
   imported identities. Select this template manually for future members.
4. Reuse Members/Gallery or customize a copy of `Templates/Bases/Starter.base`,
   preserving contextual membership and exclusions for Templates/Attachments.

Run `check-vault` after membership, template or rename changes. Ordinary links
can intentionally point to uncreated notes; a clean check does not establish
source preservation, image rendering, Base query behavior or automatic date
maintenance.

### Checker diagnostics

The checker reads current vault files without the source archive and never
repairs or rewrites them. It checks full provider chains, including problems
beyond the native eight-link lookup and declarations hidden by nearer icons. Custom properties are allowed. Fix reported problems
in Obsidian or your editor, then run it again.

| Finding | What to check |
| --- | --- |
| `invalid_frontmatter` / `invalid_property` | YAML structure, duplicate keys and known property types, dates or paired identities |
| `invalid_category` / `invalid_provider` | Category targets exist, carry the category role, and the provider is a member |
| `missing_base` / `missing_image` / `invalid_base` | Required files exist; images are nonempty and Base YAML is valid data |
| `ambiguous_reference` | Use a qualified vault path to distinguish colliding names |
| `provider_cycle` | Review the full selected provider chain and remove the repeated category; a nearer owned icon does not repair the cycle |
| `icon_lookup_depth` | Icon lookup exceeds 8 links. Assign a nearer valid icon or change a selected provider; this warning alone does not block import, update or checking. Other review safety requirements still apply |
| `duplicate_source_identity` | Multiple notes carry the same imported identity pair |
| `unsafe_reference` | A required reference or filesystem entry cannot be read safely inside the vault |
| `read_failure` | Access permissions, text encoding or file/directory availability |

Use `check-vault --json` for structured findings with artifact, property,
reference, guidance and candidate paths. A clean result covers structural
conventions, not all ordinary note links or native presentation.

## Results and troubleshooting

For `inspect` and `convert`:

| Result | Exit code | Meaning |
| --- | ---: | --- |
| `clean` | 0 | Inspection or conversion succeeded without warnings |
| `warnings` | 2 | Inspection or conversion succeeded with warnings to review |
| `refused` | 1 | The source, a feature or the destination prevents proceeding |
| `failed` | 1 | An operational error occurred; read the printed guidance |

For `check-vault`, exits are **0** for `clean`, **2** for `issues`, and **1** for
`failed`. Exit code 2 therefore means different things for conversion and
checking. In PowerShell, run `$LASTEXITCODE` immediately after a command to see
its exit code.

| Problem | What to do |
| --- | --- |
| `python` or `git` is not recognized | Install the missing prerequisite, reopen PowerShell and repeat the version check. |
| Python is older than 3.14 | Install a supported Python version, then create the environment with that interpreter. |
| `.venv\Scripts\python.exe` cannot be found | Return to the project folder and complete installation in step 2. |
| The destination is not empty | Choose a new output folder. Conversion does not overwrite or merge existing files. |
| An output path is too long | Choose a shorter destination, such as `C:\v\Brain`. |
| Home is missing or forgotten | Set an included Home thought in TheBrain, export again and inspect the new archive. |
| Source content or features are refused | Follow the [inspection guidance](#4-inspect-the-archive) and the printed diagnostic. Follow the stated action: converter limitations need a report; source or access problems have their own guidance. |
| `source_type_cycle` | Cyclic source type assignments, including self-assignment, refuse import and update. Review the reported chain, correct the assignments in TheBrain, export again for BRZ, then inspect again. Editable vault icon-provider cycles are checked separately as `provider_cycle`. |
| Conversion succeeds with warnings | Review `MIGRATION REPORT.md`, including any optional source-repair steps. |
| The checker reports issues | Follow its diagnostics and [checker guidance](#checker-diagnostics). It does not modify the vault. |

If a failure still prints `Verified vault published:` or reports
`publication_occurred`, the vault was published before a later cleanup failure.
Inspect that output before retrying, and use a fresh destination for any retry.

## Project status and developer resources

The checkout is version **0.3.0**. Version 2 was delivered and accepted. Version 3
adds forgotten-thought exclusion, reviewed missing-note image display, category
source-gap handling and category hierarchy. Complete four-archive preservation
and native output review passed; actual-user acceptance and independent final
review remain pending. See the [current frontier](https://github.com/FuzzyUn1c0rn/brz2obsidian/issues/8)
and [release verification record](https://github.com/FuzzyUn1c0rn/brz2obsidian/blob/05b36923cd330261973bd35e19e6fa20ada88290/docs/history/management-leadership-implementation/research/release-verification.md).

For contributors and library users:

- [Python library examples](#python-library)
- [Test commands and verification procedures](docs/testing.md)
- [Workspace housekeeping and private-data locations](docs/workspace.md)
- [Glossary](GLOSSARY.md) and [architecture decision](docs/adr/0001-source-neutral-core.md)

The installation above uses the pinned runtime, build and development packages
in `requirements.txt`. Contributors can explicitly install the development extra
and build a wheel using the same environment:

```powershell
.\.venv\Scripts\python.exe -m pip install --no-build-isolation -e ".[dev]"
.\.venv\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir tmp/build/wheels .
```

### Repository rules

Changes enter `main` through pull requests. The `Lint and architecture` check
from GitHub Actions must pass against an up-to-date branch before merging;
this requirement also applies to administrators. Force pushes and deletion of
`main` are disabled.

Only the repository owner may approve changes to guardrail policy or enforcement.
Record that approval and its scope in the issue and reference it in the pull
request. This uses the existing GitHub account and issue/PR review process;
GitHub does not distinguish human and agent actions made through that same account.

Run the focused repository rules and Workflow type check used by GitHub Actions
from the checkout root.

```powershell
.\.venv\Scripts\python.exe tools/check.py rules
.\.venv\Scripts\python.exe -m mypy --config-file pyproject.toml
```

The architecture check assigns all production Python files to known areas and
keeps the existing inward import permissions. Production cannot import `tests`,
`tools`, `tmp` or `pytest`. Backend GUI restrictions include dynamic imports
whose target the checker can resolve. The core, its shared dependencies and the
code that computes expected acceptance facts require static imports, including
when importing inside a function. The checker recognizes direct and supported
aliased calls to `importlib.import_module` and `__import__`. Dynamic dispatch
through arbitrary Python objects is outside that analysis.

The command compares the Python comment baseline to the local `origin/main` ref.
Fetch the target branch for an up-to-date comparison. If the target has removed
inherited entries from your checkout, merge or rebase onto it and rerun the check.

To replay a GitHub Actions check, use a checkout of the tested merge commit and a
base virtual environment without Qt. Set `$eventBase` to the base SHA printed in
the run's check output.

```powershell
.\.venv\Scripts\python.exe tools/check.py rules --environment base --base-ref $eventBase
.\.venv\Scripts\python.exe -m mypy --config-file pyproject.toml
```

The [runner contract](docs/testing.md#automated-check-runner) describes the
selection and receipts.

### Snyk dependency scan

After completing the Python 3.14+ environment setup above, run Snyk from the
checkout root using the project interpreter explicitly:

```powershell
snyk test --file=requirements.txt --command=.\.venv\Scripts\python.exe
```

Snyk builds the dependency tree from installed packages. If it reports
`Missing required packages` (`SNYK-OS-PYTHON-0013`), install `requirements.txt`
in `.venv` and use the command above so it scans that environment. A bare
`snyk test` uses the Python interpreter on `PATH`, which may be a different
installation.

For the optional GUI dependencies, install `requirements-gui.txt` in the same
environment and scan that manifest too:

```powershell
snyk test --file=requirements-gui.txt --package-manager=pip --command=.\.venv\Scripts\python.exe
```

### Python library

Use the default factory to inspect or convert a BRZ archive:

```python
from brz2obsidian.application.wiring import default_workflow

workflow = default_workflow()
inspection = workflow.inspect("source.brz")
result = workflow.convert("source.brz", "new-vault")
```

For the local API, the factory pairs the supported source profile and policy.
It reads credentials from the environment by default; callers can supply a
zero-argument `credentials` provider returning the key.

```python
from brz2obsidian.application.wiring import local_api_workflow
from brz2obsidian.sources.thebrain.local_api import LocalApiConfig, LocalApiSourceRef

workflow = local_api_workflow(LocalApiConfig())
reference = LocalApiSourceRef("11111111-1111-4111-8111-111111111111")
inspection = workflow.inspect(reference)
result = workflow.convert(reference, "new-api-vault")
```

The standalone checker needs only the current vault:

```python
from brz2obsidian.vault_check import check_vault

result = check_vault("new-vault")
for issue in result.issues:
    print(issue.code, issue.artifact, issue.guidance)
```

Implementation contracts live in [source code](src/brz2obsidian/);
[AGENTS.md](AGENTS.md#documentation) defines where project documentation belongs.

### Independent source audits (development support)

Use `python -m tests.local_acceptance.audit_run --help` for one explicitly
selected BRZ/API source or pair. These independent auditors compare pristine
outputs with original BRZ bytes or a pinned raw API baseline; the source-free
vault checker serves a separate purpose. Keep private evidence under an ignored
`tmp/<effort>/` directory and use new attempt/output paths.

```powershell
$candidate = (git rev-parse HEAD).Trim()
.\.venv\Scripts\python.exe -m tests.local_acceptance.audit_run audit --candidate $candidate --brz-source 'source.brz' --brz-vault 'C:\audit\brz-vault' --output 'tmp\source-audit\brz.json'
.\.venv\Scripts\python.exe -m tests.local_acceptance.audit_run prepare-controls --directory 'tmp\source-audit\controls'
$pin = (Get-FileHash 'tmp\source-audit\controls\manifest.json' -Algorithm SHA256).Hash.ToLowerInvariant()
.\.venv\Scripts\python.exe -m tests.local_acceptance.audit_run capture-api --candidate $candidate --api-url 'http://localhost:11522/api' --brain $brain --qualification 'tmp\source-audit\controls\manifest.json' --qualification-sha256 $pin --attempt 'tmp\source-audit\api-attempt-001' --vault 'C:\audit\api-vault'
```

Replace the source, fresh vault paths and Brain selection for the authorized
rehearsal. `capture-api` uses the configured API-key environment variable,
records its own public conversion through a bounded loopback recorder, then
seals and audits those observations. It retains each response occurrence and
exact transport/content-decoded bytes; supplemental audit reads remain distinct
from the converter's acquisition. Credentials are never retained. Missing,
contradictory, interrupted or unsafe evidence refuses qualification and preserves
the failed attempt. The approved upstream and effective loopback endpoint remain
bound to the transcript, independently of the proxy's temporary address.

`prepare-controls` reuses the maintained synthetic API3 direction/control
provenance; it performs no network operation or new native qualification. The
current capture's schema and source facts are checked separately. Inspect and
convert are distinct non-atomic acquisitions. Pair comparisons report measured
byte matches, direct classifications/tags and ordered navigation declarations
without assuming parity or shared update history. Audit results bind the
candidate/content, all selected evidence, optional run-result bytes and outputs;
they never grant complete M5, native, user or delivery acceptance.
