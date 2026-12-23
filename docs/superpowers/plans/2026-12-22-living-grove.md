# Living Grove Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for this single-worker implementation. Steps are verification checkpoints.

**Goal:** Prove an offline archive-to-experiment-and-back crossing.
**Architecture:** Reuse Compost citation resolution and Circulation, Seed Factory
creation, and Idea Grove's original Composer via a local adapter.
**Tech Stack:** Compost's Python 3.11+ and optional Node 24.
**Spec:** docs/superpowers/specs/2026-12-22-living-grove-design.md

- [x] Write a failing CLI test for the one-excerpt round trip, preview gate,
  wrong citation, replay and cold lookup.
- [x] Implement bounded brief, plant, and return subcommands in grove.py;
  add an optional handoff marker to the existing Seed Factory note.
- [x] Use a pinned local donor for Composer rendering; verify it passes only
  the selected brief, without importing archives or automatically running labs.
- [x] Run the closed specimen and full Compost regression tests; document
  the exact replay and what remains unwired.
