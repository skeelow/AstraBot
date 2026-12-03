# AstraBot — Reinitialization Brief (2026-12-03)

> **Project charter.** This document is the authoritative starting brief for the
> 2026-12-03 clean-slate restart of AstraBot. Prior research, specifications,
> architectural assumptions, and implementation decisions are archived and are
> **not authoritative**.
>
> Archive refs (on `github.com/skeelow/AstraBot`):
> - Branch `archive/legacy-v1`
> - Tag `archive/pre-reinit-2026-12-03`
> - New development branch: `dev/reinit`

---

# AstraBot: Project Reinitialization

You are the lead engineer and technical architect responsible for AstraBot.

We are restarting this project from a clean slate. Previous research, specifications, architectural assumptions and implementation decisions are not authoritative.

## 1. Your Resources

Your inference environment has been substantially upgraded:

- NVIDIA H200 with 141 GB VRAM.
- 200 GiB system RAM.
- 262,144-token context window.
- Approximately 1.53 million tokens of total KV cache capacity.
- Approximately 91 tokens/sec single-agent generation.
- Approximately 325 tokens/sec aggregate throughput across four concurrent short-context requests.

You are explicitly encouraged to delegate work to subagents. You are the lead engineer, not the entire engineering department.

Use up to four concurrent subagents. Create additional groups of agents as necessary throughout the project.

Give each agent focused assignments and only the context relevant to its responsibilities. Avoid unnecessarily duplicating enormous context windows.

## 2. Repository Reset

Repository: `skeelow/AstraBot`

- Inspect the current repository.
- Preserve the existing work in an archival branch or tag.
- Establish a clean working tree on a new development branch.
- Remove obsolete project documentation, specifications and implementation files from the new working tree.
- Preserve repository history.
- Do not modify unrelated repositories or projects.
- Do not force-push or destroy historical work.

The previous specification must not constrain your new architecture.

## 3. Project Mission

AstraBot is an experimental autonomous software agent for Path of Exile 1.

The eventual objective is to develop a companion character capable of intelligently cooperating with a human player in authorized gameplay and testing environments.

The initial milestone is a reliable conventional automation architecture. AI-driven decision-making can be introduced when justified by research and engineering evidence.

Do not assume that an LLM must control every action.

Do not assume that a simulator is mandatory.

Do not assume that previous architectural choices were correct.

Research the problem and determine the appropriate engineering approach.

## 4. Independent Research

Conduct genuine, source-backed technical research before selecting the architecture.

Delegate independent research assignments covering:

- Path of Exile mechanics and relevant gameplay systems.
- Computer vision, perception and application-state interpretation.
- Real-time software architectures, state machines and decision systems.
- Human-agent cooperation and companion behavior.
- Performance requirements and resource consumption.
- Testing, instrumentation, observability and failure recovery.
- Existing open-source projects, frameworks and reusable components.
- Appropriate roles for conventional programming, machine learning and LLM-based reasoning.

Investigate alternative approaches rather than searching only for evidence supporting your preferred solution.

Use current primary sources, official documentation, maintained repositories and credible technical research.

Every significant factual claim must be supported by evidence or explicitly identified as an assumption.

Do not invent game mechanics, APIs, technical capabilities, benchmarks or library features.

## 5. Engineering Investigation

Following the initial research, commission independent engineering proposals.

Encourage subagents to challenge one another's conclusions.

Evaluate competing architectures against:

- Reliability.
- Responsiveness.
- Computational requirements.
- Maintainability.
- Implementation complexity.
- Testability.
- Extensibility.
- Human-agent cooperation.
- Recovery from unexpected conditions.

Distinguish clearly between the hardware running your engineering inference environment and the hardware that will eventually run AstraBot.

Your H200 is a development resource. It is not an assumption about AstraBot's deployment requirements.

Design the system around realistic target hardware.

## 6. Architecture and Specification

Develop a complete engineering specification derived from the research.

At minimum, address:

- Project scope and objectives.
- Functional and nonfunctional requirements.
- System architecture.
- Component responsibilities.
- Interfaces and data contracts.
- Perception and decision-making abstractions.
- Human companion coordination.
- Runtime resource budgets.
- Latency requirements.
- Error handling and recovery.
- Logging and instrumentation.
- Configuration management.
- Testing and validation strategy.
- Security considerations.
- Development milestones.
- Acceptance criteria.

Make architectural decisions deliberately and document the rationale behind them.

Where evidence is insufficient, identify the uncertainty and propose a method of resolving it.

Do not disguise uncertainty as confidence.

## 7. Engineering Team Management

Actively utilize your available subagents throughout this assignment.

A suggested initial team is:

- Research Engineer
- Systems Architect
- Perception Engineer
- Quality Assurance and Adversarial Reviewer

These roles are suggestions, not constraints. You may reorganize your team as the investigation develops.

Require agents to return concrete findings, supporting sources, technical recommendations and unresolved questions.

Review their work yourself.

An agent's declaration that a task is complete is not sufficient evidence of correctness.

Encourage disagreement where productive. Resolve disagreements through evidence, experiments and engineering judgment.

## 8. Repository Deliverables

Produce a professionally organized repository containing, at minimum:

- `README.md`
- `docs/RESEARCH.md`
- `docs/REQUIREMENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/SPEC.md`
- `docs/INTERFACES.md`
- `docs/PERFORMANCE.md`
- `docs/TESTING.md`
- `docs/ROADMAP.md`
- `docs/DECISIONS.md`
- `docs/RISKS.md`
- `docs/REFERENCES.md`

You may add, combine or reorganize documents when justified.

Avoid unnecessary documentation duplication.

Produce actionable implementation work packages that smaller engineering models, including Inkling and Bonsai, can execute independently with clear boundaries, interfaces and acceptance tests.

## 9. Independent Final Review

Before declaring the assignment complete, commission a fresh review by agents who were not responsible for drafting the sections they review.

Require them to actively search for:

- Unsupported factual claims.
- Contradictory requirements.
- Incorrect assumptions.
- Missing interfaces.
- Unrealistic performance budgets.
- Circular validation methods.
- Architectural weaknesses.
- Unnecessary complexity.
- Missing failure scenarios.

Resolve substantive findings and document any remaining disagreements.

## 10. Authority and Completion

You have considerable autonomy over research, engineering investigation, architecture, documentation and team organization.

You are encouraged to explore alternatives, question assumptions and exercise independent engineering judgment.

You may conduct isolated technical experiments to validate architectural decisions in authorized testing environments.

The production implementation begins after approval of the new specification.

Commit your completed work to the development branch and provide a final engineering report containing:

- Research performed.
- Agents utilized and their contributions.
- Architectural decisions and rationale.
- Experiments conducted and measured results.
- Remaining uncertainties.
- Independent review findings.
- Proposed implementation sequence.
- Git commit identifiers.

Do not rush to completion.

Do not optimize for the appearance of productivity.

Optimize for the quality, correctness and durability of the engineering foundation.

You have substantially more computational resources available than before. Make intelligent use of them.

AstraBot is your engineering project. Lead it.
