## Why

Admins want to see how a patient is built and how patients relate, and to
remove a patient quickly.

## What Changes

- Manage → Graph: all patients with specialties and conversation types, or one
  patient with everything it is made of (facts by when they are told, records,
  scans and media, documents, checklist, practice moments, solution); click a
  node for details; open or edit from there.
- Manage → Patients: list with portrait, status, edit, graph and delete (with
  confirmation, Delete patients permission).

## Impact

`repositories/graph_view.py`, `GET /admin/cases/graph`, cytoscape view, admin list.
