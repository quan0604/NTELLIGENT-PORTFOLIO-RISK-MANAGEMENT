# US Economic Calendar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Automatically refresh the US calendar and answer calendar questions from the same server-side data.

**Architecture:** Persist snapshot freshness. Share the calendar query across HTTP and chat. Share polling between V3 surfaces.

**Tech Stack:** FastAPI, PostgreSQL, Alembic, React, Vitest.

**Spec:** docs/superpowers/specs/2026-12-28-v3-us-economic-calendar-design.md

## Review Focus

Vietnam day boundaries, stale/empty feeds, confirmation of Actual, polling concurrency, local chat persistence.

- [x] Persist snapshot freshness and return it from the list API.
- [x] Render calendar answers from the shared calendar service using the existing chat SSE contract.
- [x] Reuse polling on Overview and Chart and show last successful sync.
- [x] Run regression tests and build on v3/thi-truong.

PostgreSQL calendar and chat regressions, the V3 browser calendar scenario and the frontend build passed. The existing Twelve Data reconnect test timed out on the unchanged baseline. Live Trading Economics acceptance requires an authorized key, an enabled worker and a real release.
