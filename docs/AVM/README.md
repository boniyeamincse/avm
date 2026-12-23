# Ariba Vulnerability Manager (AVM) — Documentation

> **Purpose:** Navigation and source-of-truth map for the product and V1 planning documents.
>
> **Status:** Planning draft; not an approved implementation or production runbook.
> **Last updated:** 2026-12-23

The source idea remains in [docs/idea.md](../idea.md). This folder turns that idea into a reviewable product baseline and an initial V1 delivery package. Initial V1 backend and frontend slices have since been implemented; see [DEV_TASKS.md](../../DEV_TASKS.md) for current implementation evidence and status.

## Product baseline

1. [Naming and brand](1、Ariba Vulnerability Manager-命名与品牌说明.md)
2. [Glossary](2、Ariba Vulnerability Manager-术语表与词汇表.md)
3. [Market and business analysis](3、Ariba Vulnerability Manager-市场与商业分析.md)
4. [Technical feasibility](4、Ariba Vulnerability Manager-技术与可行性分析.md)
5. [Technical strategy and roadmap](5、Ariba Vulnerability Manager-技术方案与路线.md)
6. [Product and release plan](6、Ariba Vulnerability Manager-产品与版本规划.md)
7. [Domain model](7、Ariba Vulnerability Manager-领域模型设计.md)
8. [System architecture](8、Ariba-Vulnerability-Manager-Architecture.md)
9. [Visual and interaction DNA](9、Ariba Vulnerability Manager-视觉与交互DNA规范.md)
10. [Feature menu and release mapping](10、Ariba Vulnerability Manager-功能菜单与版本规划.md)
11. [Product architecture and two-layer plan](11、Ariba Vulnerability Manager-产品架构与双层规划.md) — management review pack: target 10-module IA, Infrastructure VM vs Web App & API Security split, release mapping, implementation status, open decisions

## V1 delivery package

- [Research plan](V1/1、Ariba Vulnerability Manager-需求调研文档-V1.md)
- [Requirements analysis](V1/2、Ariba Vulnerability Manager-需求分析文档-V1.md)
- [V1 architecture delta](V1/3、Ariba-Vulnerability-Manager-V1-Architecture.md)
- [Feature and screen plan](V1/4、Ariba Vulnerability Manager-功能与界面规划-V1.md)
- [V1 PRD](V1/5、Ariba Vulnerability Manager-PRD文档-V1.md)
- [V1 menu](V1/6、Ariba Vulnerability Manager-功能菜单与版本规划-V1.md)
- [V1 UI specification](V1/7、Ariba Vulnerability Manager-UI设计说明-V1.md)

## API contract draft

- [API implementation notes and remaining candidates](API.md)
- [Generated OpenAPI contract](openapi.yaml) — tracks implemented API routes; proposals that are not implemented are excluded.

## Delivery support

The documents in [其他/](其他/) are working handoff templates. They are intentionally not completed as if engineering, testing, release, or operations had already happened.

## Evidence and decision policy

- **Confirmed from source:** the original idea proposes a hybrid vulnerability-management platform, a Python/Django API, React/TypeScript UI, PostgreSQL, asynchronous scanner workers, external intelligence feeds, Wazuh integration, and authorized-scope controls. See [docs/idea.md](../idea.md).
- **Assumption:** modular monolith control plane with isolated, asynchronous scanner workers is the initial design direction.
- **To confirm:** target customer interviews, legal/commercial model, tenant isolation requirements, hosting model, supported scan profiles, team capacity, release dates, budget, SLAs, and data-retention requirements.
- External market sizing and pricing are not asserted without sourced research. Tool/license compatibility must be rechecked before a commercial release.

## Language policy

English is the canonical language for the planning documents in this set. Bangla equivalents are included in the glossary, and user-facing UI is planned to support Bangla and English. Chinese is not used as a document language in this set. Translate the canonical documents only when a specific audience or delivery need is approved.

## Reading order

Read product documents 1–11 in sequence (management reviewers can start at [document 11](11、Ariba Vulnerability Manager-产品架构与双层规划.md) for the summary), then V1 documents 1–7. Record decisions and replace assumptions only after an accountable owner approves evidence. See [technical and feasibility analysis](4、Ariba Vulnerability Manager-技术与可行性分析.md) for the initial validation gates.

---

**Document version:** 1.0.0  
**Created:** 2026-12-23  
**Status:** Draft for review