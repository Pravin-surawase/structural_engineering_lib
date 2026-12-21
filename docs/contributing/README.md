# Contributing

Guides for developers and maintainers of the structural engineering library.

---

## 🚀 Quick Start

| I want to... | Do this |
|--------------|---------|
| **Fix a bug** | Read the [Development Guide](development-guide.md), run the affected checks, and open a pull request |
| **Add a feature** | Read [API Design](../guidelines/api-design-guidelines.md) → Implement → Test → PR |
| **Set up AI agent** | Read [Git Workflow for AI Agents](git-workflow-ai-agents.md) ⚠️ **CRITICAL** |
| **Understand tests** | Read [Testing Strategy](testing-strategy.md) |

---

## ⚠️ AI Agents: MUST READ

| Guide | Purpose |
|-------|---------|
| [**Git Workflow for AI Agents**](git-workflow-ai-agents.md) | **Avoid git race conditions** |
| [Background Agent Guide](background-agent-guide.md) | Parallel work with 1-2 background agents |
| [Agent Collaboration Framework](agent-collaboration-framework.md) | Multi-agent coordination |
| [Agent Onboarding Message](agent-onboarding-message.md) | New agent onboarding |

---

## 📋 Development Guides

| Guide | Audience |
|-------|----------|
| [Development Guide](development-guide.md) | Coding standards, PR workflow |
| [Naming Conventions](naming-conventions.md) | File, module, branch naming |
| [Professional practice](repo-professionalism.md) | Starting a capability, quality evidence and support |
| [Learning paths](learning-paths.md) | Software skills practiced through F01–F14 |
| [Solo maintainer guide](solo-maintainer-operating-system.md) | Triage, ownership, released corrections and continuity |

---

## 🧪 Testing & Quality

| Guide | Purpose |
|-------|---------|
| [Testing Strategy](testing-strategy.md) | Test structure, coverage goals |
| [Docstring Style Guide](docstring-style-guide.md) | Docstring conventions |

---

## 📝 Templates

| Template | Use Case |
|----------|----------|
| [Doc Template](doc-template.md) | New documentation file |
| [Changelog Deprecation Template](changelog-deprecation-template.md) | Changelog entries |
| [End of Session Workflow](end-of-session-workflow.md) | Session wrap-up checklist |

---

## ✅ Before Contributing

Follow the [contributor setup](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/CONTRIBUTING.md#quick-start) first.
Run the maintained checks from the repository root:

```bash
./run.sh check
```

For an affected test suite, use `./run.sh test` for Python,
`./run.sh test --fastapi` for FastAPI, or `./run.sh test --react` for React.
Pass the edited Python file paths to `./scripts/python_runtime.sh -m black`
when formatting.

---

## 🏗️ Layer Architecture (Must Follow)

| Layer | Location | Responsibility |
|-------|---------|-------|
| **Core types** | `Python/structural_lib/core/` | Shared types and constants |
| **IS 456 code** | `Python/structural_lib/codes/is456/` | Pure calculations with explicit units |
| **Services** | `Python/structural_lib/services/` | Orchestration, adapters, and exports |
| **UI / I/O** | `react_app/`, `fastapi_app/`, and the Python CLI | User and application interfaces |

Each layer imports only from the layers beneath it. See the
[root architecture overview](https://github.com/Pravin-surawase/structural_engineering_lib#architecture).

---

## 📚 Related Documentation

| Document | Purpose |
|----------|---------|
| [Guidelines](../guidelines/README.md) | Development standards |
| [Architecture](../architecture/README.md) | System design decisions |
| [Agent Quick Reference](../agents/guides/agent-quick-reference.md) | Cheat sheet with first session workflow |

---

**Parent:** [docs/README.md](../README.md)
