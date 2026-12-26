# Sol

[简体中文](README.md) | English

**Edition scope:** this page documents **v0.4.0-preview.1, the runtime with Chinese commands**, in English. The formal release, [v0.3.3](https://github.com/janiezhang52-lab/sol-project-orchestrator/releases/tag/v0.3.3), passed black-box acceptance on real Codex hosts on both Windows and macOS. Building on it, this version fixes long tasks stalling, failures without reasons, and projects that could only be used once (see the [changelog](CHANGELOG.en.md)). It has completed real runs on macOS and has not been rerun on Windows since these changes. For **v0.3.4 with English commands, role prompts, and results**, use the [English runtime preview](ENGLISH-PREVIEW.md) and its [installation and usage check](INSTALLATION-CHECK.md); it does not include these fixes.

`Sol Project Orchestrator`

> **Give creators back their valuable attention and decision-making capacity.**
>
> **Give yourself an AI project team that is accountable for results.**

<p align="center">
  <img src="assets/sol-readme-hero.en.png" alt="Sol gives you an AI project team that is accountable for results. The user talks only to 00, while 01 executes, 02 performs independent acceptance, and 03 performs technical closeout." width="100%">
</p>

The more AI windows you open, the busier you may become.

Every additional AI window requires you to explain the goal, progress, dependencies, and completion criteria again. If you supervise continuously, the time saved by AI is consumed by oversight. If you do not, you worry that a window may drift or declare success on its own. AI executes faster, but you become the project manager who tracks progress, reconstructs context, and performs final acceptance.

Self-review by the execution window is not the same as independent acceptance. It may keep using the same context, mistaken premise, and checking method, then prove itself correct inside its own logic. Self-review is useful, but it cannot replace independent acceptance.

**Sol was built for this problem.**

It does not give you four AI windows that you must personally manage. It gives you a project team organized around one goal, with separate responsibilities for execution, independent acceptance, technical closeout, and accountability for the complete result.

You talk only to one controller. The controller creates the other three tasks and, following the driver's single next action, dispatches each stage, waits, and reads the result. In a normal workflow, you do not need to enter the other three windows, ask for progress, or manually carry context between them. Sol returns to you only when it needs authorization, additional information, exception handling, or a final decision.

**You own the goal and the decisions. The controller owns process advancement and result collection.**

## Understand Sol in 30 seconds

<p align="center">
  <img src="assets/sol-workflow-contract.en.png" alt="How Sol advances one round of work: 00 dispatches, waits, reads, and collects every stage. 01 execution, 02 independent acceptance, and 03 technical closeout advance in order without private handoffs between roles." width="100%">
</p>

```text
You: 立项：Add a file-fingerprint tool to this project and include tests

00 | Freeze the goal, then create and bind 01 / 02 / 03

You: 去执行

01 | Produce the real deliverable and report the execution result
     ↓
02 | Perform an independent, read-only check of the frozen goal and real artifact
     ↓
03 | Read the original reports from 01 and 02 and determine whether
     the evidence forms a technical closeout
     ↓
00 | Wait for and read each stage, then explain what is complete,
     what is verified, and what is genuinely blocked

You: 接受产品 / 需要修订 / 拒绝产品

You: 立项：Fix the problem that was just found      <- same project, next round
```

The arrows mean that 00 advances stages according to the driver. They do not mean that 01, 02, and 03 privately assign work or pass messages to one another. The four windows are how Sol works; they are not four jobs for you to manage. You do not create downstream windows or copy task IDs, JSON, receipts, or internal commands.

## Four roles, one chain of responsibility

| Role | Responsibility | Boundary |
| --- | --- | --- |
| `00｜Sol Project Controller` | Freeze the goal, advance the workflow, wait for and read stage results, and return the complete facts to you | Does not replace 02's acceptance and does not accept the product for you |
| `01｜Execution` | Produce the real deliverable against the frozen goal and report the actual result | Cannot accept its own work |
| `02｜Independent Acceptance` | Perform an independent, read-only check of the frozen goal and real artifact, then report an acceptance result | Does not modify the product; the driver compares files before and after acceptance and tells you about any change |
| `03｜Technical Closeout` | Read the original reports from 01 and 02 separately and determine whether the goal, evidence, and blockers form a technical closeout | Is not a second acceptance role |
| **You (final decision-maker)** | Decide the goal, taste, tradeoffs, and whether to accept the product | Do not need to become a fifth acceptance role |

The three downstream roles work independently. All advancement and result collection go through the controller. Following the driver's single next action, 00 dispatches, waits for, and reads each role in sequence. After 01 completes real execution, the driver records the execution-stage facts. Then 02 independently checks the frozen goal and real artifact rather than treating 01's success claim as acceptance. Finally, 03 reads the original 01 and 02 reports by exact task identity and determines whether the evidence can be technically closed. Every result returns to 00, which explains the complete facts to you in plain language.

Sol keeps four commonly confused facts separate:

```text
COMPLETE ≠ PASS ≠ TECHNICALLY_CLOSED ≠ PRODUCT_ACCEPTED
```

- `COMPLETE`: 01 reports execution complete.
- `PASS`: 02 independently accepts the result.
- `TECHNICALLY_CLOSED`: 03 confirms that the technical evidence chain can be closed.
- `PRODUCT_ACCEPTED`: only your explicit decision can produce this state.

The executor cannot issue its own acceptance. The acceptance role cannot modify the product. Technical closeout cannot impersonate your decision.

## Why you can supervise less

### No progress chasing or manual result collection

Through the driver, 00 obtains the current stage and single next action from the external ledger, then waits for and reads 01, 02, and 03 in sequence. You do not need to open every window to ask where the work stands or combine three reports yourself.

When work takes long, 00 keeps waiting instead of asking you every few minutes. It normally interrupts you only when a window is waiting for your approval or answer, when the result of a step cannot be confirmed, or when a role is still working after roughly three hours of waiting.

### Responsibility returns to the controller

Sol does more than dispatch work. It confirms that each stage result has returned, then the controller brings the execution, acceptance, and closeout facts back to you. When something fails, Sol returns the real blocker instead of calling the work "almost successful": who was stopped, why, and which files each stage really changed.

### Recovery after interruption

Workflow state is stored in a single authoritative SQLite ledger outside the project and does not depend on chat memory. After an application or task interruption, Sol restores the current stage, deduplication state, and single next action from that ledger.

### Stop when uncertain

Each round advances only one Host action specified by the driver. Side-effecting actions are not resent blindly. If a receipt is unknown, evidence is insufficient, or acceptance fails, the workflow stops at the real state instead of advancing automatically to success.

### Control files stay out of your project

Sol does not write its ledger into your project, run Git commands, or directly modify `.git/**`. Your working tree should contain only product changes permitted by the frozen goal.

To check what each stage really changed, the driver reads project files and fingerprints them. It records only paths and SHA-256 values in the ledger, never contents, does not read `.git`, and skips dependency and cache directories such as `node_modules`. It can show that files changed during a stage, not who changed them. Above 5,000 files it compares only part of the project and says so.

Sol reduces the risks of self-certification, omission, and manual tracking. It does not claim that different AI tasks can never share the same bias, and it does not describe the SQLite ledger as a tamper-proof security system.

## What you say to the controller

- `立项：<non-empty goal>`: freeze a goal and prepare the four-task chain. After a round has ended, send it again in the same project to start the next one.
- `去执行`: authorize 01 to begin real product work.
- `接受产品`: make the final product-acceptance decision.
- `需要修订`: preserve the facts, end the round, and mark revision as required. Say what to change with a new `立项：`.
- `拒绝产品`: reject the current product result.
- `继续核对`: continue after Sol has stopped to ask for you and you have dealt with it.
- `停止`: end the round at any time. This is not a rejection. Work already running in another window does not stop by itself; stop it in that window.

The Chinese trigger phrases above are the exact commands recognized by v0.3.3 and v0.4.0-preview.1.

## When Sol is worth using

Sol is useful when a task has a long delivery chain, will be iterated over time, carries a meaningful cost of failure, or requires execution, acceptance, and closeout to remain separate.

A translation, one title edit, or a concept explanation that a person can verify in a few minutes usually does not need a four-role responsibility chain. Sol should not over-govern simple work.

Know these limits first:

- **The first round needs a project without other conversations.** After that, the same project can run one round after another; each round creates new 01, 02, and 03 windows.
- **01 cannot use the network or install dependencies.** Install what the work needs beforehand, or 01 will report that it is blocked.
- **A round has a fixed cost.** Even the smoothest round takes 00 more than thirty tool calls, and long work adds more checks while waiting.
- **The next round never starts by itself.** When something does not pass, Sol gives the reason and you decide whether to go again.

## Installation

- **v0.4.0-preview.1 (preview)**: download the [package](https://github.com/janiezhang52-lab/sol-project-orchestrator/releases/download/v0.4.0-preview.1/sol-project-orchestrator-0.4.0-preview.1.zip) from the [release page](https://github.com/janiezhang52-lab/sol-project-orchestrator/releases/tag/v0.4.0-preview.1).
- **v0.3.3 (formal release)**: download the [formal ZIP](https://github.com/janiezhang52-lab/sol-project-orchestrator/releases/download/v0.3.3/sol-project-orchestrator-0.3.3.zip) from the [release page](https://github.com/janiezhang52-lab/sol-project-orchestrator/releases/tag/v0.3.3).

For either version, do not use GitHub’s automatically generated source archive.

Sol is a local Codex Skill with a Python driver and an external SQLite ledger. It requires a saved Codex project and the Host tools named in the packaged Skill; the Skill obtains bundled Python through the Host. It is not a standalone web service. Tool or project-binding mismatches stop the workflow; compatibility with every future Host version is not guaranteed. This page does not change the Chinese trigger phrases; the separate v0.3.4 English preview has its own commands and ledger.

Extract the package and place its seven files, with their directory structure, in either location:

- User scope: `$HOME/.agents/skills/sol-project-orchestrator`
- Repository scope: `$REPO_ROOT/.agents/skills/sol-project-orchestrator`

To upgrade from v0.3.3, replace the whole old folder; existing ledgers keep working. Do not reopen a ledger with v0.3.3 after the new version has used it.

Restart Codex if the new Skill does not appear. See the [official Codex Skills documentation](https://developers.openai.com/codex/skills) for installation and discovery rules.

## How far each version has been verified

- **v0.4.0-preview.1**: on 2026-12-26 it completed two consecutive rounds in one project in the real Codex desktop app on macOS, both reaching the user's final decision. In the second round, 01 worked for five minutes and the chain did not pause. The public suite passes `85/85`. It has not been rerun on Windows since these changes. Failed work, waiting for approval, and recovery after an interruption have been tested only against a simulated host modelled on the public Codex source.
- **v0.3.3**: the same formal ZIP completed the full chain once each in fresh Windows and macOS Git projects, both accepted explicitly by the user. It predates later changes to Codex's window tools, so it is not guaranteed to work on newer Codex versions.

Package sizes, hashes, and evidence boundaries are in [public provenance](provenance/PUBLIC_PROVENANCE.en.md).

## Creator and collaboration

Sol was initiated and led by Ningning, in collaboration with Codex. Codex was used as an AI collaborator during the creation and development of this project and is not a copyright holder.

Copyright © 2026 Ningning.

## License and project relationship

This is a **source-available** project for noncommercial use. It is not open-source software under the OSI definition:

- Software, runtime files, and machine-readable operational files: PolyForm Noncommercial 1.0.0.
- Documentation and written materials: CC BY-NC 4.0.
- Commercial use requires prior written permission from the copyright holder. Licensing inquiries: [janiezhang93@gmail.com](mailto:janiezhang93@gmail.com).

See `LICENSE` and `LICENSES/` for the complete terms. Sol is an independent community project and is not affiliated with, sponsored by, approved by, or endorsed by OpenAI.

## Documentation

- [Contributing and test command](CONTRIBUTING.en.md)
- [Support](SUPPORT.en.md) · [Security](SECURITY.en.md) · [Code of conduct](CODE_OF_CONDUCT.en.md)
- [Product contract](docs/PRODUCT-CONTRACT.en.md) · [Changelog](CHANGELOG.en.md)
- [Public provenance](provenance/PUBLIC_PROVENANCE.en.md)
- [Chinese–English coverage and checks](docs/DOCUMENTATION-COVERAGE.md)
