# Architecture

Deep dives into project structure, design decisions, and system architecture.

**Updated:** 2026-12-21

---

## 🏗️ Quick Architecture Summary

Start with the [current four-layer design](unified-architecture-v1.md#current-python-architecture)
and [what the checks cover](unified-architecture-v1.md#what-the-architecture-checks-establish).
Trace a request through the supported API, the calculations and the supplied
layout to the decision consumed by a report or application.

### Layer Architecture

| Layer | Modules | Rules |
|-------|---------|-------|
| **Core types** | `core/` | Shared contracts and code-independent validation |
| **Design codes** | `codes/` | Pure engineering rules, explicit units and no I/O |
| **Services** | `services/` | Compose checked results through supported operations |
| **Applications and I/O** | FastAPI, React and external applications | Translate inputs and present scoped decisions |

---

## 📋 Contents

### High-Level Architecture

| Document | Description |
|----------|-------------|
| [Engineering roadmap](../planning/engineering-verification.md) | Current review order, preserved cases and scope |
| [Project overview](project-overview.md) | Original beam and workbook scope |
| [mission-and-principles.md](mission-and-principles.md) | Core principles and non-negotiables |

### Detailed Architecture

| Document | Description |
|----------|-------------|
| [deep-project-map.md](deep-project-map.md) | Consolidated architecture and data flow |
| [visual-architecture.md](visual-architecture.md) | Mermaid diagrams for layers and modules |
| [data-flow-diagrams.md](data-flow-diagrams.md) | Job runner + smart designer data flow |
| [dependencies.md](dependencies.md) | Module dependency graph |

### Historical

| Document | Description |
|----------|-------------|
| [architecture-review-2025-12-27.md](architecture-review-2025-12-27.md) | Architecture review notes |

---

## 🎯 Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Deterministic outputs** | Same input → same output (testable, predictable) |
| **Explicit units** | No hidden conversions (mm, N, N/mm²) |
| **Cross-platform comparison** | State the matched operation, inputs, builds and limits |
| **Layer separation** | Code-specific calculations remain independent of host applications |
| **Traceability** | Link each reviewed decision to its basis and evidence |

---

## 📚 Related Documentation

| Document | Purpose |
|----------|---------|
| [API Reference](../reference/api.md) | Function signatures |
| [IS 456 Formulas](../reference/is456-formulas.md) | Formula reference |
| [Contributing Guide](../contributing/README.md) | Development workflow |

---

**Parent:** [docs/README.md](../README.md)
